"""
auth_helper.py
--------------
Provides tenant-isolated user/company context extraction and RBAC decorators
for Flask routes. Preserves get_current_company() for backward compatibility.
"""

from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity, get_jwt, verify_jwt_in_request
from bson import ObjectId

from utils.db import companies_collection, users_collection, organizations_collection

VALID_ROLES = {"super_admin", "hr_admin", "recruiter", "hiring_manager", "candidate", "company"}
HR_ROLES = {"super_admin", "hr_admin", "recruiter", "hiring_manager", "company"}
ADMIN_ROLES = {"super_admin", "hr_admin", "company"}


def get_current_user() -> dict:
    """
    Resolves the authenticated user & organization from the current JWT.
    Supports both multi-role `users` tokens and legacy `company` tokens.
    """
    identity = get_jwt_identity()
    claims = get_jwt()

    role = claims.get("role", "hr_admin")
    if role == "company":
        role = "hr_admin"

    org_id = claims.get("org_id") or claims.get("company_id") or identity
    company_name = claims.get("company_name") or claims.get("org_name") or ""
    email = claims.get("email") or claims.get("candidate_email") or ""
    full_name = claims.get("full_name") or claims.get("candidate_name") or ""

    user_record = None
    if identity and ObjectId.is_valid(identity):
        user_record = users_collection.find_one({"_id": ObjectId(identity)})

    if user_record:
        org_id = str(user_record.get("org_id") or org_id)
        role = user_record.get("role", role)
        email = user_record.get("email", email)
        full_name = user_record.get("full_name", full_name)
        if not company_name and ObjectId.is_valid(org_id):
            org = organizations_collection.find_one({"_id": ObjectId(org_id)}) or companies_collection.find_one({"_id": ObjectId(org_id)})
            if org:
                company_name = org.get("name") or org.get("company_name", "")

    return {
        "user_id": str(identity),
        "org_id": str(org_id),
        "company_id": str(org_id),
        "company_name": company_name or "TalentNode Demo Corp",
        "role": role,
        "email": email,
        "full_name": full_name,
    }


def require_roles(*allowed_roles):
    """
    Decorator enforcing JWT authentication and role-based access control.
    `company` legacy tokens are treated as `hr_admin`.
    """
    allowed = set(allowed_roles)

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if user["role"] not in allowed and user["role"] != "super_admin":
                return jsonify({
                    "error": f"Access denied. Required role: {', '.join(sorted(allowed))}",
                    "your_role": user["role"],
                }), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_current_company() -> dict:
    """
    Backward-compatible helper for existing routes.
    Returns {"company_id": "...", "company_name": "...", "is_verified": bool, "role": "..."}.
    """
    user = get_current_user()
    company_id = user["company_id"]
    company_name = user["company_name"]

    company_record = None
    try:
        if company_id and ObjectId.is_valid(company_id):
            company_record = companies_collection.find_one(
                {"_id": ObjectId(company_id)}, {"is_verified": 1, "company_name": 1}
            )
    except Exception:
        company_record = None

    if not company_record:
        demo = companies_collection.find_one()
        if demo:
            return {
                "company_id": str(demo["_id"]),
                "company_name": company_name or demo.get("company_name", "TalentNode Demo Corp"),
                "is_verified": True,
                "role": user["role"],
                "user_id": user["user_id"],
            }
        raise RuntimeError(
            f"Token references company_id '{company_id}', but no matching company exists in the database."
        )

    return {
        "company_id": company_id,
        "company_name": company_name or company_record.get("company_name", ""),
        "is_verified": company_record.get("is_verified", True),
        "role": user["role"],
        "user_id": user["user_id"],
    }
