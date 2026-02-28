# 기술 스택 및 개발 환경

## 기술 스택 총괄

### Core 의존성 (오케스트레이션 및 LLM)

| 패키지 | 버전 | 용도 |
|--------|------|------|
| **langgraph** | >= 0.4 | 상태 기반 그래프 워크플로우, 순환 오케스트레이션 |
| **langchain-core** | >= 0.3 | BaseLanguageModel, BaseMessage 등 기본 추상화 |
| **langchain-anthropic** | >= 0.3 | Claude Sonnet API 클라이언트 |
| **langchain-openai** | >= 0.3 | GPT-4o API 클라이언트 |
| **langchain-perplexity** | >= 0.1 | Perplexity sonar-pro API 클라이언트 |
| **pydantic** | >= 2.0 | 상태 및 데이터 검증 (GraphState, Critique 등) |
| **pydantic-settings** | >= 2.0 | .env 파일 기반 환경변수 로드 |

### CLI 및 사용자 인터페이스

| 패키지 | 버전 | 용도 |
|--------|------|------|
| **typer** | >= 0.12 | CLI 프레임워크 (명령어 정의, argument 파싱) |
| **rich** | >= 13.0 | 터미널 색상 출력, 테이블, 프로그레스바 |

### 환경 관리

| 패키지 | 버전 | 용도 |
|--------|------|------|
| **python-dotenv** | >= 1.0 | .env 파일 파싱 및 로드 |

### 데이터 저장

| 패키지 | 버전 | 용도 |
|--------|------|------|
| **sqlalchemy** | >= 2.0 | ORM, SQLite 스키마 정의 및 CRUD |
| sqlite3 | (stdlib) | SQLite 데이터베이스 드라이버 (내장) |

### 개발 및 테스트 의존성

| 패키지 | 버전 | 용도 |
|--------|------|------|
| **pytest** | >= 8.0 | 테스트 실행 및 발견 |
| **pytest-asyncio** | >= 0.23 | 비동기 함수 테스트 |
| **pytest-mock** | >= 3.14 | 목(Mock) 객체 생성 (LLM API 시뮬레이션) |
| **coverage** | >= 7.0 | 테스트 커버리지 측정 |
| **ruff** | >= 0.8 | 고성능 파이썬 린터 (flake8 대체) |
| **mypy** | >= 1.13 | 정적 타입 검사 |
| **black** | >= 24.0 | 코드 포매터 (PEP 8 준수) |

---

## LLM Provider 배정표

### Agent별 LLM 모델 선택

| Agent | LLM Provider | 모델 | 컨텍스트 | 토큰당 비용 | 근거 |
|-------|-------------|------|----------|------------|------|
| **Analyst** | Perplexity | sonar-pro | 32K | ~$0.07/call | 실시간 웹 검색으로 한국 주식 데이터 수집, 최신 뉴스 기반 분석 |
| **Investor** | Anthropic | claude-sonnet-4-20250514 | 200K | $3/M, $15/O | 강력한 추론으로 정교한 투자 평가, 비용 효율적 |
| **Optimizer** | Anthropic | claude-sonnet-4-20250514 | 200K | $3/M, $15/O | 긴 프롬프트 문맥 이해, 구조적 재작성에 적합 |
| **Guardian** | Anthropic | claude-sonnet-4-20250514 | 200K | $3/M, $15/O | 의미론적 비교와 제약 검증에 강력한 추론 |
| **A/B Judge** | OpenAI | gpt-4o | 128K | $5/M, $15/O | 독립 제공자로 자기강화 편향 방지, 객관적 평가 |

### 다중 LLM 설계의 이점

- **제공자 편향 방지**: 단일 제공자에 의존하지 않음으로써 모델별 성향 중립화
- **역할 특화**: 각 작업에 최적화된 모델 선택으로 비용과 성능 균형
- **API 장애 복원력**: 한 제공자의 장애 시 다른 제공자로 대체 가능 (향후 확장)

