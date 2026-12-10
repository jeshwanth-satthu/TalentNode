"""
Agent 1: JD Parser
-------------------
Job: Convert unstructured job description text into structured JSON.

Design decisions:
- temperature=0.1 -> low creativity, high consistency. Same JD in, same JD out.
- The prompt shows the EXACT JSON schema inline (not described in prose).
  This is the single biggest reliability lever for structured extraction.
- Gemini is instructed to return ONLY JSON, nothing else (no markdown fences,
  no commentary). We still defensively strip fences in case it slips up.
- This module exposes both:
    1. parse_job_description(jd_text) -> dict   (plain function, easy to unit test)
    2. jd_parser_node(state) -> dict            (LangGraph node wrapper)
  so you can call it directly OR wire it straight into your LangGraph graph.
"""

import os
import json
import re
from typing import TypedDict, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Model setup
# ---------------------------------------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    temperature=0.1,          # low temp -> consistent, near-deterministic extraction
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

# ---------------------------------------------------------------------------
# 2. The exact schema, shown inline in the prompt (not described in prose)
# ---------------------------------------------------------------------------

JD_SCHEMA_EXAMPLE = {
    "title": "Senior Backend Engineer",
    "seniority_level": "Senior",
    "required_skills": ["Python", "PostgreSQL", "AWS"],
    "preferred_skills": ["Kubernetes", "GraphQL"],
    "min_experience_years": 5,
    "responsibilities": [
        "Design and maintain scalable backend services",
        "Mentor junior engineers"
    ],
    "qualifications": [
        "Bachelor's degree in Computer Science or equivalent experience"
    ],
    "employment_type": "Full-time",
    "location": "Remote",
}

SYSTEM_PROMPT = f"""You are a strict information-extraction engine for a recruitment platform.

Your ONLY task is to convert a raw job description into JSON that matches this
EXACT schema (same keys, same types, same nesting):

{json.dumps(JD_SCHEMA_EXAMPLE, indent=2)}

Rules:
- Return ONLY valid JSON. No markdown fences, no explanations, no preamble.
- If a field is not mentioned in the JD, use an empty string "" for strings,
  an empty list [] for lists, or 0 for min_experience_years.
- Do not invent skills, numbers, or responsibilities that are not implied by the text.
- required_skills vs preferred_skills: only split them if the JD distinguishes
  "must-have" vs "nice-to-have" language. Otherwise put everything in required_skills.
- Keep list items short (max ~10 words each).
"""

# ---------------------------------------------------------------------------
# 3. Core parsing function
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    """Defensive cleanup in case Gemini wraps output in ```json ... ``` anyway."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_job_description(jd_text: str) -> dict:
    """
    Takes raw job description text, returns structured JSON (as a Python dict).

    Raises:
        ValueError if the JD text is empty.
        json.JSONDecodeError if Gemini's output can't be parsed even after cleanup.
    """
    if not jd_text or not jd_text.strip():
        raise ValueError("jd_text cannot be empty")

    messages = [
        ("system", SYSTEM_PROMPT),
        ("human", f"Job description:\n\n{jd_text}"),
    ]

    response = llm.invoke(messages)
    raw_output = response.content

    cleaned = _strip_code_fences(raw_output)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as e:
        # One retry with an explicit "fix your JSON" nudge — cheap insurance
        # against occasional malformed output on the first pass.
        retry_messages = messages + [
            ("assistant", raw_output),
            ("human", "That was not valid JSON. Return ONLY the corrected JSON object."),
        ]
        retry_response = llm.invoke(retry_messages)
        cleaned_retry = _strip_code_fences(retry_response.content)
        parsed = json.loads(cleaned_retry)  # let it raise if still broken

    return parsed


def generate_or_improve_jd(prompt_or_jd: str, mode: str = "generate") -> dict:
    """
    Creates a new structured job description from a brief prompt/title or
    improves an existing job description while extracting essential vs preferred skills.
    """
    if not prompt_or_jd or not prompt_or_jd.strip():
        raise ValueError("prompt_or_jd cannot be empty")

    action_instruction = (
        "Improve and expand the following draft job description into a clear, inclusive, "
        "production-ready job posting with well-structured responsibilities, essential_skills, "
        "and preferred_skills."
        if mode == "improve"
        else "Create a complete, inclusive, production-ready job description based on the "
        "following role brief/requirements."
    )

    gen_schema = {
        **JD_SCHEMA_EXAMPLE,
        "description": "Concise 2-paragraph overview of the role and impact.",
    }

    gen_prompt = f"""You are a senior technical talent partner.
{action_instruction}

Return ONLY valid JSON matching this EXACT schema:
{json.dumps(gen_schema, indent=2)}

Rules:
- Return ONLY valid JSON. No markdown fences or commentary.
- Keep language inclusive, bias-free, and focused on job-relevant competencies.
- Clearly distinguish essential skills (required_skills) from nice-to-have skills (preferred_skills).
"""
    messages = [
        ("system", gen_prompt),
        ("human", prompt_or_jd),
    ]
    response = llm.invoke(messages)
    cleaned = _strip_code_fences(response.content)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        retry = llm.invoke(
            messages + [("assistant", response.content), ("human", "Return ONLY valid JSON.")]
        )
        return json.loads(_strip_code_fences(retry.content))


# ---------------------------------------------------------------------------
# 4. LangGraph node wrapper
# ---------------------------------------------------------------------------
# Adjust the TypedDict to match whatever shared state schema your graph uses.
# This assumes your graph state has a "jd_text" field coming in and expects a
# "parsed_jd" field going out.

class PipelineState(TypedDict, total=False):
    jd_text: str
    parsed_jd: Optional[dict]
    error: Optional[str]


def jd_parser_node(state: PipelineState) -> PipelineState:
    """LangGraph node: reads state['jd_text'], writes state['parsed_jd']."""
    try:
        parsed = parse_job_description(state["jd_text"])
        return {**state, "parsed_jd": parsed, "error": None}
    except Exception as e:
        return {**state, "parsed_jd": None, "error": f"jd_parser_node failed: {e}"}


# ---------------------------------------------------------------------------
# 5. Quick manual test (run: python jd_parser.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample_jd = """
    We are hiring a Senior Backend Engineer to join our platform team.
    Must-have: 5+ years experience with Python, strong knowledge of PostgreSQL,
    and hands-on AWS experience. Nice to have: Kubernetes, GraphQL.
    You will design scalable backend services and mentor junior engineers.
    Bachelor's degree in CS or equivalent experience required.
    Full-time, remote.
    """

    result = parse_job_description(sample_jd)
    print(json.dumps(result, indent=2))