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

### 수정 필요 파일

| 파일 | 수정 내용 | 난이도 |
|------|----------|--------|
| `docs/prompt.md` | 새 도메인 프롬프트 작성 | 높음 |
| `prompts/investor_prompt.py` | 평가 루브릭 재작성 | 중간 |
| `nodes/guardian.py` (Layer 1) | 도메인 검증 로직 교체 | 중간 |
| `config.py` | 모델 선택 변경 | 낮음 |
| `nodes/analyst.py` | 분석 모델 교체 | 낮음 |

### 예시: 법률 계약서 분석

**config.py 수정:**

```python
analyst_model = "claude-opus-4"      # 웹 검색 불필요
investor_model = "claude-opus-4"     # 법률 평가
```

**docs/prompt.md 수정:**

```markdown
# 〈계약서명〉 법률 검토

## 당사자 및 조건
## 핵심 조항
## 위험 조항
## 협상 포인트
## 비교 분석
```

**guardian.py Layer 1 수정:**

```python
def check_required_sections(original, modified):
    required = ["당사자", "핵심 조항", "위험 조항", "협상 포인트"]
    # ...
```

**재사용 가능 컴포넌트** (수정 불필요):
- `graph.py` — LangGraph 구조
- `storage/` — DB 스키마
- `main.py` — CLI 구조
- `nodes/ab_comparator.py` — A/B 테스트
- `state.py` — 데이터 모델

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
