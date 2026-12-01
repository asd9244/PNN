"""영양제 사진 인식 시험: 1단계(PaddleOCR) 결과를 저장해 두고, 2단계 정리 모델만 바꿔 같은 정답으로 비교한다.

사용법 (ai-server 폴더에서, ai-server 가상환경의 python):
  1단계: python ../docs/eval/photo-recognition/bench.py <사진 폴더> <출력 폴더> stage1 4096
         (PaddleOCR 서버 http://127.0.0.1:8090 이 켜져 있어야 함. AI 서버가 첫 사진 때 자동으로 켬. 4096은 지금 코드의 OCR 출력 상한)
  2단계: python ../docs/eval/photo-recognition/bench.py <사진 폴더> <출력 폴더> stage2 <모델> <이름> [nothink]
         (Ollama http://127.0.0.1:11434. 지금 앱 설정은 gemma4:e4b + nothink)
  실제 API로: python ../docs/eval/photo-recognition/bench.py <사진 폴더> <출력 폴더> endpoint <이름>

- 2단계 프롬프트·옵션은 supplement_recognition.py와 같고, 3단계(줄을 이름·함량으로 나누기)는
  supplement_recognition.parse_nutrients를 그대로 가져다 쓴다.
- 사진은 저장소에 없다(test_image/). 출력 폴더에는 OCR 원문이 들어가므로 저장소 밖에 둔다.
"""
import base64, json, os, re, sys, time
import requests
from openai import OpenAI

# 지금 코드의 3단계(이름·함량 나누기)를 그대로 쓴다
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'ai-server'))
from app.api.v1.endpoints.supplement_recognition import parse_nutrients  # noqa: E402

IMG_DIR, OUT_DIR, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------- 정답 (사진 이름 끝자리 → [(이름, 찾는 패턴, 함량 후보)]) ----------------
def n(name, pat, *amounts):
    return (name, pat, amounts)

