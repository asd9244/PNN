# PNN_Project: 처방약·영양제 상호작용 분석 앱

## **1. 프로젝트 개요 (Project Overview)**

- 기획 배경: 처방약을 복용하는 동안 평소 섭취하던 영양제와의 상호작용을 일반 사용자가 직접 판단하기 어렵습니다. 흡수 방해, 시너지, 시간 간격 조정 등 의약학적 판단이 필요한 정보가 흩어져 있고, 일반인이 접근 가능한 공개 데이터셋(병용금기 등)도 약↔약 기준이라 약↔영양제 조합에는 사용할 수 없습니다.
- 프로젝트 목표: 복용 중인 처방약과 영양제를 등록하면, 약 설명서에서 그 영양 성분이 언급된 문장을 찾아 AI가 쉬운 말로 풀어 주고, 근거가 된 설명서 문장도 함께 보여 줍니다. 처방약은 식약처·한국의약품안전관리원·심평원 공공데이터를 통합한 의약품 4.8만 품목 DB에서 낱알식별·약품명으로 검색하고, 영양제는 성분표 사진을 찍거나 앨범에서 고르면 OCR로 자동 등록됩니다.

<br>

## **2. 기술 스택 (Tech Stack)**

- Backend

| Category | Detail (Java) |
| --- | --- |
| **BackEnd** | **Java 17**, **Spring Boot 3.5.11** |
| **Library & API** | **Spring Data JPA**, **QueryDSL** (동적 검색), **Spring Security**, **RestClient** (Server-to-Server Comm), **PDFBox** (PDF 텍스트 추출), Lombok, dotenv-java |
| **IDE** | IntelliJ IDEA |
| **Server** | Apache Tomcat (Spring Boot Embedded) |
| **Document** | **Swagger** (SpringDoc OpenAPI 3.0) |
| **CI** | **Gradle** (Build Tool) |
| **DataBase** | **PostgreSQL** |

<br>
<br>

- AI-server

| Category | Detail (Python) |
| --- | --- |
| **BackEnd** | **Python, FastAPI** |
| **Library & API** | **Ollama** + gemma4:e4b (설명서 문장 읽기, 영양제 추천, OCR 결과 정리), **PaddleOCR-VL 1.5** (영양성분표 OCR, llama.cpp 서버로 실행), pydantic, psycopg |
| **IDE** | **PyCharm** |
| **Server** | **Uvicorn** (FastAPI Server) |
| **Document** | **Swagger UI** (Built-in OpenAPI) |
| **CI** | **pip** |

<br>
<br>

- Frontend

| Category | Detail (TypeScript) |
| --- | --- |
| **FrontEnd** | **React Native / Expo** |
| **OS** | **Android** |
| **Library & API** | **React Navigation**, **Axios**, **Zustand**, **Expo Image Picker** |
| **IDE** | **VSCode** |
| **Server** | **Node.js** |
| **CI** | **npm** |

<br>
<br>

## **3. 시스템 아키텍처 (System Architecture)**

<div align="center">
  <img src="./assets/PnN_시스템_아키텍처.png" width="80%" />
</div>

<br>

- 모바일 앱이 Spring Boot 백엔드에 REST API로 요청
- Spring Boot는 PostgreSQL의 의약품 DB(4.8만 품목)에서 QueryDSL BooleanBuilder로 동적 검색 처리
- 약 설명서에서 영양 성분이 나오는 문장을 찾는 일은 Spring Boot가 AI 없이 처리
- 사진 글자 읽기, 설명서 문장 읽기, 영양제 추천은 FastAPI AI 서버가 내 PC의 GPU에서 처리
  - 사진: PaddleOCR-VL 1.5가 글자를 읽고 gemma4:e4b가 성분 이름과 함량만 정리
  - 설명서 문장 읽기와 영양제 추천: gemma4:e4b (Ollama)

<br>
<br>

## **4. 주요 기능 (Key Features)**

### 약품 검색

#### 1. 상세 검색

<div align="center">
<img src="./assets/약품검색_상세검색.gif" width="35%" />
</div>

- 약품명, 제조사명, 성분명 조건으로 약품 검색
- 성분명 검색 시 `drug_ingredients` 테이블과 JOIN하여 한글·영문 성분 양쪽 매칭
- QueryDSL BooleanBuilder로 입력된 조건만 동적 WHERE 절에 추가

<br>
<br>

#### 2. 낱알식별 검색

