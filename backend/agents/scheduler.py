"""
Agent 7: Scheduler (Stretch Goal)
------------------------------------
Job: Based on Agent 5's recommendation and the seniority of the role, decide
what happens next -- schedule an L2 technical round, schedule an HR round, or
close the candidate out respectfully -- then notify them.

Design decisions:
- This is MOSTLY RULE-BASED LOGIC, not an AI agent in the Gemini sense. The
  decision of "what happens next" should be deterministic and auditable --
  you never want a hiring pipeline where "why was this candidate rejected"
  has the answer "the LLM felt like it." decide_next_step() below is plain
  Python if/else, on purpose. This mirrors the real lesson of Agent 5: some
  steps in a pipeline should NOT think, they should just decide, consistently,
  every time, from the same inputs.
- The AI layer sits ONLY on top of that decision, and only for one job:
  writing the notification email in natural language. Same split as Agent 4
  (content generation vs delivery), reusing that exact pattern here rather
  than reinventing it -- generate_next_step_email() is a sibling of Agent 4's
  generate_shortlist_email(), and this file reuses Agent 4's send function
  directly instead of duplicating Resend logic.
- temperature=0.7 for the email content, same reasoning as Agent 4: rejection
  and advancement emails both benefit from sounding human rather than
  templated, especially rejections -- a robotic-sounding rejection is a worse
  candidate experience than a warm one.
- "Scheduling" here means writing a date/time field to MongoDB, not a real
  calendar integration. That's an intentional scope cut for a college
  project -- Google Calendar API is a legitimate further stretch goal, but
  the pipeline logic (decide -> notify) doesn't depend on it at all, so you
  can add real calendar sync later without touching this file's core logic.
- DATABASE: this file no longer creates its own MongoClient. It imports
  candidates_collection from utils/db.py -- the single shared connection for
  the whole app (singleton pattern). Every write also filters by company_id,
  not just candidate _id -- this is the multi-tenancy rule from the database
  guide: "If you forget the company_id filter on even one route, Company A
  could see Company B's private candidates." Filtering by both _id AND
  company_id means even a bug elsewhere that passes the wrong candidate_id
  still can't cross a tenant boundary -- the write just matches nothing.

Exposes:
    1. decide_next_step(recommendation, role_level) -> str      (pure rule-based)
    2. generate_next_step_email(...) -> dict {subject, body}     (AI content)
    3. schedule_next_step(...) -> dict                           (Mongo write, tenant-scoped)
    4. scheduler_node(state) -> dict   (LangGraph node wrapper, runs all four
       + sends the email via Agent 4's send function)
"""

import os
import sys
import json
import re
from datetime import datetime, timedelta
from typing import TypedDict, Optional, Literal

# Path fix: this file lives in backend/agents/, but utils/db.py lives in
# backend/utils/. Neither is automatically visible to the other unless
# backend/ itself is on Python's import search path. This line adds the
# parent of this file's folder (i.e. backend/) to that path, so
# "from utils.db import ..." resolves no matter which directory you run
# this script from.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

from agents.email_sender import send_shortlist_email  # reuse Agent 4's delivery step
from utils.db import candidates_collection      # shared connection, not our own client

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Model setup (DB setup now lives entirely in utils/db.py)
# ---------------------------------------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    temperature=0.7,          # same reasoning as Agent 4 -- natural, human-sounding copy
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

RoleLevel = Literal["junior", "mid", "senior"]
NextStep = Literal["L2 Technical", "HR Round", "Reject"]

# ---------------------------------------------------------------------------
# 2. RULE-BASED DECISION -- no AI, deterministic, auditable
# ---------------------------------------------------------------------------

