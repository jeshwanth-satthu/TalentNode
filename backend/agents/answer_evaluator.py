"""
Agent 5: Answer Evaluator
---------------------------
Job: Evaluate a candidate's interview answers -- regardless of whether they
came from a human-led interview, an AI-led interview (Agent 6's transcript),
or a submitted coding exercise -- and produce a final hiring recommendation
for that answer.

Design decisions:
- temperature=0.2 -> low-moderate. Similar reasoning to Agent 2: evaluation
  needs to be fair and comparable across candidates. Not as strict as
  Agent 1/2's 0.1 because reasoning/feedback text benefits from a little
  natural variation in phrasing, but the actual judgment must stay stable.
- SAME OUTPUT SHAPE REGARDLESS OF INPUT TYPE. This is the key design decision.
  Whether the input was spoken (transcribed) or code, the function returns
  {score, reasoning, recommendation} every time. Agent 7 (final decision)
  downstream should be able to aggregate a list of these results without
  ever needing an if/else on "was this a code answer or a speech answer."
  The branching complexity lives HERE, once, and nowhere else in the pipeline.
- Two internal prompt branches:
    - "code"   -> assess correctness, time/space complexity, code style.
    - "speech" -> assess clarity, depth, technical accuracy.
  Both branches share the same JSON schema and scoring philosophy, they just
  ask the model to weigh different things when forming that score.

Exposes:
    1. evaluate_answer(question, answer_text, answer_type, job_title=None) -> dict
    2. answer_evaluator_node(state) -> dict   (LangGraph node wrapper)
"""

import os
import json
import re
import time
from typing import TypedDict, Optional, List, Literal

from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# 1. Model setup
# ---------------------------------------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    temperature=0.2,          # low-moderate -> fair, consistent, but not robotic feedback
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

AnswerType = Literal["speech", "code"]

# ---------------------------------------------------------------------------
# 2. Shared output schema -- identical for both branches
# ---------------------------------------------------------------------------

EVALUATION_SCHEMA_EXAMPLE = {
    "score": 78,
    "reasoning": "The candidate correctly identified the O(n log n) approach and explained "
                 "the tradeoffs clearly, but missed discussing edge cases like empty input.",
    "recommendation": "Solid answer - proceed",
}

BASE_RULES = """
Return ONLY valid JSON matching this EXACT schema (same keys, same types):

{schema}

Scoring guide (apply consistently across every answer you evaluate):
- 90-100 = Excellent: thorough, accurate, demonstrates strong command of the topic.
- 70-89  = Good: mostly correct, reasonably complete, minor gaps.
- 50-69  = Adequate: partially correct or shallow, meaningful gaps.
- 0-49   = Weak: incorrect, very incomplete, or fails to address the question.

General rules:
- reasoning should be 1-3 sentences, specific to what was actually said/written,
  and should justify the score using the scoring guide band.
- recommendation should be a short phrase, e.g. "Strong answer - proceed",
  "Adequate - probe further in a follow-up", "Weak - consider a red flag".
- Return ONLY the JSON object. No markdown fences, no preamble, no text outside the JSON.
""".format(schema=json.dumps(EVALUATION_SCHEMA_EXAMPLE, indent=2))

SPEECH_SYSTEM_PROMPT = f"""You are an expert technical interviewer evaluating a candidate's
SPOKEN answer to an interview question (this may be a transcript from a human-led or an
AI-led interview -- treat it the same either way).

For spoken answers, weigh these specifically:
- Clarity: could a colleague follow the explanation without extra context?
- Depth: does the answer go beyond surface-level buzzwords into real understanding?
- Technical accuracy: are the claims made actually correct?

{BASE_RULES}
"""

CODE_SYSTEM_PROMPT = f"""You are an expert technical interviewer evaluating a candidate's
SUBMITTED CODE for a coding exercise.

For code answers, weigh these specifically:
- Correctness: does the code actually solve the problem, including edge cases?
- Time/space complexity: is the approach reasonably efficient, and does the candidate's
  own explanation (if included) show awareness of the complexity?
- Code style: is it readable, reasonably organized, and would it survive code review?

{BASE_RULES}
"""