<div align="center">
<img src="./assets/약품검색_낱알식별1.gif" width="35%" />
<img src="./assets/약품검색_낱알식별2.gif" width="35%" />
</div>

- 모양·색상·제형·각인 등 다중 필터 조합 검색
- 각인·색상은 앞면/뒷면 양쪽 컬럼을 OR로 묶어 검색 정확도 보완
- 입력되지 않은 조건은 동적으로 제외

<br>
<br>

#### 3. 약품정보 / 복약정보 조회

<div align="center">
<img src="./assets/약품검색_약품정보_복약정보_조회.gif" width="35%" />
</div>

- 약품정보 탭: 약 사진, 전문/일반 구분, 판매사와 제조사, 보험코드, 성분과 함량(영문), 주성분 코드, 분류명, ATC 코드
- 복약정보 탭: e약은요 자료로 쉬운 효능 설명과 복용 시 주의사항 표시 (e약은요에 있는 약만)

<br>
<br>

#### 4. 주요정보 / DUR 조회

<div align="center">
<img src="./assets/약품검색_주요정보_DUR_조회.gif" width="35%" />
</div>

- 주요정보 탭: 품목기준코드, 유효기간, 저장방법, 포장단위와 효능효과·용법용량·주의사항 원문
- DUR 탭: 병용금기 성분, 임부와 특정 연령대 금기, 효능군 중복·용량·노인·투여기간 주의

<br>
<br>

### 상호작용 분석 — A. 약 × 영양제 비교

#### A-1. 약품 조회

<div align="center">
<img src="./assets/상호작용_약품조회.gif" width="35%" />
<img src="./assets/상호작용_약품조회2.gif" width="35%" />
</div>

- 분석할 처방약을 약품 검색 또는 낱알식별로 선택
- 선택한 약품을 분석 대상 리스트에 추가

<br>
<br>

#### A-2. 영양성분 식별

<div align="center">
<img src="./assets/상호작용_영양성분 식별.gif" width="35%" />
</div>

- 영양성분표 사진을 찍거나 앨범에서 골라 서버로 보냄
- PaddleOCR-VL이 글자를 읽고, gemma4:e4b가 성분 이름과 함량만 골라 정리한 뒤, 정규식으로 JSON을 만듦

<br>
<br>

#### A-3. 상호작용 분석

<div align="center">
<img src="./assets/상호작용_상호작용 분석.gif" width="35%" />
</div>

> GIF는 2026년 3월 화면입니다. 결과 화면은 11월에 새로 만들었습니다.

- 약 설명서의 "상호작용" 항목에서 영양 성분이 나오는 문장을 찾음. 성분은 철분, 칼슘, 비타민 D 등 16가지이고, 찾는 일은 AI 없이 코드가 함
- 찾은 문장만 gemma4:e4b가 읽고 '주의', '영향 없음', '기타 영향' 중 하나로 나눈 뒤 쉬운 설명과 할 일을 붙임
- AI가 인용한 구절이 설명서에 그대로 있는지 코드가 확인하고, 다르면 AI 설명을 빼고 설명서 원문만 보여 줌
- 한 번 읽은 문장은 결과를 저장해 두고, 다음부터는 AI를 부르지 않고 바로 보여 줌
- 상호작용 항목에 언급이 없으면 '설명서에 언급 없음'으로 표시. 금기 같은 다른 항목은 보지 않으므로 안전하다는 뜻은 아님

<br>
<br>

### 상호작용 분석 — B. 영양제 추천

#### B-1. 약품 조회

<div align="center">
<img src="./assets/상호작용_영양제추천_약품조회.gif" width="35%" />
</div>

- 장기 복용 중인 처방약을 검색·낱알식별로 등록

<br>
<br>

#### B-2. 기저 질환·상태 작성

<div align="center">
<img src="./assets/상호작용_영양제추천_기저 질환·상태 작성.gif" width="35%" />
</div>

- 기저 질환이나 건강 고민 입력 (선택 사항, 비워 둬도 추천됨)
- 입력한 내용은 복용 약 정보와 함께 gemma4:e4b에 전달

<br>
<br>

#### B-3. 추천 영양성분 분석

<div align="center">
<img src="./assets/상호작용_영양제추천_추천 영양성분 분석.gif" width="35%" />
</div>

- 복용 약과 입력한 고민을 바탕으로 gemma4:e4b가 영양 성분을 최대 2개 추천
- 약과 부딪힐 수 있는 성분은 빼고, 확신이 없으면 추천하지 말라고 프롬프트로 지시 (코드에서 따로 거르지는 않음)

