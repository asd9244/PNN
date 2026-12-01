"""Issue #15 재확인: 사진 1장과 근거 읽기 1건을 동시에 보냈을 때 근거 읽기가 사진에 묶이는지 본다.

measure.py의 '사진 + 근거 읽기' 2회차와 같은 조합(사진 2번째 + 근거 요청 2번째)을
혼자 근거 읽기 / 혼자 사진 / 둘 동시 순서로 3번 잰다.

사용법 (ai-server 폴더에서, ai-server 가상환경의 python):
  python ../docs/eval/gpu-location/recheck_15.py <문장 JSON> <결과 JSON> [AI 서버 주소]

고치기 전 코드와 비교하려면 고치기 직전 커밋을 다른 폴더에 꺼내 다른 포트로 띄운 뒤 그 주소를 준다:
  git worktree add <임시 폴더> 9c64011^      (+ ai-server/.env 복사)
  <임시 폴더>/ai-server 에서: <이 저장소>/ai-server/.venv/Scripts/python.exe -m uvicorn app.main:app --port 8001
  python ../docs/eval/gpu-location/recheck_15.py sentences.json before.json http://127.0.0.1:8001
문장 JSON 만드는 법은 README.md 참고.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import measure as m  # noqa: E402

base = sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:8000"
photos = sorted((HERE.parents[2] / "test_image").glob("*.jpg"))
sentences = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
reqs = [sentences[i:i + m.SENTENCES_PER_REQUEST] for i in range(0, len(sentences), m.SENTENCES_PER_REQUEST)]

out = {"base": base, "solo_evidence": [], "solo_photo": [], "together": []}
for r in range(3):
    out["solo_evidence"].append(m.call_evidence(base, reqs[1])["sec"])
    out["solo_photo"].append(m.call_photo(base, photos[1])["sec"])
    t = m.run_together([("사진", m.call_photo, (base, photos[1])), ("근거", m.call_evidence, (base, reqs[1]))])
    out["together"].append({x["job"]: x["sec"] for x in t})
    print(r, out["solo_evidence"][-1], out["solo_photo"][-1], out["together"][-1], flush=True)
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
