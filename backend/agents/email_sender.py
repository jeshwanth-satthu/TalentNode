"""
Agent 4: Email Sender
-----------------------
Job: Write and send a warm, personalized shortlist notification email --
sent under the HIRING COMPANY's name, not TalentNode's name (TalentNode is
the platform running in the background; the candidate should feel like
they're hearing directly from the company they applied to).

Design decisions:
- temperature=0.7 -> same reasoning as Agent 3. A shortlist email that reads
  like a form letter defeats the purpose of "warm and personalized." Some
  creative variation in phrasing is a feature here, not a bug.
- TWO SEPARATE FUNCTIONS, deliberately not merged into one:
    1. generate_shortlist_email()  -> Gemini call, produces subject + body text.
    2. send_shortlist_email()      -> Resend API call, actually delivers it.
  Why split them: content generation is an AI step (can fail, can be retried,
  can be previewed/edited by a recruiter before sending) while delivery is a
  plain HTTP API call (no AI involved, must be reliable, should be logged/
  auditable independently). Merging them would make it impossible to, say,
  let a recruiter review the email before it goes out -- a real feature
  you'll likely want later.
- The prompt explicitly forbids revealing interview questions. Real recruiters
  send an invitation and confirm availability first; questions come later,
  in the interview itself. Leaking Agent 3's output into this email would be
  a genuine process mistake, not just a style issue.

Exposes:
    1. generate_shortlist_email(candidate_name, job_title, company_name,
       interviewer_name=None) -> dict {subject, body}
    2. send_shortlist_email(to_email, subject, body, company_name) -> dict
    3. email_sender_node(state) -> dict   (LangGraph node wrapper, calls both)
"""

import os
import json
import re
from typing import TypedDict, Optional

import resend
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Model + email service setup
# ---------------------------------------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    temperature=0.7,          # higher temp -> natural, non-templated writing
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

resend.api_key = os.getenv("RESEND_API_KEY")
DEFAULT_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL", "hello@example.com")

# ---------------------------------------------------------------------------
# 2. Exact output schema for the AI content-generation step
# ---------------------------------------------------------------------------

EMAIL_SCHEMA_EXAMPLE = {
    "subject": "You're moving forward, Jeshwanth!",
    "body": "Hi Jeshwanth,\n\nThank you for applying for the Senior Backend Engineer "
            "role at Acme Corp. We were impressed by your background and would "
            "love to move forward with an interview.\n\nCould you share a few "
            "times this week that work for you? We'll follow up shortly after "
            "with the details.\n\nLooking forward to speaking with you,\nThe Acme Corp Team",
}

SYSTEM_PROMPT = f"""You are writing a shortlist notification email on behalf of a hiring
company. The candidate should feel like they're hearing directly from that company --
never mention any recruitment platform, AI, or automated process.

Return ONLY valid JSON matching this EXACT schema:

{json.dumps(EMAIL_SCHEMA_EXAMPLE, indent=2)}

Rules:
- Write as if from the hiring company itself. Sign off with the company name
  (or interviewer name if provided), never with any third-party platform name.
- Tone: warm, genuine, professional -- not corporate-stiff, not overly casual.
- DO NOT reveal, hint at, or list any interview questions. Real recruiters send
  an invitation and ask about availability; questions come later, in the interview
  itself. This is a hard rule, not a style preference.
- DO NOT mention the candidate's match score, missing skills, or any internal
  screening details. The candidate should only feel good news, not evaluated.
- Keep the body under ~150 words. This is a shortlist notice, not a full offer letter.
- Ask the candidate to share their availability for an interview as the main call to action.
- Return ONLY the JSON object. No markdown fences, no preamble, no text outside the JSON.
"""

