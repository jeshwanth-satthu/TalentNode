"""
End-to-end pipeline test -- runs all 7 TalentNode agents in sequence,
chaining each agent's real output into the next, exactly like a live
candidate would flow through the system.

This is different from running each agent's own __main__ block individually
(which you've already done) -- this test proves the HANDOFFS work, not just
that each agent works in isolation. Agent 2 gets Agent 1's real output,
Agent 3 gets Agent 2's real output, and so on. That's the actual thing a
7-agent pipeline needs to prove: not just "does each station work," but
"does the assembly line work."

Notes on the two agents that don't run inline here:
  - Agent 6 (AI Interviewer) can't be tested from a script at all -- it's
    browser-only (speech APIs). It's skipped here; instead this script
    HARDCODES a plausible qa_pairs transcript in the exact shape Agent 6
    would have produced, so Agent 5 and 7 downstream can still be tested
    with realistic chained input.
  - Email SENDING (Resend) is off by default (SEND_REAL_EMAILS = False)
    so you can run this repeatedly without spamming a real inbox or
    burning Resend's rate limits. Flip it to True once you want to confirm
    actual delivery.

Run:
    python test_all_agents.py
"""

import json

from jd_parser import parse_job_description
from resume_screener import screen_resume
from question_generator import generate_interview_questions
from email_sender import generate_shortlist_email, send_shortlist_email
from answer_evaluator import evaluate_answers_batch
from scheduler import decide_next_step, generate_next_step_email, schedule_next_step

