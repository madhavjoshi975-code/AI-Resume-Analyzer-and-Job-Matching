"""
User Authentication Routes.

Handles user registration, login, logout, and session protection decorator.
"""

from functools import wraps
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from models.db import execute_insert, execute_query, query_one

auth_bp = Blueprint("auth", __name__)


def login_required(view_func):
    """Decorator to protect routes requiring an authenticated user session."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)
    return wrapped


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new job seeker account with hashed password."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        headline = request.form.get("headline", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:
            flash("Full name, email, and password are required.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        existing = query_one("SELECT user_id FROM users WHERE email = %s", (email,))
        if existing:
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("auth.login"))

        pw_hash = generate_password_hash(password)
        execute_insert(
            """
            INSERT INTO users (full_name, email, password_hash, phone, headline)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (full_name, email, pw_hash, phone or None, headline or None),
        )
        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user credentials and start a secure Flask session."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = query_one("SELECT * FROM users WHERE email = %s", (email,))
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        session.permanent = True
        session["user_id"] = user["user_id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Log out the current user without disturbing separate admin state unless cleared."""
    session.pop("user_id", None)
    session.pop("user_name", None)
    session.pop("user_email", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))


def _get_reset_serializer() -> URLSafeTimedSerializer:
    """Create a timed token serializer bound to the app SECRET_KEY."""
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="resumeai-password-reset")


def _verify_reset_token(token: str):
    """Validate token signature, 30-min expiry, and single-use password fingerprint."""
    serializer = _get_reset_serializer()
    try:
        payload = serializer.loads(token, max_age=1800)
    except (SignatureExpired, BadSignature):
        return None

    user = query_one("SELECT * FROM users WHERE user_id = %s", (payload.get("uid"),))
    if not user:
        return None
    if user["password_hash"][-12:] != payload.get("fp"):
        return None
    return user


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Generate a secure, time-limited password reset link for a registered email."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    reset_url = None
    submitted_email = ""

    if request.method == "POST":
        submitted_email = request.form.get("email", "").strip().lower()
        if not submitted_email:
            flash("Please enter your registered email address.", "danger")
            return render_template("forgot_password.html", reset_url=None, email="")

        user = query_one("SELECT user_id, email, full_name, password_hash FROM users WHERE email = %s", (submitted_email,))
        if not user:
            flash("No account was found with that email address.", "warning")
            return render_template("forgot_password.html", reset_url=None, email=submitted_email)

        token = _get_reset_serializer().dumps({
            "uid": user["user_id"],
            "fp": user["password_hash"][-12:],
        })
        reset_url = url_for("auth.reset_password", token=token, _external=True)
        flash("Password reset link generated! Use the button below within 30 minutes.", "success")

    return render_template("forgot_password.html", reset_url=reset_url, email=submitted_email)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    """Verify reset token and save the user's new hashed password."""
    if session.get("user_id"):
        return redirect(url_for("main.dashboard"))

    user = _verify_reset_token(token)
    if not user:
        flash("This password reset link is invalid or has expired. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        new_password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(new_password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("reset_password.html", token=token, email=user["email"])

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token, email=user["email"])

        new_hash = generate_password_hash(new_password)
        execute_query(
            "UPDATE users SET password_hash = %s WHERE user_id = %s",
            (new_hash, user["user_id"]),
        )
        flash("Your password has been reset successfully! You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", token=token, email=user["email"])