# ---------------------------------------------------------------------------
# 3. Step 1: Generate email content (AI)
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def generate_shortlist_email(
    candidate_name: str,
    job_title: str,
    company_name: str,
    interviewer_name: Optional[str] = None,
) -> dict:
    """
    Generates the subject + body of a shortlist notification email.
    Does NOT send anything -- pure content generation, safe to preview,
    edit, or discard before calling send_shortlist_email().

    Raises:
        ValueError if candidate_name, job_title, or company_name is empty.
        json.JSONDecodeError if Gemini's output can't be parsed even after retry.
    """
    if not candidate_name or not candidate_name.strip():
        raise ValueError("candidate_name cannot be empty")
    if not job_title or not job_title.strip():
        raise ValueError("job_title cannot be empty")
    if not company_name or not company_name.strip():
        raise ValueError("company_name cannot be empty")

    signoff_line = (
        f"Sign off using the name '{interviewer_name}' from {company_name}."
        if interviewer_name
        else f"Sign off as 'The {company_name} Team'."
    )

    human_prompt = f"""CANDIDATE NAME: {candidate_name}
ROLE: {job_title}
HIRING COMPANY: {company_name}
{signoff_line}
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
# 4. Step 2: Send the email (non-AI, Resend API)
# ---------------------------------------------------------------------------

def send_shortlist_email(
    to_email: str,
    subject: str,
    body: str,
    company_name: str,
    from_email: Optional[str] = None,
) -> dict:
    """
    Sends the already-generated email via Resend. Pure delivery step --
    no AI involved, so this can be retried/logged independently of content
    generation.

    Args:
        to_email: candidate's email address.
        subject: from generate_shortlist_email()'s output.
        body: from generate_shortlist_email()'s output.
        company_name: used as the display name on the "From" address, so the
                      candidate sees "Acme Corp <hello@example.com>", not
                      "TalentNode <hello@example.com>".
        from_email: overrides RESEND_FROM_EMAIL if you support per-tenant
                    sending domains later (real multi-tenant SaaS would send
                    from each company's own verified domain).

    Raises:
        ValueError if to_email, subject, or body is empty.
    """
    if not to_email or not to_email.strip():
        raise ValueError("to_email cannot be empty")
    if not subject or not subject.strip():
        raise ValueError("subject cannot be empty")
    if not body or not body.strip():
        raise ValueError("body cannot be empty")

    sender_address = from_email or DEFAULT_FROM_EMAIL
    formatted_from = f"{company_name} <{sender_address}>"

    # Plain text body -> simple HTML so line breaks render correctly in inboxes.
    html_body = body.replace("\n", "<br>")

    params = {
        "from": formatted_from,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
        "text": body,
    }

    result = resend.Emails.send(params)
    return result


# ---------------------------------------------------------------------------
# 5. LangGraph node wrapper -- runs both steps together
# ---------------------------------------------------------------------------
# Assumes upstream state has "parsed_jd" (Agent 1), plus candidate contact
# info and company info that your app layer already has (not produced by
# an earlier agent, since no earlier agent handles company/candidate identity).

class PipelineState(TypedDict, total=False):
    parsed_jd: Optional[dict]
    candidate_name: str
    candidate_email: str
    company_name: str
    interviewer_name: Optional[str]
    email_content: Optional[dict]
    email_send_result: Optional[dict]
    error: Optional[str]


def email_sender_node(state: PipelineState) -> PipelineState:
    """LangGraph node: generates the email, then sends it, writing both
    results into state so you have an audit trail of what was sent."""
    try:
        parsed_jd = state.get("parsed_jd") or {}

        content = generate_shortlist_email(
            candidate_name=state["candidate_name"],
            job_title=parsed_jd.get("title", ""),
            company_name=state["company_name"],
            interviewer_name=state.get("interviewer_name"),
        )

        send_result = send_shortlist_email(
            to_email=state["candidate_email"],
            subject=content["subject"],
            body=content["body"],
            company_name=state["company_name"],
        )

        return {
            **state,
            "email_content": content,
            "email_send_result": send_result,
            "error": None,
        }
    except Exception as e:
        return {**state, "email_content": None, "email_send_result": None,
                "error": f"email_sender_node failed: {e}"}


# ---------------------------------------------------------------------------
# 6. Quick manual test (run: python email_sender.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    content = generate_shortlist_email(
        candidate_name="Jeshwanth",
        job_title="Senior Backend Engineer",
        company_name="Acme Corp",
    )
    print("Generated content:")
    print(json.dumps(content, indent=2))

    # Uncomment to actually send (requires a valid RESEND_API_KEY and a
    # verified sending domain in your Resend account):
    #
    # result = send_shortlist_email(
    #     to_email="candidate@example.com",
    #     subject=content["subject"],
    #     body=content["body"],
    #     company_name="Acme Corp",
    # )
    # print("Send result:", result)