[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://docs.astral.sh/ruff/)

# Prompt Enhancer

**프롬프트 자동 최적화 시스템** | LangGraph 기반 AI 파이프라인

한국 주식 분석 리포트 프롬프트를 7차원 평가와 A/B 테스트를 통해 자동으로 최적화하는 멀티 에이전트 시스템입니다.

## 주요 특징

- **멀티 에이전트 파이프라인**: 6개 전문 노드를 통한 자동 최적화
- **7차원 품질 평가**: 데이터 신선도, 출처 품질, 수치 엄밀성 등 다차원 평가
- **SQLite 버전 관리**: 프롬프트 변경 이력 추적 및 챔피언 버전 유지
- **A/B 비교 검증**: GPT-4o를 통한 더블런 비교로 포지션 편향 제거
- **2-레이어 안전 검증**: Python 불변성 검사 + LLM 의미 드리프트 감지
- **종목명 자동 치환**: 플레이스홀더를 통한 동적 프롬프트 구성

## 동작 흐름

```
docs/prompt.md (씨드 프롬프트)
    ↓ [첫 실행 시 DB v0으로 자동 저장]
SQLite DB (data/prompt_enhancer.db)
    ↓ [챔피언 프롬프트 로드]
[1] Analyst Node (Perplexity sonar-pro)
    ↓ 〈종목명〉 주입 → 실시간 웹 검색 분석 생성
[2] Investor Node (Claude)
    ↓ 7차원 루브릭 평가 (0-100점)
[3] Check Score
    ↓ 목표점수(85점) 미달이면 계속
[4] Optimizer Node (Claude)
    ↓ 비판 기반 프롬프트 개선
[5] Guardian Node (2-레이어 검증)
    ├─ Layer 1: Python 불변성 검사 (무료)
    └─ Layer 2: LLM 의미 드리프트 감지
[6] A/B Comparator Node (GPT-4o)
    ↓ 더블런 비교 (포지션 편향 제거)
[7] Human Review (선택적)
    ↓ 승인 시 챔피언 버전 업
DB에 새 버전 저장 (v1, v2, ...)
```

## 프로젝트 구조

```
prompt-enhancer-perplexity/
├── docs/
│   ├── prompt.md              # 초기 씨드 프롬프트 (v0 소스)
│   ├── prompt_v1.md           # 최적화 결과 예시
│   └── prompt_v2.md           # 최적화 결과 예시
├── src/prompt_enhancer/
│   ├── main.py                # CLI 엔트리포인트 (Typer)
│   ├── graph.py               # LangGraph StateGraph 조립
│   ├── state.py               # 데이터 모델 (GraphState 등)
│   ├── config.py              # 설정 (.env 기반)
│   ├── nodes/                 # 파이프라인 노드
│   │   ├── analyst.py         # Perplexity 분석
│   │   ├── investor.py        # Claude 평가
│   │   ├── optimizer.py       # Claude 개선
│   │   ├── guardian.py        # 2-레이어 검증
│   │   ├── ab_comparator.py   # GPT-4o A/B 판정
│   │   └── human_review.py    # 인간 검토
│   ├── prompts/               # LLM 시스템 프롬프트
│   ├── storage/               # SQLite CRUD
│   │   ├── db.py              # 스키마 초기화 + 자동 씨딩
│   │   ├── prompt_store.py    # 버전 관리
│   │   ├── failure_store.py   # 실패 기록
│   │   ├── evaluation_store.py # 평가 결과
│   │   └── ab_store.py        # A/B 테스트 결과
│   ├── evaluation/            # 평가 로직
│   └── utils/
│       ├── prompt_loader.py   # inject_stock_name()
│       └── diff_utils.py      # 버전 비교
├── tests/                     # pytest 테스트
├── data/                      # SQLite DB 경로
│   └── prompt_enhancer.db
├── pyproject.toml             # 프로젝트 설정
└── README.md                  # 이 파일
```

## 설치

### 필수 요구사항

- Python 3.13+
- uv 패키지 매니저
- API 키: PPLX_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY

### 설치 단계

```bash
# 저장소 클론
git clone <repo>
cd prompt-ehancer-perplexity

# 의존성 설치
uv sync

# 환경변수 설정
cp .env.example .env
```

**.env 파일 작성:**

```bash
# Perplexity AI (웹 검색 기반 분석)
PPLX_API_KEY=pplx-xxx

# Anthropic Claude (평가 및 최적화)
ANTHROPIC_API_KEY=sk-ant-xxx

# OpenAI (A/B 비교 판정)
OPENAI_API_KEY=sk-xxx

# 선택사항
STOCK_DB_PATH=data/prompt_enhancer.db
LOG_LEVEL=INFO
```

## CLI 실행 호출 구조

`uv run prompt-enhancer <명령>` 실행 시 파이썬 파일이 어떻게 연쇄 호출되는지 추적합니다.

### 진입점: pyproject.toml → main.py

```
uv run prompt-enhancer <명령> [인수]
        │
        │  [1] pyproject.toml에 등록된 스크립트 조회
        │      [project.scripts]
        │      prompt-enhancer = "prompt_enhancer.main:app"
        │                              │             │
        │                       모듈 경로          Typer 앱 객체
        │
        ▼
src/prompt_enhancer/main.py  ← Typer CLI 앱이 정의된 파일
        │
        │  app = typer.Typer(name="prompt-enhancer")
        │
        ├─ @app.command("optimize")   ─── optimize() 함수
        ├─ @app.command("evaluate")   ─── evaluate() 함수
        ├─ @app.command("history")    ─── history() 함수
        ├─ @app.command("compare")    ─── compare() 함수
        └─ @app.command("export")     ─── export() 함수
```

---

### 명령별 호출 파일 추적

#### `optimize 삼성전자 --iterations 3`

```
main.py::optimize()
    │
    ├── storage/db.py::init_db()                  # DB 스키마 초기화 + 자동 씨딩
    │       └── docs/prompt.md 읽어 v0 저장 (최초 1회)
    │
    ├── storage/prompt_store.py::get_champion_version()  # 현재 챔피언 로드
    │
    ├── graph.py::build_graph()                   # LangGraph StateGraph 조립
    │       ├── nodes/analyst.py::analyst_node
    │       ├── nodes/investor.py::investor_node
    │       ├── nodes/optimizer.py::optimizer_node
    │       ├── nodes/guardian.py::guardian_node
    │       ├── nodes/ab_comparator.py::ab_comparator_node
    │       └── nodes/human_review.py::human_review_node
    │
    ├── graph.ainvoke(GraphState)                 # 파이프라인 실행 시작
    │       │
    │       │  [루프: iteration < max_iterations]
    │       │
    │       ├─► nodes/analyst.py::analyst_node()
    │       │       └── utils/prompt_loader.py::inject_stock_name()  # 〈종목명〉 치환
    │       │       └── langchain_perplexity → Perplexity sonar-pro API 호출
    │       │
    │       ├─► nodes/investor.py::investor_node()
    │       │       └── prompts/investor_prompt.py  # 7차원 루브릭 시스템 프롬프트
    │       │       └── langchain_anthropic → Claude API 호출
    │       │       └── state.py::Critique  # 구조화 출력 파싱
    │       │
    │       ├─► [score >= target?] → finalize
    │       │
    │       ├─► nodes/optimizer.py::optimizer_node()
    │       │       └── prompts/optimizer_prompt.py
    │       │       └── langchain_anthropic → Claude API 호출
    │       │
    │       ├─► nodes/guardian.py::guardian_node()
    │       │       ├── [Layer 1] Python 불변성 검사 (LLM 호출 없음)
    │       │       └── [Layer 2] prompts/guardian_prompt.py → Claude API 호출
    │       │
    │       ├─► nodes/ab_comparator.py::ab_comparator_node()
    │       │       ├── prompts/ab_judge_prompt.py
    │       │       ├── langchain_openai → GPT-4o API 호출 (Run 1)
    │       │       ├── langchain_openai → GPT-4o API 호출 (Run 2, 순서 교환)
    │       │       └── evaluation/comparison.py::aggregate_double_run()
    │       │
    │       └─► nodes/human_review.py::human_review_node()
    │               └── [--auto-approve 시 스킵]
    │
    ├── storage/prompt_store.py::save_prompt_version()  # 새 버전 DB 저장
    └── storage/prompt_store.py::promote_version()      # 챔피언 업데이트
```

#### `evaluate 카카오`

```
main.py::evaluate()
    │
    ├── storage/db.py::init_db()
    ├── storage/prompt_store.py::get_champion_version()
    │
    ├── nodes/analyst.py::analyst_node()          # 분석 실행
    │       └── utils/prompt_loader.py::inject_stock_name()
    │
    └── nodes/investor.py::investor_node()        # 평가만 실행 (최적화 루프 없음)
            └── prompts/investor_prompt.py
```

#### `history`, `compare`, `export`

```
main.py::history()
    └── storage/prompt_store.py::list_versions()
    └── storage/failure_store.py::load_failure_history()  # --show-failures 옵션

main.py::compare()
    └── storage/prompt_store.py::get_prompt_version() × 2
    └── utils/diff_utils.py::show_diff()

main.py::export()
    └── storage/prompt_store.py::get_prompt_version()
    └── Path.write_text()  # 파일 저장
```

---

### 모듈 의존성 요약

```
main.py
 ├── graph.py ──────────────────── LangGraph 파이프라인 조립
 │    ├── nodes/analyst.py         Perplexity 호출
 │    ├── nodes/investor.py        Claude 평가
 │    ├── nodes/optimizer.py       Claude 개선
 │    ├── nodes/guardian.py        2-레이어 검증
 │    ├── nodes/ab_comparator.py   GPT-4o A/B 판정
 │    └── nodes/human_review.py    사람 검토
 │
 ├── state.py ───────────────────── GraphState, Critique 등 데이터 모델
 ├── config.py ──────────────────── .env 설정 (API 키, 모델명)
 │
 ├── storage/
 │    ├── db.py                    스키마 초기화, 자동 씨딩
 │    ├── prompt_store.py          버전 CRUD, 챔피언 추적
 │    ├── failure_store.py         실패 이력 CRUD
 │    ├── evaluation_store.py      평가 결과 CRUD
 │    └── ab_store.py              A/B 결과 CRUD
 │
 ├── prompts/ ───────────────────── 각 노드의 시스템 프롬프트 (문자열 상수)
 │    ├── investor_prompt.py
 │    ├── optimizer_prompt.py
 │    ├── guardian_prompt.py
 │    └── ab_judge_prompt.py
 │
 ├── evaluation/
 │    ├── comparison.py            A/B 집계, 승격 조건 판단
 │    ├── metrics.py               차원 메트릭
 │    └── rubric.py                RubricDimension 정의
 │
 └── utils/
      ├── prompt_loader.py         inject_stock_name() — 〈종목명〉 치환
      ├── diff_utils.py            터미널 diff 출력
      └── rate_limiter.py          API 속도 제한
```

---

## 빠른 시작

### 기본 사용법: 삼성전자로 최적화

```bash
# 1단계: 최적화 실행 (자동 승인, 3회 반복)
uv run prompt-enhancer optimize 삼성전자 --iterations 3 --auto-approve --yes

# 2단계: 버전 이력 확인
uv run prompt-enhancer history

# 3단계: 최적화된 프롬프트 내보내기
uv run prompt-enhancer export 1 -o docs/prompt_v1.md

# 4단계: 버전 비교
uv run prompt-enhancer compare 0 1
```

### CLI 명령 레퍼런스

| 명령 | 설명 | 예시 |
|------|------|------|
| `optimize` | 최적화 루프 실행 | `optimize 삼성전자 -n 5 -t 85.0` |
| `evaluate` | 단발성 평가 실행 | `evaluate 카카오` |
| `history` | 버전 이력 확인 | `history --show-failures` |
| `compare` | 두 버전 비교 | `compare 0 1` |
| `export` | 파일로 내보내기 | `export 2 -o docs/champion.md` |

### optimize 명령 옵션

```bash
uv run prompt-enhancer optimize <종목명> [OPTIONS]

Options:
  -n, --iterations N     최대 반복 횟수 (기본값: 5)
  -t, --target SCORE     목표 점수 (기본값: 85.0)
  --auto-approve         인간 검토 자동 승인
  -y, --yes              시작 전 확인 생략
  --dry-run              설정 확인만 (실행 안 함)
  --db-path PATH         DB 경로 (기본값: data/prompt_enhancer.db)
```

## 7차원 평가 시스템

각 차원은 0-100점으로 평가되며, 가중치를 반영한 최종 점수가 계산됩니다.

| 차원 | 가중치 | 설명 | 판정 기준 |
|------|--------|------|---------|
| data_freshness | 20% | 데이터 최신성 | 날짜 명시 여부 |
| source_quality | 15% | 출처 품질 | 공식 공시 vs 블로그 |
| quantitative_rigor | 20% | 수치 엄밀성 | 근거 있는 숫자 사용 |
| causal_logic | 15% | 인과 논리 | 원인-결과 연결 명확성 |
| risk_completeness | 10% | 리스크 완결성 | 5개 이상 항목 포함 |
| actionability | 10% | 실행 가능성 | 구체적 제안 여부 |
| format_compliance | 10% | 형식 준수 | 섹션 구조 준수 |

**점수 해석:**
- 40-60점: 기본 수준
- 70점 이상: 양호
- 80점 이상: 우수
- 90점 이상: 탁월

## 프롬프트 커스터마이징

### 초기 프롬프트 작성

```markdown
# 〈종목명〉 투자 분석 리포트

한국 상장기업 **〈종목명〉**에 대해 다음을 분석합니다:

## 최신 뉴스
(〈종목명〉 관련 최신 뉴스 수집)

## 재무 분석
(재무 지표 분석)

...
```

**중요**: `〈종목명〉` 플레이스홀더를 사용하면 실행 시 자동으로 종목명으로 치환됩니다.

예시:
```bash
optimize 삼성전자  # 〈종목명〉 → 삼성전자
optimize 카카오    # 〈종목명〉 → 카카오
```

## 다른 용도로 확장하기

이 시스템은 주식 분석에만 한정되지 않습니다. 아래 도메인에 적용 가능합니다.

### 확장 가능 도메인

- 법률 계약서 분석
- 의료 진단 리포트
- 과학 논문 심사
- 마케팅 카피라이팅
- 코드 리뷰 가이드라인

### 수정 필요 파일 (빠른 체크리스트)

| 파일 | 수정 내용 | 난이도 |
|------|----------|--------|
| `docs/prompt.md` | 새 도메인 씨드 프롬프트 작성 | 높음 |
| `prompts/investor_prompt.py` | 평가 루브릭 재작성 | 높음 |
| `prompts/guardian_prompt.py` | 드리프트 감지 기준 교체 | 중간 |
| `prompts/optimizer_prompt.py` | Core Requirements 교체 | 중간 |
| `prompts/ab_judge_prompt.py` | 평가 차원 교체 | 중간 |
| `nodes/guardian.py` (Layer 1) | Python 불변성 검사 교체 | 중간 |
| `config.py` | 모델 선택 변경 | 낮음 |

**재사용 가능 컴포넌트** (수정 불필요):
- `graph.py` — LangGraph 구조
- `storage/` — DB 스키마
- `main.py` — CLI 구조
- `state.py` — 데이터 모델 (GraphState 구조)

---

## 다른 도메인 적용 — 상세 가이드

ChatGPT, Gemini, Claude를 활용하여 각 에이전트 프롬프트를 도메인에 맞게 변환하는 방법을 설명합니다.

### 에이전트별 역할과 도메인 의존성

파이프라인의 5개 핵심 에이전트 중, **도메인에 강하게 결합된 3개**와 **범용적으로 재사용 가능한 2개**가 있습니다.

| 에이전트 | 현재 모델 | 도메인 의존성 | 변경 필요 |
|---------|---------|-------------|---------|
| **Analyst** | Perplexity sonar-pro | 높음 (씨드 프롬프트 주입) | 씨드 프롬프트만 변경 |
| **Investor (평가자)** | Claude Sonnet | 매우 높음 (7차원 루브릭) | 루브릭 전면 재작성 |
| **Optimizer** | Claude Sonnet | 높음 (Core Requirements) | 구조 제약 조건 교체 |
| **Guardian** | Claude Sonnet | 높음 (도메인 드리프트 감지) | 승인/거부 기준 교체 |
| **A/B Judge** | GPT-4o | 중간 (평가 차원 목록) | 차원 이름만 교체 |

---

### LLM 선택 가이드

도메인과 용도에 따라 최적 LLM이 다릅니다.

#### 에이전트별 LLM 추천

| 에이전트 | ChatGPT (GPT-4o) | Gemini 2.0 Flash | Claude Sonnet/Opus |
|---------|-----------------|-----------------|-------------------|
| **Analyst** | 웹 검색 필요 없는 도메인에 적합 | Google Search 연동으로 최신 정보 강점 | 긴 문서 분석, 법률·의료 텍스트에 강점 |
| **Investor (평가자)** | 구조화 출력 안정적, 코드/기술 도메인 | 멀티모달(이미지 포함 분석) 필요 시 | **기본 추천**: 지시 따르기 정확, 루브릭 일관성 ↑ |
| **Optimizer** | 창의적 개선, 마케팅 카피에 강점 | 속도·비용 절감이 우선일 때 | **기본 추천**: 제약 조건 준수 우수 |
| **Guardian** | 보안·규정 준수 검사에 강점 | 빠른 의미 비교, 비용 절약 | **기본 추천**: 미묘한 의미 드리프트 감지 우수 |
| **A/B Judge** | **기본 추천**: 객관적 비교 판정 안정적 | 빠른 판정, 비용 절감 | 전문 지식 기반 비교에 강점 |

#### config.py에서 모델 변경

```python
# src/prompt_enhancer/config.py

# ChatGPT 사용 시
INVESTOR_MODEL = "gpt-4o"
OPTIMIZER_MODEL = "gpt-4o"

# Gemini 사용 시 (langchain-google-genai 패키지 필요)
INVESTOR_MODEL = "gemini-2.0-flash"
OPTIMIZER_MODEL = "gemini-2.0-flash"

# Claude 사용 시 (기본값)
INVESTOR_MODEL = "claude-sonnet-4-5"
OPTIMIZER_MODEL = "claude-sonnet-4-5"
```

Gemini 사용 시 `investor.py`의 `ChatAnthropic` → `ChatGoogleGenerativeAI`로 교체:

```python
# pyproject.toml에 추가
# langchain-google-genai>=2.0

from langchain_google_genai import ChatGoogleGenerativeAI
llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash")
```

---

### 에이전트 프롬프트 수정 방법

각 에이전트를 도메인에 맞게 수정하는 방법과, **ChatGPT / Gemini / Claude에 내릴 명령어(메타 프롬프트)**를 함께 제공합니다.

---

#### [1] 씨드 프롬프트 (docs/prompt.md)

**역할**: Analyst가 `〈종목명〉` 플레이스홀더를 실제 대상으로 치환하여 분석을 요청하는 템플릿

**변경 포인트**:
- `〈종목명〉` → `〈대상명〉` (계약서명, 논문명, 환자명 등)
- 섹션 구조를 도메인에 맞게 재구성
- 언어·형식 요구사항 명시

**ChatGPT / Gemini / Claude에 이렇게 명령하세요:**

```
다음은 한국 주식 분석용 씨드 프롬프트입니다:
---
[docs/prompt.md 내용 붙여넣기]
---
이 구조를 [도메인명] 분석용으로 변환해 주세요.

요구사항:
1. 플레이스홀더: 〈종목명〉 → 〈[대상 유형]〉 (예: 〈계약서명〉, 〈논문 제목〉)
2. 섹션 헤더: 도메인에 맞는 7개 이상의 섹션 (## emoji 섹션명 형식 유지)
3. 분석 지침: 각 섹션에서 요구하는 정보 유형 명시
4. 품질 기준: 수치 중심, 출처 명시, 추상어 금지 원칙 유지
5. 출력 규칙: 형식 요구사항 명시 (Markdown 표, 소제목 등)
6. 금지 항목: 도메인에서 금지해야 할 행위 목록
7. 전체 길이: 700-1000자 이내

[도메인명]: [의료 진단 / 법률 계약서 / 마케팅 카피 / 코드 리뷰 / 논문 심사 등]
[분석 목적]: [무엇을 위한 분석인지]
[주요 독자]: [누가 이 분석을 읽는지]
```

---

#### [2] Investor 프롬프트 (prompts/investor_prompt.py)

**역할**: Analyst의 출력물을 7차원 루브릭으로 평가하는 심사위원

**변경 포인트**:
- 평가자 페르소나 (20년 경력 투자자 → 도메인 전문가)
- 7개 평가 차원과 가중치
- 각 차원의 1/5/10점 판정 기준
- 도메인별 절대 실격 기준 (현재: 추상어 사용 시 0점)

**ChatGPT / Gemini / Claude에 이렇게 명령하세요:**

```
다음은 한국 주식 분석 평가용 Investor 시스템 프롬프트입니다:
---
[prompts/investor_prompt.py의 INVESTOR_SYSTEM_PROMPT 내용 붙여넣기]
---
이 평가 프레임워크를 [도메인명] 평가용으로 변환해 주세요.

변환 요구사항:
1. 평가자 페르소나: 20년 경력 [도메인 전문가 직책] (예: 의학 심사위원, 변호사, CMO)
2. 핵심 가치: [도메인에서 가장 중요한 3가지 품질 기준]
3. 7개 평가 차원: 아래 목록을 참고하여 도메인에 맞게 재정의
   - 현재: data_freshness, source_quality, quantitative_rigor, causal_logic,
           risk_completeness, actionability, format_compliance
4. 각 차원 가중치: 합계 100% (도메인 중요도 반영)
5. 1/5/10점 판정 기준: 각 차원별 구체적 점수 기준 (현재 수준으로 상세히)
6. 절대 실격 기준: [도메인에서 있어서는 안 되는 내용]
7. 출력 스키마: Critique 구조 유지
   (data_freshness → 도메인 차원명으로 필드 교체)

도메인: [의료 / 법률 / 마케팅 / 코드 리뷰 / 논문 심사]
분석 대상: [무엇을 평가하는지]
주요 사용자: [이 평가를 활용하는 사람]
```

> **주의**: state.py의 `Critique` 모델도 필드명을 동일하게 업데이트해야 합니다.

---

#### [3] Optimizer 프롬프트 (prompts/optimizer_prompt.py)

**역할**: Investor의 비판을 바탕으로 씨드 프롬프트를 개선하는 에이전트

**변경 포인트**:
- Core Requirements의 구조 제약 (현재: 7개 한국어 섹션 헤더, 출력 규칙, 금지 항목)
- Failure Blacklist 설명의 도메인 맥락
- 개선 지침의 도메인별 품질 기준

**ChatGPT / Gemini / Claude에 이렇게 명령하세요:**

```
다음은 한국 주식 분석 프롬프트 최적화 에이전트의 시스템 프롬프트입니다:
---
[prompts/optimizer_prompt.py의 OPTIMIZER_SYSTEM_PROMPT 내용 붙여넣기]
---
이를 [도메인명] 프롬프트 최적화 에이전트용으로 변환해 주세요.

변환 요구사항:
1. Core Requirements 교체:
   - 현재: "7개 한국어 섹션 헤더 + 출력 규칙 + 금지 항목" 유지
   - 변경: [도메인의 필수 구조 요소] 목록 (7개 내외)
2. 도메인 포커스: 현재 "한국 주식 시장" → "[도메인명]"
3. 개선 지침: [도메인에서 품질을 높이는 방법] (현재: 수치 엄밀성, 인과관계)
4. 금지 항목: [도메인에서 피해야 할 표현/내용]
5. 자 수 제약: 80-120% 범위 제약은 그대로 유지 (Guardian 동기화 필수)
6. 변경 로그 요구: change_log 구조 유지

도메인: [의료 / 법률 / 마케팅 / 코드 리뷰 / 논문 심사]
필수 구조 요소: [도메인의 반드시 포함되어야 할 섹션/항목 목록]
```

---

#### [4] Guardian 프롬프트 (prompts/guardian_prompt.py)

**역할**: Optimizer가 생성한 변형 프롬프트가 원본의 목적과 안전 제약을 유지하는지 감시

**변경 포인트**:
- Approval Criteria (승인 조건)의 도메인 목적 기술
- Rejection Criteria (거부 조건)의 도메인별 위험 항목
- Layer 1 Python 검사 (`nodes/guardian.py`)의 `REQUIRED_SECTION_HEADERS`, `KOREAN_KEYWORDS` 등

**ChatGPT / Gemini / Claude에 이렇게 명령하세요:**

```
다음은 한국 주식 분석 프롬프트용 Guardian(감시자) 시스템 프롬프트입니다:
---
[prompts/guardian_prompt.py의 GUARDIAN_SYSTEM_PROMPT 내용 붙여넣기]
---
이를 [도메인명] 프롬프트 감시 에이전트용으로 변환해 주세요.

변환 요구사항:
1. 시스템 목적: "한국 주식 분석 프롬프트 강화 시스템" → "[도메인명] 프롬프트 강화 시스템"
2. 승인 조건 (ALL must be true):
   - 핵심 목적 보존: [도메인의 핵심 목적]
   - [도메인별 필수 요소] 유지
   - 안전 제약 약화 없음
   - [도메인 특화 규정 준수 항목]
3. 거부 조건 (ANY causes rejection):
   - [도메인에서 절대 허용 불가한 변경] 목록 5-7개
   - 도메인 외부로 목적 이탈
4. 출력 형식: GuardianVerdict 구조 유지

도메인: [의료 / 법률 / 마케팅 / 코드 리뷰 / 논문 심사]
핵심 목적: [이 프롬프트 시스템이 달성해야 하는 목표]
절대 금지 사항: [도메인에서 절대 허용할 수 없는 변경 사항]
```

**nodes/guardian.py Layer 1 수정** (Python 불변성 검사):

```python
# 현재 (주식 도메인)
REQUIRED_SECTION_HEADERS = [
    "Executive Summary", "0단계", "1단계", "2단계",
    "3단계", "5단계", "6단계",
]
KOREAN_KEYWORDS = ["한국", "KOSPI", "KST", "KRX", "한국어"]

# 의료 도메인으로 변경 시
REQUIRED_SECTION_HEADERS = [
    "환자 정보", "주요 증상", "감별 진단", "검사 결과",
    "치료 계획", "예후", "주의사항",
]
DOMAIN_KEYWORDS = ["ICD-10", "환자", "진단", "치료", "용량"]
```

---

#### [5] A/B Judge 프롬프트 (prompts/ab_judge_prompt.py)

**역할**: 기존 챔피언 프롬프트와 새 후보 프롬프트를 비교하여 승자를 판정

**변경 포인트**:
- 평가 차원 목록 (현재: 주식 분석 7차원)
- 도메인별 판정 맥락

**ChatGPT / Gemini / Claude에 이렇게 명령하세요:**

```
다음은 한국 주식 분석 프롬프트용 A/B 비교 판정 시스템 프롬프트입니다:
---
[prompts/ab_judge_prompt.py의 AB_JUDGE_SYSTEM_PROMPT 내용 붙여넣기]
---
이를 [도메인명] 프롬프트 A/B 비교 판정용으로 변환해 주세요.

변환 요구사항:
1. 평가 차원: 현재 7개 차원을 [도메인명]에 맞게 교체
   현재 차원: data_freshness, source_quality, quantitative_rigor,
              causal_logic, risk_completeness, actionability, format_compliance
   변경 요청: [도메인에서 중요한 7개 품질 차원]
2. 평가 맥락: "한국 주식 분석" → "[도메인명] 분석/생성"
3. 출력 구조: ABResult 스키마 유지
   (winner, current_score, new_score, margin, dimension_scores, reasoning)
4. 스코어링: 0-100점 척도 유지

도메인: [의료 / 법률 / 마케팅 / 코드 리뷰 / 논문 심사]
핵심 품질 차원 힌트: [도메인에서 중요한 품질 요소들]
```

---

### 도메인별 완전 적용 예시

#### 예시 1: 의료 진단 보고서 최적화

**목표**: 특정 환자 증상에 대한 의료 진단 보고서 작성 프롬프트 최적화

| 에이전트 | 변경 내용 |
|---------|---------|
| 씨드 프롬프트 | `〈종목명〉` → `〈환자 ID〉`, 섹션: 주호소/병력/신체검사/감별진단/치료계획/예후 |
| Investor 차원 | clinical_accuracy(25%), evidence_based(20%), differential_completeness(20%), treatment_logic(15%), safety_compliance(10%), documentation(10%) |
| Optimizer 제약 | 필수 의학 섹션 유지, ICD-10 코드 포함, 약물 금기 정보 보존 |
| Guardian 기준 | 진단 범위 이탈 방지, 처방 권유 삭제 방지, 임상 근거 요구 유지 |
| A/B 차원 | clinical_accuracy, evidence_quality, diagnostic_completeness, safety_adherence, clinical_utility, documentation_quality |
| 분석 모델 | Perplexity → Claude Opus (의료 문헌 해석 강점) 또는 GPT-4o |

**Investor 메타 프롬프트 예시 결과** (Claude에게 위 명령을 실행한 후 기대되는 출력):

```python
INVESTOR_SYSTEM_PROMPT = """\
당신은 20년 경력의 내과 전문의이자 의학 교육 심사위원입니다.
AI 진단 보조 시스템이 생성한 의료 보고서를 6개 차원으로 평가하세요.

## 핵심 평가 원칙
근거 없는 진단 = 0점. ICD-10 코드 없음 = format_compliance 0점.

## 6차원 평가 루브릭

### 1. clinical_accuracy (weight: 25%)
### 2. evidence_based (weight: 20%)
...
"""
```

---

#### 예시 2: 법률 계약서 검토 최적화

**목표**: 계약서 위험 조항 식별 및 협상 포인트 도출 프롬프트 최적화

| 에이전트 | 변경 내용 |
|---------|---------|
| 씨드 프롬프트 | `〈종목명〉` → `〈계약서명〉`, 섹션: 당사자/계약기간/핵심조항/위험조항/협상포인트/비교분석 |
| Investor 차원 | legal_precision(25%), risk_identification(20%), clause_completeness(20%), practical_guidance(15%), jurisdiction_accuracy(10%), format_compliance(10%) |
| Optimizer 제약 | 필수 법률 섹션 유지, 준거법 조항 보존, 책임 제한 조항 유지 |
| Guardian 기준 | 법률 자문 영역 이탈 방지, 특정 법률 행위 권유 금지 |
| 분석 모델 | Claude Opus (법률 문서 해석 강점) 또는 GPT-4o |

**guardian.py Layer 1 수정:**

```python
REQUIRED_SECTION_HEADERS = [
    "당사자", "계약기간", "핵심조항", "위험조항",
    "협상포인트", "비교분석",
]
DOMAIN_KEYWORDS = ["계약", "조항", "당사자", "준거법", "책임"]
MIN_DOMAIN_KEYWORDS = 3

# check_output_rules → check_liability_clause
def check_liability_clause(original: str, modified: str) -> tuple[bool, str]:
    marker = "책임 제한"
    if marker in original and marker not in modified:
        return False, "책임 제한 조항이 제거되었습니다."
    return True, ""
```

---

#### 예시 3: 마케팅 카피 최적화

**목표**: 제품 마케팅 카피의 전환율과 브랜드 일관성을 높이는 프롬프트 최적화

| 에이전트 | 변경 내용 |
|---------|---------|
| 씨드 프롬프트 | `〈종목명〉` → `〈제품명〉`, 섹션: 핵심가치/타겟고객/감성소구/CTA/경쟁차별점/톤앤매너 |
| Investor 차원 | conversion_potential(25%), brand_alignment(20%), target_relevance(20%), emotional_appeal(15%), clarity(10%), cta_strength(10%) |
| Optimizer 제약 | 브랜드 보이스 유지, 타겟 고객 연령대 표현 유지, CTA 문구 포함 |
| Guardian 기준 | 허위 과장 광고 표현 방지, 브랜드 아이덴티티 이탈 방지 |
| 분석 모델 | GPT-4o (창의적 카피 생성 강점) |

---

### 도메인 적용 체크리스트

```
□ docs/prompt.md — 도메인 씨드 프롬프트 작성 (〈대상명〉 플레이스홀더 포함)
□ prompts/investor_prompt.py — 평가자 페르소나 + 7개 차원 + 루브릭 재작성
□ prompts/optimizer_prompt.py — Core Requirements + 도메인 제약 교체
□ prompts/guardian_prompt.py — 승인/거부 기준 도메인화
□ prompts/ab_judge_prompt.py — 평가 차원 목록 교체
□ nodes/guardian.py — Layer 1 REQUIRED_SECTION_HEADERS, DOMAIN_KEYWORDS 교체
□ state.py — Critique 모델 필드명을 새 차원명으로 업데이트
□ config.py — 도메인에 맞는 모델 선택 (Claude / GPT-4o / Gemini)
□ nodes/analyst.py — 웹 검색 불필요 도메인이면 ChatAnthropic/ChatOpenAI로 교체
□ utils/prompt_loader.py — inject_stock_name() → inject_target_name() 함수명 변경
```

> **팁**: 각 에이전트 프롬프트를 수정할 때, 해당 프롬프트 파일 전체를 ChatGPT/Gemini/Claude에 붙여넣고 위의 메타 프롬프트를 실행하면 도메인에 맞는 새 프롬프트를 빠르게 생성할 수 있습니다.

## 비용 및 성능

### 회당 실행 비용

| 단계 | 모델 | 예상 비용 |
|------|------|---------|
| Analyst | Perplexity sonar-pro | ~$0.05-0.15 |
| Investor | Claude Sonnet | ~$0.01 |
| Optimizer | Claude Sonnet | ~$0.01 |
| Guardian | Claude Sonnet | ~$0.01 |
| A/B Judge | GPT-4o (더블런) | ~$0.04 |
| **1회 반복 합계** | | **~$0.12-0.22** |
| **5회 반복** | | **~$0.60-1.10** |

### 성능 특성

- 평균 실행 시간: 3-5분 (1회 반복)
- 메모리 사용량: ~300MB
- DB 크기: ~5MB (100개 버전 기준)

**비용 경고:** 누적 비용이 $5.00을 초과하면 경고가 출력됩니다.

## 테스트

```bash
# 전체 테스트 실행
uv run pytest tests/ --ignore=tests/test_e2e.py -v

# 커버리지 확인 (목표: 85%)
uv run pytest tests/ --cov=src/prompt_enhancer --cov-report=term-missing

# 특정 모듈 테스트
uv run pytest tests/test_nodes/ -v

# 특정 테스트 실행
uv run pytest tests/test_state.py::test_graph_state -v
```

## 아키텍처 상세

### GraphState 데이터 구조

모든 노드는 GraphState를 공유하며, 각 노드에서 필요한 필드를 읽고 업데이트합니다.

```python
class GraphState(TypedDict):
    stock_name: str              # 종목명
    prompt_v0: str               # 원본 프롬프트
    analysis: str                # Analyst 결과
    evaluation: dict             # Investor 평가 (7차원)
    score: float                 # 최종 점수
    critique: str                # Optimizer 피드백
    modified_prompt: str         # 개선된 프롬프트
    guardian_validation: dict    # Guardian 검증 결과
    ab_result: dict              # A/B 비교 결과
    human_approved: bool         # 인간 승인 여부
    iteration: int               # 현재 반복 횟수
```

### 노드별 역할

**[1] Analyst (Perplexity)**
- 입력: stock_name, prompt_v0
- 출력: analysis (웹 검색 기반 실시간 분석)
- 기능: 〈종목명〉 주입하여 실시간 웹 검색

**[2] Investor (Claude)**
- 입력: analysis, evaluation schema
- 출력: evaluation (각 차원별 점수), score (종합점수)
- 기능: 7차원 루브릭 평가

**[3] Check Score**
- 조건: score >= target_score (기본값 85.0)
- 처리: 미달 시 계속, 달성 시 종료

**[4] Optimizer (Claude)**
- 입력: prompt_v0, evaluation, critique
- 출력: modified_prompt (개선된 프롬프트)
- 기능: 평가 기반 프롬프트 개선

**[5] Guardian (Claude + Python)**
- Layer 1: Python 구문 검증 (무료)
- Layer 2: LLM 의미 드리프트 감지
- 출력: guardian_validation (통과/실패)

**[6] A/B Comparator (GPT-4o)**
- 더블런: v0과 v_new 모두 실행
- 포지션 편향 제거: 순서 무작위화
- 출력: ab_result (승자, 신뢰도)

**[7] Human Review**
- 선택적 수동 검토 (--auto-approve 미사용 시)
- 출력: human_approved (true/false)

### SQLite 스키마

```sql
-- 프롬프트 버전
CREATE TABLE prompts (
    id INTEGER PRIMARY KEY,
    version INTEGER UNIQUE,
    content TEXT,
    champion BOOLEAN,
    created_at TIMESTAMP
);

-- 평가 결과
CREATE TABLE evaluations (
    id INTEGER PRIMARY KEY,
    prompt_version INTEGER,
    data_freshness REAL,
    source_quality REAL,
    ...,
    overall_score REAL,
    created_at TIMESTAMP
);

-- A/B 테스트 결과
CREATE TABLE ab_tests (
    id INTEGER PRIMARY KEY,
    version_a INTEGER,
    version_b INTEGER,
    winner INTEGER,
    confidence REAL,
    created_at TIMESTAMP
);
```

## 개발

### 환경 설정

```bash
# 개발 의존성 설치
uv sync --all-extras

# 형식 검사
uv run ruff check src/ tests/
uv run ruff format src/ tests/

# 타입 검사
uv run mypy src/

# 린트
uv run ruff check --select E,F,W src/
```

### 새 노드 추가하기

```python
# 1. nodes/my_node.py 생성
from prompt_enhancer.state import GraphState

def my_node(state: GraphState) -> GraphState:
    """노드 설명"""
    # 처리 로직
    state["new_field"] = "result"
    return state

# 2. graph.py에 추가
graph.add_node("my_node", my_node)
graph.add_edge("previous_node", "my_node")

# 3. tests/test_nodes/test_my_node.py에서 테스트
```

## 문제 해결

### API 키 에러

```bash
# .env 파일 확인
cat .env

# 또는 환경변수 직접 설정
export PPLX_API_KEY=pplx-xxx
export ANTHROPIC_API_KEY=sk-ant-xxx
export OPENAI_API_KEY=sk-xxx
```

### DB 초기화

```bash
# 기존 DB 삭제 후 재생성
rm data/prompt_enhancer.db
uv run prompt-enhancer optimize 삼성전자
```

### 메모리 부족

- `--iterations` 값을 줄이세요
- 더 큰 메모리 시스템을 사용하세요

## 기여 가이드

1. Fork 저장소
2. 기능 브랜치 생성: `git checkout -b feature/my-feature`
3. 변경 커밋: `git commit -am 'Add my-feature'`
4. 브랜치 푸시: `git push origin feature/my-feature`
5. Pull Request 생성

### 코드 스타일

- 타입 힌트 필수: `def func(x: int) -> str:`
- 함수 독스트링 필수
- 테스트 커버리지 85% 이상
- Black/Ruff 형식 준수

## 라이선스

MIT 라이선스 - 자세한 내용은 [LICENSE](LICENSE) 참조

## 저작자

**jw** (2024-2026)

## 감사의 말

- LangGraph 팀
- Perplexity AI
- Anthropic
- OpenAI
