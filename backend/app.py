"""
app.py -- the real Flask entry point for TalentNode's backend.

This replaces the earlier minimal app.py that only registered interview_bp
for testing Agent 6 in isolation. This version wires together everything
built so far:

    auth_bp       -- signup / verify-otp / login (routes/auth.py)
    jobs_bp       -- create/list/get jobs, runs Agent 1 (routes/jobs_routes.py)
    candidates_bp -- upload resume, runs Agents 2+3 (routes/candidates_routes.py)
    pipeline_bp   -- runs Agents 5+7 after an interview (routes/pipeline_routes.py)
    interview_bp  -- Agent 6's candidate-facing interview page (agents/ai_interviewer.py)

CORS is required here because your React frontend runs on a different port
(typically 5173 for Vite) than this Flask server (5000). Without CORS
enabled, the browser blocks every request from React to Flask with a
"blocked by CORS policy" error in the console -- this isn't optional for
local development the moment your frontend and backend are separate processes.

JWTManager is configured here, once, for the whole app. auth.py's
create_access_token() and auth_helper.py's get_jwt_identity()/get_jwt() both
depend on this being set up -- without it, every @jwt_required() route would
fail immediately since Flask wouldn't know how to verify tokens at all.

Run:
    python app.py
"""

import os
from datetime import timedelta
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from config import Config

from routes.auth import auth_bp
from routes.jobs import jobs_bp
from routes.candidate import candidates_bp
from routes.pipeline import pipeline_bp
from routes.org_admin import org_admin_bp
from routes.workflows import workflows_bp
from routes.interviews import interviews_bp
from routes.analytics_assistant import analytics_bp
from agents.ai_interviewer import interview_bp

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB upload limit

# --- CORS ---
raw_origins = [o.strip().rstrip("/") for o in (Config.FRONTEND_URL or "*").split(",") if o.strip()]
if not raw_origins or "*" in raw_origins:
    allowed_origins = "*"
else:
    allowed_origins = raw_origins + [r"https://.*\.vercel\.app"]
CORS(app, resources={r"/*": {"origins": allowed_origins}}, supports_credentials=False)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.errorhandler(PermissionError)
def handle_permission_error(err):
    return {"error": str(err)}, 403

# --- JWT ---
app.config["JWT_SECRET_KEY"] = Config.FLASK_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=30)
jwt = JWTManager(app)

# --- Blueprints ---
# auth_bp and interview_bp already define their own url_prefix / full paths
# internally (see their respective files). jobs_bp, candidates_bp, and
# pipeline_bp are registered under /api to keep the company-facing API
# surface grouped together and distinct from the public interview routes.
app.register_blueprint(auth_bp)
app.register_blueprint(jobs_bp, url_prefix="/api")
app.register_blueprint(candidates_bp, url_prefix="/api")
app.register_blueprint(pipeline_bp, url_prefix="/api")
app.register_blueprint(org_admin_bp, url_prefix="/api")
app.register_blueprint(workflows_bp, url_prefix="/api")
app.register_blueprint(interviews_bp, url_prefix="/api")
app.register_blueprint(analytics_bp, url_prefix="/api")
app.register_blueprint(interview_bp)


@app.route("/health", methods=["GET"])
def health_check():
    """Simple endpoint to confirm the server is up, independent of auth or
    the database -- useful as a first sanity check before testing anything
    that touches Mongo or Gemini."""
    return {"status": "ok", "service": "TalentNode backend"}, 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", debug=(Config.FLASK_ENV == "development"), port=port)