"""
state.py
--------
Centralized TypedDict state schema for TalentNode's LangGraph workflows.
"""

from typing import Any, Optional, TypedDict


class RecruitmentState(TypedDict, total=False):
    # Identifiers & Tenancy
    thread_id: str
    org_id: str
    job_id: str
    candidate_id: str
    application_id: str

    # Job Context
    job_title: str
    role_level: str
    required_skills: list[str]
    preferred_skills: list[str]
    min_experience_years: Optional[int]
    jd_text: str
    parsed_jd: Optional[dict[str, Any]]

    # Resume & Candidate Context
    candidate_name: str
    candidate_email: str
    resume_text: str
    parsed_resume: Optional[dict[str, Any]]

    # Matching & Screening
    match_report: Optional[dict[str, Any]]
    screening_summary: Optional[dict[str, Any]]
    incomplete_info: bool

    # Human-in-the-Loop Gate 1: HR Review
    hr_review_approved: Optional[bool]
    hr_review_notes: Optional[str]
    hr_reviewer_id: Optional[str]

    # Interview & Feedback
    interview_questions: Optional[dict[str, Any]]
    interview_schedule: Optional[dict[str, Any]]
    qa_pairs: list[dict[str, Any]]
    human_feedback: list[dict[str, Any]]

    # Decision Support & Human-in-the-Loop Gate 2
    evaluations: list[dict[str, Any]]
    feedback_summary: Optional[dict[str, Any]]
    decision_report: Optional[dict[str, Any]]
    final_human_decision: Optional[str]  # "hire" | "hold" | "reject"
    final_decision_by: Optional[str]

    # Communication & Audit
    email_draft: Optional[dict[str, Any]]
    email_sent: bool
    stage: str
    execution_log: list[dict[str, Any]]
    error: Optional[str]
    retry_count: int