<br>
<br>

#### B-4. 추천 제품 구매 링크

<div align="center">
<img src="./assets/상호작용_영양제추천_추천 제품 구매 링크(iherb).gif" width="35%" />
<img src="./assets/상호작용_영양제추천_추천 제품 구매 링크(쿠팡).gif" width="35%" />
</div>

- 추천된 성분 이름으로 쿠팡과 iHerb 검색 링크를 만들어 보여 줌

<br>
<br>

## **5. 프로젝트 종료 후 보완 (2026-11)**

2026년 3월에 마무리한 프로젝트를 11월에 다시 열어, AI가 내놓는 답에 근거를 붙이고 결과를 직접 잴 수 있게 만들었습니다. 아래 숫자는 모두 2026-12-01에 같은 시험을 다시 돌려 확인한 값입니다.

#### 1. 설명서 문장을 근거로 판단하도록 바꿈

처음에는 AI에게 약 이름과 영양제 이름만 주고 같이 먹어도 되는지 물었습니다. 답의 근거를 확인할 방법이 없어서, 약 설명서의 상호작용 항목에서 그 성분이 나오는 문장을 먼저 찾고 그 문장만 AI가 읽게 바꿨습니다. AI가 인용한 구절은 코드가 설명서 원문과 대조합니다.

- 약 6개에서 나온 문장과 성분 24쌍 모두 AI의 답이 원문 대조를 통과 (24/24)

#### 2. 외부 AI API 대신 내 PC의 모델 하나로

Gemini API는 무료 한도에 걸리거나 서버가 붐비면(503 오류) 기능이 멈췄습니다. 그래서 설명서 문장 읽기, 영양제 추천, 사진 결과 정리를 모두 내 PC에서 도는 gemma4:e4b 하나로 옮겼습니다.

- 사진 결과 정리: 성분표 사진 9장에 있는 성분 136개 중 기존 Qwen2.5는 125개, gemma는 133개를 맞힘 (엉뚱한 항목은 4개에서 2개로)

#### 3. 사진을 처리하는 동안 서버가 멈추던 문제

사진 한 장을 처리하는 동안 AI 서버가 다른 요청까지 붙잡고 있었습니다. 고친 뒤에는 다른 요청이 사진을 기다리지 않습니다.

- 사진과 설명서 문장 읽기를 동시에 3번 보냈을 때, 고치기 전에는 3번 모두 설명서 읽기가 사진에 묶였고, 고친 뒤에는 3번 모두 설명서 읽기가 먼저 끝남

#### 4. 영양제 추천을 재는 시험

추천이 잘 되는지 잴 방법이 없어서, 약 10개와 증상 2개를 묶은 20문제와 정답(약 설명서 기준)을 만들었습니다.

- 지금 추천은 같이 먹으면 안 되는 성분을 피한 문제가 20개 중 17~18개 (6번 반복)
- 설명서에서 부족해질 성분을 뽑아 추천하는 방식도 시험했지만, 와파린에 비타민 K처럼 피해야 할 성분을 내놓아서 쓰지 않음

#### 5. 자동 테스트

3월에는 앱이 뜨는지만 보는 테스트(contextLoads) 1개뿐이었습니다. 지금은 백엔드 56개와 AI 서버 9개, 모두 65개이고 전부 통과합니다. contextLoads는 `backend/.env` 값을 환경 변수로 넣어야 통과합니다.

#### 그 밖에 고친 것

- 성분표의 "1,000 mg"을 1로 읽던 문제
- "Vitamin B12"의 12를 함량으로 읽거나, B₆·B₁₂ 같은 아래 첨자 때문에 상호작용 검사에서 빠지던 문제
- 같은 글자를 끝없이 반복하는 사진이 OCR 서버를 붙잡던 문제 (출력 길이에 상한을 둬서 이런 사진도 15초 안팎에 끝남)
- 질환 칸을 비우면 추천이 오류(422)로 실패하던 문제
- 설명서 글의 띄어쓰기가 사라져 단어가 붙어 나오던 문제

시험 도구와 결과는 [`docs/eval/`](./docs/eval/)에 있어서 다시 돌려 볼 수 있습니다.

로그인, 배포, 지인 사용은 하지 않고 2026년 12월에 프로젝트를 마쳤습니다. 이유는 [`docs/project-plan-v2.md`](./docs/project-plan-v2.md) 맨 아래 "계획이 바뀐 기록"에 적어 두었습니다.
