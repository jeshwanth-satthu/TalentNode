"""
pipeline_routes.py
----------------------
Job: this is the file where Agents 5 and 7 actually get CALLED in the live
app, not just tested in isolation. Once Agent 6's browser interview finishes
and posts its transcript here, this route runs the rest of the pipeline
end to end:

    qa_pairs in
      -> Agent 5 (evaluate_answers_batch) scores every answer
      -> aggregate into one overall_recommendation
      -> Agent 7 (decide_next_step) makes the deterministic routing decision
      -> Agent 7 (schedule_next_step) writes the scheduling record
      -> Agent 7 (generate_next_step_email) writes the notification copy
      -> Agent 4's send_shortlist_email() actually delivers it
      -> candidate document updated with every result along the way

Design decisions:
- Every step is logged to pipeline_collection via _log_pipeline_event(), per
  the guide's description: "Reserved for tracking the overall pipeline
  status across jobs. We store audit logs here -- which agent ran when, and
  what happened -- useful for debugging and analytics later." This is what
  turns "something went wrong" into "Agent 7's email generation failed at
  14:32 for candidate X" -- a debuggable trail instead of a black box.
- This route is intentionally the ONLY place Agents 5 and 7 get chained
  together automatically. Compare to candidates_routes.py, where Agent 2 and
  3 run together on resume upload, but Agent 4 (sending the shortlist email)
  is a separate, manually-triggered route. Here it's the opposite: once an
  interview transcript comes in, there's no reasonable "review before
  scoring" step a recruiter would want -- evaluation and the resulting
  decision are meant to run straight through.
- role_level for Agent 7 is derived from the job's seniority_level field
  (Agent 1's output), lowercased and defaulted to "mid" if missing/
  unrecognized -- decide_next_step() only accepts "junior"/"mid"/"senior"
  exactly, so this is a small adapter function, same pattern as
  _parse_min_years() in candidates_routes.py.
- overall_recommendation is a real aggregation of Agent 5's per-question
  scores (average, bucketed into the same rubric language Agent 5 itself
  uses), not a hardcoded string -- same logic that was proven out in
  test_all_agents.py, now living in the actual application instead of a
  test script.
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from bson import ObjectId

from agents.answer_evaluator import evaluate_answers_batch
from agents.scheduler import decide_next_step, schedule_next_step, generate_next_step_email
from agents.email_sender import send_shortlist_email
from utils.db import jobs_collection, candidates_collection, pipeline_collection, email_logs_collection
from utils.auth_helper import get_current_company, require_roles

pipeline_bp = Blueprint("pipeline", __name__)


def _log_pipeline_event(company_id: str, job_id: str, candidate_id: str,
                         agent: str, status: str, details: str = "") -> None:
    """
    Writes one audit-log entry. Called before AND after each risky step, so
    a failure mid-pipeline leaves a clear trail of exactly which agent got
    to run and which one didn't, rather than just a final error with no
    history.
    """
    pipeline_collection.insert_one({
        "company_id": company_id,
        "job_id": job_id,
        "candidate_id": candidate_id,
        "agent": agent,
        "status": status,       # "started" | "completed" | "failed"
        "details": details,
        "timestamp": datetime.now(timezone.utc),
    })


def _map_role_level(seniority_level: str) -> str:
    """
    Adapts Agent 1's free-text seniority_level (e.g. "Senior", "Mid-level")
    into the exact "junior"/"mid"/"senior" literal decide_next_step()
    requires. Defaults to "mid" for anything unrecognized rather than
    raising -- a routing decision should still be possible even if this
    field is missing or oddly phrased.
    """
    if not seniority_level:
        return "mid"
    level = seniority_level.strip().lower()
    if "senior" in level or "lead" in level or "principal" in level:
        return "senior"
    if "junior" in level or "entry" in level:
        return "junior"
    return "mid"


def _aggregate_recommendation(evaluations: list) -> tuple[float, str]:
    """
    Averages Agent 5's per-question scores and buckets the average using
    the same rubric language Agent 5 itself uses, producing one
    overall_recommendation string for Agent 7 to route on. Same logic
    proven out in test_all_agents.py, now used for real.
    """
    if not evaluations:
        return 0.0, "Weak - consider a red flag"

    avg_score = sum(ev.get("score", 0) for ev in evaluations) / len(evaluations)

    if avg_score >= 70:
        recommendation = "Strong answers overall - proceed"
    elif avg_score >= 50:
        recommendation = "Adequate - probe further"
    else:
        recommendation = "Weak - consider a red flag"

    return avg_score, recommendation


def run_evaluation_and_scheduling(candidate: dict, job: dict, qa_pairs: list) -> dict:
    """
    The actual Agent 5 -> Agent 7 orchestration, extracted into a plain
    function (no Flask request/response, no @jwt_required) so it can be
    called from two different places:
        1. complete_interview() below -- a company-facing, JWT-protected
           route for manually re-running evaluation on a candidate.
        2. ai_interviewer.py's candidate-facing /complete route -- reached
           by the candidate themselves via their interview link, with no
           login at all. A candidate obviously can't hold a company's JWT,
           so that route can't call complete_interview() over HTTP; instead
           it imports and calls this function directly, in-process.
    Keeping the logic here once, called two ways, is the alternative to
    duplicating the whole Agent 5/7 chain inside ai_interviewer.py, or to
    ai_interviewer.py making a messy internal HTTP request to its own server.

    Args:
        candidate: a full candidate document already fetched and verified
                   to belong to the right tenant by the caller.
        job: the associated job document, same caller responsibility.
        qa_pairs: the interview transcript, already shaped as
                  [{"question", "answer_text", "answer_type"}, ...].

    Returns:
        A result dict with average_interview_score, overall_recommendation,
        next_step, scheduling, and email_content.

    Raises:
        Exception from whichever step fails -- callers are responsible for
        catching this, logging it via _log_pipeline_event(), and returning
        an appropriate HTTP response. This function itself has no knowledge
        of Flask at all, on purpose -- it's pure orchestration logic.
    """
    candidate_id = str(candidate["_id"])
    company_id = candidate["company_id"]
    job_id = candidate["job_id"]
    company_name = candidate.get("company_name") or job.get("company_name")

    # --- Agent 5: Answer Evaluator ---
    _log_pipeline_event(company_id, job_id, candidate_id, "agent5_evaluator", "started")
    try:
        evaluations = evaluate_answers_batch(
            qa_pairs=qa_pairs,
            job_title=job.get("job_title"),
        )
    except Exception as e:
        _log_pipeline_event(company_id, job_id, candidate_id, "agent5_evaluator", "failed", str(e))
        raise

    avg_score, overall_recommendation = _aggregate_recommendation(evaluations)
    _log_pipeline_event(company_id, job_id, candidate_id, "agent5_evaluator",
                         "completed", f"avg_score={avg_score:.1f}")

    candidates_collection.update_one(
        {"_id": ObjectId(candidate_id), "company_id": company_id},
        {"$set": {
            "qa_pairs": qa_pairs,
            "answer_evaluations": evaluations,
            "average_interview_score": avg_score,
            "overall_recommendation": overall_recommendation,
            "status": "evaluated",
        }},
    )

    # --- Agent 7: Scheduler ---
    role_level = _map_role_level(job.get("seniority_level"))

    _log_pipeline_event(company_id, job_id, candidate_id, "agent7_scheduler", "started")
    try:
        next_step = decide_next_step(recommendation=overall_recommendation, role_level=role_level)

        scheduling_record = schedule_next_step(
            candidate_id=candidate_id,
            company_id=company_id,
            next_step=next_step,
        )

        email_content = generate_next_step_email(
            candidate_name=candidate["candidate_name"],
            company_name=company_name,
            next_step=next_step,
            job_title=job.get("job_title"),
        )

        # Enforce HITL: store email as a draft in email_logs for explicit HR approval
        # instead of auto-sending rejection/status emails.
        email_logs_collection.insert_one({
            "org_id": company_id,
            "application_id": candidate_id,
            "recipient": candidate["candidate_email"],
            "template_type": "post_interview_update",
            "subject": email_content["subject"],
            "body": email_content["body"],
            "status": "draft",
            "approved_by": None,
            "sent_at": None,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception as e:
        _log_pipeline_event(company_id, job_id, candidate_id, "agent7_scheduler", "failed", str(e))
        raise

    _log_pipeline_event(company_id, job_id, candidate_id, "agent7_scheduler",
                         "completed", f"advisory_next_step={next_step}")

    # Enforce HITL: never autonomously reject or finalize hiring; keep at ai_evaluated awaiting human decision.
    candidates_collection.update_one(
        {"_id": ObjectId(candidate_id), "company_id": company_id},
        {"$set": {
            "status": "ai_evaluated",
            "advisory_next_step": next_step,
            "decision_report": {
                "average_interview_score": avg_score,
                "overall_recommendation": overall_recommendation,
                "advisory_next_step": next_step,
                "requires_human_decision": True,
            },
            "scheduling": scheduling_record,
            "email_sent": False,
        }},
    )

    return {
        "candidate_id": candidate_id,
        "average_interview_score": avg_score,
        "overall_recommendation": overall_recommendation,
        "advisory_next_step": next_step,
        "requires_human_decision": True,
        "scheduling": scheduling_record,
        "email_draft": email_content,
    }


@pipeline_bp.route("/candidates/<candidate_id>/complete-interview", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def complete_interview(candidate_id):
    """
    Company-facing, JWT-protected entry point for the same orchestration
    ai_interviewer.py's candidate-facing route also triggers. Useful for a
    recruiter manually re-running evaluation (e.g. after correcting a
    transcript), separately from the candidate's own interview flow.

    Expects JSON body:
        { "qa_pairs": [{ "question", "answer_text", "answer_type" }, ...] }
    """
    company = get_current_company()
    company_id = company["company_id"]

    body = request.get_json(silent=True) or {}
    qa_pairs = body.get("qa_pairs")
    if not qa_pairs or not isinstance(qa_pairs, list):
        return jsonify({"error": "qa_pairs must be a non-empty list"}), 400

    try:
        candidate = candidates_collection.find_one({
            "_id": ObjectId(candidate_id),
            "company_id": company_id,
        })
    except Exception:
        return jsonify({"error": "Invalid candidate ID"}), 400

    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    job = jobs_collection.find_one({
        "_id": ObjectId(candidate["job_id"]),
        "company_id": company_id,
    })
    if not job:
        return jsonify({"error": "Associated job not found"}), 404

    try:
        result = run_evaluation_and_scheduling(candidate, job, qa_pairs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify(result), 200


@pipeline_bp.route("/candidates/<candidate_id>/pipeline-log", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_pipeline_log(candidate_id):
    """Returns the audit trail for one candidate -- every agent that ran,
    in order, with status and details. Useful for debugging a candidate
    stuck mid-pipeline without digging through server logs."""
    company = get_current_company()

    events = list(pipeline_collection.find({
        "company_id": company["company_id"],
        "candidate_id": candidate_id,
    }).sort("timestamp", 1))

    for event in events:
        event["_id"] = str(event["_id"])
        event["timestamp"] = event["timestamp"].isoformat()

    return jsonify({"candidate_id": candidate_id, "events": events}), 200