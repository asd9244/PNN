# 영양제 사진 인식 시험

영양제 성분표 사진을 읽은 결과가 정답과 얼마나 맞는지 잰다. 사진에서 글자를 읽는 1단계(PaddleOCR) 결과는 저장해 두고, 그 글자를 '이름: 함량' 줄로 정리하는 2단계 모델만 바꿔 가며 비교한다.

| 파일 | 내용 |
|---|---|
| `bench.py` | 시험 도구. 사진별 정답(성분 이름과 함량)이 파일 안에 있다 |
| `results/2026-12-01.json` | 사진별 점수. 사진에서 읽은 원문은 넣지 않았다 |

사진(`test_image/`)은 저장소에 올리지 않는다.

## 다시 하는 법

ai-server 폴더에서, AI 서버로 사진을 한 장 보내 OCR 서버(8090)를 켜 둔 상태로:

```powershell
.venv\Scripts\python.exe ..\docs\eval\photo-recognition\bench.py ..\test_image <저장소 밖 폴더> stage1 4096
.venv\Scripts\python.exe ..\docs\eval\photo-recognition\bench.py ..\test_image <같은 폴더> stage2 qwen2.5:7b qwen
.venv\Scripts\python.exe ..\docs\eval\photo-recognition\bench.py ..\test_image <같은 폴더> stage2 gemma4:e4b gemma nothink
```

출력 폴더에는 사진에서 읽은 원문이 저장되니 저장소 밖에 둔다.

## 결과 (2026-12-01)

사진 11장 중 정상 사진 9장(성분 136개)으로 셌다. 나머지 2장은 같은 글자를 끝없이 반복해 OCR 출력 상한(4096토큰)에 닿은 사진이다.

| 정리 모델 | 맞힌 성분 | 함량까지 맞음 | 엉뚱한 항목 |
|---|---|---|---|
| Qwen2.5 7B | 125 | 125 | 4 |
| gemma4:e4b (생각 끔) | **133** | **133** | **2** |

11/23에 모델을 바꿀 때는 Qwen 123개, gemma 131개였다. 그 뒤 11/24에 이름과 함량을 나누는 코드를 고치면서(`5abc319`) 두 모델 모두 2개씩 늘었다. 이 도구는 지금 코드의 함수를 그대로 가져다 쓰므로 지금 숫자가 나온다.
