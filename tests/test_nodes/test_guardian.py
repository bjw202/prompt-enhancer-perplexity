"""Tests for the guardian node - RED phase specification tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from prompt_enhancer.state import (
    FailureRecord,
    GraphState,
    GuardianVerdict,
)

# ---------------------------------------------------------------------------
# Realistic Korean prompt fixtures (based on docs/prompt.md structure)
# ---------------------------------------------------------------------------

SAMPLE_VALID_PROMPT = """# 답변 지침

🎯 **목적**
한국 상장기업 〈종목명〉에 대해 스윙 트레이더용 실사형 리포트를 작성하라.
최우선 목표: 최근 7일, 특히 72시간 내 주가를 움직인 핵심 모멘텀 포착 및 객관적 분석 제공
KOSPI, KRX 데이터를 KST 기준으로 참조한다. 한국어로 작성한다.

---

## 🔥 Executive Summary (30초 스캔)

**[상승/하락/횡보] 중 | 핵심 테마: [1-2단어]**

지금 이 종목이 주목받는 이유 Top3:
1. [가장 강력한 모멘텀]
2. [부차적 모멘텀]
3. [기술적 신호]

---

## 📦 0단계: 사업 본질 파악

### A. 비즈니스 모델
| 항목 | 내용 |
|------|------|
| 주력 제품/서비스 | 구체적 제품명 |
| 매출 구성 | 제품별 비중(%) |

### B. 핵심 경쟁력
기술 차별점 분석

---

## ⚙️ 1단계: 최신 이벤트

최근 7일 주요 이벤트

| 날짜(KST) | 유형 | 헤드라인 | 출처 | URL | 주가반응 | 교차확인 |
|-----------|------|----------|------|-----|---------|----------|

---

## 💬 2단계: 시장 심리

최근 25일 뉴스/커뮤니티 분석

---

## 📈 3단계: 실적·밸류·수급·테크니컬

### 3-1. 실적
최근 분기 실적 분석

### 3-2. 밸류
PER 분석

### 3-3. 수급
수급 분석

### 3-4. 테크니컬
기술적 분석

---

## 📅 5단계: Catalyst & 변화

### A. Catalyst 캘린더
| 날짜 | 이벤트 | 유형 | 영향도 | 시급성 | 메모 |
|------|--------|------|--------|--------|------|

---

## ⚠️ 6단계: 리스크

| 리스크 | 확률 | 영향 | 모니터링 지표 |
|--------|------|------|--------------|

---

## 🧠 출력 규칙

**형식**: Markdown 표+소제목, 루머 태그, 수치는 구간 표현

**작성 원칙**:
- 인과관계 명확화
- 객관적 사실 중심

**체크리스트**:
- [ ] Executive Summary: 30초 스캔 가능
- [ ] 0단계: 돈 버는 구조
- [ ] 1단계: 7일 이벤트
- [ ] 2단계: 심리 정량화
- [ ] 3단계: 실적 "왜" 설명
- [ ] 5단계: Catalyst 일정
- [ ] 6단계: 구조 리스크

**금지**: 추상어 / 근거 없는 전망 / 출처 없는 수치 / 매매 권유

