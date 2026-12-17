"""
Admin Panel Routes.

Protected routes for administrators to manage job listings, update required
skills, monitor registered users, and inspect system analytics.
"""

from functools import wraps
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from models.db import execute_query, get_connection, query_all, query_one

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view_func):
    """Decorator to protect admin-only routes."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Administrator login required.", "warning")
            return redirect(url_for("admin.admin_login"))
        return view_func(*args, **kwargs)
    return wrapped


def _parse_skills_csv(raw: str) -> list:
    """Split comma-separated skill names cleanly and deduplicate preserving order."""
    seen = set()
    result = []
    for part in (raw or "").split(","):
        cleaned = part.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


@admin_bp.route("/login", methods=["GET", "POST"])
def admin_login():
    """Authenticate an administrator using username or email."""
    if session.get("admin_id"):
        return redirect(url_for("admin.admin_dashboard"))

    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin = query_one(
            "SELECT * FROM admin WHERE username = %s OR email = %s",
            (identifier, identifier),
        )
        if not admin or not check_password_hash(admin["password_hash"], password):
            flash("Invalid admin credentials.", "danger")
            return render_template("admin_login.html")

        session.permanent = True
        session["admin_id"] = admin["admin_id"]
        session["admin_name"] = admin["full_name"]
        flash(f"Signed in as Admin ({admin['full_name']}).", "success")
        return redirect(url_for("admin.admin_dashboard"))

    return render_template("admin_login.html")


@admin_bp.route("/logout")
def admin_logout():
    """Log out administrator session."""
    session.pop("admin_id", None)
    session.pop("admin_name", None)
    flash("Admin signed out.", "info")
    return redirect(url_for("admin.admin_login"))


@admin_bp.route("/dashboard")
@admin_required
def admin_dashboard():
    """Admin overview showing platform KPIs and job management table."""
    stats = {
        "total_users": (query_one("SELECT COUNT(*) AS cnt FROM users") or {}).get("cnt", 0),
        "total_resumes": (query_one("SELECT COUNT(*) AS cnt FROM resumes") or {}).get("cnt", 0),
        "total_analyses": (query_one("SELECT COUNT(*) AS cnt FROM resume_analysis") or {}).get("cnt", 0),
        "active_jobs": (query_one("SELECT COUNT(*) AS cnt FROM jobs WHERE is_active = 1") or {}).get("cnt", 0),
    }

    jobs = query_all("SELECT * FROM jobs ORDER BY created_at DESC")
    skills_rows = query_all("SELECT job_id, skill_name, importance FROM job_skills")
    skills_map = {}
    for row in skills_rows:
        skills_map.setdefault(row["job_id"], {"required": [], "preferred": []})
        skills_map[row["job_id"]][row["importance"]].append(row["skill_name"])

    for job in jobs:
        job_sk = skills_map.get(job["job_id"], {"required": [], "preferred": []})
        job["required_skills"] = job_sk["required"]
        job["preferred_skills"] = job_sk["preferred"]

    return render_template("admin_dashboard.html", stats=stats, jobs=jobs)


@admin_bp.route("/jobs/add", methods=["GET", "POST"])
@admin_required
def add_job():
    """Create a new job listing and associated required/preferred skills."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        company = request.form.get("company", "").strip()
        location = request.form.get("location", "Remote").strip()
        job_type = request.form.get("job_type", "Full-Time").strip()
        experience_level = request.form.get("experience_level", "Fresher").strip()
        salary_range = request.form.get("salary_range", "").strip()
        education_required = request.form.get("education_required", "").strip()
        description = request.form.get("description", "").strip()
        req_skills = _parse_skills_csv(request.form.get("required_skills", ""))
        pref_skills = _parse_skills_csv(request.form.get("preferred_skills", ""))
        is_active = 1 if request.form.get("is_active") == "on" else 0

        if not title or not company or not description or not req_skills:
            flash("Job title, company, description, and at least one required skill are mandatory.", "danger")
            return render_template("admin_job_form.html", mode="add", job=request.form)

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO jobs (
                        title, company, location, job_type, experience_level,
                        salary_range, description, education_required, is_active, created_by_admin
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        title, company, location, job_type, experience_level,
                        salary_range, description, education_required, is_active, session["admin_id"],
                    ),
                )
                job_id = cursor.lastrowid
                for sk in req_skills:
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'required')",
                        (job_id, sk),
                    )
                for sk in pref_skills:
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'preferred')",
                        (job_id, sk),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        flash(f"Job '{title}' added successfully!", "success")
        return redirect(url_for("admin.admin_dashboard"))

    return render_template("admin_job_form.html", mode="add", job=None)


