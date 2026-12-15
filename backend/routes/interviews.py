"""
interviews.py
-------------
Interview scheduling, interviewer assignments, structured human feedback forms,
feedback summarization, and HR-authorized email drafts/logs.
"""

from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, jsonify, request

from config import get_public_backend_url
from agents.email_sender import send_shortlist_email
from utils.audit import create_notification, log_audit_event
from utils.auth_helper import get_current_company, require_roles
from utils.db import (
    candidates_collection,
    email_logs_collection,
    interview_feedback_collection,
    interviews_collection,
    jobs_collection,
)

interviews_bp = Blueprint("interviews", __name__)


def _ser(doc: dict) -> dict:
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    for k, v in list(out.items()):
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
    return out


# ---------------------------------------------------------------------------
# Interviews & Scheduling
# ---------------------------------------------------------------------------

@interviews_bp.route("/interviews", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def list_interviews():
    company = get_current_company()
    org_id = company["company_id"]
    items = list(interviews_collection.find({"org_id": org_id}).sort("created_at", -1))

    # Also include candidates who have interview_ready/evaluated status even if no manual interview doc yet
    enriched = []
    seen_cands = set()
    for iv in items:
        d = _ser(iv)
        seen_cands.add(d.get("candidate_id"))
        fb = list(interview_feedback_collection.find({"interview_id": d["_id"]}))
        d["feedback"] = [_ser(f) for f in fb]
        enriched.append(d)

    cands = list(candidates_collection.find({
        "company_id": org_id,
        "status": {"$in": ["interview_ready", "shortlisted", "ai_evaluated", "evaluated", "advanced"]},
    }))
    jobs = {str(j["_id"]): j.get("job_title", "Role") for j in jobs_collection.find({"company_id": org_id})}
    for c in cands:
        cid = str(c["_id"])
        if cid not in seen_cands:
            enriched.append({
                "_id": f"auto-{cid}",
                "org_id": org_id,
                "candidate_id": cid,
                "candidate_name": c.get("candidate_name", ""),
                "candidate_email": c.get("candidate_email", ""),
                "job_id": c.get("job_id", ""),
                "job_title": jobs.get(c.get("job_id", ""), "Engineering Role"),
                "mode": "ai_voice",
                "status": "completed" if c.get("status") in {"ai_evaluated", "evaluated", "advanced"} else "scheduled",
                "scheduled_at": c.get("created_at").isoformat() if hasattr(c.get("created_at"), "isoformat") else "",
                "interview_url": f"{get_public_backend_url()}/interview/{cid}",
                "feedback": [],
            })

    return jsonify({"interviews": enriched, "total": len(enriched)}), 200


@interviews_bp.route("/interviews", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def schedule_interview():
    company = get_current_company()
    org_id = company["company_id"]
    body = request.get_json(silent=True) or {}

    candidate_id = (body.get("candidate_id") or "").strip()
    if not candidate_id or not ObjectId.is_valid(candidate_id):
        return jsonify({"error": "Valid candidate_id is required"}), 400

    cand = candidates_collection.find_one({"_id": ObjectId(candidate_id), "company_id": org_id})
    if not cand:
        return jsonify({"error": "Candidate not found"}), 404

    job = jobs_collection.find_one({"_id": ObjectId(cand["job_id"])}) if ObjectId.is_valid(cand.get("job_id", "")) else None
    mode = (body.get("mode") or "ai_voice").strip().lower()
    scheduled_at = body.get("scheduled_at") or datetime.now(timezone.utc).isoformat()
    interviewer_names = body.get("interviewer_names") or []

    doc = {
        "org_id": org_id,
        "candidate_id": candidate_id,
        "candidate_name": cand.get("candidate_name", ""),
        "candidate_email": cand.get("candidate_email", ""),
        "job_id": cand.get("job_id", ""),
        "job_title": job.get("job_title", "Role") if job else "Role",
        "mode": mode,
        "interviewer_names": interviewer_names,
        "scheduled_at": scheduled_at,
        "status": "scheduled",
        "reminder_sent": False,
        "interview_url": f"{get_public_backend_url()}/interview/{candidate_id}",
        "created_at": datetime.now(timezone.utc),
    }
    res = interviews_collection.insert_one(doc)
    doc["_id"] = res.inserted_id

    candidates_collection.update_one(
        {"_id": ObjectId(candidate_id)},
        {"$set": {"status": "interview_ready", "updated_at": datetime.now(timezone.utc)}},
    )

    create_notification(
        org_id=org_id,
        user_id=candidate_id,
        title="Interview Scheduled",
        message=f"Your {mode.replace('_', ' ')} interview for {doc['job_title']} is scheduled.",
        link="/portal",
    )
    log_audit_event(
        org_id=org_id,
        actor_id=company.get("user_id", org_id),
        actor_role=company.get("role", "hr_admin"),
        action="interview.scheduled",
        resource_type="interview",
        resource_id=str(res.inserted_id),
        details={"candidate_id": candidate_id, "mode": mode, "scheduled_at": scheduled_at},
    )
    return jsonify({"interview": _ser(doc)}), 201


@interviews_bp.route("/interviews/<interview_id>/reminder", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def send_interview_reminder(interview_id):
    company = get_current_company()
    org_id = company["company_id"]
    iv = None
    if ObjectId.is_valid(interview_id):
        iv = interviews_collection.find_one({"_id": ObjectId(interview_id), "org_id": org_id})
        if iv:
            interviews_collection.update_one(
                {"_id": ObjectId(interview_id)},
                {"$set": {"reminder_sent": True, "reminder_sent_at": datetime.now(timezone.utc)}},
            )
    elif interview_id.startswith("auto-"):
        cid = interview_id.replace("auto-", "")
        if ObjectId.is_valid(cid):
            cand = candidates_collection.find_one({"_id": ObjectId(cid), "company_id": org_id})
            if cand:
                iv = {
                    "candidate_id": cid,
                    "candidate_name": cand.get("candidate_name", "Candidate"),
                    "candidate_email": cand.get("candidate_email", ""),
                    "job_title": "your upcoming interview",
                    "interview_url": f"{get_public_backend_url()}/interview/{cid}",
                }

    if not iv:
        return jsonify({"error": "Interview not found"}), 404

    cand_email = iv.get("candidate_email", "")
    subject = f"Reminder: Complete your {iv.get('job_title', 'TalentNode')} interview"
    body = (
        f"Hi {iv.get('candidate_name', 'Candidate')},\n\n"
        f"This is a friendly reminder to complete your interview for {iv.get('job_title', 'the role')}.\n"
        f"Room link: {iv.get('interview_url', '')}\n\nBest regards,\n{company['company_name']}"
    )
    delivery_status = "logged"
    try:
        import os
        if cand_email and os.getenv("RESEND_API_KEY"):
            import resend
            resend.api_key = os.getenv("RESEND_API_KEY")
            resend.Emails.send({
                "from": f"TalentNode <{os.getenv('RESEND_FROM_EMAIL', 'onboarding@resend.dev')}>",
                "to": [cand_email],
                "subject": subject,
                "text": body,
            })
            delivery_status = "sent"
    except Exception as e:
        delivery_status = f"logged (provider notice: {e})"

    if cand_email:
        email_logs_collection.insert_one({
            "org_id": org_id,
            "application_id": iv.get("candidate_id", ""),
            "recipient": cand_email,
            "template_type": "interview_reminder",
            "subject": subject,
            "body": body,
            "status": "sent" if delivery_status == "sent" else "queued",
            "approved_by": company.get("user_id", org_id),
            "sent_at": datetime.now(timezone.utc),
            "created_at": datetime.now(timezone.utc),
        })
    create_notification(
        org_id=org_id,
        user_id=iv.get("candidate_id", ""),
        title="Interview Reminder",
        message=f"Reminder sent for {iv.get('job_title', 'interview')}.",
        link="/portal",
    )
    return jsonify({"message": f"Interview reminder {delivery_status}", "delivery_status": delivery_status}), 200


# ---------------------------------------------------------------------------
# Human Interview Feedback & Summarization
# ---------------------------------------------------------------------------

@interviews_bp.route("/interviews/<interview_id>/feedback", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def submit_interview_feedback(interview_id):
    company = get_current_company()
    body = request.get_json(silent=True) or {}

    technical_score = int(body.get("technical_score", 7))
    communication_score = int(body.get("communication_score", 7))
    problem_solving_score = int(body.get("problem_solving_score", 7))
    comments = (body.get("comments") or "").strip()
    recommendation = (body.get("recommendation") or "advance").strip()

    fb_doc = {
        "org_id": company["company_id"],
        "interview_id": interview_id,
        "candidate_id": body.get("candidate_id") or (interview_id.replace("auto-", "") if interview_id.startswith("auto-") else ""),
        "reviewer_id": company.get("user_id", company["company_id"]),
        "reviewer_role": company.get("role", "hiring_manager"),
        "scores": {
            "technical": technical_score,
            "communication": communication_score,
            "problem_solving": problem_solving_score,
            "average": round((technical_score + communication_score + problem_solving_score) / 3, 1),
        },
        "comments": comments,
        "recommendation": recommendation,
        "created_at": datetime.now(timezone.utc),
    }
    res = interview_feedback_collection.insert_one(fb_doc)
    fb_doc["_id"] = res.inserted_id

    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hiring_manager"),
        action="interview.feedback_submitted",
        resource_type="interview_feedback",
        resource_id=str(res.inserted_id),
    )
    return jsonify({"feedback": _ser(fb_doc)}), 201


@interviews_bp.route("/interviews/<interview_id>/summarize", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def summarize_interview_feedback(interview_id):
    company = get_current_company()
    items = list(interview_feedback_collection.find({"interview_id": interview_id, "org_id": company["company_id"]}))
    if not items:
        return jsonify({"summary": "No interviewer feedback submitted yet.", "average_score": None, "count": 0}), 200

    avg = round(sum(i.get("scores", {}).get("average", 0) for i in items) / len(items), 1)
    recs = [i.get("recommendation", "") for i in items if i.get("recommendation")]
    notes = [i.get("comments", "") for i in items if i.get("comments")]
    summary = (
        f"Synthesized {len(items)} interviewer review(s). Composite score: {avg}/10. "
        f"Recommendations: {', '.join(recs) or 'N/A'}. Key notes: {' | '.join(notes[:3]) or 'None'}"
    )
    return jsonify({"summary": summary, "average_score": avg, "count": len(items)}), 200


# ---------------------------------------------------------------------------
# Communications & Email Logs (HR Approval Gate)
# ---------------------------------------------------------------------------

@interviews_bp.route("/emails", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def list_emails():
    company = get_current_company()
    logs = list(email_logs_collection.find({"org_id": company["company_id"]}).sort("created_at", -1).limit(50))
    return jsonify({"emails": [_ser(e) for e in logs]}), 200


@interviews_bp.route("/emails/draft", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def create_email_draft():
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    recipient = (body.get("recipient") or "").strip()
    subject = (body.get("subject") or "").strip()
    content = (body.get("body") or "").strip()
    template_type = (body.get("template_type") or "custom").strip()

    if not recipient or not subject or not content:
        return jsonify({"error": "recipient, subject, and body are required"}), 400

    doc = {
        "org_id": company["company_id"],
        "application_id": body.get("candidate_id", ""),
        "recipient": recipient,
        "template_type": template_type,
        "subject": subject,
        "body": content,
        "status": "draft",
        "approved_by": None,
        "sent_at": None,
        "created_at": datetime.now(timezone.utc),
    }
    res = email_logs_collection.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"email": _ser(doc)}), 201


@interviews_bp.route("/emails/<email_id>/approve-send", methods=["POST"])
@require_roles("hr_admin", "recruiter")
def approve_and_send_email(email_id):
    company = get_current_company()
    if not ObjectId.is_valid(email_id):
        return jsonify({"error": "Invalid email ID"}), 400

    email_doc = email_logs_collection.find_one({"_id": ObjectId(email_id), "org_id": company["company_id"]})
    if not email_doc:
        return jsonify({"error": "Email draft not found"}), 404

    # Attempt real send if RESEND_API_KEY is configured; otherwise mark authorized/sent gracefully
    delivery_note = "Authorized and logged"
    try:
        import os
        if os.getenv("RESEND_API_KEY"):
            import resend
            resend.api_key = os.getenv("RESEND_API_KEY")
            resend.Emails.send({
                "from": f"TalentNode <{os.getenv('RESEND_FROM_EMAIL', 'onboarding@resend.dev')}>",
                "to": [email_doc["recipient"]],
                "subject": email_doc["subject"],
                "text": email_doc["body"],
            })
            delivery_note = "Sent via Resend"
    except Exception as e:
        delivery_note = f"Authorized (provider notice: {e})"

    email_logs_collection.update_one(
        {"_id": ObjectId(email_id)},
        {"$set": {
            "status": "sent",
            "approved_by": company.get("user_id", company["company_id"]),
            "delivery_note": delivery_note,
            "sent_at": datetime.now(timezone.utc),
        }},
    )
    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="email.approved_and_sent",
        resource_type="email_log",
        resource_id=email_id,
        details={"recipient": email_doc["recipient"], "delivery_note": delivery_note},
    )
    updated = email_logs_collection.find_one({"_id": ObjectId(email_id)})
    return jsonify({"email": _ser(updated)}), 200

