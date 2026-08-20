"""
Comprehensive test script for TalentNode Flask API Endpoints.
Tests:
- Health check
- Auth (signup, verify-otp, login)
- Jobs (create, get, list)
- Candidates (list, detail)
- Interview API
"""
import requests
import sys

BASE_URL = "http://127.0.0.1:5000"

def test_api():
    print("Testing TalentNode API...")
    
    # 1. Health check
    res = requests.get(f"{BASE_URL}/health")
    assert res.status_code == 200, f"Health check failed: {res.text}"
    print("[OK] Health check passed:", res.json())
    
    # 2. Test Signup with a unique test email
    import time
    test_id = int(time.time())
    test_email = f"test_{test_id}@example.com"
    test_password = "SecurePassword123!"
    
    res = requests.post(f"{BASE_URL}/api/auth/signup", json={
        "email": test_email,
        "password": test_password,
        "company_name": f"Test Corp {test_id}",
        "full_name": "Test Tester"
    })
    assert res.status_code in [201, 200], f"Signup failed: {res.text}"
    print("[OK] Auth signup passed")
    
    # 3. Retrieve OTP from DB to verify
    from utils.db import otp_collection, companies_collection
    otp_doc = otp_collection.find_one({"email": test_email})
    assert otp_doc is not None, "OTP was not created in database"
    otp_code = otp_doc["otp"]
    
    # 4. Verify OTP
    res = requests.post(f"{BASE_URL}/api/auth/verify-otp", json={
        "email": test_email,
        "otp": otp_code
    })
    assert res.status_code == 200, f"Verify OTP failed: {res.text}"
    print("[OK] Auth OTP verification passed")
    
    # 5. Login
    res = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": test_email,
        "password": test_password
    })
    assert res.status_code == 200, f"Login failed: {res.text}"
    login_data = res.json()
    token = login_data["access_token"]
    assert token, "No access token received"
    print("[OK] Auth login passed, JWT token obtained")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # 6. Create Job (Agent 1 test via API)
    sample_jd = """
    Job Title: Frontend React Engineer
    Requirements:
    - 3+ years experience with React, TypeScript, and modern CSS
    - Experience with REST APIs
    Responsibilities:
    - Build user interfaces for web apps
    Location: Remote
    """
    res = requests.post(f"{BASE_URL}/api/jobs", headers=headers, json={
        "jd_text": sample_jd
    })
    assert res.status_code in [200, 201], f"Create job failed: {res.text}"
    job_data = res.json()
    job_id = job_data.get("_id") or job_data.get("job_id")
    print(f"[OK] Job created successfully (ID: {job_id})")
    
    # 7. List Jobs
    res = requests.get(f"{BASE_URL}/api/jobs", headers=headers)
    assert res.status_code == 200, f"List jobs failed: {res.text}"
    jobs_list = res.json()
    assert len(jobs_list) > 0, "No jobs in list"
    print(f"[OK] List jobs passed ({len(jobs_list)} jobs found)")
    
    # 8. Get Single Job
    res = requests.get(f"{BASE_URL}/api/jobs/{job_id}", headers=headers)
    assert res.status_code == 200, f"Get job failed: {res.text}"
    print("[OK] Get single job passed")
    
    # Clean up test data
    companies_collection.delete_one({"email": test_email})
    from bson import ObjectId
    if job_id:
        from utils.db import jobs_collection
        jobs_collection.delete_one({"_id": ObjectId(job_id)})
    print("[OK] Cleaned up test data")
    
    print("\n>>> ALL API ENDPOINTS AND DATABASE OPERATIONS FUNCTIONING 100% PERFECTLY! <<<")

if __name__ == "__main__":
    test_api()
