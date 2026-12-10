# TalentNode

**AI-Powered Multi-Tenant Applicant Tracking System (ATS) & Autonomous Recruitment Platform**

TalentNode combines a stateful **LangGraph** multi-agent orchestration engine, a **Flask** REST API with organization-level RBAC, **MongoDB Atlas** persistence (with automatic in-memory `mongomock` fallback for local resilience), and a modern **React + Tailwind CSS** SaaS frontend.

---

## Key Features

### Multi-Agent LangGraph Orchestration (`backend/graph/`)
- **Compiled Stateful Workflows**: `screening_graph` and `evaluation_graph` built on `langgraph.graph.StateGraph` with `MemorySaver` checkpointing, conditional routing, retry handling, and per-node latency/status logging in `agent_executions`.
- **Human-in-the-Loop (HITL) Gates**: Explicit `interrupt()` checkpoints at **HR Review** and **Final Human Decision** so AI never autonomously finalizes hiring or rejection decisions.
- **Specialized Agents (`backend/agents/` & `backend/graph/nodes.py`)**:
  1. **Job Description Agent**: Parses unstructured JDs and generates or improves JDs with essential vs. preferred skills.
  2. **Resume Parsing Agent**: Extracts structured skills, education, experience, and projects from PDF, DOCX, and TXT files with consistency checks.
  3. **Candidate Matching Agent**: Computes explainable `0–100` match scores with matched/missing skills and evidence.
  4. **Candidate Screening Agent**: Evaluates qualification thresholds, flags incomplete data, and routes to HR Review.
  5. **Interview Question Agent**: Generates technical, behavioral, and gap-focused questions calibrated to role seniority.
  6. **Autonomous AI Voice Interviewer**: Conducts real-time browser TTS/STT voice interviews (`/interview/<candidate_id>`), with automatic 403 blocking for `rejected`/`closed` candidates.
  7. **Feedback Analysis & HR Decision Support Agents**: Evaluates interview transcripts, aggregates human interviewer rubrics, and produces evidence-based reports.
  8. **Communication & Scheduling Agents**: Schedules AI/human interviews, queues reminders, and drafts candidate emails requiring HR approval before sending.

### Core SaaS & ATS Capabilities
- **Multi-Tenant RBAC**: Supports `super_admin`, `hr_admin`, `recruiter`, `hiring_manager`, and `candidate` roles with JWT claims and `@require_roles` route enforcement.
- **Job & Resume Management**: Job CRUD (`POST`, `GET`, `PATCH`, `DELETE`), AI JD generation (`/api/jobs/ai-generate`), single & bulk resume uploads (`/api/jobs/<id>/resumes/bulk`), 10 MB + magic-byte validation, and SHA-256 duplicate resume detection.
- **Visual Kanban Pipeline**: Horizontal drag/move Kanban board with bulk actions, HR notes/tags, and human decision overrides.
- **Candidate Self-Service Portal (`/portal`)**: Dedicated candidate signup/login, resume upload with instant AI screening, application timeline, and status-gated voice interview launch.
- **Analytics, Search & AI Assistant**: Recruitment funnel & bottleneck analysis (`/analytics`), live global search, and a DB-grounded HR Recruitment Assistant (`/assistant`).
- **Governance & Auditability**: Immutable `audit_logs`, email draft authorization (`email_logs`), organization threshold settings (`/settings`), and a Super Admin Console (`/admin`).

---

## Tech Stack

- **Frontend**: React 19, Vite, Tailwind CSS v4, React Router v7, Lucide React, Motion
- **Backend**: Python 3.13, Flask, Flask-JWT-Extended, Flask-CORS, bcrypt, pypdf, python-docx, Resend
- **AI / Orchestration**: LangGraph, LangChain (`langchain-google-genai` / configurable `LLM_PROVIDER=gemini|openai`)
- **Database**: MongoDB Atlas via PyMongo (with `mongomock` fallback)
- **Containers**: Docker & Docker Compose

---

## Project Structure

