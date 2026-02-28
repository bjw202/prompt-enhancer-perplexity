# 프로젝트 구조 및 아키텍처

## 디렉토리 트리 (전체 구조)

```
prompt-ehancer-perplexity/
├── pyproject.toml                          # 프로젝트 메타데이터, 의존성 정의
├── README.md                               # 프로젝트 소개 및 빠른 시작 가이드
├── .env.example                            # 환경변수 샘플 (API 키 템플릿)
├── .gitignore                              # Git 무시 파일 목록
│
├── docs/                                   # 문서 디렉토리 (기존 자료)
│   ├── prompt.md                           # 원본 분석 프롬프트 (~180줄)
│   ├── answer.md                           # 프롬프트 실행 샘플 출력
│   ├── gemini-suggestion.md                # 제미나이의 개선 제안
│   ├── implementation-plan.md              # 구현 계획서 (이 프로젝트의 설계 사양)
│   └── README.md                           # 문서 폴더 설명
│
├── src/
│   └── prompt_enhancer/                    # 메인 패키지
│       ├── __init__.py                     # 패키지 진입점, 버전 정의
│       ├── main.py                         # CLI 진입점 (Typer 앱 정의)
│       ├── config.py                       # Pydantic 설정 (환경변수 로드)
│       ├── state.py                        # LangGraph GraphState 정의
│       │                                   # (State, Critique, ABResult 등)
│       ├── graph.py                        # LangGraph 워크플로우 정의
│       │                                   # (노드, 엣지, 조건부 라우팅)
│       │
│       ├── nodes/                          # 5개 에이전트 노드 구현
│       │   ├── __init__.py
│       │   ├── analyst.py                  # Perplexity sonar-pro 실행
│       │   ├── investor.py                 # 7차원 평가 + JSON 파싱
│       │   ├── optimizer.py                # 비평 기반 프롬프트 개선
│       │   ├── guardian.py                 # 불변 조건 검증
│       │   ├── ab_comparator.py            # A/B 테스트 및 비교
│       │   └── human_review.py             # Human-in-the-loop 체크포인트
│       │
│       ├── prompts/                        # LLM 시스템 프롬프트 정의
│       │   ├── __init__.py
│       │   ├── investor_prompt.py          # Investor 시스템 프롬프트
│       │   │                               # (20년 경력 가치투자자 페르소나)
│       │   ├── optimizer_prompt.py         # Optimizer 프롬프트
│       │   │                               # (구조적 재작성 가이드)
│       │   ├── guardian_prompt.py          # Guardian 프롬프트
│       │   │                               # (불변 조건 검증 명령)
│       │   └── ab_judge_prompt.py          # A/B Judge 프롬프트
│       │                                   # (익명화된 비교 평가)
│       │
│       ├── storage/                        # 데이터 저장소 (SQLite)
│       │   ├── __init__.py
│       │   ├── db.py                       # SQLite 연결 관리
│       │   ├── models.py                   # SQLAlchemy ORM 모델
│       │   ├── prompt_store.py             # 프롬프트 버전 관리 CRUD
│       │   ├── evaluation_store.py         # 평가 결과 저장 CRUD
│       │   ├── failure_store.py            # 실패 블랙리스트 CRUD
│       │   └── ab_result_store.py          # A/B 결과 저장 CRUD
│       │
│       ├── evaluation/                     # 평가 프레임워크
│       │   ├── __init__.py
│       │   ├── rubric.py                   # 7차원 평가 루브릭 정의
│       │   ├── metrics.py                  # 가중 점수 계산 로직
│       │   └── comparison.py               # A/B 비교 로직 (차원별 분석)
│       │
│       └── utils/                          # 유틸리티 함수
│           ├── __init__.py
│           ├── prompt_loader.py            # 프롬프트 파일 로딩
│           ├── diff_utils.py               # 프롬프트 변경 시각화 (diff)
│           ├── rate_limiter.py             # API 속도 제한 (Perplexity)
│           └── logger.py                   # 로깅 설정
│
├── tests/                                  # 테스트 디렉토리
│   ├── conftest.py                         # Pytest 공유 설정, 픽스처
│   ├── test_state.py                       # State 모델 테스트
│   ├── test_graph.py                       # 워크플로우 통합 테스트
│   ├── test_config.py                      # 설정 로드 테스트
│   │
│   ├── test_nodes/                         # 노드별 단위 테스트
│   │   ├── __init__.py
│   │   ├── test_analyst.py                 # Analyst 노드 테스트
│   │   ├── test_investor.py                # Investor 평가 로직 테스트
│   │   ├── test_optimizer.py               # Optimizer 재작성 로직 테스트
│   │   ├── test_guardian.py                # Guardian 검증 로직 테스트
│   │   ├── test_ab_comparator.py           # A/B 비교 로직 테스트
│   │   └── test_human_review.py            # 인간 체크포인트 테스트
│   │
│   ├── test_storage/                       # 저장소 테스트
│   │   ├── __init__.py
│   │   ├── test_prompt_store.py            # 버전 관리 CRUD 테스트
│   │   └── test_failure_store.py           # 실패 블랙리스트 테스트
│   │
│   ├── test_evaluation/                    # 평가 프레임워크 테스트
│   │   ├── __init__.py
│   │   └── test_metrics.py                 # 점수 계산 로직 테스트
│   │
│   └── test_utils/                         # 유틸리티 테스트
│       ├── __init__.py
│       └── test_rate_limiter.py            # 속도 제한 테스트
│
└── data/                                   # 자동 생성 데이터 디렉토리
    ├── prompts/                            # 버전별 프롬프트 스냅샷
    │   ├── v0_original.md                  # 원본 프롬프트
    │   ├── v1_optimized.md                 # 반복 1 최적화 버전
    │   ├── v2_optimized.md                 # 반복 2 최적화 버전
    │   └── ...
    │
    ├── evaluations/                        # 평가 결과 JSON
    │   ├── v1_evaluation_2025-02-28.json   # 버전별 평가 결과
    │   └── ...
    │
    └── prompt_enhancer.db                  # SQLite 데이터베이스
                                            # (프롬프트 버전, 평가, 실패, A/B)
```

