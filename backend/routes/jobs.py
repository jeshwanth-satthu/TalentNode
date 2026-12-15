"""
jobs_routes.py
------------------
Job: the HTTP surface for creating and listing job postings -- runs Agent 1
(JD Parser) on an uploaded file or pasted text, stores the structured result,
and lets a company list or retrieve their own jobs.

This started from your instructor's version. Three bugs were fixed here,
each explained where the fix is, since understanding why matters more than
the diff itself:

1. get_jobs(job_id) took a job_id parameter, but the route
   "/jobs" has no <job_id> in its URL. Flask would raise
   TypeError: get_jobs() missing 1 required positional argument
   the moment this route was hit. Fixed by removing the parameter --
   this route lists ALL of a company's jobs, it was never meant to take one.

2. `elif "jd_text" in request.json:` throws if the request body isn't valid
   JSON (empty body, wrong Content-Type, or a pure multipart file upload
   with no JSON part at all) -- request.json raises instead of returning
   None in that case. Fixed with request.get_json(silent=True) or {}, which
   returns an empty dict instead of raising, so the "no file, no jd_text"
   case correctly falls through to the existing validation error instead of
   crashing with an unrelated exception.

3. JDParser(jd_text) was called as if it returned a
   {"success": ..., "data": ..., "error": ...} wrapper, but the actual
   Agent 1 function -- parse_job_description() in agents/jd_parser.py --
   returns the parsed JD dict directly, with no wrapper, and raises an
   exception on failure rather than returning success=False. Fixed by
   calling parse_job_description() directly and wrapping the call in its
   own try/except, matching how every other agent (screen_resume,
   generate_interview_questions, etc.) is actually called elsewhere in
   this codebase.
"""

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from bson import ObjectId

from agents.jd_parser import parse_job_description, generate_or_improve_jd
from utils.file_extractor import extract_text_from_file
from utils.db import jobs_collection, users_collection
from utils.auth_helper import get_current_company, get_current_user, require_roles
from utils.audit import log_audit_event

jobs_bp = Blueprint("jobs", __name__)


def serialize_job(job: dict) -> dict:
    job["_id"] = str(job["_id"])
    if "created_at" in job and hasattr(job["created_at"], "isoformat"):
        job["created_at"] = job["created_at"].isoformat()
    if "updated_at" in job and hasattr(job["updated_at"], "isoformat"):
        job["updated_at"] = job["updated_at"].isoformat()
    return job


