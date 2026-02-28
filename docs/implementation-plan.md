# Stock Analysis Prompt Enhancer - Implementation Plan

## Context

현재 Perplexity에서 사용 중인 한국 주식 스윙 트레이딩 분석 프롬프트(docs/prompt.md, ~180줄)를 LLM API를 활용해 자동으로 개선하는 멀티에이전트 시스템을 구축합니다. 제미나이가 제안한 4-Agent 구조(Analyst, Investor, Optimizer, Guardian)를 기반으로, LangGraph의 상태 기반 순환 워크플로우와 최신 멀티에이전트 패턴을 결합합니다.

### 핵심 설계 결정

| 결정 | 선택 | 근거 |
|------|------|------|
| 오케스트레이션 | **LangGraph** | 순환 워크플로우, 체크포인팅, human-in-the-loop 지원 |
| CrewAI 대신 LangGraph | LangGraph | A/B 테스트, Guardian veto 등 세밀한 조건 분기 필요 |
| DSPy | **v2에서 도입** | v1은 훈련 데이터 부재; 20+ 평가 데이터 축적 후 도입 |
| 멀티 LLM | **3개 프로바이더** | 프로바이더 편향 방지 (Perplexity/Claude/GPT-4o) |
| 저장소 | **SQLite** | 단일 사용자, 경량, 설정 불필요 |

---

## Architecture

```
                    +------------------+
                    |   User / CLI     |
                    +--------+---------+
                             |
                    +--------v---------+
                    |   Orchestrator   |
                    |   (LangGraph)    |
                    +--------+---------+
                             |
          +------------------+------------------+
          |                  |                  |
+---------v------+  +--------v-------+  +-------v--------+
| Analyst Node   |  | Investor Node  |  | Optimizer Node |
| (Perplexity    |  | (Claude Sonnet)|  | (Claude Sonnet)|
|  sonar-pro)    |  +--------+-------+  +-------+--------+
+----------------+           |                  |
                    +--------v-------+  +-------v--------+
                    | A/B Judge      |  | Guardian Node  |
                    | (GPT-4o)       |  | (Claude Sonnet)|
                    +----------------+  +----------------+
```

### Workflow (LangGraph 상태 머신)

```
START → [initialize] → [analyst_execute] → [investor_critique] → [check_score]
                                                                    |
                                        score >= 85 → [finalize] → END
                                                                    |
                                        score < 85 → [optimizer_improve]
                                                          |
                                                    [guardian_validate]
                                                     /          \
                                               APPROVE        REJECT → [record_failure] → retry
                                                 |
                                         [analyst_ab_execute]
                                                 |
                                           [ab_compare]
                                            /        \
                                      New wins    Current wins → [record_failure]
                                         |
                                  [human_checkpoint] (interrupt)
                                      /        \
                                Approve      Reject
                                   |
                              [promote_new] → [check_iteration] → loop back
```

---

## Agent 설계

### 1. Analyst (Perplexity sonar-pro)
- 현재 프롬프트로 종목 분석 실행
- temperature=0.1로 재현성 확보
- 패키지: `langchain-perplexity`

### 2. Investor / 평가자 (Claude Sonnet)
- 7개 차원 평가 (각 1-10점, 가중 합산 → 100점)
  - Data Freshness (0.20), Source Quality (0.15), Quantitative Rigor (0.20)
  - Causal Logic (0.15), Risk Completeness (0.10), Actionability (0.10), Format Compliance (0.10)
- 구조화된 JSON 출력 (scores, strengths, weaknesses, improvement_priorities)
- 시스템 프롬프트: 20년 경력 가치투자자 페르소나, 추상어 사용 시 0점

### 3. Optimizer (Claude Sonnet)
- Investor 비판서 기반 프롬프트 개선
- 각 수정에 대한 이유 문서화
- 실패 이력(blacklist) 참조하여 동일 실패 패턴 회피
- 제약: 250줄 이내, 7개 섹션 유지, 한국어 헤더 보존

### 4. Guardian (Claude Sonnet)
- 원본 프롬프트 대비 의도 이탈 검증
- 불변 조건: 7개 섹션 존재, 출력 규칙 보존, 길이 80-120%, 한국 시장 특화 유지
- APPROVE/REJECT 판정, 위반 시 수정 거부

### 5. A/B Judge (GPT-4o)
- 익명화된 두 분석 결과 비교 (위치 편향 방지)
- 차원별 + 종합 승자 판정
- 독립 프로바이더 사용으로 자기강화 편향 방지

---

## 품질 저하 방지 (Anti-Degradation) 3대 장치