@admin_bp.route("/jobs/edit/<int:job_id>", methods=["GET", "POST"])
@admin_required
def edit_job(job_id: int):
    """Update an existing job listing and its required/preferred skills."""
    job = query_one("SELECT * FROM jobs WHERE job_id = %s", (job_id,))
    if not job:
        flash("Job listing not found.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        company = request.form.get("company", "").strip()
        location = request.form.get("location", "Remote").strip()
        job_type = request.form.get("job_type", "Full-Time").strip()
        experience_level = request.form.get("experience_level", "Fresher").strip()
        salary_range = request.form.get("salary_range", "").strip()
        education_required = request.form.get("education_required", "").strip()
        description = request.form.get("description", "").strip()
        req_skills = _parse_skills_csv(request.form.get("required_skills", ""))
        pref_skills = _parse_skills_csv(request.form.get("preferred_skills", ""))
        is_active = 1 if request.form.get("is_active") == "on" else 0

        if not title or not company or not description or not req_skills:
            flash("Job title, company, description, and required skills are mandatory.", "danger")
            return redirect(url_for("admin.edit_job", job_id=job_id))

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE jobs
                    SET title=%s, company=%s, location=%s, job_type=%s,
                        experience_level=%s, salary_range=%s, description=%s,
                        education_required=%s, is_active=%s
                    WHERE job_id=%s
                    """,
                    (
                        title, company, location, job_type, experience_level,
                        salary_range, description, education_required, is_active, job_id,
                    ),
                )
                cursor.execute("DELETE FROM job_skills WHERE job_id = %s", (job_id,))
                for sk in req_skills:
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'required')",
                        (job_id, sk),
                    )
                for sk in pref_skills:
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'preferred')",
                        (job_id, sk),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        flash(f"Job '{title}' updated successfully!", "success")
        return redirect(url_for("admin.admin_dashboard"))

    skill_rows = query_all("SELECT skill_name, importance FROM job_skills WHERE job_id = %s", (job_id,))
    job["required_skills"] = ", ".join(r["skill_name"] for r in skill_rows if r["importance"] == "required")
    job["preferred_skills"] = ", ".join(r["skill_name"] for r in skill_rows if r["importance"] == "preferred")
    return render_template("admin_job_form.html", mode="edit", job=job)


@admin_bp.route("/jobs/delete/<int:job_id>", methods=["POST"])
@admin_required
def delete_job(job_id: int):
    """Delete a job listing permanently."""
    affected = execute_query("DELETE FROM jobs WHERE job_id = %s", (job_id,))
    if affected:
        flash("Job listing deleted.", "info")
    else:
        flash("Job listing not found.", "warning")
    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/users")
@admin_required
def view_users():
    """List all registered users with their resume count and latest AI score."""
    users = query_all(
        """
        SELECT u.user_id, u.full_name, u.email, u.phone, u.headline, u.created_at,
               COUNT(DISTINCT r.resume_id) AS resume_count,
               MAX(ra.overall_score) AS best_score
        FROM users u
        LEFT JOIN resumes r ON u.user_id = r.user_id
        LEFT JOIN resume_analysis ra ON u.user_id = ra.user_id
        GROUP BY u.user_id
        ORDER BY u.created_at DESC
        """
    )
    return render_template("admin_users.html", users=users)
