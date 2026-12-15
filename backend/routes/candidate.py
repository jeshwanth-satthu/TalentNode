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
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from bson import ObjectId

from agents.resume_screener import screen_resume
from agents.question_generator import generate_interview_questions
from utils.file_extractor import extract_text_from_file
from utils.db import (
    db,
    jobs_collection,
    candidates_collection,
    companies_collection,
    resumes_collection,
    applications_collection,
)
from utils.auth_helper import get_current_company, get_current_user, require_roles
from config import get_public_backend_url
from utils.audit import log_audit_event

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
@require_roles("hr_admin", "recruiter", "hiring_manager")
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
    candidate_email = request.form.get("candidate_email", "").strip().lower()
    if not candidate_name or not candidate_email:
        return jsonify({"error": "candidate_name and candidate_email are required"}), 400

    # Duplicate resume / candidate detection for this job
    file_hash = extraction.get("file_hash", "")
    dup_by_email = candidates_collection.find_one({
        "company_id": company["company_id"],
        "job_id": job_id,
        "candidate_email": candidate_email,
    })
    dup_by_hash = resumes_collection.find_one({
        "org_id": company["company_id"],
        "job_id": job_id,
        "file_hash": file_hash,
    }) if file_hash else None

    if (dup_by_email or dup_by_hash) and request.form.get("allow_duplicate") != "true":
        return jsonify({
            "error": "Duplicate application detected for this job (matching email or resume file).",
            "duplicate": True,
            "existing_candidate_id": str((dup_by_email or dup_by_hash).get("candidate_id") or (dup_by_email or {}).get("_id", "")),
        }), 409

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

    user = get_current_user()
    candidate_doc = {
        "company_id": company["company_id"],
        "job_id": job_id,
        "candidate_name": candidate_name,
        "candidate_email": candidate_email,
        "match_score": screening_result.get("match_score"),
        "matched_skills": screening_result.get("matched_skills", []),
        "preferred_skills_matched": screening_result.get("preferred_skills_matched", []),
        "missing_skills": screening_result.get("missing_skills", []),
        "evidence_quotes": screening_result.get("evidence_quotes", []),
        "reasoning": screening_result.get("reasoning", ""),
        "experience_match": screening_result.get("experience_match", ""),
        "recommendation": screening_result.get("recommendation"),
        "status": "screened",
        "interview_questions": interview_questions,
        "email_sent": False,
        "resume_text": resume_text,
        "handled_by_id": user["user_id"],
        "handled_by_name": user["full_name"] or user["email"] or company["company_name"],
        "handled_by_role": user["role"],
        "last_worked_at": datetime.now(timezone.utc),
        "created_at": datetime.now(timezone.utc),
    }

    insert_result = candidates_collection.insert_one(candidate_doc)

    if file_hash:
        resumes_collection.insert_one({
            "org_id": company["company_id"],
            "job_id": job_id,
            "candidate_id": str(insert_result.inserted_id),
            "file_name": request.files["file"].filename,
            "file_hash": file_hash,
            "file_size": extraction.get("file_size", 0),
            "extracted_text": resume_text,
            "uploaded_at": datetime.now(timezone.utc),
        })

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
@require_roles("hr_admin", "recruiter", "hiring_manager")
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


@candidates_bp.route("/candidates/me", methods=["GET"])
@jwt_required()
def get_candidate_me():
    """Returns the authenticated candidate's profile, job details, and interview status."""
    cand_id = get_jwt_identity()
    claims = get_jwt()

    cand = None
    if cand_id:
        try:
            cand = candidates_collection.find_one({"_id": ObjectId(cand_id)})
        except Exception:
            pass
        if not cand:
            cand = candidates_collection.find_one({"_id": cand_id})

    if not cand:
        cand_email = claims.get("candidate_email")
        if cand_email:
            cand = candidates_collection.find_one({"candidate_email": cand_email})

    if not cand:
        return jsonify({"error": "Candidate not found"}), 404

    # Fetch job info
    job = None
    job_id = cand.get("job_id")
    if job_id:
        try:
            job = jobs_collection.find_one({"_id": ObjectId(job_id)})
        except Exception:
            pass
        if not job:
            job = jobs_collection.find_one({"_id": job_id})

    # Fetch company info
    company = None
    company_id = cand.get("company_id")
    if company_id:
        try:
            company = companies_collection.find_one({"_id": ObjectId(company_id)})
        except Exception:
            pass
        if not company:
            company = companies_collection.find_one({"_id": company_id})

    cand_status = (cand.get("status") or "").lower()
    is_eligible = cand_status in ["interview_ready", "shortlisted"]

    sc = serialize_candidate(cand)
    sc.pop("password", None)
    sc["interview_eligible"] = is_eligible
    sc["job_info"] = {
        "job_title": job.get("job_title", "Senior Full-Stack Engineer") if job else "Senior Full-Stack Engineer",
        "company_name": company.get("company_name", "TalentNode Demo Corp") if company else (job.get("company_name", "TalentNode Demo Corp") if job else "TalentNode Demo Corp"),
        "experience_required": job.get("experience_required", "4+ years") if job else "4+ years",
        "seniority": job.get("seniority", "Senior") if job else "Senior",
        "location": job.get("location", "Remote / Hybrid") if job else "Remote / Hybrid",
    }
    sc["interview_url"] = f"{get_public_backend_url()}/interview/{str(cand['_id'])}" if is_eligible else None
    return jsonify(sc), 200


