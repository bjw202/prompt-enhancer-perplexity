"""LangGraph StateGraph assembly for the prompt optimization workflow.

Nodes:
    initialize, analyst_execute, investor_critique, check_score,
    optimizer_improve, guardian_validate, ab_execute, ab_compare,
    human_checkpoint, promote_new, record_failure, check_iteration, finalize

Routing Functions:
    route_after_score_check, route_after_guardian, route_after_ab,
    route_after_human, check_iteration
"""

from __future__ import annotations

import logging
from typing import Any

from langgraph.graph import END, StateGraph

from prompt_enhancer.evaluation.comparison import check_promotion_criteria
from prompt_enhancer.nodes.ab_comparator import ab_comparator_node
from prompt_enhancer.nodes.analyst import analyst_node
from prompt_enhancer.nodes.guardian import CONSECUTIVE_REJECT_THRESHOLD, guardian_node
from prompt_enhancer.nodes.human_review import human_review_node
from prompt_enhancer.nodes.investor import investor_node
from prompt_enhancer.nodes.optimizer import optimizer_node
from prompt_enhancer.state import GraphState

logger = logging.getLogger(__name__)

# Node name constants
NODE_INITIALIZE = "initialize"
NODE_ANALYST = "analyst_execute"
NODE_INVESTOR = "investor_critique"
NODE_CHECK_SCORE = "check_score"
NODE_OPTIMIZER = "optimizer_improve"
NODE_GUARDIAN = "guardian_validate"
NODE_AB_EXECUTE = "ab_execute"
NODE_AB_COMPARE = "ab_compare"
NODE_HUMAN = "human_checkpoint"
NODE_PROMOTE = "promote_new"
NODE_RECORD_FAILURE = "record_failure"
NODE_CHECK_ITER = "check_iteration_node"
NODE_FINALIZE = "finalize"

# Route destination constants
ROUTE_FINALIZE = "finalize"
ROUTE_OPTIMIZER = "optimizer_improve"
ROUTE_AB_EXECUTE = "ab_execute"
ROUTE_HUMAN = "human_checkpoint"
ROUTE_RECORD_FAILURE = "record_failure"
ROUTE_PROMOTE = "promote_new"


# ---------------------------------------------------------------------------
# Routing Functions
# ---------------------------------------------------------------------------


def route_after_score_check(state: GraphState) -> str:
    """Route after score check node.

    Args:
        state: Current graph state.

    Returns:
        'finalize' if best_score >= target_score, else 'optimizer_improve'.
    """
    if state.best_score >= state.target_score:
        logger.info(
            "Score check: %.2f >= %.2f target. Routing to finalize.",
            state.best_score, state.target_score,
        )
        return ROUTE_FINALIZE
    logger.info(
        "Score check: %.2f < %.2f target. Routing to optimizer.",
        state.best_score, state.target_score,
    )
    return ROUTE_OPTIMIZER


def route_after_guardian(state: GraphState) -> str:
    """Route after guardian validation node.

    Args:
        state: Current graph state with guardian_verdict set.

    Returns:
        'ab_execute' if APPROVE,
        'human_checkpoint' if REJECT and consecutive >= 3,
        'record_failure' if REJECT and consecutive < 3.
    """
    verdict = state.guardian_verdict
    if verdict is None:
        logger.warning("Guardian verdict is None, routing to record_failure.")
        return ROUTE_RECORD_FAILURE

    if verdict.verdict == "APPROVE":
        logger.info("Guardian APPROVE. Routing to A/B execute.")
        return ROUTE_AB_EXECUTE

    # REJECT case
    reject_count = state.consecutive_guardian_rejects
    if reject_count >= CONSECUTIVE_REJECT_THRESHOLD:
        logger.warning(
            "Guardian REJECT: %d consecutive rejects >= %d threshold. "
            "Routing to human checkpoint.",
            reject_count, CONSECUTIVE_REJECT_THRESHOLD,
        )
        return ROUTE_HUMAN

    logger.info(
        "Guardian REJECT: %d consecutive rejects. Routing to record_failure.",
        reject_count,
    )
    return ROUTE_RECORD_FAILURE


