# TalentNode 🚀
### AI-Powered Multi-Agent Hiring Pipeline & Autonomous Interview Platform

TalentNode is a full-stack recruiting platform powered by a 7-agent AI orchestration pipeline (built with Google Gemini and LangGraph), paired with a modern React frontend and Flask REST API.

---

## 🌟 Key Features

1. **Agent 1: JD Parser** – Converts unstructured job descriptions into structured requirements, required skills, and seniority criteria.
2. **Agent 2: Resume Screener** – Performs semantic matching of resumes against required skills, outputting normalized match scores (0-100) and structured reasoning.
3. **Agent 3: Question Generator** – Generates tailored technical, behavioral, and gap-focused interview questions based on candidate profile.
4. **Agent 4: Email Sender** – Generates personalized shortlist and interview invitation emails via Resend.
5. **Agent 5: Answer Evaluator** – Objectively scores candidate speech transcripts or code answers against standardized evaluation rubrics.
6. **Agent 6: Autonomous AI Interviewer** – Conducts voice interviews using Web Speech API (TTS & STT) in real time.
7. **Agent 7: Scheduler & Decision Maker** – Decides pipeline progression and schedules next steps.

---

## 🏗️ Architecture & Tech Stack

### **Backend**
- **Framework:** Python Flask
- **AI & Orchestration:** Google Gemini (`gemini-2.0-flash` / `gemini-2.5-flash`), LangChain, LangGraph
- **Database:** MongoDB Atlas (via PyMongo)
- **Authentication:** Flask-JWT-Extended + bcrypt password hashing
- **Email:** Resend API
- **Document Parsing:** `pypdf`, `python-docx`

### **Frontend**
- **Framework:** React 19 + Vite
- **Styling:** Modern Vanilla CSS + TailwindCSS + Motion animations
- **Routing:** React Router v7
- **Icons:** Lucide React

---

## 📁 Repository Structure

```text
TalentNode/
├── backend/
│   ├── agents/            # All 7 AI pipeline agents
│   │   ├── jd_parser.py
│   │   ├── resume_screener.py
│   │   ├── question_generator.py
│   │   ├── email_sender.py
│   │   ├── answer_evaluator.py
│   │   ├── ai_interviewer.py
│   │   └── scheduler.py
│   ├── routes/            # Flask REST API Blueprints
│   │   ├── auth.py
│   │   ├── jobs.py
│   │   ├── candidate.py
│   │   └── pipeline.py
│   ├── utils/             # Database & auth helpers
│   ├── app.py             # Main Flask server
│   ├── config.py          # Configuration loader
│   ├── requirements.txt   # Python dependencies
│   └── .env.example       # Environment template
│
├── frontend/
│   ├── src/
│   │   ├── components/    # Reusable UI components
│   │   ├── pages/         # Dashboard, Jobs, Candidates, Auth, Landing
│   │   ├── context/       # Auth state management
│   │   └── lib/           # API client
│   ├── package.json
│   └── vite.config.js
│
└── .gitignore             # Project-wide ignore rules
```

---

## 🚀 Getting Started

### 1. Backend Setup

```bash
cd backend
python -m pip install -r requirements.txt
cp .env.example .env
# Fill in your GOOGLE_API_KEY, RESEND_API_KEY, MONGO_URI, and FLASK_SECRET_KEY
python app.py
```
*Backend runs at `http://127.0.0.1:5000` (Health check: `/health`)*

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```
*Frontend runs at `http://localhost:5173`*

---

## 🧪 Testing

- **Backend API Endpoints:**
  ```bash
  cd backend
  python test_all_endpoints.py
  ```
- **End-to-End AI Multi-Agent Pipeline:**
  ```bash
  cd backend/agents
  python test_all_agents.py
  ```
- **Frontend Lint & Build:**
  ```bash
  cd frontend
  npm run lint
  npm run build
  ```
>>>>>>> e7bcffb (feat: full-stack TalentNode hiring platform with 7-agent AI pipeline)
