"""
nodes.py
--------
LangGraph agent nodes with retry handling, structured execution logging,
and human-in-the-loop interrupt gates.
"""

import time
from datetime import datetime, timezone
from typing import Any, Callable, cast

from langgraph.types import interrupt

from agents.answer_evaluator import evaluate_answers_batch
from agents.jd_parser import parse_job_description
from agents.question_generator import generate_interview_questions
from agents.resume_screener import screen_resume
from config import get_public_backend_url
from graph.state import RecruitmentState
from utils.db import agent_executions_collection, candidates_collection, email_logs_collection
from utils.llm_factory import get_llm, invoke_json_with_retry


def _run_with_retry_and_log(
    node_name: str,
    state: RecruitmentState,
    fn: Callable[[RecruitmentState], RecruitmentState],
    max_retries: int = 2,
) -> RecruitmentState:
    """Executes an agent node with retries, latency measurement, and DB audit logging."""
    thread_id = state.get("thread_id", "")
    org_id = state.get("org_id", "")
    application_id = state.get("application_id", state.get("candidate_id", ""))
    logs = list(state.get("execution_log") or [])

    last_error = None
    for attempt in range(1, max_retries + 2):
        t0 = time.perf_counter()
        try:
            updates = fn(state)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            entry = {
                "node": node_name,
                "status": "completed",
                "attempt": attempt,
                "latency_ms": latency_ms,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            logs.append(entry)
            agent_executions_collection.insert_one({
                "org_id": org_id,
                "thread_id": thread_id,
                "application_id": application_id,
                "node_name": node_name,
                "status": "completed",
                "attempt": attempt,
                "latency_ms": latency_ms,
                "error": None,
                "created_at": datetime.now(timezone.utc),
            })
            merged: dict[str, Any] = dict(state)
            merged.update(updates)
            merged["execution_log"] = logs
            merged["error"] = None
            return cast(RecruitmentState, merged)
        except Exception as e:
            last_error = str(e)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            agent_executions_collection.insert_one({
                "org_id": org_id,
                "thread_id": thread_id,
                "application_id": application_id,
                "node_name": node_name,
                "status": "retrying" if attempt <= max_retries else "failed",
                "attempt": attempt,
                "latency_ms": latency_ms,
                "error": last_error,
                "created_at": datetime.now(timezone.utc),
            })
            if attempt <= max_retries:
                time.sleep(0.3 * attempt)

    logs.append({
        "node": node_name,
        "status": "failed",
        "error": last_error,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    return {**state, "execution_log": logs, "error": f"{node_name} failed: {last_error}"}


def job_description_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        parsed = parse_job_description(s.get("jd_text", ""))
        return {"parsed_jd": parsed, "stage": "job_parsed"}

    return _run_with_retry_and_log("job_description_agent", state, _exec)


def resume_parsing_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        resume_text = s.get("resume_text", "")
        if not resume_text.strip():
            raise ValueError("resume_text is empty")

        system_prompt = """You are a Resume Parsing Agent. Extract ONLY factual, job-relevant details into valid JSON:
{
  "skills": ["Python", "FastAPI"],
  "education": [{"degree": "B.Tech CS", "institution": "...", "year": "..."}],
  "experience": [{"role": "Software Engineer", "company": "...", "duration": "2 years"}],
  "projects": ["Project summary"],
  "estimated_years_experience": 3,
  "consistency_flags": []
}
Rules:
- Never extract or infer protected attributes (age, gender, race, religion, appearance).
- Flag timeline overlaps or missing dates in consistency_flags only if clearly present.
- Return ONLY valid JSON."""

        try:
            llm = get_llm(temperature=0.0)
            parsed = invoke_json_with_retry(llm, system_prompt, f"Resume:\n\n{resume_text[:8000]}")
        except Exception:
            # Deterministic fallback if LLM is unavailable
            parsed = {
                "skills": [],
                "education": [],
                "experience": [],
                "projects": [],
                "estimated_years_experience": 0,
                "consistency_flags": ["LLM unavailable; raw resume text preserved"],
            }
        return {"parsed_resume": parsed, "stage": "resume_parsed"}

    return _run_with_retry_and_log("resume_parsing_agent", state, _exec)


def candidate_matching_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        req_skills = s.get("required_skills") or []
        resume_text = s.get("resume_text") or ""
        parsed_resume = s.get("parsed_resume") or {}
        if parsed_resume.get("skills"):
            resume_text = f"Extracted Skills: {', '.join(parsed_resume['skills'])}\n\n{resume_text}"
        min_years = s.get("min_experience_years") or parsed_resume.get("estimated_years_experience")
        result = screen_resume(
            required_skills=req_skills,
            resume_text=resume_text,
            min_experience_years=min_years,
        )
        matched = result.get("matched_skills", [])
        missing = result.get("missing_skills", [])
        match_report = {
            "match_score": result.get("match_score", 0),
            "matched_skills": matched,
            "preferred_skills_matched": result.get("preferred_skills_matched", []),
            "missing_skills": missing,
            "experience_match": result.get("experience_match", ""),
            "evidence_quotes": result.get("evidence_quotes", []),
            "evidence": result.get("reasoning", ""),
            "skill_gaps": missing,
            "recommendation": result.get("recommendation", ""),
            "advisory_notice": "AI match scores are advisory only; final decisions require human review.",
        }
        return {"match_report": match_report, "stage": "matched"}

    return _run_with_retry_and_log("candidate_matching_agent", state, _exec)


def candidate_screening_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        report = s.get("match_report") or {}
        parsed_resume = s.get("parsed_resume") or {}
        score = report.get("match_score") or 0
        flags = list(parsed_resume.get("consistency_flags") or [])

        incomplete_fields = []
        if not (s.get("candidate_email") or "").strip():
            incomplete_fields.append("candidate_email")
        if len((s.get("resume_text") or "").strip()) < 80:
            incomplete_fields.append("resume_content_too_short")

        incomplete_info = len(incomplete_fields) > 0
        recommend_for_review = score >= 50 and not incomplete_info

        summary = {
            "qualified": score >= 70,
            "match_score": score,
            "incomplete_fields": incomplete_fields,
            "consistency_flags": flags,
            "recommend_for_review": recommend_for_review,
            "summary_text": (
                f"Score {score}/100. Matched {len(report.get('matched_skills', []))} skills; "
                f"missing {len(report.get('missing_skills', []))}."
            ),
        }
        return {
            "screening_summary": summary,
            "incomplete_info": incomplete_info,
            "stage": "hr_review",
        }

    return _run_with_retry_and_log("candidate_screening_agent", state, _exec)


def hr_review_gate_node(state: RecruitmentState) -> RecruitmentState:
    """Human-in-the-loop gate: pauses workflow until HR approves or declines interview."""
    if state.get("hr_review_approved") is not None:
        return state

    decision_payload = interrupt({
        "gate": "hr_review",
        "message": "HR review required before scheduling interview or sending candidate communication.",
        "candidate_id": state.get("candidate_id"),
        "match_report": state.get("match_report"),
        "screening_summary": state.get("screening_summary"),
    })
    approved = bool(decision_payload.get("approved", False)) if isinstance(decision_payload, dict) else bool(decision_payload)
    notes = decision_payload.get("notes", "") if isinstance(decision_payload, dict) else ""
    reviewer = decision_payload.get("reviewer_id", "") if isinstance(decision_payload, dict) else ""
    return {
        **state,
        "hr_review_approved": approved,
        "hr_review_notes": notes,
        "hr_reviewer_id": reviewer,
        "stage": "interview_ready" if approved else "hr_declined",
    }


def interview_question_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        report = s.get("match_report") or {}
        questions = generate_interview_questions(
            job_title=s.get("job_title", "Software Engineer"),
            matched_skills=report.get("matched_skills", []),
            missing_skills=report.get("missing_skills", []),
            reasoning=f"Role level: {s.get('role_level', 'mid')}. {report.get('evidence', '')}",
        )
        return {"interview_questions": questions, "stage": "questions_generated"}

    return _run_with_retry_and_log("interview_question_agent", state, _exec)


def interview_scheduling_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        cand_id = s.get("candidate_id", "")
        schedule = {
            "mode": "ai_voice",
            "interview_url": f"{get_public_backend_url()}/interview/{cand_id}" if cand_id else "",
            "status": "scheduled",
            "reminder_scheduled": True,
        }
        return {"interview_schedule": schedule, "stage": "interview_scheduled"}

    return _run_with_retry_and_log("interview_scheduling_agent", state, _exec)


def feedback_analysis_node(state: RecruitmentState) -> RecruitmentState:
    def _exec(s: RecruitmentState):
        qa_pairs = s.get("qa_pairs") or []
        evaluations = evaluate_answers_batch(qa_pairs) if qa_pairs else []
        avg_score = (
            round(sum(e.get("score", 0) for e in evaluations) / len(evaluations), 1)
            if evaluations
            else 0.0
        )
        human_fb = s.get("human_feedback") or []
        feedback_summary = {
            "ai_average_score": avg_score,
            "questions_evaluated": len(evaluations),
            "human_feedback_count": len(human_fb),
            "summary": f"Evaluated {len(evaluations)} responses with average score {avg_score}/10.",
        }
        return {
            "evaluations": evaluations,
            "feedback_summary": feedback_summary,
            "stage": "evaluated",
        }

    return _run_with_retry_and_log("feedback_analysis_agent", state, _exec)


def hr_decision_support_node(state: RecruitmentState) -> RecruitmentState:
    """Produces an evidence-based decision support report. Never makes final hiring decisions."""
    def _exec(s: RecruitmentState):
        match_score = (s.get("match_report") or {}).get("match_score") or 0
        ai_avg = (s.get("feedback_summary") or {}).get("ai_average_score") or 0
        combined = round((match_score * 0.4) + (ai_avg * 10 * 0.6), 1)
        advisory_tier = "Strong Recommend" if combined >= 75 else ("Consider / Hold" if combined >= 55 else "Below Bar")
        decision_report = {
            "combined_score": combined,
            "resume_match_score": match_score,
            "interview_avg_score": ai_avg,
            "advisory_recommendation": advisory_tier,
            "evidence": (s.get("match_report") or {}).get("evidence", ""),
            "requires_human_decision": True,
        }
        return {"decision_report": decision_report, "stage": "awaiting_final_decision"}

    return _run_with_retry_and_log("hr_decision_support_agent", state, _exec)


def final_human_decision_gate_node(state: RecruitmentState) -> RecruitmentState:
    """Human-in-the-loop gate: AI never autonomously finalizes hire or rejection."""
    if state.get("final_human_decision"):
        return state

    payload = interrupt({
        "gate": "final_human_decision",
        "message": "Final human decision required (hire | hold | reject).",
        "candidate_id": state.get("candidate_id"),
        "decision_report": state.get("decision_report"),
    })
    decision = payload.get("decision", "hold") if isinstance(payload, dict) else str(payload)
    decided_by = payload.get("decided_by", "") if isinstance(payload, dict) else ""
    return {
        **state,
        "final_human_decision": decision,
        "final_decision_by": decided_by,
        "stage": "advanced" if decision == "hire" else ("rejected" if decision == "reject" else "hold"),
    }


def communication_draft_node(state: RecruitmentState) -> RecruitmentState:
    """Drafts candidate communication into email_logs for HR authorization (human-controlled)."""
    def _exec(s: RecruitmentState):
        stage = s.get("stage", "")
        cand_name = s.get("candidate_name", "Candidate")
        job_title = s.get("job_title", "the role")
        cand_email = s.get("candidate_email", "")

        if s.get("incomplete_info"):
            template_type = "clarification_request"
            subject = f"Additional details needed for your {job_title} application"
            body = f"Hi {cand_name},\n\nThank you for applying for {job_title}. Please update your resume/contact details in the candidate portal so we can complete your review."
        elif stage in {"interview_scheduled", "interview_ready"}:
            template_type = "interview_invitation"
            url = (s.get("interview_schedule") or {}).get("interview_url", "")
            subject = f"Interview Invitation: {job_title}"
            body = f"Hi {cand_name},\n\nYou have been invited to complete your interview for {job_title}. Access your portal or room here: {url}"
        elif stage in {"rejected", "hr_declined"}:
            template_type = "status_update"
            subject = f"Update on your {job_title} application"
            body = f"Hi {cand_name},\n\nThank you for your interest in {job_title}. After careful review, we will not be moving forward at this time."
        else:
            template_type = "application_update"
            subject = f"Application status update: {job_title}"
            body = f"Hi {cand_name},\n\nYour application for {job_title} is currently in stage: {stage}."

        draft = {
            "recipient": cand_email,
            "template_type": template_type,
            "subject": subject,
            "body": body,
            "status": "draft",
        }
        if cand_email:
            email_logs_collection.insert_one({
                "org_id": s.get("org_id", ""),
                "application_id": s.get("application_id", s.get("candidate_id", "")),
                "recipient": cand_email,
                "template_type": template_type,
                "subject": subject,
                "body": body,
                "status": "draft",
                "approved_by": None,
                "sent_at": None,
                "created_at": datetime.now(timezone.utc),
            })
        return {"email_draft": draft, "email_sent": False}

    return _run_with_retry_and_log("communication_agent", state, _exec)

