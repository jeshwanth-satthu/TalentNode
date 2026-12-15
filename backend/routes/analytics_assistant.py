"""
analytics_assistant.py
----------------------
Recruitment Analytics, Bottleneck Analysis, Global Search, and the
DB-grounded AI Recruitment Assistant for HR.
"""

import re
from collections import Counter

from bson import ObjectId
from flask import Blueprint, jsonify, request

from agents.question_generator import generate_interview_questions
from utils.auth_helper import get_current_company, require_roles
from utils.db import candidates_collection, interviews_collection, jobs_collection
from utils.llm_factory import get_llm

analytics_bp = Blueprint("analytics", __name__)


def _ser_basic(doc: dict, job_map: dict) -> dict:
    return {
        "_id": str(doc["_id"]),
        "candidate_name": doc.get("candidate_name", ""),
        "candidate_email": doc.get("candidate_email", ""),
        "job_id": doc.get("job_id", ""),
        "job_title": job_map.get(doc.get("job_id", ""), "General Opening"),
        "match_score": doc.get("match_score"),
        "matched_skills": doc.get("matched_skills", []),
        "missing_skills": doc.get("missing_skills", []),
        "status": doc.get("status", "screened"),
        "recommendation": doc.get("recommendation", ""),
    }


@analytics_bp.route("/analytics/overview", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def analytics_overview():
    company = get_current_company()
    org_id = company["company_id"]

    jobs = list(jobs_collection.find({"company_id": org_id}))
    cands = list(candidates_collection.find({"company_id": org_id}))

    total_apps = len(cands)
    stage_counts = Counter((c.get("status") or "screened").lower() for c in cands)
    shortlisted = stage_counts.get("interview_ready", 0) + stage_counts.get("shortlisted", 0)
    evaluated = stage_counts.get("ai_evaluated", 0) + stage_counts.get("evaluated", 0)
    advanced = stage_counts.get("advanced", 0)
    rejected = stage_counts.get("rejected", 0)

    scored = [c.get("match_score") for c in cands if isinstance(c.get("match_score"), (int, float))]
    avg_match = round(sum(scored) / len(scored), 1) if scored else 0.0
    interview_conversion = round(((shortlisted + evaluated + advanced) / total_apps) * 100, 1) if total_apps else 0.0

    # Compute real average time-to-hire (days) from advanced candidates
    hire_durations = []
    for c in cands:
        if (c.get("status") or "").lower() == "advanced" and c.get("created_at"):
            end_dt = c.get("last_worked_at") or c.get("updated_at")
            if end_dt and hasattr(end_dt, "timestamp") and hasattr(c["created_at"], "timestamp"):
                days = max(0.1, (end_dt.timestamp() - c["created_at"].timestamp()) / 86400.0)
                hire_durations.append(days)
    avg_time_to_hire = round(sum(hire_durations) / len(hire_durations), 1) if hire_durations else 0.0

    # Job-wise breakdown
    job_stats = []
    for j in jobs:
        jid = str(j["_id"])
        jcands = [c for c in cands if c.get("job_id") == jid]
        jscores = [c.get("match_score") for c in jcands if isinstance(c.get("match_score"), (int, float))]
        job_stats.append({
            "job_id": jid,
            "job_title": j.get("job_title", ""),
            "status": j.get("status", "active"),
            "applicants": len(jcands),
            "avg_match_score": round(sum(jscores) / len(jscores), 1) if jscores else 0,
            "interview_ready": sum(1 for c in jcands if (c.get("status") or "").lower() in {"interview_ready", "shortlisted"}),
            "advanced": sum(1 for c in jcands if (c.get("status") or "").lower() == "advanced"),
        })

    funnel = [
        {"stage": "Total Applications", "count": total_apps},
        {"stage": "Screened", "count": total_apps - rejected},
        {"stage": "Interview Ready", "count": shortlisted + evaluated + advanced},
        {"stage": "Evaluated", "count": evaluated + advanced},
        {"stage": "Advanced / Offer", "count": advanced},
    ]

    return jsonify({
        "summary": {
            "total_jobs": len(jobs),
            "active_jobs": sum(1 for j in jobs if j.get("status") == "active"),
            "total_applications": total_apps,
            "shortlisted_candidates": shortlisted,
            "evaluated_candidates": evaluated,
            "advanced_candidates": advanced,
            "rejected_candidates": rejected,
            "avg_match_score": avg_match,
            "interview_conversion_rate": interview_conversion,
            "avg_time_to_hire_days": avg_time_to_hire,
            "scheduled_interviews": interviews_collection.count_documents({"org_id": org_id}),
        },
        "stage_counts": dict(stage_counts),
        "funnel": funnel,
        "job_stats": job_stats,
    }), 200


@analytics_bp.route("/analytics/bottlenecks", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def analytics_bottlenecks():
    company = get_current_company()
    cands = list(candidates_collection.find({"company_id": company["company_id"]}))
    counts = Counter((c.get("status") or "screened").lower() for c in cands)
    bottlenecks = []
    if counts.get("screened", 0) > 0:
        bottlenecks.append({
            "stage": "Screened (Awaiting HR Review)",
            "count": counts["screened"],
            "severity": "medium",
            "recommendation": "Review screened candidates and approve qualified profiles for voice interviews.",
        })
    if counts.get("interview_ready", 0) > 2:
        bottlenecks.append({
            "stage": "Interview Ready (Pending Completion)",
            "count": counts["interview_ready"],
            "severity": "high",
            "recommendation": "Send automated interview reminders to pending candidates.",
        })
    if counts.get("ai_evaluated", 0) + counts.get("evaluated", 0) > 0:
        bottlenecks.append({
            "stage": "Evaluated (Awaiting Final Human Decision)",
            "count": counts.get("ai_evaluated", 0) + counts.get("evaluated", 0),
            "severity": "medium",
            "recommendation": "Assign hiring managers to review AI evaluation rubrics and record final decisions.",
        })
    return jsonify({"bottlenecks": bottlenecks}), 200


@analytics_bp.route("/search", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def global_search():
    company = get_current_company()
    org_id = company["company_id"]
    q = (request.args.get("q") or "").strip().lower()
    if not q:
        return jsonify({"jobs": [], "candidates": []}), 200

    jobs = list(jobs_collection.find({"company_id": org_id}))
    cands = list(candidates_collection.find({"company_id": org_id}))
    job_map = {str(j["_id"]): j.get("job_title", "") for j in jobs}

    matched_jobs = [
        {
            "_id": str(j["_id"]),
            "job_title": j.get("job_title", ""),
            "status": j.get("status", "active"),
            "location": j.get("location", ""),
        }
        for j in jobs
        if q in (j.get("job_title") or "").lower()
        or any(q in s.lower() for s in (j.get("required_skills") or []))
    ][:8]

    matched_cands = [
        _ser_basic(c, job_map)
        for c in cands
        if q in (c.get("candidate_name") or "").lower()
        or q in (c.get("candidate_email") or "").lower()
        or any(q in s.lower() for s in (c.get("matched_skills") or []))
    ][:10]

    return jsonify({"jobs": matched_jobs, "candidates": matched_cands}), 200


@analytics_bp.route("/assistant/query", methods=["POST"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def hr_assistant_query():
    """
    Conversational HR Assistant grounded strictly in authorized organization data.
    Never invents candidate records.
    """
    company = get_current_company()
    org_id = company["company_id"]
    body = request.get_json(silent=True) or {}
    query = (body.get("query") or "").strip()
    if not query:
        return jsonify({"error": "query is required"}), 400

    q_lower = query.lower()
    jobs = list(jobs_collection.find({"company_id": org_id}))
    cands = list(candidates_collection.find({"company_id": org_id}))
    job_map = {str(j["_id"]): j.get("job_title", "") for j in jobs}

    # 1. Interview question generation intent
    if "question" in q_lower and ("generate" in q_lower or "interview" in q_lower):
        role_hint = query
        try:
            qs = generate_interview_questions(
                job_title=role_hint,
                matched_skills=["Backend Architecture", "APIs", "Databases"],
                missing_skills=[],
                reasoning=f"Requested by HR assistant query: {query}",
            )
            return jsonify({
                "answer": "Here are tailored interview questions generated for your request:",
                "questions": qs,
                "candidates": [],
                "source": "interview_question_agent",
            }), 200
        except Exception as e:
            return jsonify({
                "answer": f"Could not generate questions right now ({e}).",
                "candidates": [],
                "source": "error",
            }), 200

    # 2. Statistics / summary intent
    if any(w in q_lower for w in ["stat", "metric", "count", "how many", "summary", "summarize"]):
        total = len(cands)
        shortlisted = sum(1 for c in cands if (c.get("status") or "").lower() in {"interview_ready", "shortlisted"})
        advanced = sum(1 for c in cands if (c.get("status") or "").lower() == "advanced")
        rejected = sum(1 for c in cands if (c.get("status") or "").lower() == "rejected")
        scored = [c.get("match_score") for c in cands if isinstance(c.get("match_score"), (int, float))]
        avg = round(sum(scored) / len(scored), 1) if scored else 0
        answer = (
            f"Organization Summary for {company['company_name']}: "
            f"{len(jobs)} job opening(s) and {total} total candidate application(s). "
            f"{shortlisted} are Interview Ready/Shortlisted, {advanced} Advanced, and {rejected} Rejected. "
            f"Average AI resume match score is {avg}%."
        )
        return jsonify({
            "answer": answer,
            "candidates": [_ser_basic(c, job_map) for c in sorted(cands, key=lambda x: x.get("match_score") or 0, reverse=True)[:5]],
            "source": "authorized_db",
        }), 200

    # 3. Compare shortlisted candidates intent
    if "compare" in q_lower:
        shortlisted = [
            c for c in cands
            if (c.get("status") or "").lower() in {"interview_ready", "shortlisted", "ai_evaluated", "advanced"}
        ]
        shortlisted.sort(key=lambda x: x.get("match_score") or 0, reverse=True)
        top_two = shortlisted[:2]
        if len(top_two) < 2:
            return jsonify({
                "answer": "Fewer than 2 shortlisted candidates exist in your organization to compare.",
                "candidates": [_ser_basic(c, job_map) for c in top_two],
                "source": "authorized_db",
            }), 200
        a, b = top_two[0], top_two[1]
        answer = (
            f"Comparison of top shortlisted candidates:\n"
            f"• {a.get('candidate_name')} ({a.get('match_score')}% match) — Matched: {', '.join(a.get('matched_skills', []))}. "
            f"Missing: {', '.join(a.get('missing_skills', [])) or 'None'}.\n"
            f"• {b.get('candidate_name')} ({b.get('match_score')}% match) — Matched: {', '.join(b.get('matched_skills', []))}. "
            f"Missing: {', '.join(b.get('missing_skills', [])) or 'None'}."
        )
        return jsonify({
            "answer": answer,
            "candidates": [_ser_basic(a, job_map), _ser_basic(b, job_map)],
            "source": "authorized_db",
        }), 200

    # 4. Skill / top-N candidate search grounded in authorized DB
    skill_tokens = [
        tok for tok in re.findall(r"[a-zA-Z0-9+#.]+", q_lower)
        if tok not in {"find", "the", "top", "five", "5", "show", "candidates", "with", "experience", "and", "or", "in", "for", "who", "know", "have", "all", "best"}
    ]
    matched_cands = []
    for c in cands:
        blob = " ".join([
            c.get("candidate_name", ""),
            c.get("recommendation", ""),
            " ".join(c.get("matched_skills", [])),
            c.get("resume_text", "")[:1500],
        ]).lower()
        if not skill_tokens or any(tok in blob for tok in skill_tokens):
            matched_cands.append(c)

    matched_cands.sort(key=lambda x: x.get("match_score") or 0, reverse=True)
    top_n = matched_cands[:5]

    if not top_n:
        return jsonify({
            "answer": f"No candidates in your organization matched '{query}'.",
            "candidates": [],
            "source": "authorized_db",
        }), 200

    names = ", ".join(f"{c.get('candidate_name')} ({c.get('match_score') or 0}%)" for c in top_n)
    fallback_answer = f"Found {len(matched_cands)} matching candidate(s) in your authorized database. Top results: {names}."

    # Synthesize a concise, DB-grounded response using configured LLM (fallback to deterministic text if offline)
    synthesized = fallback_answer
    try:
        import json as _json
        context_records = [_ser_basic(c, job_map) for c in top_n]
        llm = get_llm(temperature=0.2)
        resp = llm.invoke([
            ("system", "You are TalentNode's HR Assistant. Answer the user's question using ONLY the provided authorized candidate records. Never invent names, scores, or skills."),
            ("human", f"Question: {query}\n\nAuthorized Candidate Records:\n{_json.dumps(context_records, indent=2)}"),
        ])
        if getattr(resp, "content", "").strip():
            synthesized = resp.content.strip()
    except Exception:
        pass

    return jsonify({
        "answer": synthesized,
        "candidates": [_ser_basic(c, job_map) for c in top_n],
        "source": "authorized_db",
    }), 200