---

## 각 디렉토리의 목적

### 최상위 레벨

**pyproject.toml**: 프로젝트의 메타데이터(이름, 버전, 저자), 의존성 정의, 빌드 시스템 설정을 포함합니다. pip와 uv 모두 이 파일을 읽어 설치합니다.

**.env.example**: 환경변수의 템플릿입니다. 사용자가 복사하여 실제 API 키를 채우도록 합니다. 버전 관리에 포함되어 안전합니다.

**docs/**: 프로젝트 기획 단계에서 수집한 기존 자료(원본 프롬프트, 샘플 출력, 제미나이 제안)와 구현 계획을 저장합니다.

---

### src/prompt_enhancer/

**__init__.py**: 패키지 진입점. 버전 정보(__version__) 및 주요 클래스 임포트를 정의합니다.

**main.py**: Typer CLI 애플리케이션의 진입점. `optimize`, `evaluate`, `history`, `compare`, `export` 명령어를 정의합니다.

**config.py**: Pydantic BaseSettings를 상속하여 환경변수(.env 파일)에서 설정을 로드합니다. API 키, 반복 횟수, 목표 점수 등을 관리합니다.

**state.py**: LangGraph 워크플로우의 상태 정의. GraphState (메인 상태), Critique (Investor 평가), ABResult (A/B 결과), GuardianVerdict (Guardian 검증) 등을 Pydantic 모델로 정의합니다.

**graph.py**: LangGraph 워크플로우의 핵심. 노드와 엣지를 연결하여 상태 머신을 구성합니다. 조건부 라우팅(점수 체크, Guardian 판정 등)도 여기서 정의합니다.

---

### src/prompt_enhancer/nodes/

5개 에이전트의 실제 구현 파일들입니다:

**analyst.py**: ChatPerplexity를 사용하여 현재 프롬프트로 주식 분석을 실행합니다. 온도를 0.1로 설정하여 재현성을 확보합니다.

**investor.py**: ChatAnthropic(Claude Sonnet)을 사용하여 분석 결과를 7개 차원으로 평가합니다. 구조화된 JSON 출력을 파싱하여 점수와 비평을 추출합니다.

**optimizer.py**: Investor의 비평을 기반으로 프롬프트를 개선합니다. 실패 블랙리스트를 참조하여 동일 패턴을 회피합니다. 250줄 제한, 7개 섹션 유지, 한국어 헤더 보존 등의 제약을 준수합니다.

**guardian.py**: 원본 프롬프트와 비교하여 의도 이탈을 검증합니다. 7개 섹션 존재 여부, 길이 80-120% 범위, 한국 시장 특화 유지 등의 불변 조건을 검사합니다.

**ab_comparator.py**: 새 프롬프트와 기존 프롬프트의 분석 결과를 A/B Judge(GPT-4o)에게 익명화하여 보냅니다. 차원별 및 종합 승자를 판정합니다.

**human_review.py**: LangGraph의 interrupt() 함수를 사용하여 워크플로우를 일시 정지하고, 인간의 승인을 대기합니다. CLI에서 사용자 입력을 받아 워크플로우를 재개합니다.

---

### src/prompt_enhancer/prompts/

각 에이전트의 시스템 프롬프트를 별도 파일로 관리합니다:

**investor_prompt.py**: "20년 경력의 가치투자자" 페르소나를 정의하고, 7개 차원 평가 방식을 명시합니다. 추상어 사용 시 0점 부여 등의 엄격한 평가 기준도 포함합니다.

**optimizer_prompt.py**: Investor 비평서의 각 항목을 처리하는 방식을 정의합니다. 변경의 이유를 명확히 문서화하도록 지시합니다.

**guardian_prompt.py**: 원본 의도 대비 이탈 여부를 검증하는 체크리스트를 제공합니다. APPROVE/REJECT 판정을 명확하게 요구합니다.

**ab_judge_prompt.py**: 두 분석 결과를 익명화하여 제시하고, 위치 편향 없이 객관적으로 비교하도록 지시합니다.

---

### src/prompt_enhancer/storage/

SQLite 데이터베이스를 통해 데이터를 영구 저장합니다:

**db.py**: SQLite 연결 관리. 데이터베이스 초기화, 마이그레이션, 연결 풀링 등을 담당합니다.

**models.py**: SQLAlchemy ORM 모델. prompt_versions, evaluations, failures, ab_results 테이블의 스키마를 정의합니다.

**prompt_store.py**: 프롬프트 버전 관리. 새 버전 저장, 버전 조회, 부모-자식 관계 추적 등의 CRUD를 구현합니다.

**evaluation_store.py**: 평가 결과 저장. 각 버전에 대한 7차원 점수, 종합 점수, 비평 텍스트를 저장합니다.

**failure_store.py**: 실패 블랙리스트. 실패한 수정 패턴을 저장하여 Optimizer가 다음 반복에서 참조하도록 합니다.

**ab_result_store.py**: A/B 테스트 결과. 비교 대상 버전, 승자, 차원별 점수, 판정 근거를 저장합니다.

---

### src/prompt_enhancer/evaluation/

평가 프레임워크를 중앙화합니다:

**rubric.py**: 7개 차원의 평가 루브릭을 정의합니다. 각 차원의 가중치(20%, 15% 등), 평가 기준, 점수 범위 등을 명시합니다.

**metrics.py**: 7개 점수를 가중 합산하여 종합 점수(0-100점)를 계산합니다. Investor와 A/B Judge에서 생성된 JSON 응답을 파싱하고 계산합니다.

**comparison.py**: A/B 결과를 분석합니다. 차원별 승자 판정, 종합 승자 결정, 최소 +2점 개선 여부 확인 등을 수행합니다.

---

### src/prompt_enhancer/utils/

일반적인 보조 함수들:

**prompt_loader.py**: 파일 시스템에서 프롬프트를 로드합니다. Markdown 파일의 헤더 파싱, 섹션별 추출 등을 수행합니다.

**diff_utils.py**: 두 버전의 프롬프트 차이를 시각화합니다. 추가된 줄, 삭제된 줄, 수정된 줄을 색상으로 표시합니다.

**rate_limiter.py**: Perplexity API의 속도 제한(rate limiting)을 구현합니다. 요청 간 대기 시간을 동적으로 계산합니다.

**logger.py**: 로깅 설정. 콘솔과 파일에 일관된 형식으로 로그를 기록합니다.

---

### tests/

각 모듈에 대응하는 테스트 파일들:

**conftest.py**: 모든 테스트가 공유하는 픽스처(예: 목업 LLM 응답, 임시 데이터베이스)를 정의합니다.

**test_state.py**: GraphState의 검증, 상태 전이 로직 등을 테스트합니다.

**test_graph.py**: 전체 워크플로우를 목록 LLM으로 시뮬레이션하여 엣지 라우팅, 조건부 분기 등을 검증합니다.

**test_nodes/***: 각 노드의 입출력을 검증합니다. 예를 들어 test_investor.py는 분석 결과가 올바르게 평가되는지 확인합니다.

**test_storage/***: 데이터베이스 CRUD 작업의 정합성을 검증합니다.

**test_evaluation/***: 점수 계산 로직이 정확한지 검증합니다.

---

### data/

워크플로우 실행 중 생성되는 데이터를 저장합니다:

**prompts/**: 각 반복마다 생성된 프롬프트의 스냅샷을 Markdown으로 저장합니다.

**evaluations/**: 각 버전의 평가 결과를 JSON으로 저장합니다. 이력 추적 및 분석에 사용됩니다.

**prompt_enhancer.db**: SQLite 데이터베이스 파일. 모든 메타데이터와 이력이 저장됩니다.

---

## 주요 파일 위치와 역할

### 의존성 관리
**pyproject.toml** → uv, pip이 자동으로 읽음 → 모든 의존성 설치

### 환경 설정
**.env 파일** (사용자가 .env.example을 복사하여 작성) → **config.py**가 로드 → 모든 에이전트가 참조

### CLI 명령어 실행
**CLI 입력** → **main.py** (Typer) → **graph.py** (LangGraph) → 해당 노드 실행

### 데이터 저장
**graph.py** (워크플로우) → **storage/** (CRUD) → **data/prompt_enhancer.db** (SQLite)

### 프롬프트 정보
**docs/prompt.md** (원본) → **storage/prompt_store.py** (버전 관리) → **data/prompts/** (스냅샷)

---

## 모듈 간 의존성 관계

```
main.py (CLI)
    └── graph.py (LangGraph 오케스트레이션)
        ├── nodes/analyst.py
        ├── nodes/investor.py
        │   └── prompts/investor_prompt.py
        │   └── evaluation/metrics.py
        ├── nodes/optimizer.py
        │   └── prompts/optimizer_prompt.py
        │   └── storage/failure_store.py
        ├── nodes/guardian.py
        │   └── prompts/guardian_prompt.py
        ├── nodes/ab_comparator.py
        │   └── prompts/ab_judge_prompt.py
        │   └── evaluation/comparison.py
        └── state.py (상태 정의)

config.py (환경변수 로드)
    ↑
    └── 모든 모듈이 참조

storage/ (데이터 저장)
    ├── db.py (SQLite 연결)
    ├── prompt_store.py
    ├── evaluation_store.py
    ├── failure_store.py
    └── ab_result_store.py

utils/ (보조 함수)
    ├── prompt_loader.py
    ├── diff_utils.py
    ├── rate_limiter.py
    └── logger.py

tests/ (모든 모듈 테스트)
```

---

## 데이터 흐름

### 최적화 워크플로우의 데이터 흐름

```
1. 초기화 (initialize)
   └─ config.py에서 설정 로드
   └─ storage/db.py로 데이터베이스 초기화
   └─ docs/prompt.md 로드

2. Analyst 실행 (analyst_execute)
   └─ 현재 프롬프트 + 종목명 입력
   └─ Perplexity API 호출 (rate_limiter.py로 속도 제한)
   └─ 분석 결과 반환

3. Investor 평가 (investor_critique)
   └─ 분석 결과 + prompts/investor_prompt.py
   └─ Claude Sonnet API 호출
   └─ 7차원 점수 + 비평 반환
   └─ evaluation/metrics.py로 점수 계산

4. 점수 체크
   ├─ 점수 >= 85 → 완료 (finalize)
   └─ 점수 < 85 → Optimizer로 진행

5. Optimizer 개선 (optimizer_improve)
   └─ 비평 + 실패 블랙리스트 (storage/failure_store.py)
   └─ prompts/optimizer_prompt.py
   └─ Claude Sonnet API 호출
   └─ 개선된 프롬프트 반환
   └─ storage/prompt_store.py로 버전 저장

6. Guardian 검증 (guardian_validate)
   └─ 원본 프롬프트 + 개선 프롬프트
   └─ prompts/guardian_prompt.py
   └─ Claude Sonnet API 호출
   └─ APPROVE/REJECT 판정

7. A/B Judge 비교 (ab_compare) [Guardian이 APPROVE인 경우만]
   └─ 현재 분석 + 신규 분석 (익명화)
   └─ prompts/ab_judge_prompt.py
   └─ GPT-4o API 호출
   └─ 승자 판정 + 차원별 비교
   └─ storage/ab_result_store.py로 결과 저장

8. 인간 체크포인트 (human_checkpoint)
   └─ main.py의 interactive input 대기
   └─ 사용자 승인/거부 선택

9. 최종화 (finalize)
   └─ 최종 프롬프트를 storage/prompt_store.py에 저장
   └─ data/prompts/v[N]_optimized.md로 스냅샷 생성
```

### 쿼리 워크플로우의 데이터 흐름

**evaluate**: main.py → storage/evaluation_store.py (특정 버전 평가 조회)

**history**: main.py → storage/prompt_store.py (모든 버전 이력) → 터미널 테이블 출력

**compare**: main.py → storage/prompt_store.py (두 버전 조회) + storage/ab_result_store.py (A/B 결과) → utils/diff_utils.py (시각화)

**export**: main.py → storage/prompt_store.py (버전 조회) → 파일로 저장

---

## 설정 및 확장성

### 설정 파일 계층

1. **pyproject.toml**: 프로젝트 메타데이터 (버전, 의존성 등 - 개발 시에만 변경)
2. **.env.example**: 환경변수 템플릿 (버전 관리에 포함, 사용자는 .env로 복사)
3. **.env** (사용자 로컬): 실제 API 키 (버전 관리에서 제외)
4. **config.py**: Pydantic BaseSettings로 .env 파일 파싱

### 새로운 에이전트 추가 방법

1. **src/prompt_enhancer/nodes/new_agent.py** 파일 생성
2. **src/prompt_enhancer/prompts/new_agent_prompt.py** 생성 (시스템 프롬프트)
3. **graph.py**에서 노드 추가 및 엣지 연결
4. **tests/test_nodes/test_new_agent.py** 작성
5. **state.py**에서 필요시 상태 스키마 확장

### 데이터베이스 마이그레이션

1. **storage/models.py**에서 ORM 모델 수정
2. **storage/db.py**에서 마이그레이션 로직 추가 (또는 Alembic 통합)
3. 마이그레이션 스크립트 제공
4. **tests/**에서 테스트

---

## 핵심 설계 원칙

### 단일 책임 원칙 (Single Responsibility)
각 모듈이 하나의 책임만 갖도록 설계:
- `nodes/` → 에이전트 로직만
- `storage/` → 데이터 저장만
- `prompts/` → LLM 지시문만
- `evaluation/` → 평가 로직만
- `utils/` → 보조 함수만

### 상태 중심 설계
LangGraph의 GraphState를 중심으로, 모든 데이터가 상태를 통해 흐름:
- 각 노드가 입력 상태를 받아 처리
- 출력 상태로 결과 반환
- 조건부 라우팅은 상태의 값에 따라 결정

### 테스트 가능성
- 모든 LLM 호출을 의존성 주입으로 구성하여 목업 가능
- 데이터베이스를 SQLite로 경량화하여 테스트 용이
- conftest.py에서 테스트 픽스처 중앙화

### 확장성
- 새로운 에이전트/노드 추가 용이
- 평가 루브릭 수정 용이 (rubric.py)
- 새로운 저장소 타입 추가 용이 (storage/ 확장)
- 새로운 CLI 명령어 추가 용이 (main.py)

---

## 디렉토리 크기 및 성장 예상

| 디렉토리 | 현재 파일 수 | 설명 |
|---------|-----------|------|
| src/prompt_enhancer | ~20 | 코어 로직, 상대적으로 고정 |
| tests | ~20 | 테스트, 모듈 추가 시 함께 증가 |
| data | 동적 | 반복 실행 시마다 증가 |
| docs | ~5 | 기획 문서, 거의 변하지 않음 |

**최적화 5회 반복 후 예상**:
- data/prompts/: 5-10개 Markdown 파일 (각 10-20KB)
- data/evaluations/: 5개 JSON 파일 (각 5-10KB)
- prompt_enhancer.db: 50-100KB (구조화 데이터)

**월간 사용량 예상** (주 2회 최적화, 5회 반복):
- 저장 데이터: ~1MB
- 데이터베이스: ~5MB

---