def decide_next_step(recommendation: str, role_level: RoleLevel) -> NextStep:
    """
    Plain rule-based routing. Deliberately NOT an LLM call: the "what happens
    next" decision needs to be the same every time for the same inputs, and
    needs to be explainable to a human without reading model output.

    Args:
        recommendation: Agent 5's recommendation string, e.g. "Strong answer - proceed",
                         "Adequate - probe further in a follow-up", "Weak - consider a red flag"
                         (or an aggregated overall recommendation across all Agent 5 evaluations).
        role_level: "junior" | "mid" | "senior" -- seniority of the role being hired for.

    Returns:
        "L2 Technical" | "HR Round" | "Reject"
    """
    if role_level not in ("junior", "mid", "senior"):
        raise ValueError('role_level must be "junior", "mid", or "senior"')

    rec = recommendation.lower()

    is_strong = "strong" in rec or "excellent" in rec or "proceed" in rec
    is_weak = "weak" in rec or "red flag" in rec or "not a fit" in rec

    if is_weak:
        return "Reject"

    if is_strong:
        # Senior and mid roles get another technical bar before HR;
        # junior roles move straight to HR once the technical signal is good.
        if role_level in ("senior", "mid"):
            return "L2 Technical"
        return "HR Round"

    # Anything in between ("adequate", "borderline", etc.) -- give junior/mid
    # candidates the benefit of an HR conversation, but hold senior candidates
    # to a higher bar since the role expects more independent judgment already.
    if role_level == "senior":
        return "Reject"
    return "HR Round"


# ---------------------------------------------------------------------------
# 3. AI layer -- ONLY for writing the notification email
# ---------------------------------------------------------------------------

EMAIL_SCHEMA_EXAMPLE = {
    "subject": "Next steps for your application",
    "body": "Hi Jane,\n\nThank you for taking the time to interview with us. We'd love to "
            "move forward with a technical round...\n\nBest,\nThe Acme Corp Team",
}

ADVANCE_SYSTEM_PROMPT = f"""You are writing a "moving forward" email on behalf of a hiring
company, informing a candidate they are advancing to the next stage of the process.

Return ONLY valid JSON matching this EXACT schema:

{json.dumps(EMAIL_SCHEMA_EXAMPLE, indent=2)}

Rules:
- Write as if from the hiring company itself. Never mention any recruitment platform,
  AI, or automated process.
- Tone: warm, genuine, professional.
- Clearly state the name of the next step (e.g. "L2 Technical" or "HR Round") in
  plain, friendly language -- do not use those exact internal labels verbatim if they
  read as jargon; rephrase naturally (e.g. "a second technical conversation").
- DO NOT reveal any interview questions, scores, or internal evaluation details.
- Ask for the candidate's availability as the main call to action.
- Keep the body under ~150 words.
- Return ONLY the JSON object. No markdown fences, no preamble, no text outside the JSON.
"""

REJECT_SYSTEM_PROMPT = f"""You are writing a respectful rejection email on behalf of a
hiring company, informing a candidate they will not be moving forward.

Return ONLY valid JSON matching this EXACT schema:

{json.dumps(EMAIL_SCHEMA_EXAMPLE, indent=2)}

Rules:
- Write as if from the hiring company itself. Never mention any recruitment platform,
  AI, or automated process.
- Tone: respectful, warm, and genuinely appreciative of their time -- never cold or
  purely template-sounding. This is often a candidate's only takeaway from the whole
  process; make it a good one.
- DO NOT reveal scores, specific weaknesses, or internal evaluation details. It is
  fine to be gently general (e.g. "we've decided to move forward with other candidates
  whose experience more closely matches this particular role").
- DO NOT make false promises about future roles unless explicitly told to.
- Keep the body under ~120 words.
- Return ONLY the JSON object. No markdown fences, no preamble, no text outside the JSON.
"""


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def generate_next_step_email(
    candidate_name: str,
    company_name: str,
    next_step: NextStep,
    job_title: Optional[str] = None,
) -> dict:
    """
    Generates the subject + body for whichever email fits the decided next step.
    Reject -> respectful rejection copy. L2 Technical / HR Round -> advancement copy.

    Raises:
        ValueError if required fields are empty.
        json.JSONDecodeError if Gemini's output can't be parsed even after retry.
    """
    if not candidate_name or not candidate_name.strip():
        raise ValueError("candidate_name cannot be empty")
    if not company_name or not company_name.strip():
        raise ValueError("company_name cannot be empty")

    is_reject = next_step == "Reject"
    system_prompt = REJECT_SYSTEM_PROMPT if is_reject else ADVANCE_SYSTEM_PROMPT

    role_line = f"ROLE: {job_title}\n" if job_title else ""
    next_step_line = "" if is_reject else f"NEXT STEP: {next_step}\n"

    human_prompt = f"""CANDIDATE NAME: {candidate_name}
{role_line}HIRING COMPANY: {company_name}
{next_step_line}"""

    messages = [
        ("system", system_prompt),
        ("human", human_prompt),
    ]

    response = llm.invoke(messages)
    raw_output = response.content
    cleaned = _strip_code_fences(raw_output)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        retry_messages = messages + [
            ("assistant", raw_output),
            ("human", "That was not valid JSON. Return ONLY the corrected JSON object."),
        ]
        retry_response = llm.invoke(retry_messages)
        cleaned_retry = _strip_code_fences(retry_response.content)
        parsed = json.loads(cleaned_retry)

    return parsed