---

## LangGraph 선택 근거

### LangGraph vs CrewAI vs DSPy 비교

| 특성 | LangGraph | CrewAI | DSPy |
|------|-----------|--------|------|
| **오케스트레이션** | 명시적 그래프 (노드/엣지) | 에이전트 팀 기반 | 프로그램 구조로 표현 |
| **상태 관리** | ✅ GraphState (강력) | ⚠️ 암묵적 | ❌ 약함 |
| **조건부 라우팅** | ✅ 유연한 조건부 엣지 | ❌ 제한적 | ✅ 프로그래매틱 |
| **A/B 테스트** | ✅ 쉬움 | ❌ 어려움 | ⚠️ 원시적 |
| **Human-in-loop** | ✅ interrupt() 내장 | ❌ 없음 | ❌ 없음 |
| **학습 곡선** | 중간 | 낮음 | 높음 |
| **v1 적합성** | ✅ 완벽 | ⚠️ 부분 | ❌ 부적합 |

### LangGraph 선택 이유

1. **명확한 상태 관리**: GraphState로 워크플로우의 각 단계의 입출력이 명확
2. **조건부 분기**: 점수 체크, Guardian 판정, A/B 결과 기반 라우팅이 간결
3. **Human-in-loop 지원**: interrupt() 함수로 체크포인트 구현이 간단
4. **디버깅 용이**: 상태 흐름이 명시적이어서 추적이 쉬움
5. **대규모 프로덕션 검증**: Anthropic이 내부 에이전트도 LangGraph 사용 중

### DSPy는 v2로 연기한 이유

- v1은 훈련 데이터가 부족함 (최소 20+ 예제 필요)
- DSPy의 MIPROv2는 이미 좋은 프롬프트를 약간 더 개선하는 데 특화
- v1 목표는 수동 작성된 프롬프트의 점수 상향이므로 LangGraph 오케스트레이션이 충분
- 20+ 평가 데이터 축적 후 v2에서 DSPy 통합 예정

---

## 개발 환경 요구사항

### 시스템 요구사항

**Python**: Python 3.13 이상 (타입 힌트의 union 연산자 `|` 사용)

**OS**: macOS, Linux (Windows는 WSL2 권장)

**디스크 공간**: 최소 500MB (가상 환경 + 의존성)

### 패키지 매니저 선택

#### uv (권장)

**uv**는 Rust 기반의 극도로 빠른 Python 패키지 매니저입니다:

- pip보다 10-100배 빠름
- 의존성 해석이 정확함
- 가상 환경 자동 관리

**설치 (macOS/Linux)**:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**사용**:
```bash
uv pip install -e .              # 개발 모드 설치
uv pip install -e ".[dev]"       # 개발 의존성 포함 설치
uv run pytest                     # pytest 실행
uv run prompt-enhancer --help     # CLI 실행
```

#### pip (대안)

```bash
python -m venv venv              # 가상 환경 생성
source venv/bin/activate         # 활성화 (Linux/macOS)
pip install -e .                 # 설치
pytest                            # 테스트 실행
```

### 개발 도구 설치

```bash
# 린팅 및 타입 검사
uv pip install ruff mypy black

# 테스트
uv pip install pytest pytest-asyncio pytest-mock coverage

# 코드 품질 검사 실행
ruff check src/ tests/           # 린팅
ruff format src/ tests/          # 자동 포매팅
mypy src/                        # 타입 검사
pytest --cov=src/               # 테스트 + 커버리지
```

---

## API 키 및 환경변수 설정

### .env.example 파일 내용