VA, VC, VD, VE, VK = r"vitamin\s*a\b|비타민\s*a", r"vitamin\s*c\b|비타민\s*c", r"vitamin\s*d|비타민\s*d", r"vitamin\s*e\b|비타민\s*e", r"vitamin\s*k\b|비타민\s*k"
B1, B2, B3 = r"thiamin|vitamin\s*b\s*1(?!\d)|비타민\s*b\s*1(?!\d)", r"riboflavin|vitamin\s*b\s*2|비타민\s*b\s*2", r"niacin"
B6, B9, B12 = r"vitamin\s*b\s*6|비타민\s*b\s*6", r"fola|folic", r"vitamin\s*b\s*12"
GT = {
    "170343522": [n("Calories", r"calorie", 20), n("Protein", r"protein", 4), n("Vitamin C", VC, 90), n("Sodium", r"sodium", 20),
                  n("Collagen Peptides", r"hydrolyzed|marine|collagen", 5), n("Hyaluronic Acid", r"hyaluronic", 60)],
    "170344308": [n("Vitamin D3", VD, 10, 400), n("Calcium", r"calcium", 1000), n("Magnesium", r"magnesium", 400), n("Zinc", r"zinc", 15)],
    "170345000": [n("Vitamin A", VA, 1050), n("Vitamin C", VC, 120), n("Vitamin D3", VD, 25, 1000), n("Vitamin E", VE, 27), n("Vitamin K", VK, 60),
                  n("Thiamin", B1, 1.5), n("Riboflavin", B2, 1.7), n("Niacin", B3, 20), n("Vitamin B6", B6, 6), n("Folate", B9, 500, 300),
                  n("Vitamin B12", B12, 100), n("Biotin", r"biotin", 30), n("Pantothenic Acid", r"pantothen", 10), n("Calcium", r"calcium", 210),
                  n("Phosphorus", r"phosph", 20), n("Iodine", r"iodine", 150), n("Magnesium", r"magnesium", 75), n("Zinc", r"zinc", 15),
                  n("Selenium", r"selenium", 21), n("Copper", r"copper", 0.5), n("Manganese", r"manganese", 4), n("Chromium", r"chromium", 60),
                  n("Molybdenum", r"molybdenum", 50), n("Chloride", r"chloride", 72), n("Potassium", r"potassium", 80),
                  n("Lutein", r"lutein", 300), n("Lycopene", r"lycopene", 600)],
    "170345857": [n("Vitamin A", VA, 1260), n("Vitamin C", VC, 180), n("Vitamin D", VD, 50), n("Vitamin E", VE, 60), n("Vitamin K", VK, 120),
                  n("Thiamin", B1, 12), n("Riboflavin", B2, 17), n("Niacin", B3, 25), n("Vitamin B6", B6, 7), n("Folate", B9, 400),
                  n("Vitamin B12", B12, 60), n("Pantothenic Acid", r"pantothen", 100), n("Iodine", r"iodine", 113), n("Magnesium", r"magnesium", 40),
                  n("Zinc", r"zinc", 11), n("Selenium", r"selenium", 140), n("Copper", r"copper", 1.5), n("Manganese", r"manganese", 2.3),
                  n("Chromium", r"chromium", 35), n("Molybdenum", r"molybdenum", 45), n("Calcium", r"calcium", 50), n("Iron", r"iron", 10),
                  n("Probiotic Enzyme Blend", r"probiotic", 45), n("Vanadium", r"vanadium", 20)],
    "170346581": [n("Calories", r"calorie", 10), n("Total Carbohydrate", r"(total\s*)?carbohydrate", 3), n("Xylitol", r"xylitol", 2),
                  n("Vitamin A", VA, 1500, 5000), n("Vitamin C", VC, 60), n("Vitamin D", VD, 13, 500), n("Vitamin E", VE, 20, 30),
                  n("Thiamin", B1, 1.5), n("Riboflavin", B2, 1.7), n("Niacin", B3, 20), n("Vitamin B6", B6, 2), n("Folate", B9, 17, 10),
                  n("Vitamin B12", B12, 6), n("Biotin", r"biotin", 50), n("Pantothenic Acid", r"pantothen", 10), n("Calcium", r"calcium", 25),
                  n("Iron", r"iron", 5), n("Iodine", r"iodine", 100), n("Magnesium", r"magnesium", 10), n("Zinc", r"zinc", 3),
                  n("Selenium", r"selenium", 35), n("Manganese", r"manganese", 1), n("Chromium", r"chromium", 60)],
    "170347379": [n("Calcium", r"calcium", 220), n("Phosphorus", r"phosph(orus)?\b(?!ati)", 160),
                  n("Alpha-GPC", r"alpha|glycerylphosphoryl", 300), n("Phosphatidylserine", r"phosphatidyl", 100)],
    "170348290": [n("Vitamin A", VA, 1300, 4333), n("Vitamin C", VC, 120), n("Vitamin D3", VD, 25, 1000), n("Vitamin E", VE, 15), n("Vitamin K", VK, 90),
                  n("Thiamine", B1, 1.4), n("Riboflavin", B2, 1.6), n("Niacin", B3, 18), n("Vitamin B6", B6, 2), n("Folate", B9, 1020),
                  n("Vitamin B12", B12, 8), n("Biotin", r"biotin", 35), n("Pantothenic Acid", r"pantothen", 7), n("Iron", r"iron", 27),
                  n("Iodine", r"iodine", 290), n("Zinc", r"zinc", 13), n("Selenium", r"selenium", 70), n("Copper", r"copper", 1.3),
                  n("Manganese", r"manganese", 2.6), n("Chromium", r"chromium", 45), n("Molybdenum", r"molybdenum", 50),
                  n("Choline", r"choline", 275), n("Potassium", r"potassium", 99), n("DHA", r"dha", 200), n("Marigold extract", r"marigold", 17.5)],
    "170542594": [n("열량", r"열량", 14), n("탄수화물", r"탄수화물", 1.3), n("단백질", r"단백질", 0), n("지방", r"지방", 1), n("나트륨", r"나트륨", 0),
                  n("실리마린", r"실리마린", 130), n("로사빈", r"로사빈", 4.2), n("아스타잔틴", r"아스타잔틴", 4), n("옥타코사놀", r"옥타코사놀", 7),
                  n("비타민A", VA, 700), n("비타민B1", B1, 1.2), n("비타민B2", B2, 1.4), n("비타민B6", B6, 1.5), n("비타민C", VC, 100),
                  n("비타민D", VD, 10), n("칼슘", r"칼슘", 210), n("아연", r"아연", 2.55)],
    "170544283": [n("구아이페네신", r"구아이페네신", 41.6), n("dl-메틸에페드린염산염", r"(dl\s*-?\s*)?메틸에페드린", 12.5),
                  n("덱스트로메토르판", r"덱스트로메토르판", 8), n("슈도에페드린염산염", r"슈도에페드린", 15),
                  n("아세트아미노펜", r"아세트아미노펜", 200), n("클로르페니라민말레산염", r"클로르페니라민", 1.25)],
    "170546211": [n("클로르족사존", r"클로르족사존", 150), n("에텐자미드", r"에텐자미드", 150), n("카페인수화물", r"카페인", 25, 22.87)],
}
# 정답 표에는 없지만 실제 제품에 적힌 성분이라 '엉뚱한 항목'으로 치지 않는 것
ALLOWED_EXTRA = {
    "170542594": r"밀크씨슬|홍경천|헤마토코쿠스|옥타코사놀|1일\s*섭취량",
    "170345000": r"beta-?carotene|folic",
    "170346581": r"l-?methylfolate",
    "170348290": r"lutein|zeaxanthin",
}
LABEL = {"170343522": "콜라겐(영어, 옆에 긴 글)", "170344308": "D3·칼슘·마그네슘·아연(영어)", "170345000": "종합비타민 2단 표(영어)",
         "170345857": "종합비타민(영어)", "170346581": "종합비타민 점선 표(영어)", "170347379": "알파GPC(영어)",
         "170348290": "종합비타민(영어, 옆면 주소)", "170541031": "약 봉투 복약안내(한글)", "170542594": "건강기능식품(한글, 누운 사진)",
         "170544283": "감기약 설명(한글, 누운 사진)", "170546211": "진통제 설명(한글)"}