@jobs_bp.route("/jobs", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def create_job():
    company = get_current_company()  # get the current company from the JWT token
    jd_text = None

    if "file" in request.files:
        file = request.files["file"]
        extraction = extract_text_from_file(file)
        if not extraction["success"]:
            return jsonify({"error": extraction["message"]}), 400
        jd_text = extraction["text"]
    else:
        # FIX #2: request.get_json(silent=True) returns None/empty dict
        # instead of raising when the body isn't valid JSON, so a malformed
        # or missing body falls through to the validation check below
        # instead of crashing with an unrelated 500 error.
        body = request.get_json(silent=True) or {}
        jd_text = body.get("jd_text", "").strip()

    if not jd_text:
        return jsonify({"error": "Provide either a file or JD text"}), 400

    # FIX #3: parse_job_description() returns the parsed dict directly and
    # raises on failure -- it does NOT return a {"success": ...} wrapper.
    try:
        parsed_data = parse_job_description(jd_text)
    except Exception as e:
        return jsonify({"error": f"JD parsing failed: {e}"}), 500

    # FIX #4: Agent 1's parse_job_description() returns a field called
    # "title", but the rest of the schema (candidates_routes.py,
    # pipeline_routes.py) expects "job_title". Rather than changing Agent 1's
    # already-tested output shape, that translation happens here, once, at
    # the one point where Agent 1's output becomes a stored job document.
    user = get_current_user()
    job_title = parsed_data.pop("title", "")

    job_doc = {
        **parsed_data,
        "job_title": job_title,
        "company_id": company["company_id"],
        "company_name": company["company_name"],
        "created_by_id": user["user_id"],
        "created_by_name": user["full_name"] or user["email"] or company["company_name"],
        "created_by_role": user["role"],
        "assigned_recruiter_id": "",
        "assigned_recruiter_name": "",
        "raw_jd_text": jd_text,
        "status": "active",
        "candidates_count": 0,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    insert_result = jobs_collection.insert_one(job_doc)
    job_doc["_id"] = insert_result.inserted_id

    log_audit_event(
        org_id=company["company_id"],
        actor_id=user["user_id"],
        actor_role=user["role"],
        action="job.created",
        resource_type="job",
        resource_id=str(insert_result.inserted_id),
        details={"job_title": job_title, "created_by": job_doc["created_by_name"]},
    )

    return jsonify({
        "message": "Job created successfully",
        "job_id": str(insert_result.inserted_id),
        "job": serialize_job(job_doc),
    }), 201


@jobs_bp.route("/jobs", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_jobs():
    # FIX #1: this route lists ALL of a company's jobs -- it never took a
    # job_id in the first place, since "/jobs" (no <job_id> in the URL)
    # can't supply one. The parameter here was the bug; removing it is the fix.
    company = get_current_company()  # get the current company from the JWT token
    jobs = list(jobs_collection.find(
        {"company_id": company["company_id"]})
        .sort("created_at", -1))
    return jsonify({
        "jobs": [serialize_job(job) for job in jobs],
        "total": len(jobs),
    }), 200


@jobs_bp.route("/jobs/<job_id>", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_job(job_id):
    company = get_current_company()  # get the current company from the JWT token
    try:
        job = jobs_collection.find_one({
            "_id": ObjectId(job_id),
            "company_id": company["company_id"],
        })
        if not job:
            return jsonify({"error": "Job not found"}), 404
        return jsonify(serialize_job(job)), 200
    except Exception:
        return jsonify({"error": "Invalid job ID"}), 400


@jobs_bp.route("/jobs/ai-generate", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def ai_generate_job():
    """Uses the Job Description Agent to generate a new JD or improve an existing draft."""
    body = request.get_json(silent=True) or {}
    prompt = (body.get("prompt") or body.get("jd_text") or "").strip()
    mode = (body.get("mode") or "generate").strip().lower()
    if not prompt:
        return jsonify({"error": "prompt or jd_text is required"}), 400
    try:
        generated = generate_or_improve_jd(prompt, mode=mode)
        return jsonify({"generated_jd": generated}), 200
    except Exception as e:
        return jsonify({"error": f"AI JD generation failed: {e}"}), 500


@jobs_bp.route("/jobs/<job_id>", methods=["PATCH"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def update_job(job_id):
    """Updates job metadata, required/preferred skills, experience, or status."""
    company = get_current_company()
    if not ObjectId.is_valid(job_id):
        return jsonify({"error": "Invalid job ID"}), 400

    body = request.get_json(silent=True) or {}
    allowed_fields = {
        "job_title",
        "description",
        "required_skills",
        "preferred_skills",
        "experience_required",
        "min_experience_years",
        "seniority_level",
        "seniority",
        "location",
        "employment_type",
        "status",
        "assigned_recruiter_id",
        "assigned_recruiter_name",
    }
    updates = {k: v for k, v in body.items() if k in allowed_fields}
    if not updates:
        return jsonify({"error": "No valid fields to update"}), 400

    # Auto-resolve assigned_recruiter_name from users_collection if only ID is provided
    if "assigned_recruiter_id" in updates and "assigned_recruiter_name" not in updates:
        rid = updates["assigned_recruiter_id"]
        if rid and ObjectId.is_valid(rid):
            rec = users_collection.find_one({"_id": ObjectId(rid), "org_id": company["company_id"]})
            updates["assigned_recruiter_name"] = rec.get("full_name", "") if rec else ""
        elif not rid:
            updates["assigned_recruiter_name"] = ""

    updates["updated_at"] = datetime.now(timezone.utc)
    res = jobs_collection.update_one(
        {"_id": ObjectId(job_id), "company_id": company["company_id"]},
        {"$set": updates},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Job not found"}), 404

    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="job.updated",
        resource_type="job",
        resource_id=job_id,
        details={"fields": list(updates.keys())},
    )
    job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    return jsonify({"job": serialize_job(job)}), 200


@jobs_bp.route("/jobs/<job_id>", methods=["DELETE"])
@require_roles("hr_admin", "recruiter")
def delete_job(job_id):
    """Deletes (or archives if ?archive=true) a job posting scoped to the organization."""
    company = get_current_company()
    if not ObjectId.is_valid(job_id):
        return jsonify({"error": "Invalid job ID"}), 400

    archive = request.args.get("archive", "false").lower() == "true"
    if archive:
        res = jobs_collection.update_one(
            {"_id": ObjectId(job_id), "company_id": company["company_id"]},
            {"$set": {"status": "closed", "updated_at": datetime.now(timezone.utc)}},
        )
    else:
        res = jobs_collection.delete_one({"_id": ObjectId(job_id), "company_id": company["company_id"]})

    if getattr(res, "matched_count", getattr(res, "deleted_count", 0)) == 0:
        return jsonify({"error": "Job not found"}), 404

    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="job.archived" if archive else "job.deleted",
        resource_type="job",
        resource_id=job_id,
    )
    return jsonify({"message": "Job archived" if archive else "Job deleted"}), 200