@candidates_bp.route("/candidates/open-jobs", methods=["GET"])
@jwt_required()
def get_open_jobs_for_candidate():
    """Lists active job openings so self-registered candidates can pick a role to apply to."""
    jobs = list(jobs_collection.find({"status": "active"}).sort("created_at", -1))
    result = []
    for j in jobs:
        result.append({
            "_id": str(j["_id"]),
            "job_title": j.get("job_title", "Engineering Role"),
            "company_id": str(j.get("company_id", "")),
            "company_name": j.get("company_name", "TalentNode Demo Corp"),
            "seniority": j.get("seniority", ""),
            "experience_required": j.get("experience_required", ""),
            "location": j.get("location", "Remote / Hybrid"),
            "required_skills": j.get("required_skills", []),
        })
    return jsonify({"jobs": result}), 200


@candidates_bp.route("/candidates/me/resume", methods=["POST"])
@jwt_required()
def upload_candidate_me_resume():
    """Allows an authenticated candidate to upload their resume against an open job,
    runs Agent 2 (screening) and Agent 3 (question generation), and updates their profile."""
    cand_id = get_jwt_identity()
    claims = get_jwt()

    cand = None
    if cand_id and ObjectId.is_valid(cand_id):
        cand = candidates_collection.find_one({"_id": ObjectId(cand_id)})
    if not cand and claims.get("candidate_email"):
        cand = candidates_collection.find_one({"candidate_email": claims.get("candidate_email")})
    if not cand:
        return jsonify({"error": "Candidate not found"}), 404

    if "file" not in request.files:
        return jsonify({"error": "Please select a resume file (PDF, DOCX, or TXT)"}), 400

    extraction = extract_text_from_file(request.files["file"])
    if not extraction["success"]:
        return jsonify({"error": extraction["message"]}), 400
    resume_text = extraction["text"]

    job_id = (request.form.get("job_id") or cand.get("job_id") or "65f000000000000000000001").strip()
    job = None
    if ObjectId.is_valid(job_id):
        job = jobs_collection.find_one({"_id": ObjectId(job_id)})
    if not job:
        job = jobs_collection.find_one({"status": "active"})
    if not job:
        return jsonify({"error": "Selected job opening not found"}), 404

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
    try:
        interview_questions = generate_interview_questions(
            job_title=job.get("job_title", ""),
            matched_skills=screening_result.get("matched_skills", []),
            missing_skills=screening_result.get("missing_skills", []),
            reasoning=screening_result.get("reasoning", ""),
        )
    except Exception as e:
        return jsonify({"error": f"Interview question generation failed: {e}"}), 500

    match_score = screening_result.get("match_score") or 0
    # Enforce Human-in-the-Loop: self-registered candidates always enter HR review ("screened"),
    # never auto-rejected or auto-advanced without recruiter approval.
    new_status = "screened"

    update_fields = {
        "job_id": str(job["_id"]),
        "company_id": str(job.get("company_id", cand.get("company_id", ""))),
        "resume_text": resume_text,
        "match_score": match_score,
        "matched_skills": screening_result.get("matched_skills", []),
        "missing_skills": screening_result.get("missing_skills", []),
        "preferred_skills_matched": screening_result.get("preferred_skills_matched", []),
        "evidence_quotes": screening_result.get("evidence_quotes", []),
        "reasoning": screening_result.get("reasoning", ""),
        "experience_match": screening_result.get("experience_match", ""),
        "recommendation": screening_result.get("recommendation"),
        "interview_questions": interview_questions,
        "status": new_status,
        "updated_at": datetime.now(timezone.utc),
    }

    candidates_collection.update_one({"_id": cand["_id"]}, {"$set": update_fields})
    updated_cand = candidates_collection.find_one({"_id": cand["_id"]})

    is_eligible = new_status in ["interview_ready", "shortlisted"]
    sc = serialize_candidate(updated_cand)
    sc.pop("password", None)
    sc["interview_eligible"] = is_eligible
    sc["job_info"] = {
        "job_title": job.get("job_title", "Senior Full-Stack Engineer"),
        "company_name": job.get("company_name", "TalentNode Demo Corp"),
        "experience_required": job.get("experience_required", "4+ years"),
        "seniority": job.get("seniority", "Senior"),
        "location": job.get("location", "Remote / Hybrid"),
    }
    sc["interview_url"] = f"{get_public_backend_url()}/interview/{str(updated_cand['_id'])}" if is_eligible else None
    return jsonify(sc), 200