# ---------------------------------------------------------------------------
# 3. Core evaluation function
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def evaluate_answer(
    question: str,
    answer_text: str,
    answer_type: AnswerType,
    job_title: Optional[str] = None,
) -> dict:
    """
    Evaluates a single answer to a single question and returns a score +
    reasoning + recommendation -- same shape regardless of answer_type.

    Args:
        question: the interview question that was asked.
        answer_text: the candidate's answer. For "speech", this is a transcript
                     (e.g. from Agent 6). For "code", this is the submitted code,
                     optionally with the candidate's own explanation appended.
        answer_type: "speech" or "code" -- selects which prompt branch runs.
        job_title: optional context so the bar can be calibrated to seniority
                   (e.g. from Agent 1's parsed_jd["title"]).

    Raises:
        ValueError if question/answer_text is empty or answer_type is invalid.
        json.JSONDecodeError if Gemini's output can't be parsed even after retry.
    """
    if not question or not question.strip():
        raise ValueError("question cannot be empty")
    if not answer_text or not answer_text.strip():
        raise ValueError("answer_text cannot be empty")
    if answer_type not in ("speech", "code"):
        raise ValueError('answer_type must be "speech" or "code"')

    system_prompt = SPEECH_SYSTEM_PROMPT if answer_type == "speech" else CODE_SYSTEM_PROMPT

    role_line = f"ROLE CONTEXT: {job_title}\n" if job_title else ""
    answer_label = "TRANSCRIPT OF CANDIDATE'S SPOKEN ANSWER" if answer_type == "speech" \
        else "CANDIDATE'S SUBMITTED CODE"

    human_prompt = f"""{role_line}QUESTION ASKED:
{question}

{answer_label}:
{answer_text}
"""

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
        parsed = json.loads(cleaned_retry)  # let it raise if still broken

    # Defensive clamp, same reasoning as Agent 2.
    if "score" in parsed:
        parsed["score"] = max(0, min(100, int(parsed["score"])))

    return parsed


def evaluate_answers_batch(
    qa_pairs: List[dict],
    job_title: Optional[str] = None,
    seconds_between_calls: float = 13.0,
) -> List[dict]:
    """
    Convenience helper for evaluating a full interview's worth of answers at once.

    Args:
        qa_pairs: list of dicts, each with keys "question", "answer_text", "answer_type".
        job_title: optional, passed through to every evaluate_answer() call.
        seconds_between_calls: pause between each Gemini call. Defaults to 13s,
            which keeps you under the free tier's 5-requests-per-minute cap
            (60s / 5 = 12s minimum spacing; 13s gives a small safety margin).
            Set to 0 if you're on a paid tier with a higher rate limit.

    Returns:
        List of evaluation dicts, one per input pair, in the same order.
    """
    results = []
    for i, pair in enumerate(qa_pairs):
        result = evaluate_answer(
            question=pair["question"],
            answer_text=pair["answer_text"],
            answer_type=pair["answer_type"],
            job_title=job_title,
        )
        results.append(result)

        # Pause after every call except the last one -- no point waiting
        # after the final answer is evaluated.
        if seconds_between_calls > 0 and i < len(qa_pairs) - 1:
            time.sleep(seconds_between_calls)

    return results


# ---------------------------------------------------------------------------
# 4. LangGraph node wrapper
# ---------------------------------------------------------------------------
# Assumes upstream state has "parsed_jd" (Agent 1) and "qa_pairs" -- a list of
# {question, answer_text, answer_type} dicts collected from wherever the
# interview happened (human-led notes, Agent 6's transcript, or a code
# submission form).

class PipelineState(TypedDict, total=False):
    parsed_jd: Optional[dict]
    qa_pairs: List[dict]
    answer_evaluations: Optional[List[dict]]
    error: Optional[str]


def answer_evaluator_node(state: PipelineState) -> PipelineState:
    """LangGraph node: reads state['qa_pairs'], writes state['answer_evaluations']
    as a list of {score, reasoning, recommendation} dicts, one per Q&A pair."""
    try:
        parsed_jd = state.get("parsed_jd") or {}
        job_title = parsed_jd.get("title")

        results = evaluate_answers_batch(
            qa_pairs=state["qa_pairs"],
            job_title=job_title,
        )
        return {**state, "answer_evaluations": results, "error": None}
    except Exception as e:
        return {**state, "answer_evaluations": None, "error": f"answer_evaluator_node failed: {e}"}


# ---------------------------------------------------------------------------
# 5. Quick manual test (run: python answer_evaluator.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    speech_result = evaluate_answer(
        question="How would you design a rate limiter for a public API?",
        answer_text="I'd use a token bucket algorithm stored in Redis, with each API key "
                    "getting its own bucket that refills at a fixed rate. This handles "
                    "bursts reasonably well and is easy to reason about.",
        answer_type="speech",
        job_title="Senior Backend Engineer",
    )
    print("Speech evaluation:")
    print(json.dumps(speech_result, indent=2))

    code_result = evaluate_answer(
        question="Write a function to find the first non-repeating character in a string.",
        answer_text="""
def first_non_repeating(s):
    counts = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    for ch in s:
        if counts[ch] == 1:
            return ch
    return None
""",
        answer_type="code",
        job_title="Senior Backend Engineer",
    )
    print("\nCode evaluation:")
    print(json.dumps(code_result, indent=2))

    # Weak-answer check: confirms the rubric actually penalizes poor answers,
    # not just rewards strong ones. A trustworthy evaluator has to move in
    # both directions.
    weak_result = evaluate_answer(
        question="How would you design a rate limiter for a public API?",
        answer_text="I'm not totally sure, maybe just check if too many requests happen "
                     "and block them?",
        answer_type="speech",
        job_title="Senior Backend Engineer",
    )
    print("\nWeak-answer evaluation:")
    print(json.dumps(weak_result, indent=2))