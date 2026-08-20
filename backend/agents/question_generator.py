"""
Agent 3: Interview Question Generator
---------------------------------------
Job: Generate 8 interview questions personalized to one specific candidate's
profile -- not generic, off-the-shelf questions.

Design decisions:
- temperature=0.7 -> the ONE agent in this pipeline where you want creativity.
  Agents 1 and 2 needed consistency (same input -> same output). This agent
  is the opposite: two candidates with the same missing skill (say,
  "Kubernetes") should NOT get the identical "Tell me about your Kubernetes
  experience" question word-for-word. Higher temperature gives natural
  variation in phrasing while the structure/rules still keep it on-topic.
- Agent chaining: this agent does NOT re-read the raw resume. It consumes
  Agent 2's structured output (matched_skills, missing_skills, reasoning) --
  the analysis, not the raw material. That's the point of a pipeline: each
  agent gets smarter by standing on the previous agent's work instead of
  re-deriving it from scratch.
- Output is split into three fixed categories (technical, behavioral,
  gap-focused) with a fixed count (3/3/2 = 8 total) so an interviewer gets a
  usable, structured question sheet -- not an undifferentiated list.

Exposes:
    1. generate_interview_questions(job_title, matched_skills, missing_skills,
       reasoning) -> dict
    2. interview_question_node(state) -> dict   (LangGraph node wrapper)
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
    temperature=0.7,          # higher temp -> varied, personalized phrasing
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

# ---------------------------------------------------------------------------
# 2. Exact output schema, shown inline (same technique as Agents 1 & 2)
# ---------------------------------------------------------------------------

QUESTION_SCHEMA_EXAMPLE = {
    "technical_questions": [
        "Walk me through how you'd design a rate limiter for a public API.",
        "You mentioned PostgreSQL query optimization -- describe a slow query you fixed.",
        "How would you structure a service that needs to scale to 10x traffic overnight?",
    ],
    "behavioral_questions": [
        "Tell me about a time you disagreed with a technical decision on your team.",
        "Describe a project where the requirements changed midway through.",
        "How do you handle being the only person on a team who knows a given system?",
    ],
    "gap_focused_questions": [
        "You haven't used Kubernetes directly -- have you worked with Docker or other "
        "container tooling that would transfer?",
        "This role leans heavily on distributed systems -- what's the closest experience "
        "you've had to that, even outside a formal job?",
    ],
}

SYSTEM_PROMPT = f"""You are an expert technical interviewer creating a personalized interview
question set for ONE specific candidate applying for ONE specific role.

Return ONLY valid JSON matching this EXACT schema (same keys, same structure):

{json.dumps(QUESTION_SCHEMA_EXAMPLE, indent=2)}

Rules:
- Generate EXACTLY 8 questions total: 3 technical_questions, 3 behavioral_questions,
  2 gap_focused_questions.
- technical_questions must be grounded in the candidate's MATCHED skills -- ask them to
  go deep on things they actually claim to know, not generic textbook questions.
- behavioral_questions should probe how the candidate works (collaboration, conflict,
  ambiguity, ownership) -- these can be less tied to specific skills, but should still
  fit the seniority/role implied by the job title.
- gap_focused_questions must directly address the candidate's MISSING skills or the
  concerns raised in the screening reasoning. The goal is to find out if the gap is
  real or if adjacent experience covers it -- not to "gotcha" the candidate.
- Every question must be personalized to THIS candidate's specific matched/missing
  skills. Do not write generic questions that could apply to any candidate for any role.
- Two different candidates with the same missing skill should still get differently
  phrased questions -- vary the angle, scenario, and wording each time.
- Return ONLY the JSON object. No markdown fences, no preamble, no text outside the JSON.
"""

# ---------------------------------------------------------------------------
# 3. Core generation function
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def generate_interview_questions(
    job_title: str,
    matched_skills: List[str],
    missing_skills: List[str],
    reasoning: str,
) -> dict:
    """
    Generates 8 personalized interview questions based on Agent 2's screening
    output -- not the raw resume.

    Args:
        job_title: role title, e.g. from Agent 1's parsed_jd["title"].
        matched_skills: from Agent 2's screening_result["matched_skills"].
        missing_skills: from Agent 2's screening_result["missing_skills"].
        reasoning: from Agent 2's screening_result["reasoning"] -- gives the
                   model context on *why* the score landed where it did, so
                   gap questions can target real concerns, not just a skill list.

    Raises:
        ValueError if job_title is empty or both skill lists are empty.
        json.JSONDecodeError if Gemini's output can't be parsed even after retry.
    """
    if not job_title or not job_title.strip():
        raise ValueError("job_title cannot be empty")
    if not matched_skills and not missing_skills:
        raise ValueError("matched_skills and missing_skills cannot both be empty")

    human_prompt = f"""ROLE: {job_title}

CANDIDATE'S MATCHED SKILLS (things they demonstrably know):
{", ".join(matched_skills) if matched_skills else "None identified"}

CANDIDATE'S MISSING SKILLS (gaps versus the role requirements):
{", ".join(missing_skills) if missing_skills else "None identified"}

SCREENING NOTES (why the candidate scored the way they did):
{reasoning if reasoning else "No additional notes."}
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

    return parsed


# ---------------------------------------------------------------------------
# 4. LangGraph node wrapper
# ---------------------------------------------------------------------------
# Assumes upstream state already has "parsed_jd" (Agent 1) and
# "screening_result" (Agent 2).

class PipelineState(TypedDict, total=False):
    parsed_jd: Optional[dict]
    screening_result: Optional[dict]
    interview_questions: Optional[dict]
    error: Optional[str]


def interview_question_node(state: PipelineState) -> PipelineState:
    """LangGraph node: reads state['parsed_jd'] + state['screening_result'],
    writes state['interview_questions']."""
    try:
        parsed_jd = state.get("parsed_jd") or {}
        screening_result = state.get("screening_result") or {}

        result = generate_interview_questions(
            job_title=parsed_jd.get("title", ""),
            matched_skills=screening_result.get("matched_skills", []),
            missing_skills=screening_result.get("missing_skills", []),
            reasoning=screening_result.get("reasoning", ""),
        )
        return {**state, "interview_questions": result, "error": None}
    except Exception as e:
        return {**state, "interview_questions": None, "error": f"interview_question_node failed: {e}"}


# ---------------------------------------------------------------------------
# 5. Quick manual test (run: python interview_question_generator.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = generate_interview_questions(
        job_title="Senior Backend Engineer",
        matched_skills=["Python", "PostgreSQL", "AWS"],
        missing_skills=["Kubernetes"],
        reasoning="Candidate has strong backend experience aligned with the role, "
                  "lacking only container orchestration exposure.",
    )
    print(json.dumps(result, indent=2))