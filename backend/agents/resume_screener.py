"""
Agent 2: Resume Screener
-------------------------
Job: Compare a resume against a job's required skills and return a 0-100
match score with reasoning.

Design decisions:
- temperature=0.1 -> same reasoning as Agent 1. Scoring needs to be stable;
  if you re-ran the same resume through this agent twice, you want roughly
  the same score both times, not a +/-15 point swing.
- The prompt embeds an explicit SCORING RUBRIC with numeric bands
  (90-100 exceptional, 70-89 strong, 50-69 partial, <50 weak). Without this,
  the model's internal sense of "what an 80 looks like" drifts from resume
  to resume, and scores stop being comparable across candidates -- which
  defeats the whole point of a ranked shortlist.
- Same pattern as jd_parser.py: exact JSON schema shown inline, "return ONLY
  JSON" instruction, defensive fence-stripping, one retry on malformed JSON.
- This agent takes structured input from Agent 1 (parsed_jd) rather than raw
  JD text, so it's working off clean skills/experience data, not prose.

Exposes:
    1. screen_resume(required_skills, resume_text, min_experience_years=None) -> dict
    2. resume_screener_node(state) -> dict   (LangGraph node wrapper)
"""

import os
import json
import re
from typing import TypedDict, Optional, List

from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Model setup
# ---------------------------------------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    temperature=0.1,          # low temp -> stable, comparable scores across resumes
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

# ---------------------------------------------------------------------------
# 2. Exact output schema, shown inline (same technique as Agent 1)
# ---------------------------------------------------------------------------

SCREENER_SCHEMA_EXAMPLE = {
    "match_score": 82,
    "matched_skills": ["Python", "PostgreSQL"],
    "missing_skills": ["Kubernetes"],
    "experience_match": "Meets minimum experience requirement",
    "reasoning": "Candidate has strong backend experience aligned with the role, "
                 "lacking only container orchestration exposure.",
    "recommendation": "Strong candidate - proceed to interview",
}

# The rubric is the key design decision here: concrete numeric bands anchor
# the model so an "80" means the same thing for candidate A and candidate Z.
SYSTEM_PROMPT = f"""You are an expert technical recruiter scoring resumes against job requirements.

Return ONLY valid JSON matching this EXACT schema (same keys, same types):

{json.dumps(SCREENER_SCHEMA_EXAMPLE, indent=2)}

SCORING RUBRIC (apply this consistently across every resume you evaluate):
- 90-100 = Exceptional match: has nearly all required skills, meets or exceeds experience bar.
- 70-89  = Strong match: has most required skills, minor gaps, meets experience bar.
- 50-69  = Partial match: has some required skills, notable gaps, or under-experienced.
- 0-49   = Weak match: missing most required skills, or far under-experienced.

Rules:
- Base match_score ONLY on how well the resume covers the required skills and
  experience level given. Do not reward unrelated impressive-sounding experience.
- matched_skills / missing_skills must be drawn from the required skills list provided,
  not invented.
- reasoning should be 1-3 sentences, specific, and justify the score using the rubric band.
- recommendation should be a short phrase, e.g. "Strong candidate - proceed to interview",
  "Borderline - consider for junior role", "Not a fit for this role".
- Return ONLY the JSON object. No markdown fences, no preamble, no explanation outside the JSON.
"""

# ---------------------------------------------------------------------------
# 3. Core screening function
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def screen_resume(
    required_skills: List[str],
    resume_text: str,
    min_experience_years: Optional[int] = None,
) -> dict:
    """
    Compares a resume against required skills (+ optional experience bar)
    and returns a structured match score.

    Args:
        required_skills: list of skills pulled from Agent 1's parsed_jd output.
        resume_text: raw resume text (already extracted from PDF/DOCX upstream).
        min_experience_years: optional minimum years of experience for the role.

    Raises:
        ValueError if resume_text or required_skills is empty.
        json.JSONDecodeError if Gemini's output can't be parsed even after retry.
    """
    if not resume_text or not resume_text.strip():
        raise ValueError("resume_text cannot be empty")
    if not required_skills:
        raise ValueError("required_skills cannot be empty")

    experience_line = (
        f"Minimum required experience: {min_experience_years} years."
        if min_experience_years is not None
        else "Minimum required experience: not specified."
    )

    human_prompt = f"""JOB REQUIREMENTS:
Required skills: {", ".join(required_skills)}
{experience_line}

RESUME:
{resume_text}
"""

    messages = [
        ("system", SYSTEM_PROMPT),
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
        parsed = json.loads(cleaned_retry)  # let it raise if still broken

    # Defensive clamp: keep score in range even if the model drifts slightly outside it.
    if "match_score" in parsed:
        parsed["match_score"] = max(0, min(100, int(parsed["match_score"])))

    return parsed


# ---------------------------------------------------------------------------
# 4. LangGraph node wrapper
# ---------------------------------------------------------------------------
# Assumes upstream state already has "parsed_jd" (from jd_parser_node) and
# "resume_text" (from wherever your resume-upload/extraction step lives).

class PipelineState(TypedDict, total=False):
    parsed_jd: Optional[dict]
    resume_text: str
    screening_result: Optional[dict]
    error: Optional[str]


def resume_screener_node(state: PipelineState) -> PipelineState:
    """LangGraph node: reads state['parsed_jd'] + state['resume_text'],
    writes state['screening_result']."""
    try:
        parsed_jd = state.get("parsed_jd") or {}
        required_skills = parsed_jd.get("required_skills", [])
        min_experience = parsed_jd.get("min_experience_years") or None

        result = screen_resume(
            required_skills=required_skills,
            resume_text=state["resume_text"],
            min_experience_years=min_experience,
        )
        return {**state, "screening_result": result, "error": None}
    except Exception as e:
        return {**state, "screening_result": None, "error": f"resume_screener_node failed: {e}"}


# ---------------------------------------------------------------------------
# 5. Quick manual test (run: python resume_screener.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample_required_skills = ["Python", "PostgreSQL", "AWS", "Kubernetes"]
    sample_resume = """
    Jane Doe - Backend Engineer
    5 years of experience building REST APIs in Python (Flask, FastAPI).
    Deep experience with PostgreSQL schema design and query optimization.
    Deployed and managed services on AWS (EC2, RDS, S3).
    No direct Kubernetes experience, but familiar with Docker.
    """

    result = screen_resume(
        required_skills=sample_required_skills,
        resume_text=sample_resume,
        min_experience_years=4,
    )
    print(json.dumps(result, indent=2))