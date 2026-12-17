"""
Application Configuration Module.

Loads environment variables from .env (if present) and defines paths,
upload restrictions, and MySQL connection settings securely.
"""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Central Flask and database configuration."""

    # Security & Sessions
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-fallback-secret-change-in-prod")
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=6)

    # File Upload Restrictions
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max PDF size
    ALLOWED_EXTENSIONS = {"pdf"}

    # Datasets
    DATASETS_FOLDER = os.path.join(BASE_DIR, "datasets")
    SKILLS_TAXONOMY_PATH = os.path.join(DATASETS_FOLDER, "skills_taxonomy.json")
    JOBS_DATASET_PATH = os.path.join(DATASETS_FOLDER, "jobs_dataset.json")

    # MySQL Database Settings (never hardcode real production credentials)
    DB_BACKEND = os.environ.get("DB_BACKEND", "auto").lower()
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", 3306))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "ai_resume_analyzer")
    SQLITE_PATH = os.path.join(BASE_DIR, "ai_resume_analyzer.db")

    # Initial Admin Credentials (override via environment variables)
    DEFAULT_ADMIN_USERNAME = os.environ.get("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_EMAIL = os.environ.get("DEFAULT_ADMIN_EMAIL", "admin@resumeai.local")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("DEFAULT_ADMIN_PASSWORD", "Admin@123")