def route_after_ab(state: GraphState) -> str:
    """Route after A/B comparison node.

    Args:
        state: Current graph state with ab_result set.

    Returns:
        'human_checkpoint' if new wins with margin >= 2.0,
        'record_failure' otherwise.
    """
    ab_result = state.ab_result
    if ab_result is None:
        logger.warning("A/B result is None, routing to record_failure.")
        return ROUTE_RECORD_FAILURE

    if check_promotion_criteria(ab_result):
        logger.info(
            "A/B result: new wins with margin=%.2f. Routing to human checkpoint.",
            ab_result.margin,
        )
        return ROUTE_HUMAN

    logger.info(
        "A/B result: winner=%s, margin=%.2f. Routing to record_failure.",
        ab_result.winner, ab_result.margin,
    )
    return ROUTE_RECORD_FAILURE


def route_after_human(state: GraphState) -> str:
    """Route after human review node.

    Args:
        state: Current graph state (human may have added a failure record).

    Returns:
        'promote_new' if human approved,
        'record_failure' if human rejected (failure_history has human_reject).
    """
    # Check if the latest failure is a human_reject
    if state.failure_history:
        latest = state.failure_history[-1]
        if latest.failure_reason == "human_reject":
            logger.info("Human rejected. Routing to record_failure.")
            return ROUTE_RECORD_FAILURE

    logger.info("Human approved. Routing to promote_new.")
    return ROUTE_PROMOTE


def check_iteration(state: GraphState) -> str:
    """Check whether the maximum iteration count has been reached.

    Args:
        state: Current graph state.

    Returns:
        'finalize' if iteration >= max_iterations, else 'optimizer_improve'.
    """
    if state.iteration >= state.max_iterations:
        logger.info(
            "Max iterations reached: %d >= %d. Routing to finalize.",
            state.iteration, state.max_iterations,
        )
        return ROUTE_FINALIZE
    logger.info(
        "Iteration %d/%d. Routing to optimizer.",
        state.iteration, state.max_iterations,
    )
    return ROUTE_OPTIMIZER


# ---------------------------------------------------------------------------
# Node Functions (lightweight wrappers / pass-through nodes)
# ---------------------------------------------------------------------------


async def initialize_node(state: GraphState) -> GraphState:
    """Initialize the workflow state.

    Args:
        state: Initial graph state.

    Returns:
        Initialized state with iteration reset to 0.
    """
    logger.info("Initializing workflow for stock: %s", state.stock_name)
    return state.model_copy(update={"iteration": 0})


async def check_score_node(state: GraphState) -> GraphState:
    """Check if current score meets target. Updates best_score if critique is better.

    Args:
        state: Current graph state with current_critique populated.

    Returns:
        Updated state (pass-through; routing handles the decision).
    """
    if state.current_critique is not None:
        score = state.current_critique.overall_score
        if score > state.best_score:
            return state.model_copy(update={
                "best_score": score,
                "best_prompt": state.current_prompt,
            })
    return state


async def record_failure_node(state: GraphState) -> GraphState:
    """Record a failure and increment iteration counter.

    Args:
        state: Current graph state.

    Returns:
        Updated state with iteration incremented.
    """
    new_iteration = state.iteration + 1
    logger.info("Recording failure. Iteration: %d -> %d", state.iteration, new_iteration)
    return state.model_copy(update={"iteration": new_iteration})


async def check_iteration_node(state: GraphState) -> GraphState:
    """Pass-through node for iteration check (routing is done by check_iteration).

    Args:
        state: Current graph state.

    Returns:
        Unchanged state.
    """
    return state


async def promote_new_node(state: GraphState) -> GraphState:
    """Promote the new optimized prompt as the new champion.

    Args:
        state: Current graph state with optimized_prompt.

    Returns:
        Updated state with current_prompt set to optimized_prompt,
        champion_version incremented.
    """
    if state.optimized_prompt is None:
        logger.warning("promote_new called but optimized_prompt is None.")
        return state

    new_version = state.champion_version + 1
    logger.info(
        "Promoting new prompt. Version: %d -> %d",
        state.champion_version, new_version,
    )
    return state.model_copy(update={
        "current_prompt": state.optimized_prompt,
        "champion_version": new_version,
        "optimized_prompt": None,
        "guardian_verdict": None,
        "ab_result": None,
        "consecutive_guardian_rejects": 0,
    })


