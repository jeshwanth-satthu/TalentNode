"""
test_platform.py
----------------
Comprehensive automated test suite covering:
- Auth & RBAC (hr_admin, hiring_manager, super_admin, candidate)
- Tenant isolation & Super Admin access
- Job CRUD & File Validation
- LangGraph screening & evaluation workflows (with HITL interrupt/resume)
- Analytics, Global Search, AI Assistant, Interviews & Email Approval Gate
"""

import io
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timezone
import bcrypt
from bson import ObjectId
from app import app
from utils.db import candidates_collection, jobs_collection
from utils.file_extractor import extract_text_from_file
from werkzeug.datastructures import FileStorage


class TalentNodePlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()
        demo_job_id = ObjectId("65f000000000000000000001")
        if not jobs_collection.find_one({"_id": demo_job_id}):
            jobs_collection.insert_one({
                "_id": demo_job_id,
                "job_title": "Senior Full-Stack Engineer",
                "company_id": "65f000000000000000000000",
                "company_name": "TalentNode Demo Corp",
                "required_skills": ["Python", "React"],
                "status": "active",
                "candidates_count": 2,
                "created_at": datetime.now(timezone.utc),
            })

        cand_pw = bcrypt.hashpw(b"Candidate123!", bcrypt.gensalt()).decode("utf-8")
        test_cands = [
            {
                "_id": ObjectId("65f000000000000000000012"),
                "company_id": "65f000000000000000000000",
                "job_id": str(demo_job_id),
                "candidate_name": "Arjun Sharma",
                "candidate_email": "arjun.sharma@example.com",
                "password": cand_pw,
                "resume_text": "Senior Python Developer with 6+ years experience in FastAPI, React, Docker, and SQL.",
                "match_score": 94,
                "matched_skills": ["Python", "FastAPI", "React"],
                "missing_skills": [],
                "status": "interview_ready",
                "interview_questions": {"technical_questions": ["Explain FastAPI."]},
                "created_at": datetime.now(timezone.utc),
            },
            {
                "_id": ObjectId("65f000000000000000000014"),
                "company_id": "65f000000000000000000000",
                "job_id": str(demo_job_id),
                "candidate_name": "Rahul Verma",
                "candidate_email": "rahul.verma@example.com",
                "password": cand_pw,
                "match_score": 24,
                "matched_skills": ["HTML"],
                "missing_skills": ["Python"],
                "status": "rejected",
                "interview_questions": {"technical_questions": ["Explain HTML."]},
                "created_at": datetime.now(timezone.utc),
            },
        ]
        for tc in test_cands:
            candidates_collection.delete_one({"_id": tc["_id"]})
            candidates_collection.insert_one(tc)

    def _login(self, email, password):
        res = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(res.status_code, 200, res.get_json())
        return res.get_json()

    def test_01_health_check(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "ok")

    def test_02_rbac_super_admin_vs_hr_admin_vs_candidate(self):
        hr = self._login("demo@talentnode.com", "Password123!")
        sa = self._login("superadmin@talentnode.com", "Admin123!")
        cand = self._login("arjun.sharma@example.com", "Candidate123!")

        # HR Admin cannot access Super Admin metrics
        r1 = self.client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {hr['access_token']}"})
        self.assertEqual(r1.status_code, 403)

        # Super Admin can access Super Admin metrics
        r2 = self.client.get("/api/admin/metrics", headers={"Authorization": f"Bearer {sa['access_token']}"})
        self.assertEqual(r2.status_code, 200)
        self.assertIn("total_organizations", r2.get_json())

        # Candidate cannot access recruiter analytics or recruiter endpoints
        r3 = self.client.get("/api/analytics/overview", headers={"Authorization": f"Bearer {cand['access_token']}"})
        self.assertEqual(r3.status_code, 403)
        r4 = self.client.get("/api/candidates", headers={"Authorization": f"Bearer {cand['access_token']}"})
        self.assertEqual(r4.status_code, 403)
        r5 = self.client.post("/api/jobs", json={"jd_text": "Python dev"}, headers={"Authorization": f"Bearer {cand['access_token']}"})
        self.assertEqual(r5.status_code, 403)

        # Backdoor password must be rejected
        bad_login = self.client.post("/api/auth/login", json={"email": "arjun.sharma@example.com", "password": "Password123!"})
        self.assertEqual(bad_login.status_code, 401)

    def test_03_rejected_candidate_and_replay_blocked_from_interview(self):
        rahul = self._login("rahul.verma@example.com", "Candidate123!")
        self.assertFalse(rahul["interview_eligible"])
        r = self.client.get(f"/interview/{rahul['candidate_id']}")
        self.assertEqual(r.status_code, 403)
        rq = self.client.get(f"/api/interview/{rahul['candidate_id']}/questions")
        self.assertEqual(rq.status_code, 403)
        rc = self.client.post(f"/api/interview/{rahul['candidate_id']}/complete", json={"qa_pairs": [{"question": "q", "answer_text": "a", "answer_type": "text"}]})
        self.assertEqual(rc.status_code, 403)

        # Verify answer_evaluator accepts answer_type="text" without raising ValueError
        from agents.answer_evaluator import evaluate_answer
        with patch("agents.answer_evaluator.llm") as mock_llm:
            mock_llm.invoke.return_value = type("Resp", (), {"content": '{"score": 85, "reasoning": "Clear", "recommendation": "Strong"}'})()
            ev = evaluate_answer("Explain REST?", "REST uses stateless HTTP resources.", "text", "Backend Engineer")
            self.assertEqual(ev["score"], 85)

    def test_04_file_validation_security(self):
        # Unsupported extension
        bad_ext = FileStorage(stream=io.BytesIO(b"hello"), filename="malware.exe")
        res1 = extract_text_from_file(bad_ext)
        self.assertFalse(res1["success"])

        # Spoofed PDF magic bytes
        bad_pdf = FileStorage(stream=io.BytesIO(b"NOT_A_PDF"), filename="fake.pdf")
        res2 = extract_text_from_file(bad_pdf)
        self.assertFalse(res2["success"])

        # Valid TXT with SHA-256 hash
        good_txt = FileStorage(stream=io.BytesIO(b"Senior Python Engineer with 6 years FastAPI"), filename="cv.txt")
        res3 = extract_text_from_file(good_txt)
        self.assertTrue(res3["success"])
        self.assertEqual(len(res3["file_hash"]), 64)

    def test_05_job_crud_and_analytics_search_assistant(self):
        hr = self._login("demo@talentnode.com", "Password123!")
        headers = {"Authorization": f"Bearer {hr['access_token']}"}

        # Update existing demo job
        upd = self.client.patch(
            "/api/jobs/65f000000000000000000001",
            json={"location": "Remote (Global)"},
            headers=headers,
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.get_json()["job"]["location"], "Remote (Global)")

        # Analytics overview & bottlenecks
        an = self.client.get("/api/analytics/overview", headers=headers)
        self.assertEqual(an.status_code, 200)
        self.assertGreaterEqual(an.get_json()["summary"]["total_applications"], 2)

        # Global search
        sr = self.client.get("/api/search?q=Arjun", headers=headers)
        self.assertEqual(sr.status_code, 200)
        self.assertTrue(any("Arjun" in c["candidate_name"] for c in sr.get_json()["candidates"]))

        # AI Assistant grounded DB query
        ast = self.client.post(
            "/api/assistant/query",
            json={"query": "Find the top five Python candidates"},
            headers=headers,
        )
        self.assertEqual(ast.status_code, 200)
        self.assertGreater(len(ast.get_json()["candidates"]), 0)

    def test_06_langgraph_workflow_hitl_interrupt_and_resume(self):
        hr = self._login("demo@talentnode.com", "Password123!")
        headers = {"Authorization": f"Bearer {hr['access_token']}"}

        mock_screen = {
            "match_score": 88,
            "matched_skills": ["Python", "React"],
            "missing_skills": ["Docker"],
            "experience_match": "Meets bar",
            "reasoning": "Strong full-stack match",
            "recommendation": "Strong candidate",
        }
        mock_qs = {
            "technical_questions": ["Explain React reconciliation."],
            "behavioral_questions": ["Describe a production incident."],
            "gap_focused_questions": ["How would you learn Docker?"],
        }

        with patch("graph.nodes.screen_resume", return_value=mock_screen), \
             patch("graph.nodes.generate_interview_questions", return_value=mock_qs), \
             patch("graph.nodes.invoke_json_with_retry", return_value={"skills": ["Python"], "consistency_flags": []}):

            # 1. Start screening workflow -> should pause at hr_review_gate
            start_res = self.client.post(
                "/api/workflows/screen",
                json={"candidate_id": "65f000000000000000000012"},
                headers=headers,
            )
            self.assertEqual(start_res.status_code, 200, start_res.get_json())
            data = start_res.get_json()
            self.assertTrue(data["interrupted"])
            self.assertIn("hr_review_gate", data["next_nodes"])

            # 2. Resume with HR approval -> generates questions, schedules, drafts email
            resume_res = self.client.post(
                f"/api/workflows/{data['thread_id']}/resume",
                json={"approved": True, "notes": "Approved for voice interview"},
                headers=headers,
            )
            self.assertEqual(resume_res.status_code, 200, resume_res.get_json())
            rdata = resume_res.get_json()
            self.assertFalse(rdata["interrupted"])
            self.assertEqual(rdata["email_draft"]["status"], "draft")

    def test_07_interviews_feedback_and_email_approval(self):
        hr = self._login("demo@talentnode.com", "Password123!")
        headers = {"Authorization": f"Bearer {hr['access_token']}"}

        # Schedule interview
        sch = self.client.post(
            "/api/interviews",
            json={"candidate_id": "65f000000000000000000012", "mode": "human", "interviewer_names": ["Alex"]},
            headers=headers,
        )
        self.assertEqual(sch.status_code, 201)
        iv_id = sch.get_json()["interview"]["_id"]

        # Submit feedback & summarize
        fb = self.client.post(
            f"/api/interviews/{iv_id}/feedback",
            json={"technical_score": 9, "communication_score": 8, "problem_solving_score": 9, "comments": "Great architecture depth"},
            headers=headers,
        )
        self.assertEqual(fb.status_code, 201)

        sm = self.client.post(f"/api/interviews/{iv_id}/summarize", headers=headers)
        self.assertEqual(sm.status_code, 200)
        self.assertEqual(sm.get_json()["count"], 1)

        # Draft & approve email
        dr = self.client.post(
            "/api/emails/draft",
            json={"recipient": "arjun.sharma@example.com", "subject": "Next Steps", "body": "Welcome!"},
            headers=headers,
        )
        self.assertEqual(dr.status_code, 201)
        eid = dr.get_json()["email"]["_id"]

        ap = self.client.post(f"/api/emails/{eid}/approve-send", headers=headers)
        self.assertEqual(ap.status_code, 200)
        self.assertEqual(ap.get_json()["email"]["status"], "sent")


if __name__ == "__main__":
    unittest.main()