1. **A/B Testing**: 새 프롬프트가 현재보다 반드시 나아야 승격 (최소 +2점)
2. **Negative Constraints**: 길이 80-120%, 수치 중심, 형용사 제한
3. **Failure Reflection**: 실패한 수정 패턴을 블랙리스트에 저장, 다음 반복에서 참조

추가: Guardian veto (불변 조건 위반 시 자동 거부), 연속 3회 실패 시 인간 개입

---

## 기술 스택

### Core
- `langgraph>=0.4` - 그래프 오케스트레이션
- `langchain-core>=0.3` - 기본 추상화
- `langchain-anthropic>=0.3` - Claude API
- `langchain-openai>=0.3` - GPT-4o
- `langchain-perplexity>=0.1` - Perplexity API
- `pydantic>=2.0` - 상태 스키마 검증
- `pydantic-settings>=2.0` - 환경변수 기반 설정
- `typer>=0.12` - CLI
- `rich>=13.0` - 터미널 출력
- `python-dotenv>=1.0` - 환경변수

### Dev
- `pytest>=8.0`, `pytest-asyncio`, `pytest-mock`
- `ruff>=0.8`, `mypy>=1.13`, `coverage>=7.0`

---

## 프로젝트 구조

```
prompt-ehancer-perplexity/
├── pyproject.toml
├── .env.example
├── docs/
│   ├── prompt.md                    # 원본 프롬프트 (기존)
│   ├── answer.md                    # 샘플 출력 (기존)
│   ├── gemini-suggestion.md         # 제미나이 제안 (기존)
│   └── implementation-plan.md       # 이 문서
├── src/
│   └── prompt_enhancer/
│       ├── __init__.py
│       ├── main.py                  # CLI (typer)
│       ├── config.py                # Settings (pydantic-settings)
│       ├── state.py                 # GraphState, Critique, ABResult 등
│       ├── graph.py                 # LangGraph 워크플로우 정의
│       ├── nodes/
│       │   ├── __init__.py
│       │   ├── analyst.py           # Perplexity 실행
│       │   ├── investor.py          # 7차원 평가
│       │   ├── optimizer.py         # 프롬프트 개선
│       │   ├── guardian.py          # 의도 이탈 검증
│       │   ├── ab_comparator.py     # A/B 테스트
│       │   └── human_review.py      # Human-in-the-loop
│       ├── prompts/
│       │   ├── investor_prompt.py   # Investor 시스템 프롬프트
│       │   ├── optimizer_prompt.py  # Optimizer 시스템 프롬프트
│       │   ├── guardian_prompt.py   # Guardian 시스템 프롬프트
│       │   └── ab_judge_prompt.py   # A/B Judge 시스템 프롬프트
│       ├── storage/
│       │   ├── prompt_store.py      # 프롬프트 버전 관리 (SQLite)
│       │   ├── evaluation_store.py  # 평가 결과 저장
│       │   └── failure_store.py     # 실패 블랙리스트
│       ├── evaluation/
│       │   ├── rubric.py            # 평가 루브릭 정의
│       │   ├── metrics.py           # 가중 점수 계산
│       │   └── comparison.py        # A/B 비교 로직
│       └── utils/
│           ├── prompt_loader.py     # 프롬프트 파일 로딩
│           ├── diff_utils.py        # 프롬프트 변경 시각화
│           └── rate_limiter.py      # API 속도 제한
├── tests/
│   ├── conftest.py
│   ├── test_state.py
│   ├── test_graph.py
│   ├── test_nodes/
│   │   ├── test_analyst.py
│   │   ├── test_investor.py
│   │   ├── test_optimizer.py
│   │   ├── test_guardian.py
│   │   └── test_ab_comparator.py
│   ├── test_storage/
│   └── test_evaluation/
└── data/
    ├── prompts/                     # 버전별 프롬프트 스냅샷 (자동 생성)
    ├── evaluations/                 # 평가 결과 JSON (자동 생성)
    └── prompt_enhancer.db           # SQLite DB (자동 생성)
```

---

## LLM Provider 배정

| Agent | Provider | Model | 근거 |
|-------|----------|-------|------|
| Analyst | Perplexity | `sonar-pro` | 실시간 웹 검색으로 한국 주식 데이터 수집 |
| Investor | Anthropic | `claude-sonnet-4-20250514` | 강력한 추론, 비용 효율적 |
| Optimizer | Anthropic | `claude-sonnet-4-20250514` | 구조화된 재작성에 적합 |
| Guardian | Anthropic | `claude-sonnet-4-20250514` | 의미론적 비교에 강력한 추론 필요 |
| A/B Judge | OpenAI | `gpt-4o` | 독립 프로바이더로 편향 방지 |

---

## CLI 인터페이스

