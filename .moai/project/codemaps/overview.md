# Architecture Overview

## Project Goals

Stock Analysis Prompt Enhancer - LangGraph 기반 멀티에이전트 프롬프트 최적화 시스템

### High-Level Architecture

```
User CLI (Typer) → LangGraph Orchestrator → Agent Nodes → LLM APIs
                                          ↕
                                    SQLite Storage
```

### Design Patterns

- **State Machine**: LangGraph 상태 기반 순환 워크플로우
- **Multi-Agent**: 5개 독립 에이전트 노드 (Analyst, Investor, Optimizer, Guardian, A/B Judge)
- **Repository Pattern**: SQLite 기반 프롬프트/평가/실패 저장소

### System Boundaries

- **External**: Perplexity API, Anthropic API, OpenAI API
- **Internal**: CLI Layer, Graph Layer, Node Layer, Storage Layer

---

> Note: 이 파일은 소스 코드 구현 후 codemaps 워크플로우를 통해 상세 내용으로 업데이트됩니다.
