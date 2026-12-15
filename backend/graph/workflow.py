"""
workflow.py
-----------
Compiled LangGraph StateGraphs with MemorySaver checkpointing, conditional routing,
and human-in-the-loop interrupt gates.
"""

from typing import Any, Optional

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from graph.checkpointer import MongoCheckpointSaver

from graph.nodes import (
    candidate_matching_node,
    candidate_screening_node,
    communication_draft_node,
    feedback_analysis_node,
    final_human_decision_gate_node,
    hr_decision_support_node,
    hr_review_gate_node,
    interview_question_node,
    interview_scheduling_node,
    resume_parsing_node,
)
from graph.state import RecruitmentState

_checkpointer = MongoCheckpointSaver()


def _route_after_screening(state: RecruitmentState) -> str:
    if state.get("error"):
        return END
    if state.get("incomplete_info"):
        return "communication_draft"
    return "hr_review_gate"


def _route_after_hr_review(state: RecruitmentState) -> str:
    if state.get("hr_review_approved"):
        return "interview_question"
    return "communication_draft"


def _build_screening_graph():
    builder = StateGraph(RecruitmentState)
    builder.add_node("resume_parsing", resume_parsing_node)
    builder.add_node("candidate_matching", candidate_matching_node)
    builder.add_node("candidate_screening", candidate_screening_node)
    builder.add_node("hr_review_gate", hr_review_gate_node)
    builder.add_node("interview_question", interview_question_node)
    builder.add_node("interview_scheduling", interview_scheduling_node)
    builder.add_node("communication_draft", communication_draft_node)

    builder.add_edge(START, "resume_parsing")
    builder.add_edge("resume_parsing", "candidate_matching")
    builder.add_edge("candidate_matching", "candidate_screening")
    builder.add_conditional_edges(
        "candidate_screening",
        _route_after_screening,
        {
            "communication_draft": "communication_draft",
            "hr_review_gate": "hr_review_gate",
            END: END,
        },
    )
    builder.add_conditional_edges(
        "hr_review_gate",
        _route_after_hr_review,
        {
            "interview_question": "interview_question",
            "communication_draft": "communication_draft",
        },
    )
    builder.add_edge("interview_question", "interview_scheduling")
    builder.add_edge("interview_scheduling", "communication_draft")
    builder.add_edge("communication_draft", END)

    return builder.compile(checkpointer=_checkpointer)


def _route_after_final_decision(state: RecruitmentState) -> str:
    if state.get("final_human_decision") in {"hire", "reject"}:
        return "communication_draft"
    return END


def _build_evaluation_graph():
    builder = StateGraph(RecruitmentState)
    builder.add_node("feedback_analysis", feedback_analysis_node)
    builder.add_node("hr_decision_support", hr_decision_support_node)
    builder.add_node("final_human_decision_gate", final_human_decision_gate_node)
    builder.add_node("communication_draft", communication_draft_node)

    builder.add_edge(START, "feedback_analysis")
    builder.add_edge("feedback_analysis", "hr_decision_support")
    builder.add_edge("hr_decision_support", "final_human_decision_gate")
    builder.add_conditional_edges(
        "final_human_decision_gate",
        _route_after_final_decision,
        {
            "communication_draft": "communication_draft",
            END: END,
        },
    )
    builder.add_edge("communication_draft", END)

    return builder.compile(checkpointer=_checkpointer)


screening_graph = _build_screening_graph()
evaluation_graph = _build_evaluation_graph()


def run_screening_workflow(initial_state: RecruitmentState, thread_id: str) -> dict[str, Any]:
    config = {"configurable": {"thread_id": thread_id}}
    state_with_id = {**initial_state, "thread_id": thread_id}
    result = screening_graph.invoke(state_with_id, config=config)
    snapshot = screening_graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or []),
    }


def resume_screening_workflow(thread_id: str, resume_payload: dict[str, Any]) -> dict[str, Any]:
    config = {"configurable": {"thread_id": thread_id}}
    result = screening_graph.invoke(Command(resume=resume_payload), config=config)
    snapshot = screening_graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or []),
    }


def run_evaluation_workflow(initial_state: RecruitmentState, thread_id: str) -> dict[str, Any]:
    config = {"configurable": {"thread_id": thread_id}}
    state_with_id = {**initial_state, "thread_id": thread_id}
    result = evaluation_graph.invoke(state_with_id, config=config)
    snapshot = evaluation_graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or []),
    }


def resume_evaluation_workflow(thread_id: str, resume_payload: dict[str, Any]) -> dict[str, Any]:
    config = {"configurable": {"thread_id": thread_id}}
    result = evaluation_graph.invoke(Command(resume=resume_payload), config=config)
    snapshot = evaluation_graph.get_state(config)
    return {
        "thread_id": thread_id,
        "state": result,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or []),
    }


def get_workflow_state(thread_id: str, graph_type: str = "screening") -> Optional[dict[str, Any]]:
    config = {"configurable": {"thread_id": thread_id}}
    graph = evaluation_graph if graph_type == "evaluation" else screening_graph
    snapshot = graph.get_state(config)
    if not snapshot or not snapshot.values:
        return None
    return {
        "thread_id": thread_id,
        "values": snapshot.values,
        "interrupted": bool(snapshot.next),
        "next_nodes": list(snapshot.next or []),
    }

