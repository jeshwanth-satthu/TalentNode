"""
workflows.py
------------
HTTP endpoints to trigger, inspect, and resume LangGraph multi-agent workflows
with human-in-the-loop approval gates.
"""

from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, jsonify, request

from graph.workflow import (
    get_workflow_state,
    resume_evaluation_workflow,
    resume_screening_workflow,
    run_evaluation_workflow,
    run_screening_workflow,
)
from utils.audit import log_audit_event
from utils.auth_helper import get_current_company, require_roles
from utils.db import agent_executions_collection, candidates_collection, jobs_collection

workflows_bp = Blueprint("workflows", __name__)


@workflows_bp.route("/workflows/screen", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def trigger_screening_workflow():
    """Runs the LangGraph screening workflow for a candidate up to the HR Review Gate."""
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    candidate_id = (body.get("candidate_id") or "").strip()

    if not candidate_id or not ObjectId.is_valid(candidate_id):
        return jsonify({"error": "Valid candidate_id is required"}), 400

    cand = candidates_collection.find_one({"_id": ObjectId(candidate_id), "company_id": company["company_id"]})
    if not cand:
        return jsonify({"error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(cand["job_id"])}) if ObjectId.is_valid(cand.get("job_id", "")) else None
    thread_id = f"screen-{candidate_id}"

    initial_state = {
        "org_id": company["company_id"],
        "job_id": cand.get("job_id", ""),
        "candidate_id": candidate_id,
        "application_id": candidate_id,
        "job_title": job.get("job_title", "Software Engineer") if job else "Software Engineer",
        "role_level": (job.get("seniority_level") or job.get("seniority") or "mid").lower() if job else "mid",
        "required_skills": job.get("required_skills", []) if job else [],
        "preferred_skills": job.get("preferred_skills", []) if job else [],
        "candidate_name": cand.get("candidate_name", ""),
        "candidate_email": cand.get("candidate_email", ""),
        "resume_text": cand.get("resume_text") or cand.get("recommendation", "Candidate resume"),
    }

    res = run_screening_workflow(initial_state, thread_id=thread_id)
    state_vals = res["state"]

    # Sync match & screening summary back to candidate document
    match_report = state_vals.get("match_report") or {}
    if match_report:
        candidates_collection.update_one(
            {"_id": ObjectId(candidate_id)},
            {"$set": {
                "match_score": match_report.get("match_score", cand.get("match_score")),
                "matched_skills": match_report.get("matched_skills", cand.get("matched_skills", [])),
                "missing_skills": match_report.get("missing_skills", cand.get("missing_skills", [])),
                "screening_summary": state_vals.get("screening_summary"),
                "parsed_resume": state_vals.get("parsed_resume"),
                "thread_id": thread_id,
                "updated_at": datetime.now(timezone.utc),
            }},
        )

    return jsonify({
        "thread_id": thread_id,
        "interrupted": res["interrupted"],
        "next_nodes": res["next_nodes"],
        "stage": state_vals.get("stage"),
        "match_report": match_report,
        "screening_summary": state_vals.get("screening_summary"),
        "execution_log": state_vals.get("execution_log", []),
    }), 200


@workflows_bp.route("/workflows/<thread_id>/resume", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def resume_workflow_gate(thread_id):
    """Resumes a paused LangGraph workflow from an HR Review or Final Decision interrupt gate."""
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    graph_type = (body.get("graph_type") or ("evaluation" if thread_id.startswith("eval-") else "screening")).strip()

    if graph_type == "evaluation":
        decision = (body.get("decision") or "hold").strip().lower()
        res = resume_evaluation_workflow(
            thread_id,
            {"decision": decision, "decided_by": company.get("user_id", company["company_id"])},
        )
    else:
        approved = bool(body.get("approved", True))
        notes = body.get("notes", "")
        res = resume_screening_workflow(
            thread_id,
            {"approved": approved, "notes": notes, "reviewer_id": company.get("user_id", company["company_id"])},
        )

    state_vals = res["state"]
    cand_id = state_vals.get("candidate_id")
    if cand_id and ObjectId.is_valid(cand_id):
        updates = {"stage": state_vals.get("stage"), "updated_at": datetime.now(timezone.utc)}
        if state_vals.get("interview_questions"):
            updates["interview_questions"] = state_vals["interview_questions"]
        if state_vals.get("hr_review_approved") is True:
            updates["status"] = "interview_ready"
        elif state_vals.get("hr_review_approved") is False:
            updates["status"] = "rejected"
        if state_vals.get("final_human_decision"):
            updates["status"] = state_vals.get("stage", "advanced")
        candidates_collection.update_one({"_id": ObjectId(cand_id)}, {"$set": updates})

    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="workflow.resumed",
        resource_type="workflow",
        resource_id=thread_id,
        details={"graph_type": graph_type, "stage": state_vals.get("stage")},
    )

    return jsonify({
        "thread_id": thread_id,
        "interrupted": res["interrupted"],
        "next_nodes": res["next_nodes"],
        "stage": state_vals.get("stage"),
        "email_draft": state_vals.get("email_draft"),
        "execution_log": state_vals.get("execution_log", []),
    }), 200


@workflows_bp.route("/workflows/<thread_id>/evaluate", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def trigger_evaluation_workflow(thread_id):
    """Runs the post-interview evaluation & decision-support graph up to Final Human Decision."""
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    candidate_id = (body.get("candidate_id") or "").strip()
    if not candidate_id or not ObjectId.is_valid(candidate_id):
        return jsonify({"error": "Valid candidate_id is required"}), 400

    cand = candidates_collection.find_one({"_id": ObjectId(candidate_id), "company_id": company["company_id"]})
    if not cand:
        return jsonify({"error": "Candidate not found"}), 404

    eval_thread_id = thread_id if thread_id.startswith("eval-") else f"eval-{candidate_id}"
    res = run_evaluation_workflow(
        {
            "org_id": company["company_id"],
            "candidate_id": candidate_id,
            "application_id": candidate_id,
            "candidate_name": cand.get("candidate_name", ""),
            "candidate_email": cand.get("candidate_email", ""),
            "qa_pairs": body.get("qa_pairs") or cand.get("qa_pairs") or [],
            "match_report": {"match_score": cand.get("match_score", 0)},
        },
        thread_id=eval_thread_id,
    )
    state_vals = res["state"]
    return jsonify({
        "thread_id": eval_thread_id,
        "interrupted": res["interrupted"],
        "next_nodes": res["next_nodes"],
        "decision_report": state_vals.get("decision_report"),
        "feedback_summary": state_vals.get("feedback_summary"),
        "execution_log": state_vals.get("execution_log", []),
    }), 200


@workflows_bp.route("/workflows/<thread_id>/state", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def inspect_workflow_state(thread_id):
    graph_type = request.args.get("graph_type", "evaluation" if thread_id.startswith("eval-") else "screening")
    snapshot = get_workflow_state(thread_id, graph_type=graph_type)
    executions = list(agent_executions_collection.find({"thread_id": thread_id}).sort("created_at", -1).limit(50))
    for ex in executions:
        ex["_id"] = str(ex["_id"])
        if hasattr(ex.get("created_at"), "isoformat"):
            ex["created_at"] = ex["created_at"].isoformat()

    return jsonify({
        "thread_id": thread_id,
        "snapshot": snapshot,
        "executions": executions,
    }), 200