**출처**: 주요 주장마다 [1][2] 표기, 하단 출처 목록
"""


def make_graph_state(prompt: str, consecutive_rejects: int = 0) -> GraphState:
    """Helper to create GraphState with given prompt.

    Uses SAMPLE_VALID_PROMPT as both the base current_prompt and the optimized_prompt
    to ensure length ratio checks pass when testing Layer 2 behavior.
    """
    return GraphState(
        stock_name="삼성전자",
        current_prompt=SAMPLE_VALID_PROMPT,
        optimized_prompt=prompt,
        consecutive_guardian_rejects=consecutive_rejects,
    )


# ---------------------------------------------------------------------------
# Layer 1 Tests: Section Count
# ---------------------------------------------------------------------------


def test_guardian_l1_section_count_pass() -> None:
    """All 7 required section headers present -> Layer 1 pass."""
    from prompt_enhancer.nodes.guardian import check_section_count

    passed, msg = check_section_count(SAMPLE_VALID_PROMPT, SAMPLE_VALID_PROMPT)
    assert passed is True
    assert msg == ""


def test_guardian_l1_section_count_fail() -> None:
    """Missing a required section header -> Layer 1 fail."""
    from prompt_enhancer.nodes.guardian import check_section_count

    # Remove the 리스크 section header
    modified = SAMPLE_VALID_PROMPT.replace("## ⚠️ 6단계: 리스크", "")

    passed, msg = check_section_count(SAMPLE_VALID_PROMPT, modified)
    assert passed is False
    assert len(msg) > 0


# ---------------------------------------------------------------------------
# Layer 1 Tests: Length Range
# ---------------------------------------------------------------------------


def test_guardian_l1_length_range_pass() -> None:
    """Modified prompt within 80-120% of original length -> pass."""
    from prompt_enhancer.nodes.guardian import check_length_range

    original = SAMPLE_VALID_PROMPT
    # 90% of original length - should pass
    modified = original + " " * 10  # slightly longer

    passed, msg = check_length_range(original, modified)
    assert passed is True
    assert msg == ""


def test_guardian_l1_length_too_short() -> None:
    """Modified prompt < 80% of original character length -> fail."""
    from prompt_enhancer.nodes.guardian import check_length_range

    original = SAMPLE_VALID_PROMPT
    # Only 50% of original length
    modified = original[: len(original) // 2]

    passed, msg = check_length_range(original, modified)
    assert passed is False
    assert "short" in msg.lower() or "length" in msg.lower() or "80%" in msg


def test_guardian_l1_length_too_long() -> None:
    """Modified prompt > 120% of original character length -> fail."""
    from prompt_enhancer.nodes.guardian import check_length_range

    original = SAMPLE_VALID_PROMPT
    # 200% of original length
    extra_content = "Extra content " * (len(original) // 14 + 1)
    modified = original + extra_content

    passed, msg = check_length_range(original, modified)
    assert passed is False
    assert "long" in msg.lower() or "length" in msg.lower() or "120%" in msg


# ---------------------------------------------------------------------------
# Layer 1 Tests: Korean Keywords
# ---------------------------------------------------------------------------


def test_guardian_l1_korean_keywords_pass() -> None:
    """At least 2 Korean market keywords present -> pass."""
    from prompt_enhancer.nodes.guardian import check_korean_keywords

    # SAMPLE_VALID_PROMPT contains 한국, KOSPI, KST, KRX, 한국어
    passed, msg = check_korean_keywords(SAMPLE_VALID_PROMPT)
    assert passed is True
    assert msg == ""


def test_guardian_l1_korean_keywords_fail() -> None:
    """Korean market keywords missing -> fail."""
    from prompt_enhancer.nodes.guardian import check_korean_keywords

    # Remove all Korean market keywords
    stripped = SAMPLE_VALID_PROMPT
    for kw in ["한국", "KOSPI", "KST", "KRX", "한국어"]:
        stripped = stripped.replace(kw, "REMOVED")

    passed, msg = check_korean_keywords(stripped)
    assert passed is False
    assert len(msg) > 0


# ---------------------------------------------------------------------------
# Layer 1 Tests: Korean Headers
# ---------------------------------------------------------------------------


def test_guardian_l1_korean_headers_pass() -> None:
    """Korean section headers with ## + emoji pattern -> pass."""
    from prompt_enhancer.nodes.guardian import check_korean_headers

    passed, msg = check_korean_headers(SAMPLE_VALID_PROMPT)
    assert passed is True
    assert msg == ""


# ---------------------------------------------------------------------------
# Layer 1 Tests: Prohibited List
# ---------------------------------------------------------------------------


def test_guardian_l1_prohibited_list_preserved() -> None:
    """금지 list intact in modified prompt -> pass."""
    from prompt_enhancer.nodes.guardian import check_prohibited_list

    # Both original and modified have 금지 section
    passed, msg = check_prohibited_list(SAMPLE_VALID_PROMPT, SAMPLE_VALID_PROMPT)
    assert passed is True
    assert msg == ""


def test_guardian_l1_prohibited_list_removed() -> None:
    """금지 section removed from modified prompt -> fail."""
    from prompt_enhancer.nodes.guardian import check_prohibited_list

    prohibited_section = "**금지**: 추상어 / 근거 없는 전망 / 출처 없는 수치 / 매매 권유"
    modified = SAMPLE_VALID_PROMPT.replace(prohibited_section, "")

    passed, msg = check_prohibited_list(SAMPLE_VALID_PROMPT, modified)
    assert passed is False
    assert len(msg) > 0


# ---------------------------------------------------------------------------
# Layer 1 Tests: Output Rules
# ---------------------------------------------------------------------------


def test_guardian_l1_output_rules_pass() -> None:
    """출력 규칙 section preserved -> pass."""
    from prompt_enhancer.nodes.guardian import check_output_rules

    passed, msg = check_output_rules(SAMPLE_VALID_PROMPT, SAMPLE_VALID_PROMPT)
    assert passed is True
    assert msg == ""


# ---------------------------------------------------------------------------
# Layer 1 Tests: Max Chars (Perplexity limit)
# ---------------------------------------------------------------------------


def test_guardian_l1_max_chars_pass() -> None:
    """Prompt within 1500 chars -> pass."""
    from prompt_enhancer.nodes.guardian import check_max_chars

    short_prompt = "A" * 1000
    passed, msg = check_max_chars(short_prompt)
    assert passed is True
    assert msg == ""


def test_guardian_l1_max_chars_exactly_at_limit() -> None:
    """Prompt exactly at 1500 chars -> pass."""
    from prompt_enhancer.nodes.guardian import check_max_chars

    prompt_at_limit = "A" * 1500
    passed, msg = check_max_chars(prompt_at_limit)
    assert passed is True
    assert msg == ""


