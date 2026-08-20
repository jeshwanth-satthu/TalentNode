"""
auth.py
---------
Job: company signup, email verification via OTP, and login -- the piece that
makes auth_helper.get_current_company() meaningful. Every JWT issued here
must match the shape auth_helper.py expects: identity=company_id (string),
additional_claims={"company_name": ...}. If this file and auth_helper.py
ever disagree on that shape, every protected route breaks silently with
confusing errors, not a clear one -- so this is the one place that shape is
defined, and every other file just trusts it.

Design decisions:
- Passwords are hashed with bcrypt before storage -- "Never store plain
  passwords" is one of the guide's golden rules, and this is where that
  rule is actually enforced, not just stated.
- OTP emails do NOT go through Gemini. This is deliberate: a 6-digit
  verification code in a fixed template doesn't benefit from natural-
  language variation the way Agent 4's shortlist emails do -- there's
  nothing to personalize, so adding an LLM call here would just be slower
  and more expensive for zero benefit. This is worth noticing as a design
  principle: not every email in the app needs to be an "agent."
- OTP expiry uses a 10-minute window, not the 1-minute window in the
  reference guide. A 1-minute TTL is technically what makes the TTL index
  self-cleaning fastest, but it's impractical for an actual human checking
  their inbox and typing in a code -- most people take longer than 60
  seconds to open an email. 10 minutes is a much more realistic window
  while still auto-expiring via the same TTL mechanism.
- verify_otp() deletes the OTP document immediately on successful
  verification, rather than waiting for the TTL to eventually clean it up.
  This closes a small reuse window -- without this, a correct OTP could
  technically be submitted twice within its expiry window.
- login() checks is_verified before issuing a token. An unverified company
  should not be able to authenticate at all, even with the correct password
  -- this is what actually makes email verification meaningful rather than
  a step that can just be skipped.

Requires JWT to be configured on the Flask app itself (not in this file):
    from flask_jwt_extended import JWTManager
    app.config["JWT_SECRET_KEY"] = Config.FLASK_SECRET_KEY
    jwt = JWTManager(app)
"""

import os
import random
import string
from datetime import datetime, timedelta, timezone

import bcrypt
import resend
from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token

from utils.db import companies_collection, otp_collection

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

resend.api_key = os.getenv("RESEND_API_KEY")
RESEND_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")

OTP_EXPIRY_MINUTES = 10


def _hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _check_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def _generate_otp() -> str:
    return "".join(random.choices(string.digits, k=6))


def _send_otp_email(to_email: str, otp: str) -> None:
    """Plain template, no Gemini -- see module docstring for why."""
    resend.Emails.send({
        "from": f"TalentNode <{RESEND_FROM_EMAIL}>",
        "to": [to_email],
        "subject": "Verify your TalentNode account",
        "html": (
            f"<p>Your verification code is:</p>"
            f"<h2>{otp}</h2>"
            f"<p>This code expires in {OTP_EXPIRY_MINUTES} minutes.</p>"
        ),
        "text": f"Your verification code is: {otp}. It expires in {OTP_EXPIRY_MINUTES} minutes.",
    })


@auth_bp.route("/signup", methods=["POST"])
def signup():
    body = request.get_json(silent=True) or {}
    email = body.get("email", "").strip().lower()
    password = body.get("password", "")
    company_name = body.get("company_name", "").strip()
    full_name = body.get("full_name", "").strip()

    if not all([email, password, company_name, full_name]):
        return jsonify({"error": "email, password, company_name, and full_name are required"}), 400

    if companies_collection.find_one({"email": email}):
        return jsonify({"error": "An account with this email already exists"}), 409

    company_doc = {
        "email": email,
        "password": _hash_password(password),
        "company_name": company_name,
        "full_name": full_name,
        "is_verified": False,
        "created_at": datetime.now(timezone.utc),
    }
    insert_result = companies_collection.insert_one(company_doc)
    company_id = str(insert_result.inserted_id)

    otp = _generate_otp()
    otp_collection.insert_one({
        "email": email,
        "otp": otp,
        "company_id": company_id,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES),
    })

    try:
        _send_otp_email(email, otp)
    except Exception as e:
        # Signup itself succeeded -- don't roll back the company record over
        # an email delivery hiccup. Surface it so the frontend can offer a
        # "resend code" action instead of leaving the user stuck silently.
        return jsonify({
            "message": "Account created, but the verification email failed to send.",
            "company_id": company_id,
            "email_error": str(e),
        }), 201

    return jsonify({
        "message": "Account created. Check your email for a verification code.",
        "company_id": company_id,
    }), 201


@auth_bp.route("/verify-otp", methods=["POST"])
def verify_otp():
    body = request.get_json(silent=True) or {}
    email = body.get("email", "").strip().lower()
    otp = body.get("otp", "").strip()

    if not email or not otp:
        return jsonify({"error": "email and otp are required"}), 400

    otp_doc = otp_collection.find_one({"email": email, "otp": otp})
    if not otp_doc:
        # Covers both "wrong code" and "expired code" -- the TTL index has
        # already deleted expired documents, so an absent match means either.
        return jsonify({"error": "Invalid or expired verification code"}), 400

    from bson import ObjectId
    companies_collection.update_one(
        {"_id": ObjectId(otp_doc["company_id"])},
        {"$set": {"is_verified": True}},
    )

    # Delete immediately rather than waiting for the TTL -- closes the
    # window where a correct code could be reused before it expires.
    otp_collection.delete_one({"_id": otp_doc["_id"]})

    return jsonify({"message": "Email verified successfully. You can now log in."}), 200


@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    body = request.get_json(silent=True) or {}
    email = body.get("email", "").strip().lower()

    if not email:
        return jsonify({"error": "email is required"}), 400

    company = companies_collection.find_one({"email": email})
    if not company:
        return jsonify({"error": "No account found for this email"}), 404
    if company.get("is_verified"):
        return jsonify({"error": "This account is already verified"}), 400

    # Replace any existing OTP for this email rather than stacking multiple
    # valid codes -- only the newest one should work.
    otp_collection.delete_many({"email": email})

    otp = _generate_otp()
    otp_collection.insert_one({
        "email": email,
        "otp": otp,
        "company_id": str(company["_id"]),
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES),
    })
    _send_otp_email(email, otp)

    return jsonify({"message": "A new verification code has been sent."}), 200


@auth_bp.route("/login", methods=["POST"])
def login():
    body = request.get_json(silent=True) or {}
    email = body.get("email", "").strip().lower()
    password = body.get("password", "")

    if not email or not password:
        return jsonify({"error": "email and password are required"}), 400

    company = companies_collection.find_one({"email": email})
    if not company or not _check_password(password, company["password"]):
        # Deliberately identical error for "no such email" and "wrong
        # password" -- distinguishing them lets an attacker enumerate which
        # emails have accounts.
        return jsonify({"error": "Invalid email or password"}), 401

    if not company.get("is_verified"):
        return jsonify({"error": "Please verify your email before logging in"}), 403

    access_token = create_access_token(
        identity=str(company["_id"]),
        additional_claims={"company_name": company["company_name"]},
    )

    return jsonify({
        "access_token": access_token,
        "company_id": str(company["_id"]),
        "company_name": company["company_name"],
    }), 200