def images():
    for f in sorted(os.listdir(IMG_DIR)):
        if f.lower().endswith(".jpg"):
            yield f[-13:-4], os.path.join(IMG_DIR, f)


# ---------------- 1단계: PaddleOCR (supplement_recognition.py 와 같은 호출) ----------------
def stage1():
    client = OpenAI(base_url="http://127.0.0.1:8090/v1", api_key="sk-no-key-required")
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else None  # 시험용 출력 한도 (지금 코드엔 없음)
    for key, path in images():
        if os.path.exists(os.path.join(OUT_DIR, f"ocr_{key}.txt")):
            continue
        b64 = base64.b64encode(open(path, "rb").read()).decode()
        t = time.time()
        extra = {"max_tokens": limit} if limit else {}
        r = client.chat.completions.create(model="paddleocr-vl", temperature=0.0, messages=[{"role": "user", "content": [
            {"type": "text", "text": "OCR. Please output text using plain Unicode characters directly (e.g., µ, α):"},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}], **extra)
        text = r.choices[0].message.content.strip()
        sec = time.time() - t
        open(os.path.join(OUT_DIR, f"ocr_{key}.txt"), "w", encoding="utf-8").write(text)
        print(f"[1단계] {key} {sec:5.1f}s  글자 {len(text)}  출력토큰 {r.usage.completion_tokens if r.usage else '?'}"
              f"  끝남: {r.choices[0].finish_reason}", flush=True)
        with open(os.path.join(OUT_DIR, "stage1_time.json"), "a", encoding="utf-8") as fp:
            fp.write(json.dumps({"key": key, "sec": sec, "finish": r.choices[0].finish_reason}) + "\n")


# ---------------- 3단계: supplement_recognition.parse_nutrients (위에서 가져옴) ----------------
parse = parse_nutrients


def norm(name):
    return re.sub(r"^[^0-9a-zA-Z가-힣]+", "", name).lower()


def score(key, items):
    gt = GT.get(key)
    if gt is None:
        return None
    found, amount_ok, junk, used = set(), 0, [], set()
    for it in items:
        nm = norm(it["name"])
        hit = None
        for i, (gname, pat, amounts) in enumerate(gt):
            if i not in found and re.match(pat, nm, re.IGNORECASE):
                hit = i
                break
        if hit is None:
            # 이미 찾은 성분의 중복이거나 허용된 추가 성분이면 엉뚱한 항목 아님
            dup = any(re.match(p, nm, re.IGNORECASE) for _, p, _ in gt)
            extra = ALLOWED_EXTRA.get(key) and re.search(ALLOWED_EXTRA[key], nm, re.IGNORECASE)
            if not dup and not extra:
                junk.append(it["name"])
            continue
        found.add(hit)
        amounts = gt[hit][2]
        if it["amount"] is not None and any(abs(it["amount"] - a) < 1e-6 for a in amounts):
            amount_ok += 1
    missed = [gt[i][0] for i in range(len(gt)) if i not in found]
    return {"total": len(gt), "found": len(found), "amount_ok": amount_ok, "junk": junk, "missed": missed}


def stage1_presence(key, ocr_text):
    """1단계 글자 안에 성분 이름이 나오기는 하는지 (대략)."""
    gt = GT.get(key)
    if gt is None:
        return None
    low = ocr_text.lower()
    return sum(1 for _, pat, _ in gt if re.search(pat, low, re.IGNORECASE))


# ---------------- 2단계: 정리 모델 (supplement_recognition.py 와 같은 프롬프트·호출) ----------------
def unload(model):
    try:
        requests.post("http://127.0.0.1:11434/api/generate", json={"model": model, "keep_alive": 0}, timeout=30)
    except Exception:
        pass


def stage2(model, label):
    client = OpenAI(base_url="http://127.0.0.1:11434/v1", api_key="sk-no-key-required")
    for other in ("qwen2.5:7b", "gemma4:e4b"):
        unload(other)
    client.chat.completions.create(model=model, messages=[{"role": "user", "content": "hi"}], temperature=0.0, max_tokens=5)  # 미리 올려 두기
    ps = requests.get("http://127.0.0.1:11434/api/ps").json()["models"]
    print(f"[{label}] 메모리: " + ", ".join(f"{m['name']} 전체 {m['size']/1e9:.1f}GB 중 GPU {m['size_vram']/1e9:.1f}GB" for m in ps), flush=True)
    results = []
    for key, _ in images():
        raw_ocr_text = open(os.path.join(OUT_DIR, f"ocr_{key}.txt"), encoding="utf-8").read()
        refine_prompt = f"""
        아래 영양 성분표 텍스트에서 '영양소 이름'과 '함량'만 찾아서 한 줄에 하나씩 나열해줘.
        % 정보나 기타 정보는 모두 제외하고 오직 '이름: 함량' 형식으로만 적어줘.
        절대 요약하지 말고 모든 성분을 다 적어.

        [원본 텍스트]
        {raw_ocr_text}
        """
        t = time.time()
        if NO_THINK:  # 생각 끄기: Ollama 기본 API로 think=False
            j = requests.post("http://127.0.0.1:11434/api/chat", timeout=300, json={
                "model": model, "messages": [{"role": "user", "content": refine_prompt}], "stream": False, "think": False,
                "options": {"temperature": 0, "num_predict": 2048, "num_ctx": 8192}}).json()
            from types import SimpleNamespace as NS
            r = NS(choices=[NS(message=NS(content=j["message"]["content"]), finish_reason=j.get("done_reason"))],
                   usage=NS(prompt_tokens=j.get("prompt_eval_count"), completion_tokens=j.get("eval_count")))
        else:
            r = client.chat.completions.create(model=model, messages=[{"role": "user", "content": refine_prompt}],
                                               temperature=0.0, max_tokens=2048)
        sec = time.time() - t
        refined = (r.choices[0].message.content or "").strip()
        items = parse(refined)
        s = score(key, items)
        results.append({"key": key, "label": LABEL[key], "sec": round(sec, 1), "finish": r.choices[0].finish_reason,
                        "prompt_tokens": r.usage.prompt_tokens if r.usage else None,
                        "completion_tokens": r.usage.completion_tokens if r.usage else None,
                        "stage1_names": stage1_presence(key, raw_ocr_text), "score": s,
                        "items": items, "refined": refined})
        msg = f"{s['found']}/{s['total']} 함량맞음 {s['amount_ok']} 엉뚱 {len(s['junk'])}" if s else f"정답 없음, 항목 {len(items)}개"
        print(f"[{label}] {key} {sec:5.1f}s  {msg}  (끝남: {r.choices[0].finish_reason})", flush=True)
    json.dump(results, open(os.path.join(OUT_DIR, f"stage2_{label}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # 합계: 정답이 있고, 1단계가 출력 상한에 닿지 않은 사진만
    limited = set()
    tf = os.path.join(OUT_DIR, "stage1_time.json")
    if os.path.exists(tf):
        for line in open(tf, encoding="utf-8"):
            j = json.loads(line)
            if j.get("finish") == "length":
                limited.add(j["key"])
    ok = [x["score"] for x in results if x["score"] and x["key"] not in limited]
    print(f"[{label}] 합계 (정상 사진 {len(ok)}장): 성분 {sum(s['found'] for s in ok)}/{sum(s['total'] for s in ok)}"
          f"  함량맞음 {sum(s['amount_ok'] for s in ok)}  엉뚱 {sum(len(s['junk']) for s in ok)}"
          f"  (상한에 닿아 뺀 사진: {', '.join(sorted(limited)) or '없음'})")


def endpoint(label, skip):
    """실제 API(/api/v1/supplement/extract)에 사진을 보내 채점."""
    results, total = [], [0, 0, 0, 0, 0.0]
    for key, path in images():
        if key in skip:
            continue
        t = time.time()
        with open(path, "rb") as fp:
            j = requests.post("http://127.0.0.1:8000/api/v1/supplement/extract", timeout=300,
                              files={"image": (os.path.basename(path), fp, "image/jpeg")}).json()
        sec = time.time() - t
        items = j.get("nutrients", [])
        s = score(key, items)
        total[4] += sec
        if s:
            total[0] += s["total"]; total[1] += s["found"]; total[2] += s["amount_ok"]; total[3] += len(s["junk"])
        msg = (f"{s['found']}/{s['total']} 함량맞음 {s['amount_ok']} 엉뚱 {len(s['junk'])}" if s
               else f"정답 없음, 항목 {len(items)}개") + (f"  오류: {j['error']}" if j.get("error") else "")
        print(f"[{label}] {key} {sec:5.1f}s  {msg}", flush=True)
        results.append({"key": key, "sec": round(sec, 1), "score": s, "items": items, "error": j.get("error")})
    print(f"[{label}] 합계 성분 {total[1]}/{total[0]} 함량맞음 {total[2]} 엉뚱 {total[3]} 총시간 {total[4]:.1f}s")
    json.dump(results, open(os.path.join(OUT_DIR, f"endpoint_{label}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if MODE == "endpoint":
    endpoint(sys.argv[4], set(sys.argv[5].split(",")) if len(sys.argv) > 5 else set())
elif MODE == "stage1":
    stage1()
elif MODE == "stage2":
    NO_THINK = len(sys.argv) > 6 and sys.argv[6] == "nothink"
    stage2(sys.argv[4], sys.argv[5])