# ---------------------------------------------------------------------------
# Toggle this to True once you want to confirm real email delivery via Resend.
# Leave False for routine pipeline testing.
# ---------------------------------------------------------------------------
SEND_REAL_EMAILS = False
TEST_RECIPIENT_EMAIL = "your.actual.email@gmail.com"  # only used if SEND_REAL_EMAILS = True


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def main():
    candidate_name = "Jane Doe"
    company_name = "Acme Corp"
    role_level = "senior"  # used by Agent 7's rule-based decision

    # -----------------------------------------------------------------------
    # Agent 1: JD Parser
    # -----------------------------------------------------------------------
    section("AGENT 1: JD Parser")

    raw_jd = """
    We are hiring a Senior Backend Engineer to join our platform team.
    Must-have: 5+ years experience with Python, strong knowledge of PostgreSQL,
    and hands-on AWS experience. Nice to have: Kubernetes, GraphQL.
    You will design scalable backend services and mentor junior engineers.
    Bachelor's degree in CS or equivalent experience required.
    Full-time, remote.
    """

    parsed_jd = parse_job_description(raw_jd)
    print(json.dumps(parsed_jd, indent=2))

    # -----------------------------------------------------------------------
    # Agent 2: Resume Screener -- fed Agent 1's real required_skills
    # -----------------------------------------------------------------------
    section("AGENT 2: Resume Screener")

    resume_text = """
    Jane Doe - Backend Engineer
    5 years of experience building REST APIs in Python (Flask, FastAPI).
    Deep experience with PostgreSQL schema design and query optimization.
    Deployed and managed services on AWS (EC2, RDS, S3).
    No direct Kubernetes experience, but familiar with Docker.
    """

    screening_result = screen_resume(
        required_skills=parsed_jd["required_skills"],
        resume_text=resume_text,
        min_experience_years=parsed_jd["min_experience_years"],
    )
    print(json.dumps(screening_result, indent=2))

    # -----------------------------------------------------------------------
    # Agent 3: Interview Question Generator -- fed Agent 2's real analysis
    # -----------------------------------------------------------------------
    section("AGENT 3: Interview Question Generator")

    interview_questions = generate_interview_questions(
        job_title=parsed_jd["title"],
        matched_skills=screening_result["matched_skills"],
        missing_skills=screening_result["missing_skills"],
        reasoning=screening_result["reasoning"],
    )
    print(json.dumps(interview_questions, indent=2))

    # -----------------------------------------------------------------------
    # Agent 4: Email Sender -- shortlist notice (content always generated;
    # actual send gated behind SEND_REAL_EMAILS)
    # -----------------------------------------------------------------------
    section("AGENT 4: Email Sender (shortlist notice)")

    shortlist_email = generate_shortlist_email(
        candidate_name=candidate_name,
        job_title=parsed_jd["title"],
        company_name=company_name,
    )
    print(json.dumps(shortlist_email, indent=2))

    if SEND_REAL_EMAILS:
        send_result = send_shortlist_email(
            to_email=TEST_RECIPIENT_EMAIL,
            subject=shortlist_email["subject"],
            body=shortlist_email["body"],
            company_name=company_name,
        )
        print("Send result:", send_result)
    else:
        print("(SEND_REAL_EMAILS is False -- skipping actual delivery)")

    # -----------------------------------------------------------------------
    # Agent 6: AI Interviewer -- can't run here (browser-only). Hardcoding a
    # plausible transcript in the EXACT shape Agent 6 would produce, so
    # Agent 5 gets realistic chained input instead of being tested alone.
    # -----------------------------------------------------------------------
    section("AGENT 6: AI Interviewer (skipped -- browser-only, using stand-in transcript)")

    flat_questions = (
        interview_questions["technical_questions"]
        + interview_questions["behavioral_questions"]
        + interview_questions["gap_focused_questions"]
    )

    # Stand-in answers -- deliberately mixed quality (not all excellent) so
    # Agent 5's scores below aren't suspiciously uniform.
    stand_in_answers = [
        "I'd use a token bucket algorithm backed by Redis, with per-key buckets that refill at a fixed rate.",
        "I once had a query doing a full table scan; adding a composite index on the filtered columns cut it from seconds to milliseconds.",
        "I'd use multi-AZ RDS with read replicas, and put services behind an ALB with auto-scaling groups.",
        "I pushed back on a teammate's approach once, we discussed tradeoffs in a doc, and ended up going with a hybrid of both ideas.",
        "Not really sure, I guess I'd just try to communicate more.",
        "I try to write things down and pair with people so knowledge isn't stuck in one head.",
        "I haven't used Kubernetes but I've run multi-container apps with Docker Compose in production.",
        "I mostly relied on managed AWS services so I didn't need full orchestration myself.",
    ]

    qa_pairs = [
        {"question": q, "answer_text": a, "answer_type": "speech"}
        for q, a in zip(flat_questions, stand_in_answers)
    ]
    print(f"Using {len(qa_pairs)} stand-in Q&A pairs as if Agent 6 had produced them.")

    # -----------------------------------------------------------------------
    # Agent 5: Answer Evaluator -- fed the stand-in transcript above
    # -----------------------------------------------------------------------
    section("AGENT 5: Answer Evaluator")

    evaluations = evaluate_answers_batch(qa_pairs=qa_pairs, job_title=parsed_jd["title"])
    for i, ev in enumerate(evaluations):
        print(f"\nQ{i + 1} evaluation:")
        print(json.dumps(ev, indent=2))

    # Aggregate a simple overall recommendation for Agent 7 -- average score,
    # then bucket it using the same rubric language Agent 5 uses.
    avg_score = sum(ev["score"] for ev in evaluations) / len(evaluations)
    if avg_score >= 70:
        overall_recommendation = "Strong answers overall - proceed"
    elif avg_score >= 50:
        overall_recommendation = "Adequate - probe further"
    else:
        overall_recommendation = "Weak - consider a red flag"

    print(f"\nAverage score across all answers: {avg_score:.1f}")
    print(f"Overall recommendation fed to Agent 7: '{overall_recommendation}'")

    # -----------------------------------------------------------------------
    # Agent 7: Scheduler -- fed the real aggregated recommendation above
    # -----------------------------------------------------------------------
    section("AGENT 7: Scheduler")

    next_step = decide_next_step(recommendation=overall_recommendation, role_level=role_level)
    print(f"Rule-based decision: {next_step}")

    scheduling_record = schedule_next_step(session_id="test-session-001", next_step=next_step)
    print("Scheduling record written to MongoDB:", scheduling_record)

    next_step_email = generate_next_step_email(
        candidate_name=candidate_name,
        company_name=company_name,
        next_step=next_step,
        job_title=parsed_jd["title"],
    )
    print(json.dumps(next_step_email, indent=2))

    if SEND_REAL_EMAILS:
        send_result = send_shortlist_email(
            to_email=TEST_RECIPIENT_EMAIL,
            subject=next_step_email["subject"],
            body=next_step_email["body"],
            company_name=company_name,
        )
        print("Send result:", send_result)
    else:
        print("(SEND_REAL_EMAILS is False -- skipping actual delivery)")

    section("PIPELINE COMPLETE")
    print(f"Candidate: {candidate_name}")
    print(f"Role: {parsed_jd['title']}")
    print(f"Resume match score: {screening_result['match_score']}")
    print(f"Average interview score: {avg_score:.1f}")
    print(f"Final decision: {next_step}")


if __name__ == "__main__":
    main()