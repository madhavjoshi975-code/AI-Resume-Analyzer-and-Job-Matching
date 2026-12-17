"""
End-to-End Integration Test Suite for ResumeAI (Flask + MySQL + AI/ML).
Tests database initialization, auth, PDF upload & rejection, AI analysis,
jobs & skill gap pages, and admin CRUD routes.
"""

import io
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from config import Config
from models.db import execute_query, get_active_backend, query_all, query_one


def run_e2e_tests():
    app = create_app(initialize_db=True)
    app.config["TESTING"] = True

    # 1. Verify all 7 tables and seed data exist
    backend = get_active_backend()
    if backend == "sqlite":
        tables = [row["name"] for row in query_all("SELECT name FROM sqlite_master WHERE type='table'")]
    else:
        tables = [row[f"Tables_in_{Config.DB_NAME}"] for row in query_all("SHOW TABLES")]
    expected_tables = {"users", "resumes", "extracted_skills", "jobs", "job_skills", "resume_analysis", "admin"}
    assert expected_tables.issubset(set(tables)), f"Missing tables: {expected_tables - set(tables)}"

    jobs_count = query_one("SELECT COUNT(*) AS cnt FROM jobs")["cnt"]
    assert jobs_count >= 15, f"Expected >= 15 seeded jobs, got {jobs_count}"
    print(f"[PASS] All 7 {backend.upper()} tables verified; {jobs_count} jobs seeded.")

    client = app.test_client()

    # 2. Landing page & protected route redirect check
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Resume" in resp.data

    resp_unauth = client.get("/dashboard", follow_redirects=False)
    assert resp_unauth.status_code == 302
    assert "/login" in resp_unauth.headers["Location"]
    print("[PASS] Landing page & auth guard verified.")

    # 3. Register & Login test user
    test_email = "e2e_student@example.com"
    execute_query("DELETE FROM users WHERE email = %s", (test_email,))

    resp_reg = client.post(
        "/register",
        data={
            "full_name": "E2E Test Student",
            "email": test_email,
            "phone": "9876543210",
            "headline": "B.Tech CSE",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert resp_reg.status_code == 200
    assert b"Registration successful" in resp_reg.data

    resp_login_page = client.get("/login")
    assert b"Forgot Password?" in resp_login_page.data

    resp_login = client.post(
        "/login",
        data={"email": test_email, "password": "Password123"},
        follow_redirects=True,
    )
    assert resp_login.status_code == 200
    assert b"Candidate Dashboard" in resp_login.data
    print("[PASS] User registration & login verified.")

    # 3b. Forgot Password & Reset Password flow
    client.get("/logout", follow_redirects=True)
    resp_forgot = client.post(
        "/forgot-password",
        data={"email": test_email},
        follow_redirects=True,
    )
    assert resp_forgot.status_code == 200
    assert b"Reset My Password Now" in resp_forgot.data

    import re as _re
    m_token = _re.search(rb"/reset-password/([^\"']+)", resp_forgot.data)
    assert m_token is not None, "Reset token link missing in forgot-password response"
    reset_token = m_token.group(1).decode("utf-8")

    resp_reset = client.post(
        f"/reset-password/{reset_token}",
        data={"password": "NewPassword456", "confirm_password": "NewPassword456"},
        follow_redirects=True,
    )
    assert resp_reset.status_code == 200
    assert b"password has been reset successfully" in resp_reset.data

    # Reuse of already-consumed token must be rejected
    resp_reuse = client.get(f"/reset-password/{reset_token}", follow_redirects=True)
    assert b"invalid or has expired" in resp_reuse.data

    # Log in with the new password
    resp_relogin = client.post(
        "/login",
        data={"email": test_email, "password": "NewPassword456"},
        follow_redirects=True,
    )
    assert b"Candidate Dashboard" in resp_relogin.data
    print("[PASS] Forgot password, token reset, single-use check & relogin verified.")

    # 4. Reject invalid non-PDF upload & spoofed PDF upload
    resp_bad_ext = client.post(
        "/upload",
        data={"resume_file": (io.BytesIO(b"hello world"), "notes.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Invalid file format" in resp_bad_ext.data

    resp_fake_pdf = client.post(
        "/upload",
        data={"resume_file": (io.BytesIO(b"not a real pdf"), "fake.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"not a valid PDF document" in resp_fake_pdf.data
    print("[PASS] Invalid & spoofed PDF upload rejection verified.")

    # 5. Upload real sample PDF resume & verify AI analysis
    sample_pdf_path = os.path.join(os.path.dirname(__file__), "..", "datasets", "sample_resume_rahul_sharma.pdf")
    with open(sample_pdf_path, "rb") as pdf_f:
        resp_upload = client.post(
            "/upload",
            data={"resume_file": (pdf_f, "sample_resume_rahul_sharma.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
    assert resp_upload.status_code == 200
    assert b"Resume analyzed successfully" in resp_upload.data
    assert b"Rahul Sharma" in resp_upload.data
    assert b"Scikit-learn" in resp_upload.data
    assert b"GitHub Projects Connected to Resume" in resp_upload.data
    assert b"AI-Based Resume Analyzer and Job Matching System" in resp_upload.data
    print("[PASS] Real PDF upload, NLP extraction, scoring, job & GitHub project matching verified.")

    # 6. Check Dashboard, Jobs, and Job Detail Skill Gap pages
    assert client.get("/dashboard").status_code == 200
    assert client.get("/jobs?q=Python").status_code == 200
    first_job = query_one("SELECT job_id FROM jobs LIMIT 1")
    resp_job_detail = client.get(f"/jobs/{first_job['job_id']}")
    assert resp_job_detail.status_code == 200
    assert b"Personalized Skill Gap Analysis" in resp_job_detail.data
    print("[PASS] Dashboard, Jobs search, and Skill Gap detail pages verified.")

    # 7. Admin Login & Job CRUD
    resp_admin_login = client.post(
        "/admin/login",
        data={"username": Config.DEFAULT_ADMIN_USERNAME, "password": Config.DEFAULT_ADMIN_PASSWORD},
        follow_redirects=True,
    )
    assert resp_admin_login.status_code == 200
    assert b"Admin Control Panel" in resp_admin_login.data

    resp_add_job = client.post(
        "/admin/jobs/add",
        data={
            "title": "E2E Temp ML Role",
            "company": "TestCorp",
            "location": "Remote",
            "job_type": "Internship",
            "experience_level": "Fresher",
            "salary_range": "25k/month",
            "education_required": "B.Tech CS",
            "required_skills": "Python, Flask, MySQL",
            "preferred_skills": "Docker",
            "description": "Temporary test job listing.",
            "is_active": "on",
        },
        follow_redirects=True,
    )
    assert b"added successfully" in resp_add_job.data
    temp_job = query_one("SELECT job_id FROM jobs WHERE title = %s", ("E2E Temp ML Role",))
    assert temp_job is not None

    resp_edit_job = client.post(
        f"/admin/jobs/edit/{temp_job['job_id']}",
        data={
            "title": "E2E Temp ML Role Updated",
            "company": "TestCorp",
            "location": "Remote",
            "job_type": "Full-Time",
            "experience_level": "Fresher",
            "salary_range": "6 LPA",
            "education_required": "B.Tech CS",
            "required_skills": "Python, Flask, MySQL, Scikit-learn",
            "preferred_skills": "Docker",
            "description": "Updated temporary test job listing.",
            "is_active": "on",
        },
        follow_redirects=True,
    )
    assert b"updated successfully" in resp_edit_job.data

    assert client.get("/admin/users").status_code == 200

    resp_del_job = client.post(f"/admin/jobs/delete/{temp_job['job_id']}", follow_redirects=True)
    assert b"Job listing deleted" in resp_del_job.data
    print("[PASS] Admin login, Add/Edit/Delete job, and View Users verified.")

    # Cleanup uploaded file and test user
    user_row = query_one("SELECT user_id FROM users WHERE email = %s", (test_email,))
    if user_row:
        resumes = query_all("SELECT stored_filename FROM resumes WHERE user_id = %s", (user_row["user_id"],))
        for r in resumes:
            fpath = os.path.join(Config.UPLOAD_FOLDER, r["stored_filename"])
            if os.path.exists(fpath):
                os.remove(fpath)
        execute_query("DELETE FROM users WHERE user_id = %s", (user_row["user_id"],))

    print("ALL END-TO-END FLASK + MYSQL TESTS PASSED!")


if __name__ == "__main__":
    run_e2e_tests()