```text
TalentNode/
├── backend/
│   ├── agents/                 # Specialized AI agent modules & Web Speech interviewer
│   ├── graph/                  # Centralized LangGraph state, nodes, checkpointer & workflows
│   ├── routes/                 # Modular Flask blueprints (auth, jobs, candidate, pipeline,
│   │                           # workflows, interviews, analytics_assistant, org_admin)
│   ├── tests/                  # Automated unit & integration tests (test_platform.py)
│   ├── utils/                  # DB singleton, RBAC auth_helper, audit, file_extractor, llm_factory
│   ├── app.py                  # Flask entry point with security headers & upload limits
│   ├── config.py               # Environment config loader
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/         # AppShell (with global search), ProtectedRoute, StatusPill, etc.
│   │   ├── context/            # AuthContext (multi-role session management)
│   │   ├── lib/                # API client (api.js)
│   │   └── pages/              # Dashboard, PipelineOverview, CandidatePortal, InterviewsPage,
│   │                           # AnalyticsPage, AssistantPage, SettingsPage, SuperAdminPage, etc.
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
└── README.md
```

---

## Getting Started

### Prerequisites
- Python 3.11+ (tested on Python 3.13)
- Node.js 20+
- MongoDB Atlas URI (or run locally with automatic `mongomock` fallback)

### 1. Backend Setup

```bash
cd backend
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and configure your keys (never commit `.env`):
- `LLM_PROVIDER` (`gemini` or `openai`)
- `GOOGLE_API_KEY` / `GEMINI_MODEL` (or `OPENAI_API_KEY` / `OPENAI_MODEL`)
- `MONGO_URI` and `MONGO_DB_NAME`
- `FLASK_SECRET_KEY`
- `RESEND_API_KEY` and `RESEND_FROM_EMAIL` (optional, for live email delivery)

Run the backend:
```bash
python app.py
```
Backend runs at `http://127.0.0.1:5000` (Health check: `GET /health`).

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.

### 3. Docker Compose (Optional)

```bash
docker compose up --build
```
- Backend: `http://localhost:5000`
- Frontend: `http://localhost:5173`

### 4. Production Deployment (Render + Vercel)

#### Backend on Render (`render.yaml`)
1. Go to [Render](https://render.com) → **New +** → **Web Service** (or **Blueprint** using `render.yaml`).
2. Connect `jeshwanth-satthu/TalentNode`:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
3. Set Environment Variables on Render:
   - `FLASK_ENV=production`
   - `FLASK_SECRET_KEY=<random-secret>`
   - `GOOGLE_API_KEY=<your-gemini-key>`
   - `MONGO_URI=<your-mongodb-atlas-uri>`
   - `FRONTEND_URL=https://<your-vercel-app>.vercel.app`
   - `PUBLIC_BACKEND_URL=https://<your-render-service>.onrender.com`

#### Frontend on Vercel (`frontend/vercel.json`)
1. Go to [Vercel](https://vercel.com) → **Add New Project** → import `jeshwanth-satthu/TalentNode`.
2. Set **Root Directory** to `frontend` (Framework Preset: **Vite**).
3. Add Environment Variable:
   - `VITE_API_URL=https://<your-render-service>.onrender.com`
4. Deploy! `frontend/vercel.json` handles SPA client-side routing automatically.

---

## Testing

### Backend Platform Tests
```bash
cd backend
python -m unittest tests/test_platform.py -v
```

### Frontend Build & Lint
```bash
cd frontend
npm run lint
npm run build
```

---

## Demo Accounts (Seeded Automatically in Development)

| Role | Email | Password | Landing Route |
| :--- | :--- | :--- | :--- |
| **HR Admin** | `demo@talentnode.com` | `Password123!` | `/dashboard` |
| **Hiring Manager** | `manager@talentnode.com` | `Manager123!` | `/dashboard` |
| **Super Admin** | `superadmin@talentnode.com` | `Admin123!` | `/dashboard` & `/admin` |
| **Candidate (Interview Ready)** | `arjun.sharma@example.com` | `Candidate123!` | `/portal` |
| **Candidate (Rejected / Blocked)** | `rahul.verma@example.com` | `Candidate123!` | `/portal` |