async def finalize_node(state: GraphState) -> GraphState:
    """Finalize the workflow.

    Args:
        state: Current graph state.

    Returns:
        Final state unchanged.
    """
    logger.info(
        "Workflow finalized. Best score: %.2f, Champion version: %d",
        state.best_score,
        state.champion_version,
    )
    return state


# ---------------------------------------------------------------------------
# Graph Assembly
# ---------------------------------------------------------------------------


def build_graph() -> Any:
    """Build and compile the LangGraph StateGraph for prompt optimization.

    Returns:
        Compiled LangGraph graph ready for invocation.
    """
    # Build graph with GraphState schema
    builder = StateGraph(GraphState)

    # Add all nodes
    builder.add_node(NODE_INITIALIZE, initialize_node)
    builder.add_node(NODE_ANALYST, analyst_node)
    builder.add_node(NODE_INVESTOR, investor_node)
    builder.add_node(NODE_CHECK_SCORE, check_score_node)
    builder.add_node(NODE_OPTIMIZER, optimizer_node)
    builder.add_node(NODE_GUARDIAN, guardian_node)
    builder.add_node(NODE_AB_EXECUTE, ab_comparator_node)
    builder.add_node(NODE_HUMAN, human_review_node)
    builder.add_node(NODE_PROMOTE, promote_new_node)
    builder.add_node(NODE_RECORD_FAILURE, record_failure_node)
    builder.add_node(NODE_CHECK_ITER, check_iteration_node)
    builder.add_node(NODE_FINALIZE, finalize_node)

    # Set entry point
    builder.set_entry_point(NODE_INITIALIZE)

    # Linear edges: initialize -> analyst -> investor -> check_score
    builder.add_edge(NODE_INITIALIZE, NODE_ANALYST)
    builder.add_edge(NODE_ANALYST, NODE_INVESTOR)
    builder.add_edge(NODE_INVESTOR, NODE_CHECK_SCORE)

    # Conditional: check_score -> finalize | optimizer
    builder.add_conditional_edges(
        NODE_CHECK_SCORE,
        route_after_score_check,
        {
            ROUTE_FINALIZE: NODE_FINALIZE,
            ROUTE_OPTIMIZER: NODE_OPTIMIZER,
        },
    )

    # optimizer -> guardian
    builder.add_edge(NODE_OPTIMIZER, NODE_GUARDIAN)

    # Conditional: guardian -> ab_execute | human_checkpoint | record_failure
    builder.add_conditional_edges(
        NODE_GUARDIAN,
        route_after_guardian,
        {
            ROUTE_AB_EXECUTE: NODE_AB_EXECUTE,
            ROUTE_HUMAN: NODE_HUMAN,
            ROUTE_RECORD_FAILURE: NODE_RECORD_FAILURE,
        },
    )

    # Conditional: ab_execute -> human_checkpoint | record_failure
    builder.add_conditional_edges(
        NODE_AB_EXECUTE,
        route_after_ab,
        {
            ROUTE_HUMAN: NODE_HUMAN,
            ROUTE_RECORD_FAILURE: NODE_RECORD_FAILURE,
        },
    )

    # Conditional: human -> promote_new | record_failure
    builder.add_conditional_edges(
        NODE_HUMAN,
        route_after_human,
        {
            ROUTE_PROMOTE: NODE_PROMOTE,
            ROUTE_RECORD_FAILURE: NODE_RECORD_FAILURE,
        },
    )

    # promote_new -> analyst (restart loop with new prompt)
    builder.add_edge(NODE_PROMOTE, NODE_ANALYST)

    # record_failure -> check_iteration_node
    builder.add_edge(NODE_RECORD_FAILURE, NODE_CHECK_ITER)

    # Conditional: check_iteration -> finalize | optimizer
    builder.add_conditional_edges(
        NODE_CHECK_ITER,
        check_iteration,
        {
            ROUTE_FINALIZE: NODE_FINALIZE,
            ROUTE_OPTIMIZER: NODE_OPTIMIZER,
        },
    )

    # finalize -> END
    builder.add_edge(NODE_FINALIZE, END)

    return builder.compile()
