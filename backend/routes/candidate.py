"""
candidates_routes.py
------------------------
Job: the HTTP surface for the candidate side of the pipeline -- upload a
resume against a specific job, run it through Agent 2 (screen) and Agent 3
(generate interview questions), store the result, and let the company list
or retrieve candidates for a job.

Design decisions (mirrors jobs_routes.py's pattern exactly, on purpose --
consistency across route files matters more than any one file being clever):
- Every route calls get_current_company() first and scopes every query by
  company_id. A candidate route additionally scopes by job_id where relevant,
  since candidates always belong to exactly one job.
- Resume text extraction reuses the SAME extract_text_from_file() from
  file_extractor.py that jobs_routes.py uses for JD uploads -- one function,
  two callers, instead of duplicating file-parsing logic.
- Screening (Agent 2) and question generation (Agent 3) both run inside
  create_candidate(), back to back, because that's the real agent-chaining
  behavior from the design doc: Agent 3 needs Agent 2's matched_skills/
  missing_skills/reasoning as input, not the raw resume. This route is where
  that handoff actually happens in the live application, not just in test
  scripts.
- Sending the shortlist email (Agent 4) is DELIBERATELY its own separate
  route, not bundled into candidate creation. This mirrors Agent 4's own
  internal split between generate_shortlist_email() and
  send_shortlist_email() -- content generation and delivery are separate
  concerns, and here that separation happens one level up too: screening a
  resume and notifying a candidate are two different actions a recruiter may
  want to trigger at different times (e.g. review the score first, decide,
  then send).
- experience_required on the job document is a free-text string (e.g.
  "5+ years"), not a number -- because that's how Agent 1 / the job schema
  stores it. screen_resume() needs an integer, so _parse_min_years() below
  does a best-effort extraction and falls back to None (meaning "no minimum
  enforced") if it can't confidently parse one.
"""

import re
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from bson import ObjectId

from agents.resume_screener import screen_resume
from agents.question_generator import generate_interview_questions
from utils.file_extractor import extract_text_from_file
from utils.db import jobs_collection, candidates_collection
from utils.auth_helper import get_current_company

candidates_bp = Blueprint("candidates", __name__)


def serialize_candidate(candidate: dict) -> dict:
    candidate["_id"] = str(candidate["_id"])
    if "created_at" in candidate and hasattr(candidate["created_at"], "isoformat"):
        candidate["created_at"] = candidate["created_at"].isoformat()
    return candidate


def _parse_min_years(experience_required: str):
    """
    Best-effort extraction of a minimum years-of-experience integer from a
    free-text field like "5+ years" or "3-5 years". Returns None if nothing
    parseable is found, rather than raising -- a missing/odd-format
    experience_required field shouldn't block screening entirely, it should
    just mean screen_resume() doesn't enforce a minimum for this job.
    """
    if not experience_required:
        return None
    match = re.search(r"\d+", experience_required)
    return int(match.group()) if match else None


@candidates_bp.route("/jobs/<job_id>/candidates", methods=["POST"])
@jwt_required()
def create_candidate(job_id):
    """
    Uploads a resume against a specific job, runs Agent 2 (screening) and
    Agent 3 (interview question generation) on it, and stores the result.

    Expects multipart/form-data:
        file            -- the resume file (pdf/docx/txt)
        candidate_name  -- form field (Agent 2 doesn't extract this from
                            the resume itself, so the recruiter provides it)
        candidate_email -- form field, same reason as above
    """
    company = get_current_company()

    try:
        job = jobs_collection.find_one({
            "_id": ObjectId(job_id),
            "company_id": company["company_id"],
        })
    except Exception:
        return jsonify({"error": "Invalid job ID"}), 400

    if not job:
        return jsonify({"error": "Job not found"}), 404

    if "file" not in request.files:
        return jsonify({"error": "Provide a resume file"}), 400

    extraction = extract_text_from_file(request.files["file"])
    if not extraction["success"]:
        return jsonify({"error": extraction["message"]}), 400
    resume_text = extraction["text"]

    candidate_name = request.form.get("candidate_name", "").strip()
    candidate_email = request.form.get("candidate_email", "").strip()
    if not candidate_name or not candidate_email:
        return jsonify({"error": "candidate_name and candidate_email are required"}), 400

    # --- Agent 2: Resume Screener ---
    try:
        screening_result = screen_resume(
            required_skills=job.get("required_skills", []),
            resume_text=resume_text,
            min_experience_years=_parse_min_years(job.get("experience_required")),
        )
    except Exception as e:
        return jsonify({"error": f"Resume screening failed: {e}"}), 500

    # --- Agent 3: Interview Question Generator ---
    # Fed Agent 2's real output (matched_skills, missing_skills, reasoning),
    # not the raw resume -- this is the agent-chaining handoff in practice.
    try:
        interview_questions = generate_interview_questions(
            job_title=job.get("job_title", ""),
            matched_skills=screening_result.get("matched_skills", []),
            missing_skills=screening_result.get("missing_skills", []),
            reasoning=screening_result.get("reasoning", ""),
        )
    except Exception as e:
        return jsonify({"error": f"Interview question generation failed: {e}"}), 500

    candidate_doc = {
        "company_id": company["company_id"],
        "job_id": job_id,
        "candidate_name": candidate_name,
        "candidate_email": candidate_email,
        "match_score": screening_result.get("match_score"),
        "matched_skills": screening_result.get("matched_skills", []),
        "missing_skills": screening_result.get("missing_skills", []),
        "recommendation": screening_result.get("recommendation"),
        "status": "screened",
        "interview_questions": interview_questions,
        "email_sent": False,
        "resume_text": resume_text,
        "created_at": datetime.now(timezone.utc),
    }

    insert_result = candidates_collection.insert_one(candidate_doc)

    jobs_collection.update_one(
        {"_id": ObjectId(job_id), "company_id": company["company_id"]},
        {"$inc": {"candidates_count": 1}},
    )

    candidate_doc["_id"] = insert_result.inserted_id
    return jsonify({
        "message": "Candidate screened successfully",
        "candidate_id": str(insert_result.inserted_id),
        "candidate": serialize_candidate(candidate_doc),
    }), 201


@candidates_bp.route("/jobs/<job_id>/candidates", methods=["GET"])
@jwt_required()
def get_candidates(job_id):
    """Lists all candidates for a specific job, sorted by match_score
    descending (highest match first) -- matches the guide's schema note
    that candidates_collection is meant to be sorted this way for review."""
    company = get_current_company()

    candidates = list(candidates_collection.find({
        "company_id": company["company_id"],
        "job_id": job_id,
    }).sort("match_score", -1))

    return jsonify({
        "candidates": [serialize_candidate(c) for c in candidates],
        "total": len(candidates),
    }), 200


@candidates_bp.route("/candidates/<candidate_id>", methods=["GET"])
@jwt_required()
def get_candidate(candidate_id):
    """Retrieves a single candidate's full record, including their
    generated interview questions and (once Agent 5 has run) evaluations."""
    company = get_current_company()

    try:
        candidate = candidates_collection.find_one({
            "_id": ObjectId(candidate_id),
            "company_id": company["company_id"],
        })
    except Exception:
        return jsonify({"error": "Invalid candidate ID"}), 400

    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    return jsonify(serialize_candidate(candidate)), 200