@candidates_bp.route("/candidates/<candidate_id>", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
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


@candidates_bp.route("/candidates", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_all_candidates():
    """Lists all candidates across all jobs for this company, enriched
    with job_title for cross-job pipeline and candidates views."""
    company = get_current_company()

    candidates = list(candidates_collection.find({
        "company_id": company["company_id"]
    }).sort("created_at", -1))

    # Fetch jobs map
    job_ids = []
    for c in candidates:
        jid = c.get("job_id")
        if jid and ObjectId.is_valid(jid):
            job_ids.append(ObjectId(jid))

    jobs = list(jobs_collection.find({"_id": {"$in": job_ids}, "company_id": company["company_id"]})) if job_ids else []
    job_map = {str(j["_id"]): j.get("job_title", "") for j in jobs}

    enriched = []
    for c in candidates:
        sc = serialize_candidate(c)
        sc["job_title"] = job_map.get(sc.get("job_id"), "General Opening")
        enriched.append(sc)

    return jsonify({"candidates": enriched, "total": len(enriched)}), 200


@candidates_bp.route("/candidates/<candidate_id>/status", methods=["PATCH"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def update_candidate_status(candidate_id):
    """Updates candidate pipeline status (e.g. screened, interview_ready,
    evaluated, advanced, rejected) and logs the event to the pipeline audit log."""
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    new_status = body.get("status")
    next_step = body.get("next_step")

    if not new_status:
        return jsonify({"error": "status is required"}), 400

    try:
        candidate = candidates_collection.find_one({
            "_id": ObjectId(candidate_id),
            "company_id": company["company_id"],
        })
    except Exception:
        return jsonify({"error": "Invalid candidate ID"}), 400

    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    user = get_current_user()
    update_fields = {
        "status": new_status,
        "handled_by_id": user["user_id"],
        "handled_by_name": user["full_name"] or user["email"] or company["company_name"],
        "handled_by_role": user["role"],
        "last_worked_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    if next_step is not None:
        update_fields["next_step"] = next_step

    candidates_collection.update_one(
        {"_id": ObjectId(candidate_id)},
        {"$set": update_fields}
    )

    try:
        from routes.pipeline import _log_pipeline_event
        _log_pipeline_event(
            company_id=company["company_id"],
            job_id=candidate.get("job_id", ""),
            candidate_id=candidate_id,
            agent="pipeline_manager",
            status="completed",
            details=f"Status manually moved to '{new_status}' (Next Step: {next_step or 'N/A'})"
        )
    except Exception:
        pass

    candidate.update(update_fields)
    return jsonify({
        "message": "Candidate status updated successfully",
        "candidate": serialize_candidate(candidate)
    }), 200


_bulk_executor = ThreadPoolExecutor(max_workers=2)


def _process_extracted_resume(company: dict, job_id: str, job: dict, filename: str, extraction: dict) -> dict:
    """Screens one extracted resume and persists candidate + resume hash."""
    if not extraction["success"]:
        return {"file_name": filename, "status": "failed", "error": extraction["message"]}

    file_hash = extraction.get("file_hash", "")
    if file_hash and resumes_collection.find_one({"org_id": company["company_id"], "job_id": job_id, "file_hash": file_hash}):
        return {"file_name": filename, "status": "duplicate_skipped"}

    base_name = (filename.rsplit(".", 1)[0] if "." in filename else filename).replace("_", " ").replace("-", " ").strip()
    cand_name = base_name.title() or "Candidate"
    cand_email = f"{re.sub(r'[^a-z0-9]+', '.', base_name.lower()).strip('.')}@candidate.local"

    try:
        screening_result = screen_resume(
            required_skills=job.get("required_skills", []),
            resume_text=extraction["text"],
            min_experience_years=_parse_min_years(job.get("experience_required")),
        )
        interview_questions = generate_interview_questions(
            job_title=job.get("job_title", ""),
            matched_skills=screening_result.get("matched_skills", []),
            missing_skills=screening_result.get("missing_skills", []),
            reasoning=screening_result.get("reasoning", ""),
        )
    except Exception as e:
        return {"file_name": filename, "status": "failed", "error": str(e)}

    cand_doc = {
        "company_id": company["company_id"],
        "job_id": job_id,
        "candidate_name": cand_name,
        "candidate_email": cand_email,
        "match_score": screening_result.get("match_score"),
        "matched_skills": screening_result.get("matched_skills", []),
        "preferred_skills_matched": screening_result.get("preferred_skills_matched", []),
        "missing_skills": screening_result.get("missing_skills", []),
        "evidence_quotes": screening_result.get("evidence_quotes", []),
        "reasoning": screening_result.get("reasoning", ""),
        "experience_match": screening_result.get("experience_match", ""),
        "recommendation": screening_result.get("recommendation"),
        "status": "screened",
        "interview_questions": interview_questions,
        "email_sent": False,
        "resume_text": extraction["text"],
        "handled_by_id": company.get("user_id", company["company_id"]),
        "handled_by_name": company.get("company_name", "Recruiter"),
        "handled_by_role": company.get("role", "recruiter"),
        "created_at": datetime.now(timezone.utc),
    }
    ins = candidates_collection.insert_one(cand_doc)
    resumes_collection.insert_one({
        "org_id": company["company_id"],
        "job_id": job_id,
        "candidate_id": str(ins.inserted_id),
        "file_name": filename,
        "file_hash": file_hash,
        "file_size": extraction.get("file_size", 0),
        "extracted_text": extraction["text"],
        "uploaded_at": datetime.now(timezone.utc),
    })
    jobs_collection.update_one({"_id": ObjectId(job_id)}, {"$inc": {"candidates_count": 1}})
    return {
        "file_name": filename,
        "status": "screened",
        "candidate_id": str(ins.inserted_id),
        "match_score": cand_doc["match_score"],
    }


def _run_bulk_batch(batch_id: ObjectId, company: dict, job_id: str, job: dict, extracted_items: list) -> None:
    results = []
    for filename, extraction in extracted_items:
        results.append(_process_extracted_resume(company, job_id, job, filename, extraction))
        db["bulk_batches"].update_one(
            {"_id": batch_id},
            {"$set": {"results": results, "processed": len(results), "updated_at": datetime.now(timezone.utc)}},
        )
    db["bulk_batches"].update_one(
        {"_id": batch_id},
        {"$set": {"status": "completed", "results": results, "processed": len(results), "updated_at": datetime.now(timezone.utc)}},
    )


@candidates_bp.route("/jobs/<job_id>/resumes/bulk", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def bulk_upload_resumes(job_id):
    """Uploads and screens multiple resume files for a job, using background execution
    for batches > 2 files (or ?async=true) to avoid HTTP request timeouts."""
    company = get_current_company()
    if not ObjectId.is_valid(job_id):
        return jsonify({"error": "Invalid job ID"}), 400

    job = jobs_collection.find_one({"_id": ObjectId(job_id), "company_id": company["company_id"]})
    if not job:
        return jsonify({"error": "Job not found"}), 404

    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        return jsonify({"error": "Provide one or more resume files under 'files'"}), 400

    extracted_items = [(getattr(f, "filename", "unknown"), extract_text_from_file(f)) for f in files]
    run_async = request.args.get("async", "").lower() == "true" or len(extracted_items) > 2

    if run_async:
        batch_doc = {
            "org_id": company["company_id"],
            "job_id": job_id,
            "status": "processing",
            "total": len(extracted_items),
            "processed": 0,
            "results": [],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        ins = db["bulk_batches"].insert_one(batch_doc)
        _bulk_executor.submit(_run_bulk_batch, ins.inserted_id, company, job_id, job, extracted_items)
        return jsonify({
            "batch_id": str(ins.inserted_id),
            "status": "processing",
            "total": len(extracted_items),
        }), 202

    results = [_process_extracted_resume(company, job_id, job, fn, ex) for fn, ex in extracted_items]
    return jsonify({"results": results, "processed": len(results), "status": "completed"}), 200


@candidates_bp.route("/jobs/<job_id>/resumes/bulk/<batch_id>", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_bulk_batch_status(job_id, batch_id):
    company = get_current_company()
    if not ObjectId.is_valid(batch_id):
        return jsonify({"error": "Invalid batch ID"}), 400
    batch = db["bulk_batches"].find_one({"_id": ObjectId(batch_id), "org_id": company["company_id"], "job_id": job_id})
    if not batch:
        return jsonify({"error": "Batch not found"}), 404
    return jsonify({
        "batch_id": str(batch["_id"]),
        "status": batch.get("status", "processing"),
        "total": batch.get("total", 0),
        "processed": batch.get("processed", 0),
        "results": batch.get("results", []),
    }), 200


@candidates_bp.route("/candidates/<candidate_id>/notes", methods=["PATCH"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def update_candidate_notes(candidate_id):
    """Updates HR notes and tags on a candidate profile."""
    company = get_current_company()
    if not ObjectId.is_valid(candidate_id):
        return jsonify({"error": "Invalid candidate ID"}), 400

    body = request.get_json(silent=True) or {}
    updates = {"updated_at": datetime.now(timezone.utc)}
    if "notes" in body:
        updates["notes"] = body["notes"]
    if "tags" in body and isinstance(body["tags"], list):
        updates["tags"] = [str(t).strip() for t in body["tags"] if str(t).strip()]

    res = candidates_collection.update_one(
        {"_id": ObjectId(candidate_id), "company_id": company["company_id"]},
        {"$set": updates},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Candidate not found"}), 404

    updated = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    return jsonify({"candidate": serialize_candidate(updated)}), 200


@candidates_bp.route("/candidates/<candidate_id>/decision", methods=["PATCH"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def human_override_decision(candidate_id):
    """Records an explicit human hiring/advancement/rejection decision (overriding AI)."""
    company = get_current_company()
    if not ObjectId.is_valid(candidate_id):
        return jsonify({"error": "Invalid candidate ID"}), 400

    body = request.get_json(silent=True) or {}
    decision = (body.get("decision") or "").strip().lower()
    reason = (body.get("reason") or "").strip()

    decision_to_status = {
        "hire": "advanced",
        "advance": "advanced",
        "interview": "interview_ready",
        "hold": "screened",
        "reject": "rejected",
    }
    if decision not in decision_to_status:
        return jsonify({"error": "decision must be one of: hire, advance, interview, hold, reject"}), 400

    new_status = decision_to_status[decision]
    human_decision = {
        "decision": decision,
        "reason": reason,
        "decided_by": company.get("user_id", company["company_id"]),
        "decided_role": company.get("role", "hr_admin"),
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }

    res = candidates_collection.update_one(
        {"_id": ObjectId(candidate_id), "company_id": company["company_id"]},
        {"$set": {"status": new_status, "human_decision": human_decision, "updated_at": datetime.now(timezone.utc)}},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Candidate not found"}), 404

    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="candidate.human_decision",
        resource_type="candidate",
        resource_id=candidate_id,
        details=human_decision,
    )
    updated = candidates_collection.find_one({"_id": ObjectId(candidate_id)})
    return jsonify({"candidate": serialize_candidate(updated)}), 200


@candidates_bp.route("/candidates/bulk-action", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def bulk_candidate_action():
    """Updates status for multiple candidates at once in the Kanban pipeline."""
    company = get_current_company()
    body = request.get_json(silent=True) or {}
    candidate_ids = body.get("candidate_ids") or []
    new_status = (body.get("status") or "").strip()

    if not candidate_ids or not new_status:
        return jsonify({"error": "candidate_ids and status are required"}), 400

    obj_ids = [ObjectId(cid) for cid in candidate_ids if ObjectId.is_valid(cid)]
    res = candidates_collection.update_many(
        {"_id": {"$in": obj_ids}, "company_id": company["company_id"]},
        {"$set": {"status": new_status, "updated_at": datetime.now(timezone.utc)}},
    )
    log_audit_event(
        org_id=company["company_id"],
        actor_id=company.get("user_id", company["company_id"]),
        actor_role=company.get("role", "hr_admin"),
        action="candidate.bulk_status_update",
        resource_type="candidate",
        details={"count": res.modified_count, "status": new_status},
    )
    return jsonify({"updated_count": res.modified_count, "status": new_status}), 200