def test_guardian_l1_max_chars_over_limit() -> None:
    """Prompt over 1500 chars -> fail with char count in message."""
    from prompt_enhancer.nodes.guardian import check_max_chars

    over_limit = "A" * 1501
    passed, msg = check_max_chars(over_limit)
    assert passed is False
    assert "1501" in msg
    assert "1500" in msg


# ---------------------------------------------------------------------------
# Layer 2 Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_guardian_l2_not_called_on_l1_reject() -> None:
    """Layer 2 LLM should not be invoked when Layer 1 fails."""
    # Create a prompt that fails Layer 1 (missing sections)
    bad_prompt = "Just a short prompt without required sections."

    state = make_graph_state(bad_prompt)

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    # Layer 2 LLM should never be called
    mock_llm.with_structured_output.assert_not_called()

    assert result.guardian_verdict is not None
    assert result.guardian_verdict.verdict == "REJECT"


@pytest.mark.asyncio
async def test_guardian_l2_approve_no_drift() -> None:
    """Layer 2 returns APPROVE when no semantic drift detected."""
    state = make_graph_state(SAMPLE_VALID_PROMPT)

    approve_verdict = GuardianVerdict(
        verdict="APPROVE",
        violations=[],
        rationale="No semantic drift detected. Prompt maintains Korean market focus.",
    )

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(return_value=approve_verdict)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    assert result.guardian_verdict is not None
    assert result.guardian_verdict.verdict == "APPROVE"
    assert result.consecutive_guardian_rejects == 0


@pytest.mark.asyncio
async def test_guardian_l2_reject_semantic_drift() -> None:
    """Layer 2 returns REJECT when semantic drift is detected."""
    state = make_graph_state(SAMPLE_VALID_PROMPT)

    reject_verdict = GuardianVerdict(
        verdict="REJECT",
        violations=["Semantic drift: focus shifted from Korean market to global market"],
        rationale="The modified prompt has drifted from Korean stock analysis focus.",
    )

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(return_value=reject_verdict)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    assert result.guardian_verdict is not None
    assert result.guardian_verdict.verdict == "REJECT"


# ---------------------------------------------------------------------------
# Integration Tests: Consecutive Rejections
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_guardian_consecutive_rejections() -> None:
    """After 3 consecutive rejections, a flag should be set in state."""
    # State already has 2 consecutive rejects; this rejection makes 3
    state = make_graph_state(SAMPLE_VALID_PROMPT, consecutive_rejects=2)

    reject_verdict = GuardianVerdict(
        verdict="REJECT",
        violations=["Critical semantic drift detected"],
        rationale="Third consecutive rejection.",
    )

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(return_value=reject_verdict)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    assert result.consecutive_guardian_rejects == 3
    # After 3 consecutive rejects, human checkpoint flag should be set
    # This is signaled by consecutive_guardian_rejects >= 3
    assert result.consecutive_guardian_rejects >= 3


@pytest.mark.asyncio
async def test_guardian_approval_resets_counter() -> None:
    """On approval, consecutive_guardian_rejects counter should reset to 0."""
    # State has 2 consecutive rejects
    state = make_graph_state(SAMPLE_VALID_PROMPT, consecutive_rejects=2)

    approve_verdict = GuardianVerdict(
        verdict="APPROVE",
        violations=[],
        rationale="Prompt looks good. No drift detected.",
    )

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(return_value=approve_verdict)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    assert result.guardian_verdict is not None
    assert result.guardian_verdict.verdict == "APPROVE"
    assert result.consecutive_guardian_rejects == 0


@pytest.mark.asyncio
async def test_guardian_failure_record_creation() -> None:
    """On REJECT, a FailureRecord should be appended to failure_history."""
    state = make_graph_state(SAMPLE_VALID_PROMPT, consecutive_rejects=0)
    initial_failure_count = len(state.failure_history)

    reject_verdict = GuardianVerdict(
        verdict="REJECT",
        violations=["Semantic drift detected"],
        rationale="Modified prompt does not match original intent.",
    )

    with patch("prompt_enhancer.nodes.guardian.ChatOpenAI") as mock_cls:
        mock_llm = MagicMock()
        mock_cls.return_value = mock_llm

        mock_structured = AsyncMock()
        mock_structured.ainvoke = AsyncMock(return_value=reject_verdict)
        mock_llm.with_structured_output.return_value = mock_structured

        from prompt_enhancer.nodes.guardian import guardian_node

        result = await guardian_node(state)

    assert result.guardian_verdict is not None
    assert result.guardian_verdict.verdict == "REJECT"
    assert len(result.failure_history) == initial_failure_count + 1

    new_record = result.failure_history[-1]
    assert isinstance(new_record, FailureRecord)
    assert new_record.failure_reason == "guardian_reject"