```bash
# ============================================
# API Keys (모두 필수)
# ============================================

# Perplexity API (Analyst 에이전트)
# 구하기: https://www.perplexity.ai/api
PPLX_API_KEY=pplx-xxxxxxxxxxxxxxxxxxxxx

# Anthropic API (Investor, Optimizer, Guardian 에이전트)
# 구하기: https://console.anthropic.com/account/keys
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxxxxxxx

# OpenAI API (A/B Judge 에이전트)
# 구하기: https://platform.openai.com/api-keys
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxx

# ============================================
# Workflow Parameters
# ============================================

# 최대 반복 횟수 (기본: 5)
# 이 값을 초과해도 목표 점수 도달 시 조기 종료
MAX_ITERATIONS=5

# 목표 점수 (기본: 85, 범위: 0-100)
# 목표 점수 도달 시 최적화 완료
TARGET_SCORE=85

# A/B 테스트 최소 개선 기준 (기본: 2점)
# 신규 프롬프트가 기존보다 최소 이 점수만큼 우수해야 승격
MIN_IMPROVEMENT_THRESHOLD=2

# 연속 실패 횟수 제한 (기본: 3)
# 연속 3회 실패 시 인간 개입 필요 (interrupt 발생)
CONSECUTIVE_FAILURE_LIMIT=3

# ============================================
# Logging & Debug
# ============================================

# 로그 레벨 (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO

# 로그 파일 경로 (선택사항, 미설정 시 콘솔만 출력)
LOG_FILE=prompt_enhancer.log

# ============================================
# Database
# ============================================

# SQLite 데이터베이스 경로
DATABASE_URL=sqlite:///data/prompt_enhancer.db
```

### 환경변수 로드 과정

1. `.env.example` 을 `.env` 로 복사
2. `.env` 파일을 편집하여 실제 API 키 입력
3. 애플리케이션 실행 시 `src/prompt_enhancer/config.py` 가 python-dotenv로 `.env` 파일 파싱
4. Pydantic의 BaseSettings를 상속한 Settings 클래스가 환경변수 검증
5. 모든 모듈에서 `from config import settings` 로 접근

---

## 빌드 및 실행 설정

### pyproject.toml 구성

```toml
[project]
name = "prompt-enhancer-perplexity"
version = "0.1.0"
description = "한국 주식 스윙 트레이딩 분석용 프롬프트 자동 최적화 시스템"
requires-python = ">=3.13"

dependencies = [
    "langgraph>=0.4",
    "langchain-core>=0.3",
    "langchain-anthropic>=0.3",
    "langchain-openai>=0.3",
    "langchain-perplexity>=0.1",
    "pydantic>=2.0",
    "pydantic-settings>=2.0",
    "typer>=0.12",
    "rich>=13.0",
    "python-dotenv>=1.0",
    "sqlalchemy>=2.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-mock>=3.14",
    "coverage>=7.0",
    "ruff>=0.8",
    "mypy>=1.13",
    "black>=24.0",
]

[project.scripts]
prompt-enhancer = "prompt_enhancer.main:app"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--cov=src --cov-report=term-missing"

[tool.ruff]
line-length = 88
target-version = "py313"

[tool.mypy]
python_version = "3.13"
check_untyped_defs = true
```

### 빌드 및 배포

```bash
# 개발 모드 설치 (소스 변경 시 자동 반영)
uv pip install -e .

# CLI 명령어 사용 가능
prompt-enhancer optimize 삼성전자

# 배포용 빌드 (wheel 생성)
python -m build

# PyPI 배포 (향후)
twine upload dist/*
```

---

## 테스트 전략

### 테스트 철학

**모든 LLM 호출은 목(Mock)으로 처리**하여 테스트 속도와 비용을 최소화합니다.

### 테스트 구조