# ---------------------------------------------------------------------------
# 4. Scheduling -- a date/time field in MongoDB, not a real calendar
# ---------------------------------------------------------------------------

def schedule_next_step(
    candidate_id: str,
    company_id: str,
    next_step: NextStep,
    days_from_now: int = 3,
) -> dict:
    """
    Writes the decided next step + a proposed slot onto the candidate's
    document in candidates_collection. This is intentionally simple: a
    single datetime field, not a calendar integration. Swap this out for
    Google Calendar API later without touching decide_next_step() or
    generate_next_step_email() at all.

    Args:
        candidate_id: the candidate document's _id in candidates_collection.
        company_id: the tenant this candidate belongs to. Required in the
                    filter, not just as a stored field -- see the module
                    docstring's note on defense-in-depth tenant isolation.
        next_step: output of decide_next_step().
        days_from_now: how far out to propose the slot (default 3 days).

    Returns:
        The scheduling record written to MongoDB.
    """
    proposed_slot = None
    if next_step != "Reject":
        proposed_slot = datetime.utcnow() + timedelta(days=days_from_now)

    record = {
        "next_step": next_step,
        "proposed_slot": proposed_slot,
        "decided_at": datetime.utcnow(),
    }

    candidates_collection.update_one(
        {"_id": candidate_id, "company_id": company_id},
        {"$set": {"scheduling": record}},
    )

    return record


# ---------------------------------------------------------------------------
# 5. LangGraph node wrapper -- decide, write copy, schedule, send
# ---------------------------------------------------------------------------

class PipelineState(TypedDict, total=False):
    parsed_jd: Optional[dict]
    candidate_id: str
    company_id: str
    candidate_name: str
    candidate_email: str
    company_name: str
    role_level: RoleLevel
    overall_recommendation: str   # aggregated from Agent 5's evaluations
    next_step: Optional[str]
    scheduling: Optional[dict]
    email_content: Optional[dict]
    email_send_result: Optional[dict]
    error: Optional[str]


def scheduler_node(state: PipelineState) -> PipelineState:
    """LangGraph node: runs the full Agent 7 sequence --
    decide -> schedule -> generate email -> send email."""
    try:
        next_step = decide_next_step(
            recommendation=state["overall_recommendation"],
            role_level=state["role_level"],
        )

        scheduling_record = schedule_next_step(
            candidate_id=state["candidate_id"],
            company_id=state["company_id"],
            next_step=next_step,
        )

        parsed_jd = state.get("parsed_jd") or {}
        content = generate_next_step_email(
            candidate_name=state["candidate_name"],
            company_name=state["company_name"],
            next_step=next_step,
            job_title=parsed_jd.get("title"),
        )

        send_result = send_shortlist_email(
            to_email=state["candidate_email"],
            subject=content["subject"],
            body=content["body"],
            company_name=state["company_name"],
        )

        return {
            **state,
            "next_step": next_step,
            "scheduling": scheduling_record,
            "email_content": content,
            "email_send_result": send_result,
            "error": None,
        }
    except Exception as e:
        return {**state, "next_step": None, "scheduling": None,
                "email_content": None, "email_send_result": None,
                "error": f"scheduler_node failed: {e}"}


# ---------------------------------------------------------------------------
# 6. Quick manual test (run: python scheduler.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Rule-based logic -- no API calls, instant, deterministic.
    print(decide_next_step("Strong answer - proceed", "senior"))   # -> "L2 Technical"
    print(decide_next_step("Strong answer - proceed", "junior"))   # -> "HR Round"
    print(decide_next_step("Weak - consider a red flag", "mid"))   # -> "Reject"
    print(decide_next_step("Adequate - probe further", "senior"))  # -> "Reject"
    print(decide_next_step("Adequate - probe further", "junior"))  # -> "HR Round"

    # AI layer -- only the email copy.
    email = generate_next_step_email(
        candidate_name="Jane Doe",
        company_name="Acme Corp",
        next_step="L2 Technical",
        job_title="Senior Backend Engineer",
    )
    print(json.dumps(email, indent=2))