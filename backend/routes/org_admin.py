"""
org_admin.py
------------
Organization settings, team user/RBAC management, notifications, audit logs,
and Super Administrator platform endpoints.
"""

from datetime import datetime, timezone

import bcrypt
from bson import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from utils.audit import log_audit_event
from utils.auth_helper import get_current_user, require_roles
from utils.db import (
    applications_collection,
    audit_logs_collection,
    candidates_collection,
    companies_collection,
    jobs_collection,
    notifications_collection,
    organizations_collection,
    users_collection,
)

org_admin_bp = Blueprint("org_admin", __name__)


def _serialize_doc(doc: dict) -> dict:
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    for k, v in list(out.items()):
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
    out.pop("password", None)
    out.pop("password_hash", None)
    return out


# ---------------------------------------------------------------------------
# Organization Settings
# ---------------------------------------------------------------------------

@org_admin_bp.route("/org/settings", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_org_settings():
    user = get_current_user()
    org_id = user["org_id"]

    org = None
    if ObjectId.is_valid(org_id):
        org = organizations_collection.find_one({"_id": ObjectId(org_id)})
    if not org:
        org = organizations_collection.find_one({"company_id": org_id})
    if not org:
        # Auto-initialize org document from companies_collection
        comp = companies_collection.find_one({"_id": ObjectId(org_id)}) if ObjectId.is_valid(org_id) else None
        org = {
            "company_id": org_id,
            "name": comp.get("company_name", user["company_name"]) if comp else user["company_name"],
            "slug": f"org-{org_id[-6:]}",
            "plan": "enterprise",
            "settings": {
                "min_interview_score": 70,
                "auto_reject_below": 40,
                "require_hr_approval_for_emails": True,
                "workflow_stages": ["screened", "interview_ready", "ai_evaluated", "advanced", "rejected"],
            },
            "created_at": datetime.now(timezone.utc),
        }
        res = organizations_collection.insert_one(org)
        org["_id"] = res.inserted_id

    return jsonify({"organization": _serialize_doc(org)}), 200


@org_admin_bp.route("/org/settings", methods=["PATCH"])
@require_roles("hr_admin")
def update_org_settings():
    user = get_current_user()
    org_id = user["org_id"]
    body = request.get_json(silent=True) or {}

    org = organizations_collection.find_one({"_id": ObjectId(org_id)}) if ObjectId.is_valid(org_id) else None
    if not org:
        org = organizations_collection.find_one({"company_id": org_id})

    updates = {}
    if "name" in body and body["name"].strip():
        updates["name"] = body["name"].strip()
    if "settings" in body and isinstance(body["settings"], dict):
        current_settings = org.get("settings", {}) if org else {}
        current_settings.update(body["settings"])
        updates["settings"] = current_settings

    if org and updates:
        organizations_collection.update_one({"_id": org["_id"]}, {"$set": updates})
        if "name" in updates and ObjectId.is_valid(org_id):
            companies_collection.update_one({"_id": ObjectId(org_id)}, {"$set": {"company_name": updates["name"]}})

    log_audit_event(
        org_id=org_id,
        actor_id=user["user_id"],
        actor_role=user["role"],
        action="org.settings_updated",
        resource_type="organization",
        resource_id=org_id,
        details=updates,
    )

    updated = organizations_collection.find_one({"_id": org["_id"]}) if org else updates
    return jsonify({"organization": _serialize_doc(updated)}), 200


# ---------------------------------------------------------------------------
# Team Users & RBAC
# ---------------------------------------------------------------------------

@org_admin_bp.route("/users", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def list_org_users():
    user = get_current_user()
    org_id = user["org_id"]
    users = list(users_collection.find({"org_id": org_id}).sort("created_at", -1))
    return jsonify({"users": [_serialize_doc(u) for u in users]}), 200


@org_admin_bp.route("/team/activity", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_team_activity():
    """Returns job ownership (added by HR) and recruiter workload across the organization."""
    user = get_current_user()
    org_id = user["org_id"]

    users = list(users_collection.find({"org_id": org_id}).sort("created_at", -1))
    jobs = list(jobs_collection.find({"company_id": org_id}).sort("created_at", -1))
    cands = list(candidates_collection.find({"company_id": org_id}))

    team_stats = []
    for u in users:
        uid = str(u["_id"])
        u_name = u.get("full_name", u.get("email", "Member"))
        jobs_added = [
            {"_id": str(j["_id"]), "job_title": j.get("job_title", ""), "status": j.get("status", "active")}
            for j in jobs
            if j.get("created_by_id") == uid
        ]
        jobs_assigned = [
            {"_id": str(j["_id"]), "job_title": j.get("job_title", ""), "status": j.get("status", "active")}
            for j in jobs
            if j.get("assigned_recruiter_id") == uid
        ]
        candidates_worked = sum(1 for c in cands if c.get("handled_by_id") == uid)
        team_stats.append({
            "user_id": uid,
            "full_name": u_name,
            "email": u.get("email", ""),
            "role": u.get("role", "recruiter"),
            "jobs_added_count": len(jobs_added),
            "jobs_added": jobs_added,
            "jobs_assigned_count": len(jobs_assigned),
            "jobs_assigned": jobs_assigned,
            "candidates_worked_count": candidates_worked,
        })

    jobs_summary = [
        {
            "_id": str(j["_id"]),
            "job_title": j.get("job_title", ""),
            "status": j.get("status", "active"),
            "created_by_name": j.get("created_by_name") or "Demo HR Admin",
            "created_by_role": j.get("created_by_role") or "hr_admin",
            "assigned_recruiter_id": j.get("assigned_recruiter_id", ""),
            "assigned_recruiter_name": j.get("assigned_recruiter_name") or "Unassigned",
            "candidates_count": j.get("candidates_count", 0),
        }
        for j in jobs
    ]

    return jsonify({"team": team_stats, "jobs": jobs_summary}), 200


@org_admin_bp.route("/users", methods=["POST"])
@require_roles("hr_admin")
def create_org_user():
    user = get_current_user()
    org_id = user["org_id"]
    body = request.get_json(silent=True) or {}

    email = (body.get("email") or "").strip().lower()
    full_name = (body.get("full_name") or "").strip()
    password = body.get("password") or "Welcome123!"
    role = (body.get("role") or "recruiter").strip().lower()

    if role not in {"hr_admin", "recruiter", "hiring_manager"}:
        return jsonify({"error": "Invalid role. Must be hr_admin, recruiter, or hiring_manager"}), 400
    if not email or not full_name:
        return jsonify({"error": "email and full_name are required"}), 400
    if users_collection.find_one({"email": email}):
        return jsonify({"error": "A user with this email already exists"}), 409

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    new_user = {
        "org_id": org_id,
        "email": email,
        "full_name": full_name,
        "role": role,
        "password_hash": pw_hash,
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
    }
    res = users_collection.insert_one(new_user)
    new_user["_id"] = res.inserted_id

    log_audit_event(
        org_id=org_id,
        actor_id=user["user_id"],
        actor_role=user["role"],
        action="user.created",
        resource_type="user",
        resource_id=str(res.inserted_id),
        details={"email": email, "role": role},
    )
    return jsonify({"user": _serialize_doc(new_user)}), 201


@org_admin_bp.route("/users/<target_user_id>/role", methods=["PATCH"])
@require_roles("hr_admin")
def update_org_user_role(target_user_id):
    user = get_current_user()
    org_id = user["org_id"]
    body = request.get_json(silent=True) or {}
    new_role = (body.get("role") or "").strip().lower()

    if new_role not in {"hr_admin", "recruiter", "hiring_manager"}:
        return jsonify({"error": "Invalid role"}), 400
    if not ObjectId.is_valid(target_user_id):
        return jsonify({"error": "Invalid user ID"}), 400

    res = users_collection.update_one(
        {"_id": ObjectId(target_user_id), "org_id": org_id},
        {"$set": {"role": new_role}},
    )
    if res.matched_count == 0:
        return jsonify({"error": "User not found in your organization"}), 404

    log_audit_event(
        org_id=org_id,
        actor_id=user["user_id"],
        actor_role=user["role"],
        action="user.role_updated",
        resource_type="user",
        resource_id=target_user_id,
        details={"new_role": new_role},
    )
    updated = users_collection.find_one({"_id": ObjectId(target_user_id)})
    return jsonify({"user": _serialize_doc(updated)}), 200


# ---------------------------------------------------------------------------
# Audit Logs & Notifications
# ---------------------------------------------------------------------------

@org_admin_bp.route("/audit-logs", methods=["GET"])
@require_roles("hr_admin", "recruiter", "hiring_manager")
def get_audit_logs():
    user = get_current_user()
    limit = min(int(request.args.get("limit", 50)), 200)
    query = {} if user["role"] == "super_admin" else {"org_id": user["org_id"]}
    logs = list(audit_logs_collection.find(query).sort("timestamp", -1).limit(limit))
    return jsonify({"logs": [_serialize_doc(l) for l in logs]}), 200


@org_admin_bp.route("/notifications", methods=["GET"])
@jwt_required()
def get_notifications():
    user = get_current_user()
    items = list(
        notifications_collection.find(
            {"$or": [{"user_id": user["user_id"]}, {"org_id": user["org_id"]}]}
        )
        .sort("created_at", -1)
        .limit(30)
    )
    return jsonify({"notifications": [_serialize_doc(n) for n in items]}), 200


@org_admin_bp.route("/notifications/<notif_id>/read", methods=["PATCH"])
@jwt_required()
def mark_notification_read(notif_id):
    user = get_current_user()
    if not ObjectId.is_valid(notif_id):
        return jsonify({"error": "Invalid notification ID"}), 400
    res = notifications_collection.update_one(
        {"_id": ObjectId(notif_id), "$or": [{"user_id": user["user_id"]}, {"org_id": user["org_id"]}]},
        {"$set": {"is_read": True}},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"status": "ok"}), 200


# ---------------------------------------------------------------------------
# Super Administrator Dashboard APIs
# ---------------------------------------------------------------------------

@org_admin_bp.route("/admin/organizations", methods=["GET"])
@require_roles("super_admin")
def admin_list_organizations():
    orgs = list(organizations_collection.find().sort("created_at", -1))
    if not orgs:
        comps = list(companies_collection.find().sort("created_at", -1))
        orgs = [
            {
                "_id": c["_id"],
                "name": c.get("company_name", "Organization"),
                "plan": "standard",
                "created_at": c.get("created_at"),
            }
            for c in comps
        ]

    enriched = []
    for org in orgs:
        oid = str(org.get("company_id") or org["_id"])
        doc = _serialize_doc(org)
        doc["jobs_count"] = jobs_collection.count_documents({"$or": [{"company_id": oid}, {"org_id": oid}]})
        doc["candidates_count"] = candidates_collection.count_documents({"$or": [{"company_id": oid}, {"org_id": oid}]})
        doc["users_count"] = users_collection.count_documents({"org_id": oid})
        enriched.append(doc)

    return jsonify({"organizations": enriched}), 200


@org_admin_bp.route("/admin/metrics", methods=["GET"])
@require_roles("super_admin")
def admin_platform_metrics():
    return jsonify({
        "total_organizations": max(organizations_collection.count_documents({}), companies_collection.count_documents({})),
        "total_users": users_collection.count_documents({}),
        "total_jobs": jobs_collection.count_documents({}),
        "total_candidates": candidates_collection.count_documents({}),
        "total_applications": applications_collection.count_documents({}),
        "total_audit_events": audit_logs_collection.count_documents({}),
    }), 200