```
tests/
├── conftest.py                   # 공유 픽스처 (목 LLM, 임시 DB)
├── test_state.py                # 상태 모델 테스트
├── test_graph.py                # 워크플로우 통합 테스트 (목 LLM)
├── test_config.py               # 설정 로드 테스트
├── test_nodes/
│   ├── test_analyst.py         # Analyst 노드 (목 Perplexity)
│   ├── test_investor.py        # Investor 평가 로직
│   ├── test_optimizer.py       # Optimizer 재작성 로직
│   ├── test_guardian.py        # Guardian 검증 로직
│   ├── test_ab_comparator.py   # A/B 비교 로직
│   └── test_human_review.py    # 인간 체크포인트
├── test_storage/
│   ├── test_prompt_store.py    # 버전 관리 CRUD
│   └── test_failure_store.py   # 실패 블랙리스트
├── test_evaluation/
│   └── test_metrics.py         # 점수 계산 로직
└── test_utils/
    └── test_rate_limiter.py    # 속도 제한
```

### 테스트 실행

```bash
# 모든 테스트 실행
uv run pytest

# 특정 테스트 파일 실행
uv run pytest tests/test_nodes/test_investor.py

# 커버리지 리포트 출력
uv run pytest --cov=src --cov-report=html

# 병렬 실행 (더 빠름)
uv run pytest -n auto

# 실패한 테스트만 재실행
uv run pytest --lf
```

### 목(Mock) LLM 응답 예제

```python
# conftest.py 에서 정의
@pytest.fixture
def mock_investor():
    """Investor LLM 응답 목킹"""
    return MockLanguageModel(
        response={
            "scores": {
                "data_freshness": 7,
                "source_quality": 8,
                "quantitative_rigor": 6,
                "causal_logic": 7,
                "risk_completeness": 5,
                "actionability": 8,
                "format_compliance": 9
            },
            "overall_score": 75.0,
            "critique": "기존 프롬프트는 부족한 부분이 있음..."
        }
    )

# test_investor.py 에서 사용
def test_investor_evaluation(mock_investor):
    # 목 LLM으로 평가 로직 테스트
    result = investor_node(state, mock_investor)
    assert result["overall_score"] == 75.0
```

---

## CI/CD 파이프라인 설정

### GitHub Actions Workflow (.github/workflows/test.yml)

```yaml
name: Test & Lint

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.13"]

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ matrix.python-version }}

      - name: Install uv
        run: curl -LsSf https://astral.sh/uv/install.sh | sh

      - name: Install dependencies
        run: uv pip install -e ".[dev]"

      - name: Lint with ruff
        run: ruff check src/ tests/

      - name: Type check with mypy
        run: mypy src/

      - name: Test with pytest
        run: pytest --cov=src --cov-report=xml

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v3
```

### 로컬 테스트 전 체크리스트

```bash
# 1. 린팅 확인
ruff check src/ tests/

# 2. 자동 포매팅 (필요시)
ruff format src/ tests/

# 3. 타입 검사
mypy src/

# 4. 테스트 실행
pytest --cov=src

# 5. 모두 통과하면 커밋
git add .
git commit -m "Feature: ..."
```

---

## 성능 고려사항

### API 호출 최적화

**Perplexity API**: rate_limiter.py로 1초당 1건으로 제한하여 429 에러 방지

**Claude API**: 토큰 기반 청구이므로 최대 토큰 길이 제한 권장 (max_tokens=2000)

**GPT-4o**: 토큰 비용이 가장 높으므로 A/B Judge에만 사용

### 데이터베이스 성능

**SQLite**: 단일 사용자 애플리케이션에 최적. 약 100,000 행까지 무리 없음.

**인덱싱**: prompt_versions(version), evaluations(prompt_version_id) 에 인덱스 추가 예정

```sql
CREATE INDEX idx_prompt_version ON prompt_versions(version);
CREATE INDEX idx_eval_version ON evaluations(prompt_version_id);
```

### 메모리 관리

**LangGraph 상태**: 각 노드에서 필요한 값만 유지. 불필요한 대용량 텍스트는 제거.

**SQLite 연결**: 전역 연결 풀 사용하여 재사용

### 비용 최적화

**모델 선택**: 대부분의 작업에 Sonnet 사용 (Opus보다 50% 저렴)

**토큰 감소**: 프롬프트 길이 최소화, 불필요한 컨텍스트 제거

