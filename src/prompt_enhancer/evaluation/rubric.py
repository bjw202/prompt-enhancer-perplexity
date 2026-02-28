"""7-dimension evaluation rubric for stock analysis prompt quality assessment."""

from dataclasses import dataclass

from prompt_enhancer.state import DIMENSION_WEIGHTS


@dataclass(frozen=True)
class RubricDimension:
    """Definition of a single evaluation dimension."""

    name: str
    weight: float
    description: str
    score_1: str  # Description for score = 1 (lowest)
    score_5: str  # Description for score = 5 (mid)
    score_10: str  # Description for score = 10 (highest)


RUBRIC_DIMENSIONS: list[RubricDimension] = [
    RubricDimension(
        name="data_freshness",
        weight=DIMENSION_WEIGHTS["data_freshness"],
        description="How recent and timely is the data cited in the analysis?",
        score_1=(
            "All data is outdated (>6 months old) or no dates are cited. "
            "No real-time or recent market data referenced."
        ),
        score_5=(
            "Mix of recent (1-3 months) and older data. Some citations with "
            "dates, but temporal relevance is inconsistent."
        ),
        score_10=(
            "All key data points are from the most recent quarter or real-time feeds. "
            "Every figure includes an explicit date or reporting period."
        ),
    ),
    RubricDimension(
        name="source_quality",
        weight=DIMENSION_WEIGHTS["source_quality"],
        description="Are sources authoritative, verifiable, and diverse?",
        score_1=(
            "No sources cited, or sources are anonymous/unverifiable. "
            "Relies entirely on unattributed claims."
        ),
        score_5=(
            "Some named sources (news, company IR), but lacks diversity. "
            "Missing primary financial filings or regulatory data."
        ),
        score_10=(
            "Primary sources (SEC filings, earnings transcripts, central bank data) "
            "combined with at least two independent analyst reports. All sources named."
        ),
    ),
    RubricDimension(
        name="quantitative_rigor",
        weight=DIMENSION_WEIGHTS["quantitative_rigor"],
        description="Does the analysis use concrete numbers rather than vague language?",
        score_1=(
            "Entirely abstract: 'revenue grew significantly', 'margins improved'. "
            "Zero numeric evidence provided."
        ),
        score_5=(
            "Some numeric data present (e.g., one revenue figure) but key claims "
            "still supported only by qualitative language."
        ),
        score_10=(
            "Every material claim backed by specific numbers: exact revenue, "
            "EPS, margins, YoY/QoQ percentages, and comparisons to consensus estimates."
        ),
    ),
    RubricDimension(
        name="causal_logic",
        weight=DIMENSION_WEIGHTS["causal_logic"],
        description="Are cause-effect relationships clearly explained with evidence?",
        score_1=(
            "No causal reasoning. Statements of fact with no explanation of "
            "why outcomes occurred or what drove them."
        ),
        score_5=(
            "Some causal links mentioned (e.g., 'higher rates caused margin compression') "
            "but without quantifying the effect or citing supporting data."
        ),
        score_10=(
            "Every key outcome has a clearly stated cause with quantified impact. "
            "Multi-step reasoning chains are logically sound and supported by data."
        ),
    ),
    RubricDimension(
        name="risk_completeness",
        weight=DIMENSION_WEIGHTS["risk_completeness"],
        description="Are material downside risks identified and quantified?",
        score_1=(
            "No risks mentioned, or only one generic risk listed without "
            "any quantification of potential impact."
        ),
        score_5=(
            "2-3 risks identified with brief descriptions but without "
            "probability estimates or potential magnitude of impact."
        ),
        score_10=(
            "5+ distinct risk categories (market, regulatory, operational, "
            "competitive, macro), each with estimated probability and potential "
            "impact on key financial metrics."
        ),
    ),
    RubricDimension(
        name="actionability",
        weight=DIMENSION_WEIGHTS["actionability"],
        description="Does the analysis lead to clear, specific investment conclusions?",
        score_1=(
            "No actionable conclusion. Analysis ends without a recommendation "
            "or specific investment thesis."
        ),
        score_5=(
            "Vague recommendation (e.g., 'cautiously optimistic') without "
            "entry/exit prices, position sizing, or time horizon."
        ),
        score_10=(
            "Explicit BUY/HOLD/SELL with target price, time horizon, "
            "key catalysts to monitor, and defined conditions for thesis invalidation."
        ),
    ),
    RubricDimension(
        name="format_compliance",
        weight=DIMENSION_WEIGHTS["format_compliance"],
        description="Does the output follow the required structured format?",
        score_1=(
            "Unstructured prose. Missing required sections. "
            "No headers, tables, or organized layout."
        ),
        score_5=(
            "Partially structured with some headers but missing required "
            "sections or inconsistent formatting throughout."
        ),
        score_10=(
            "Fully compliant with all required sections present, "
            "proper Markdown formatting, tables for data comparison, "
            "and consistent structure throughout."
        ),
    ),
]
