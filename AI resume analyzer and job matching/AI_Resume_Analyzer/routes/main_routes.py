"""
Main Application Routes (User Dashboard, Resume Upload, AI Analysis, Jobs & Skill Gap).
"""

import json
import os
import uuid
from collections import Counter
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from config import Config
from models.db import execute_insert, execute_query, get_connection, query_all, query_one
from routes.auth_routes import login_required
from services.github_service import resolve_github_projects
from services.job_matcher import match_resume_to_jobs
from services.resume_parser import parse_resume
from services.resume_scorer import score_resume
from services.skill_extractor import extract_skills

main_bp = Blueprint("main", __name__)


def _allowed_pdf(filename: str) -> bool:
    """Check filename has .pdf extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def _is_valid_pdf_signature(file_path: str) -> bool:
    """Verify the uploaded file actually starts with the %PDF- magic bytes."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(5)
        return header == b"%PDF-"
    except Exception:
        return False


def _fetch_active_jobs_with_skills() -> list:
    """Load all active jobs along with their required and preferred skills."""
    jobs = query_all("SELECT * FROM jobs WHERE is_active = 1 ORDER BY created_at DESC")
    if not jobs:
        return []

    skills_rows = query_all("SELECT job_id, skill_name, importance FROM job_skills")
    skills_by_job = {}
    for row in skills_rows:
        bucket = skills_by_job.setdefault(row["job_id"], {"required": [], "preferred": []})
        bucket[row["importance"]].append(row["skill_name"])

    for job in jobs:
        job_skills = skills_by_job.get(job["job_id"], {"required": [], "preferred": []})
        job["required_skills"] = job_skills["required"]
        job["preferred_skills"] = job_skills["preferred"]

    return jobs


