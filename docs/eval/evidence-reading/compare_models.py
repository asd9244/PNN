"""3단계 근거 읽기를 Gemini / gemma4:e4b / qwen3.5:9b로 같은 입력에 돌려 비교한다.
사용 (ai-server 폴더에서, 백엔드 8080·Ollama 켠 상태): .venv/Scripts/python.exe ../docs/eval/evidence-reading/compare_models.py . <결과 json> [모델들...]
- 입력: 실제 Spring /api/interaction/evidence 결과로 Spring과 똑같이 문장 목록을 만든다.
- 프롬프트·파싱: 프로젝트의 evidence_reading.py를 그대로 가져다 쓴다.
- 채점: Spring EvidenceCheckService와 같은 기준(근거 구절 글자 대조, 숫자 대조).
"""
import json, re, sys, time
import requests

sys.path.insert(0, sys.argv[1])
from app.api.v1.endpoints import evidence_reading as er  # noqa: E402
from app.services.gemini_service import chat as gemini_chat  # noqa: E402

OUT = sys.argv[2]
MODELS = sys.argv[3:] or ["gemini", "gemma4:e4b", "qwen3.5:9b"]
DRUGS = [3124, 15974, 9790, 12907, 12942, 14384]
NUTRIENTS = ["철분", "칼슘", "마그네슘", "아연", "칼륨", "엽산", "비타민 A", "비타민 B6", "비타민 B12",
             "비타민 C", "비타민 D", "비타민 E", "비타민 K", "비오틴", "오메가3", "세인트존스워트"]
NUMBER = re.compile(r"\d+(\.\d+)?")


def squash(s):
    return (s or "").replace("…", "").replace(" ", "").replace("\n", "").replace("\t", "").replace("\r", "")


def quote_ok(quote, sentence):  # Spring quoteAppearsIn과 같음
    q = re.sub(r"\s+", "", (quote or "").replace("…", ""))
    return len(q) >= 4 and q in re.sub(r"\s+", "", sentence.replace("…", ""))


def numbers_ok(text, sentence):  # Spring numbersAppearIn과 같음
    inside = {m.group() for m in NUMBER.finditer(sentence)}
    return all(m.group() in inside for m in NUMBER.finditer(text or ""))


def build_items(drug_id):
    r = requests.get("http://localhost:8080/api/interaction/evidence",
                     params={"drugId": drug_id, "nutrients": ",".join(NUTRIENTS)}, timeout=60).json()
    ids, groups = {}, {}
    for n in r["nutrients"]:
        for s in n["sentences"]:
            ids.setdefault(s, len(ids) + 1)
            groups.setdefault(ids[s], []).append(n["matchedGroup"])
    items = [er.EvidenceItem(id=i, sentence=s, nutrients=groups[i]) for s, i in ids.items()]
    return r["drugName"], items


def call(model, system, user):
    if model == "gemini":
        return gemini_chat(prompt=user, system=system)
    body = {"model": model, "stream": False, "format": "json", "options": {"temperature": 0, "num_ctx": 8192},  # 기본 대화 길이로는 긴 답이 잘림
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if model.startswith("qwen"):
        body["think"] = False  # 생각 모드 끔
    r = requests.post("http://localhost:11434/api/chat", json=body, timeout=600)
    r.raise_for_status()
    return r.json()["message"]["content"]


cases = [(d, *build_items(d)) for d in DRUGS]
print("약", len(cases), "개 / 묻는 (문장, 성분) 짝", sum(len(it.nutrients) for _, _, its in cases for it in its), "개", flush=True)
report = {"cases": [{"drugId": d, "drugName": n, "items": [it.model_dump() for it in its]} for d, n, its in cases], "models": {}}

for model in MODELS:
    if model != "gemini":
        call(model, "JSON으로 답하세요.", '{"ping": 1} 을 그대로 돌려주세요.')  # 모델을 GPU에 미리 올림 (불러오는 시간은 재지 않음)
    m = {"pairs": 0, "verified": 0, "parse_fail": 0, "errors": 0, "seconds": [], "answers": []}
    for i, (drug_id, name, items) in enumerate(cases):
        if model == "gemini" and i > 0:
            time.sleep(1.5)
        req = er.EvidenceReadRequest(drug_name=name, items=items)
        asked = {(it.id, g): it.sentence for it in items for g in it.nutrients}
        m["pairs"] += len(asked)
        t0 = time.time()
        try:
            text = call(model, er.SYSTEM_PROMPT, er._build_user_prompt(req))
        except Exception as e:
            m["errors"] += 1
            print(f"[{model}] {name[:10]} 호출 실패: {e}", flush=True)
            continue
        m["seconds"].append(round(time.time() - t0, 1))
        results = er._parse(text)
        if not results:
            m["parse_fail"] += 1
        seen = set()
        for r in results:
            key = (r.id, r.nutrient)
            sentence = asked.get(key)
            ok = sentence is not None and key not in seen and quote_ok(r.quote, sentence) \
                and numbers_ok(f"{r.explanation} {r.action}", sentence)
            seen.add(key)
            if ok:
                m["verified"] += 1
            m["answers"].append({"drugId": drug_id, "id": r.id, "nutrient": r.nutrient, "kind": r.kind, "ok": ok,
                                 "quote": r.quote, "explanation": r.explanation, "action": r.action})
        print(f"[{model}] {name[:10]} {m['seconds'][-1]}초, 결과 {len(results)}건", flush=True)
    report["models"][model] = m
    json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("\n모델 | 통과/전체 짝 | 평균 시간 | JSON 실패 | 호출 실패")
for model, m in report["models"].items():
    avg = round(sum(m["seconds"]) / len(m["seconds"]), 1) if m["seconds"] else "-"
    print(f"{model} | {m['verified']}/{m['pairs']} | {avg}초 | {m['parse_fail']} | {m['errors']}")