```bash
# 프롬프트 최적화 실행
prompt-enhancer optimize 대한조선 --iterations 5 --target 85

# 특정 버전 평가
prompt-enhancer evaluate 대한조선 --version 3

# 버전 히스토리 조회
prompt-enhancer history

# 두 버전 A/B 비교
prompt-enhancer compare 1 3 --stock 대한조선

# 특정 버전 내보내기
prompt-enhancer export 3 --output improved_prompt.md
```

---

## 환경 설정 (.env.example)

```bash
# Perplexity API (Analyst)
PPLX_API_KEY=pplx-xxxxx

# Anthropic API (Investor, Optimizer, Guardian)
ANTHROPIC_API_KEY=sk-ant-xxxxx

# OpenAI API (A/B Judge)
OPENAI_API_KEY=sk-xxxxx

# Workflow parameters
MAX_ITERATIONS=5
TARGET_SCORE=85
MIN_IMPROVEMENT_THRESHOLD=2
CONSECUTIVE_FAILURE_LIMIT=3
```

---

## 구현 순서

### Phase 1: Foundation
1. pyproject.toml, 디렉토리 구조, .env.example
2. state.py - Pydantic 상태 모델 (GraphState, Critique, ABResult, GuardianVerdict)
3. config.py - pydantic-settings 기반 설정
4. storage/ - SQLite 스키마 및 CRUD (prompt_versions, evaluations, failures, ab_results)

### Phase 2: Individual Nodes
5. analyst.py - ChatPerplexity 연동
6. investor.py - 7차원 평가 + JSON 파싱
7. optimizer.py - 프롬프트 개선 + 실패 이력 주입
8. guardian.py - 불변 조건 검증
9. ab_comparator.py - 익명화 A/B 비교

### Phase 3: Graph Assembly
10. graph.py - LangGraph 워크플로우 정의 (노드, 엣지, 조건부 라우팅)
11. 조건부 엣지 (점수 체크, Guardian 판정, A/B 결과)
12. human_review.py - interrupt() 기반 인간 승인

### Phase 4: CLI & Integration
13. main.py - Typer CLI (optimize, evaluate, history, compare, export)
14. E2E 통합 테스트 (mocked LLMs)
15. rate_limiter.py - Perplexity API 속도 제한

### Phase 5: Testing
16. 전체 노드 단위 테스트 (mocked LLM 응답)
17. 그래프 워크플로우 통합 테스트

---

## 비용 추정

- Perplexity sonar-pro: ~$0.07/call, 반복당 2회 = $0.14
- 5회 반복 기준: Perplexity $0.70 + Claude ~$0.50 + GPT-4o ~$0.30 = **~$1.50/실행**

---

## v2 로드맵 (DSPy 통합)

20+ 평가 데이터 축적 후:
- DSPy MIPROv2로 Investor/Optimizer 시스템 프롬프트 자동 최적화
- LangGraph가 오케스트레이터로 유지, DSPy가 개별 노드 내부 최적화
- 인간 평가 점수와 LLM 평가 점수 간 상관관계 분석

---

## SQLite 스키마

```sql
CREATE TABLE prompt_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version INTEGER NOT NULL,
    prompt_text TEXT NOT NULL,
    change_log TEXT,          -- JSON
    parent_version INTEGER REFERENCES prompt_versions(id),
    overall_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt_version_id INTEGER REFERENCES prompt_versions(id),
    stock_name TEXT NOT NULL,
    analysis_output TEXT NOT NULL,
    scores TEXT NOT NULL,     -- JSON (7차원 점수)
    overall_score REAL NOT NULL,
    critique_text TEXT,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE failures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt_version_id INTEGER REFERENCES prompt_versions(id),
    change_description TEXT NOT NULL,
    failure_reason TEXT NOT NULL,  -- guardian_reject | ab_loss | human_reject
    iteration INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ab_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    current_version_id INTEGER REFERENCES prompt_versions(id),
    new_version_id INTEGER REFERENCES prompt_versions(id),
    winner TEXT NOT NULL,     -- "current" | "new"
    dimension_scores TEXT NOT NULL,  -- JSON
    reasoning TEXT,
    tested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## Verification

1. **단위 테스트**: 각 노드에 mocked LLM 응답으로 입출력 검증
2. **통합 테스트**: 전체 그래프 워크플로우를 mocked LLMs로 E2E 실행
3. **실제 실행**: `prompt-enhancer optimize 대한조선 -n 1`로 1회 반복 테스트
4. **품질 검증**: 원본 vs 개선 프롬프트의 Perplexity 출력 비교 (수동)
5. **회귀 테스트**: Guardian이 의도적으로 나쁜 프롬프트를 거부하는지 확인