@main_bp.route("/")
def index():
    """Render modern landing page."""
    stats = {
        "jobs_count": (query_one("SELECT COUNT(*) AS cnt FROM jobs WHERE is_active = 1") or {}).get("cnt", 0),
        "users_count": (query_one("SELECT COUNT(*) AS cnt FROM users") or {}).get("cnt", 0),
        "analyses_count": (query_one("SELECT COUNT(*) AS cnt FROM resume_analysis") or {}).get("cnt", 0),
    }
    featured_jobs = _fetch_active_jobs_with_skills()[:3]
    return render_template("index.html", stats=stats, featured_jobs=featured_jobs)


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Render user dashboard with resume score, skills, Chart.js data, jobs & history."""
    user_id = session["user_id"]

    history = query_all(
        """
        SELECT ra.*, r.original_filename, r.candidate_name, r.uploaded_at,
               j.title AS top_job_title, j.company AS top_job_company
        FROM resume_analysis ra
        JOIN resumes r ON ra.resume_id = r.resume_id
        LEFT JOIN jobs j ON ra.top_matched_job_id = j.job_id
        WHERE ra.user_id = %s
        ORDER BY ra.analyzed_at DESC
        """,
        (user_id,),
    )

    latest = history[0] if history else None
    latest_skills = []
    category_counts = {}
    matched_jobs = []
    recommendations = []

    if latest:
        latest_skills = query_all(
            "SELECT * FROM extracted_skills WHERE resume_id = %s ORDER BY skill_category, skill_name",
            (latest["resume_id"],),
        )
        category_counts = dict(Counter(s["skill_category"] for s in latest_skills))
        matched_jobs = json.loads(latest["matched_jobs_json"] or "[]")
        recommendations = json.loads(latest["recommendations_json"] or "[]")

    return render_template(
        "dashboard.html",
        latest=latest,
        latest_skills=latest_skills,
        category_counts=category_counts,
        matched_jobs=matched_jobs[:5],
        recommendations=recommendations,
        history=history,
    )


@main_bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    """Handle PDF resume upload, run AI/NLP pipeline, and persist results."""
    user_id = session["user_id"]

    if request.method == "POST":
        if "resume_file" not in request.files:
            flash("No file selected. Please choose a PDF resume.", "danger")
            return redirect(request.url)

        file = request.files["resume_file"]
        if not file or not file.filename:
            flash("No file selected. Please choose a PDF resume.", "danger")
            return redirect(request.url)

        if not _allowed_pdf(file.filename):
            flash("Invalid file format. Only PDF (.pdf) resumes are allowed.", "danger")
            return redirect(request.url)

        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        original_filename = secure_filename(file.filename)
        stored_filename = f"{user_id}_{uuid.uuid4().hex}.pdf"
        save_path = os.path.join(Config.UPLOAD_FOLDER, stored_filename)
        file.save(save_path)

        # Security check: verify magic bytes
        if not _is_valid_pdf_signature(save_path):
            os.remove(save_path)
            flash("Uploaded file is not a valid PDF document.", "danger")
            return redirect(request.url)

        file_size_kb = max(1, os.path.getsize(save_path) // 1024)

        # 1. Parse PDF text & structured resume sections
        parsed = parse_resume(save_path)
        if len(parsed["raw_text"]) < 30:
            os.remove(save_path)
            flash(
                "Could not extract readable text from this PDF (it may be a scanned image). "
                "Please upload a text-based PDF resume.",
                "danger",
            )
            return redirect(request.url)

        # 2. NLP Skill Extraction
        skills = extract_skills(parsed["raw_text"])

        # 3. AI Resume Scoring
        score_report = score_resume(parsed, skills)

        # 4. TF-IDF + Cosine Similarity Job Matching
        active_jobs = _fetch_active_jobs_with_skills()
        matched_jobs = match_resume_to_jobs(parsed["raw_text"], skills, active_jobs)
        top_job = matched_jobs[0] if matched_jobs else None

        # 5. Match Mentioned Resume Projects with Live GitHub Repositories
        github_data = resolve_github_projects(
            parsed["raw_text"],
            parsed["projects_text"],
            pdf_links=parsed.get("pdf_links"),
        )

        # 6. Persist everything inside a database transaction
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO resumes (
                        user_id, original_filename, stored_filename, file_size_kb,
                        raw_text, candidate_name, candidate_email, candidate_phone,
                        education_text, experience_text, projects_text, certifications_text,
                        github_url, github_projects_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        original_filename,
                        stored_filename,
                        file_size_kb,
                        parsed["raw_text"],
                        parsed["candidate_name"],
                        parsed["candidate_email"],
                        parsed["candidate_phone"],
                        parsed["education_text"],
                        parsed["experience_text"],
                        parsed["projects_text"],
                        parsed["certifications_text"],
                        github_data.get("github_url") or None,
                        json.dumps(github_data),
                    ),
                )
                resume_id = cursor.lastrowid

                for skill in skills:
                    cursor.execute(
                        """
                        INSERT INTO extracted_skills (resume_id, skill_name, skill_category, confidence_score)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            resume_id,
                            skill["skill_name"],
                            skill["skill_category"],
                            skill["confidence_score"],
                        ),
                    )

                cursor.execute(
                    """
                    INSERT INTO resume_analysis (
                        resume_id, user_id, overall_score, skills_score, education_score,
                        experience_score, projects_score, certifications_score, completeness_score,
                        total_skills_count, top_matched_job_id, top_match_percentage,
                        matched_jobs_json, recommendations_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        resume_id,
                        user_id,
                        score_report["overall_score"],
                        score_report["skills_score"],
                        score_report["education_score"],
                        score_report["experience_score"],
                        score_report["projects_score"],
                        score_report["certifications_score"],
                        score_report["completeness_score"],
                        len(skills),
                        top_job["job_id"] if top_job else None,
                        top_job["match_percentage"] if top_job else 0.0,
                        json.dumps(matched_jobs),
                        json.dumps(score_report["recommendations"]),
                    ),
                )
                analysis_id = cursor.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            if os.path.exists(save_path):
                os.remove(save_path)
            raise
        finally:
            conn.close()

        flash("Resume analyzed successfully!", "success")
        return redirect(url_for("main.analysis_detail", analysis_id=analysis_id))

    recent_resumes = query_all(
        """
        SELECT r.resume_id, r.original_filename, r.file_size_kb, r.uploaded_at,
               ra.analysis_id, ra.overall_score, ra.total_skills_count
        FROM resumes r
        LEFT JOIN resume_analysis ra ON r.resume_id = ra.resume_id
        WHERE r.user_id = %s
        ORDER BY r.uploaded_at DESC
        """,
        (user_id,),
    )
    return render_template("upload.html", recent_resumes=recent_resumes)


@main_bp.route("/analysis/<int:analysis_id>")
@login_required
def analysis_detail(analysis_id: int):
    """Display comprehensive AI analysis report, score breakdown, and job matches."""
    user_id = session["user_id"]
    record = query_one(
        """
        SELECT ra.*, r.original_filename, r.file_size_kb, r.raw_text,
               r.candidate_name, r.candidate_email, r.candidate_phone,
               r.education_text, r.experience_text, r.projects_text,
               r.certifications_text, r.github_url, r.github_projects_json, r.uploaded_at
        FROM resume_analysis ra
        JOIN resumes r ON ra.resume_id = r.resume_id
        WHERE ra.analysis_id = %s AND ra.user_id = %s
        """,
        (analysis_id, user_id),
    )

    if not record:
        flash("Analysis report not found or access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    skills = query_all(
        "SELECT * FROM extracted_skills WHERE resume_id = %s ORDER BY skill_category, skill_name",
        (record["resume_id"],),
    )
    skills_by_category = {}
    for s in skills:
        skills_by_category.setdefault(s["skill_category"], []).append(s)

    category_counts = {cat: len(items) for cat, items in skills_by_category.items()}
    matched_jobs = json.loads(record["matched_jobs_json"] or "[]")
    recommendations = json.loads(record["recommendations_json"] or "[]")

    if record.get("github_projects_json"):
        github_data = json.loads(record["github_projects_json"])
    else:
        github_data = resolve_github_projects(record["raw_text"], record["projects_text"])
        execute_query(
            "UPDATE resumes SET github_url = %s, github_projects_json = %s WHERE resume_id = %s",
            (github_data.get("github_url") or None, json.dumps(github_data), record["resume_id"]),
        )

    return render_template(
        "analysis_result.html",
        record=record,
        skills=skills,
        skills_by_category=skills_by_category,
        category_counts=category_counts,
        matched_jobs=matched_jobs,
        recommendations=recommendations,
        github_data=github_data,
    )


@main_bp.route("/analysis/<int:analysis_id>/github", methods=["POST"])
@login_required
def refresh_github_projects(analysis_id: int):
    """Connect or refresh GitHub repositories matched against the resume's mentioned projects."""
    user_id = session["user_id"]
    record = query_one(
        """
        SELECT ra.analysis_id, r.resume_id, r.raw_text, r.projects_text
        FROM resume_analysis ra
        JOIN resumes r ON ra.resume_id = r.resume_id
        WHERE ra.analysis_id = %s AND ra.user_id = %s
        """,
        (analysis_id, user_id),
    )
    if not record:
        flash("Analysis report not found or access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    username_override = request.form.get("github_username", "").strip()
    github_data = resolve_github_projects(
        record["raw_text"],
        record["projects_text"],
        username_override=username_override,
    )
    execute_query(
        "UPDATE resumes SET github_url = %s, github_projects_json = %s WHERE resume_id = %s",
        (github_data.get("github_url") or None, json.dumps(github_data), record["resume_id"]),
    )

    if github_data["api_status"] == "matched":
        matched_cnt = sum(1 for p in github_data["projects"] if p["matched"])
        flash(
            f"Fetched {github_data['total_public_repos']} public repos for @{github_data['github_username']} "
            f"({matched_cnt} project(s) matched directly).",
            "success",
        )
    elif github_data["api_status"] == "not_found":
        flash(f"GitHub user '@{github_data['github_username']}' was not found.", "warning")
    elif github_data["api_status"] == "no_github":
        flash("Please enter a GitHub username to fetch repositories.", "warning")
    else:
        flash(
            f"Connected @{github_data['github_username']}, though live repo details could not be loaded ({github_data['api_status']}).",
            "info",
        )

    return redirect(url_for("main.analysis_detail", analysis_id=analysis_id))


@main_bp.route("/resume/<int:resume_id>/delete", methods=["POST"])
@login_required
def delete_resume(resume_id: int):
    """Delete a user's uploaded resume and associated analysis records."""
    user_id = session["user_id"]
    resume = query_one(
        "SELECT resume_id, stored_filename FROM resumes WHERE resume_id = %s AND user_id = %s",
        (resume_id, user_id),
    )
    if not resume:
        flash("Resume not found or permission denied.", "danger")
        return redirect(url_for("main.dashboard"))

    execute_query("DELETE FROM resumes WHERE resume_id = %s AND user_id = %s", (resume_id, user_id))
    file_path = os.path.join(Config.UPLOAD_FOLDER, resume["stored_filename"])
    if os.path.exists(file_path):
        os.remove(file_path)

    flash("Resume and analysis deleted.", "info")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/jobs")
def jobs_list():
    """Browse active job roles, optionally matched against the logged-in user's latest resume."""
    search_q = request.args.get("q", "").strip().lower()
    job_type_filter = request.args.get("job_type", "").strip()

    jobs = _fetch_active_jobs_with_skills()

    if search_q:
        jobs = [
            j for j in jobs
            if search_q in j["title"].lower()
            or search_q in j["company"].lower()
            or search_q in j["description"].lower()
            or any(search_q in s.lower() for s in j["required_skills"] + j["preferred_skills"])
        ]

    if job_type_filter:
        jobs = [j for j in jobs if j["job_type"].lower() == job_type_filter.lower()]

    match_map = {}
    has_resume = False
    if session.get("user_id"):
        latest_resume = query_one(
            "SELECT resume_id, raw_text FROM resumes WHERE user_id = %s ORDER BY uploaded_at DESC LIMIT 1",
            (session["user_id"],),
        )
        if latest_resume and jobs:
            has_resume = True
            skills = query_all(
                "SELECT skill_name, skill_category, confidence_score FROM extracted_skills WHERE resume_id = %s",
                (latest_resume["resume_id"],),
            )
            matches = match_resume_to_jobs(latest_resume["raw_text"], skills, jobs)
            match_map = {m["job_id"]: m for m in matches}
            jobs.sort(key=lambda j: match_map.get(j["job_id"], {}).get("match_percentage", 0), reverse=True)

    return render_template(
        "jobs.html",
        jobs=jobs,
        match_map=match_map,
        has_resume=has_resume,
        search_q=request.args.get("q", ""),
        job_type_filter=job_type_filter,
    )


@main_bp.route("/jobs/<int:job_id>")
def job_detail(job_id: int):
    """Display full job details and live Skill Gap Analysis for the logged-in user."""
    job = query_one("SELECT * FROM jobs WHERE job_id = %s AND is_active = 1", (job_id,))
    if not job:
        flash("Job listing not found.", "danger")
        return redirect(url_for("main.jobs_list"))

    skill_rows = query_all(
        "SELECT skill_name, importance FROM job_skills WHERE job_id = %s",
        (job_id,),
    )
    job["required_skills"] = [r["skill_name"] for r in skill_rows if r["importance"] == "required"]
    job["preferred_skills"] = [r["skill_name"] for r in skill_rows if r["importance"] == "preferred"]

    match_info = None
    if session.get("user_id"):
        latest_resume = query_one(
            "SELECT resume_id, raw_text, original_filename FROM resumes WHERE user_id = %s ORDER BY uploaded_at DESC LIMIT 1",
            (session["user_id"],),
        )
        if latest_resume:
            skills = query_all(
                "SELECT skill_name, skill_category, confidence_score FROM extracted_skills WHERE resume_id = %s",
                (latest_resume["resume_id"],),
            )
            results = match_resume_to_jobs(latest_resume["raw_text"], skills, [job])
            if results:
                match_info = results[0]
                match_info["resume_filename"] = latest_resume["original_filename"]

    return render_template("job_detail.html", job=job, match_info=match_info)