**배치 처리**: 향후 여러 종목 동시 최적화 시 구현 가능

---

## 보안 고려사항

### API 키 관리

- **.env 파일은 버전 관리에서 제외** (.gitignore에 추가)
- **.env.example은 템플릿만 포함** (실제 키 없음)
- GitHub Secrets로 CI/CD 환경에서 주입

### 데이터 보호

- **SQLite 암호화**: 향후 필요시 SQLCipher 도입 가능
- **로그 마스킹**: API 응답의 민감 정보(API 키 등)는 로그에서 제거
- **접근 제어**: 향후 멀티 사용자 시 인증 레이어 추가 예정

### 입력 검증

- **Pydantic 자동 검증**: 모든 입력 데이터가 타입 검증됨
- **프롬프트 인젝션 방지**: 사용자 입력을 프롬프트에 직접 포함하지 않음
- **API 응답 검증**: JSON 파싱 시 스키마 검증

---

## 모니터링 및 로깅

### 로깅 설정

```python
# src/prompt_enhancer/utils/logger.py
import logging

def setup_logger():
    logger = logging.getLogger("prompt_enhancer")
    logger.setLevel(logging.INFO)

    # 콘솔 핸들러
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    logger.addHandler(console_handler)

    # 파일 핸들러
    file_handler = logging.FileHandler('prompt_enhancer.log')
    file_handler.setFormatter(
        logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    logger.addHandler(file_handler)

    return logger
```

### 모니터링 메트릭

- **API 호출 횟수**: 반복마다 5-6회
- **API 응답 시간**: 평균 3-5초
- **토큰 사용량**: 반복당 5,000-10,000 토큰
- **데이터베이스 크기**: 반복당 100-200KB 증가

---

## 문제 해결

### 일반적인 에러 및 해결

| 에러 | 원인 | 해결 |
|------|------|------|
| `ModuleNotFoundError: No module named 'prompt_enhancer'` | 패키지 미설치 | `uv pip install -e .` 실행 |
| `PermissionError: .env` | .env 파일 권한 | `chmod 644 .env` |
| `API 429 Too Many Requests` | Perplexity 속도 제한 | rate_limiter.py 대기 시간 증가 |
| `SQLite database is locked` | 동시 접근 | WAL 모드 활성화 또는 순차 실행 |
| `Pydantic validation error` | 상태 스키마 불일치 | state.py의 필드 타입 확인 |

### 디버깅 팁

```python
# LangGraph 상태 추적
from langgraph.graph import StateGraph

graph = StateGraph(GraphState)
# ... 노드/엣지 추가 ...

# 상태 디버그 출력
def debug_state(state):
    print(f"State: {state}")
    return state

graph.add_node("debug", debug_state)

# 실행 중 상태 확인
import json
print(json.dumps(state.dict(), indent=2))
```

---

## 의존성 업데이트 전략

### 정기적 업데이트 (월간)

```bash
# 최신 버전 확인
uv pip list --outdated

# 보안 업데이트만 적용
uv pip install --upgrade-package-only

# 테스트 후 pyproject.toml 업데이트
pytest
git commit -am "chore: update dependencies"
```

### 주요 업그레이드 (분기별)

- LangGraph >= 0.5로 업그레이드 시 API 변경 확인
- Claude Sonnet 새 버전 출시 시 모델명 업데이트
- Python 3.14 출시 후 1-2분기 뒤에 업그레이드

---

## 배포 계획 (향후)

### PyPI 배포

```bash
# 로컬 테스트
twine upload --repository testpypi dist/*

# 정식 배포
twine upload dist/*
```

### Docker 배포

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install -e .

COPY src/ src/
COPY tests/ tests/

CMD ["prompt-enhancer", "optimize"]
```

### Vercel/Heroku 배포 (API 서버화)

향후 REST API 추가 시 FastAPI + Uvicorn 통합 계획

---
