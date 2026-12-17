"""
Database Connection & Schema Initialization Module.

Primary Backend: MySQL via PyMySQL.
Automatic Local Fallback: SQLite (`ai_resume_analyzer.db`) when DB_BACKEND=auto
and no MySQL server is reachable/authenticated, ensuring the application always
runs reliably out of the box while remaining 100% MySQL-ready.
"""

import json
import os
import sqlite3
from datetime import datetime
import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import generate_password_hash

from config import Config

_ACTIVE_BACKEND = "mysql"

_TIMESTAMP_FIELDS = {"created_at", "updated_at", "uploaded_at", "analyzed_at"}


def get_active_backend() -> str:
    """Return currently active database backend ('mysql' or 'sqlite')."""
    return _ACTIVE_BACKEND


def _parse_sqlite_row(cursor, row):
    """Convert sqlite3 row tuple into a dict with datetime objects for timestamps."""
    if row is None:
        return None
    result = {}
    for idx, col in enumerate(cursor.description):
        col_name = col[0]
        val = row[idx]
        if col_name in _TIMESTAMP_FIELDS and isinstance(val, str):
            try:
                val = datetime.fromisoformat(val)
            except ValueError:
                pass
        result[col_name] = val
    return result


class _SQLiteCursorWrapper:
    """Provide PyMySQL DictCursor-compatible interface over sqlite3.Cursor."""

    def __init__(self, raw_cursor):
        self._cur = raw_cursor

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._cur.close()

    def execute(self, sql: str, params: tuple = ()):
        # Translate PyMySQL %s placeholders to SQLite ? placeholders
        sqlite_sql = sql.replace("%s", "?")
        self._cur.execute(sqlite_sql, params or ())
        return self._cur.rowcount

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def lastrowid(self):
        return self._cur.lastrowid


class _SQLiteConnectionWrapper:
    """Provide PyMySQL Connection-compatible interface over sqlite3.Connection."""

    def __init__(self, db_path: str):
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = _parse_sqlite_row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def cursor(self):
        return _SQLiteCursorWrapper(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _mysql_connect(use_db: bool = True):
    params = {
        "host": Config.DB_HOST,
        "port": Config.DB_PORT,
        "user": Config.DB_USER,
        "password": Config.DB_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 3,
    }
    if use_db:
        params["database"] = Config.DB_NAME
    return pymysql.connect(**params)


def get_connection(use_db: bool = True):
    """Return a database connection for the active backend ('mysql' or 'sqlite')."""
    if _ACTIVE_BACKEND == "sqlite":
        return _SQLiteConnectionWrapper(Config.SQLITE_PATH)
    return _mysql_connect(use_db=use_db)


def query_one(sql: str, params: tuple = ()):
    """Execute a SELECT query and return a single row dictionary or None."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()
    finally:
        conn.close()


def query_all(sql: str, params: tuple = ()):
    """Execute a SELECT query and return a list of row dictionaries."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        conn.close()


def execute_insert(sql: str, params: tuple = ()) -> int:
    """Execute an INSERT statement and return the newly generated primary key."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            last_id = cursor.lastrowid
        conn.commit()
        return last_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute_query(sql: str, params: tuple = ()) -> int:
    """Execute an UPDATE or DELETE statement and return affected row count."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute(sql, params)
        conn.commit()
        return affected
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    """
    Initialize database, all 7 tables, default admin, and sample jobs.
    Uses MySQL when reachable/configured; falls back to local SQLite if
    DB_BACKEND=auto and MySQL cannot connect.
    """
    global _ACTIVE_BACKEND

    if Config.DB_BACKEND == "sqlite":
        _ACTIVE_BACKEND = "sqlite"
        _init_sqlite_tables()
    else:
        try:
            conn_server = _mysql_connect(use_db=False)
            try:
                with conn_server.cursor() as cursor:
                    cursor.execute(
                        f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` "
                        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
                conn_server.commit()
            finally:
                conn_server.close()

            _ACTIVE_BACKEND = "mysql"
            _init_mysql_tables()
        except Exception as exc:
            if Config.DB_BACKEND == "mysql":
                raise
            _ACTIVE_BACKEND = "sqlite"
            print(
                f"[INFO] MySQL unavailable ({exc}). "
                f"Using local SQLite database at {Config.SQLITE_PATH}"
            )
            _init_sqlite_tables()

    _ensure_resumes_github_columns()
    _seed_default_admin()
    _seed_sample_jobs()


def _ensure_resumes_github_columns():
    """Add github_url and github_projects_json columns if upgrading an existing DB."""
    if _ACTIVE_BACKEND == "sqlite":
        cols = {row["name"] for row in query_all("PRAGMA table_info(resumes)")}
        if "github_url" not in cols:
            execute_query("ALTER TABLE resumes ADD COLUMN github_url TEXT DEFAULT NULL")
        if "github_projects_json" not in cols:
            execute_query("ALTER TABLE resumes ADD COLUMN github_projects_json TEXT DEFAULT NULL")
    else:
        cols = {row["Field"] for row in query_all("SHOW COLUMNS FROM resumes")}
        if "github_url" not in cols:
            execute_query("ALTER TABLE resumes ADD COLUMN github_url VARCHAR(255) DEFAULT NULL")
        if "github_projects_json" not in cols:
            execute_query("ALTER TABLE resumes ADD COLUMN github_projects_json LONGTEXT DEFAULT NULL")


def _init_mysql_tables():
    """Create all 7 tables in MySQL."""
    table_statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(120) NOT NULL,
            email VARCHAR(150) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            phone VARCHAR(30) DEFAULT NULL,
            headline VARCHAR(200) DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_users_email (email)
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS admin (
            admin_id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(80) NOT NULL UNIQUE,
            email VARCHAR(150) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            full_name VARCHAR(120) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS resumes (
            resume_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            original_filename VARCHAR(255) NOT NULL,
            stored_filename VARCHAR(255) NOT NULL,
            file_size_kb INT NOT NULL DEFAULT 0,
            raw_text LONGTEXT NOT NULL,
            candidate_name VARCHAR(150) DEFAULT NULL,
            candidate_email VARCHAR(150) DEFAULT NULL,
            candidate_phone VARCHAR(50) DEFAULT NULL,
            education_text TEXT DEFAULT NULL,
            experience_text TEXT DEFAULT NULL,
            projects_text TEXT DEFAULT NULL,
            certifications_text TEXT DEFAULT NULL,
            github_url VARCHAR(255) DEFAULT NULL,
            github_projects_json LONGTEXT DEFAULT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_resumes_user
                FOREIGN KEY (user_id) REFERENCES users(user_id)
                ON DELETE CASCADE,
            INDEX idx_resumes_user (user_id)
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS extracted_skills (
            skill_id INT AUTO_INCREMENT PRIMARY KEY,
            resume_id INT NOT NULL,
            skill_name VARCHAR(100) NOT NULL,
            skill_category VARCHAR(80) NOT NULL DEFAULT 'Technical',
            confidence_score DECIMAL(5,2) NOT NULL DEFAULT 1.00,
            CONSTRAINT fk_extracted_skills_resume
                FOREIGN KEY (resume_id) REFERENCES resumes(resume_id)
                ON DELETE CASCADE,
            INDEX idx_extracted_skills_resume (resume_id),
            INDEX idx_extracted_skills_name (skill_name)
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS jobs (
            job_id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(150) NOT NULL,
            company VARCHAR(150) NOT NULL,
            location VARCHAR(120) NOT NULL DEFAULT 'Remote / Hybrid',
            job_type VARCHAR(50) NOT NULL DEFAULT 'Full-Time',
            experience_level VARCHAR(60) NOT NULL DEFAULT 'Entry Level / Fresher',
            salary_range VARCHAR(80) DEFAULT NULL,
            description TEXT NOT NULL,
            education_required VARCHAR(200) DEFAULT NULL,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_by_admin INT DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_jobs_admin
                FOREIGN KEY (created_by_admin) REFERENCES admin(admin_id)
                ON DELETE SET NULL,
            INDEX idx_jobs_active (is_active)
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS job_skills (
            job_skill_id INT AUTO_INCREMENT PRIMARY KEY,
            job_id INT NOT NULL,
            skill_name VARCHAR(100) NOT NULL,
            importance ENUM('required', 'preferred') NOT NULL DEFAULT 'required',
            CONSTRAINT fk_job_skills_job
                FOREIGN KEY (job_id) REFERENCES jobs(job_id)
                ON DELETE CASCADE,
            INDEX idx_job_skills_job (job_id),
            INDEX idx_job_skills_name (skill_name)
        ) ENGINE=InnoDB
        """,
        """
        CREATE TABLE IF NOT EXISTS resume_analysis (
            analysis_id INT AUTO_INCREMENT PRIMARY KEY,
            resume_id INT NOT NULL,
            user_id INT NOT NULL,
            overall_score DECIMAL(5,2) NOT NULL,
            skills_score DECIMAL(5,2) NOT NULL,
            education_score DECIMAL(5,2) NOT NULL,
            experience_score DECIMAL(5,2) NOT NULL,
            projects_score DECIMAL(5,2) NOT NULL,
            certifications_score DECIMAL(5,2) NOT NULL,
            completeness_score DECIMAL(5,2) NOT NULL,
            total_skills_count INT NOT NULL DEFAULT 0,
            top_matched_job_id INT DEFAULT NULL,
            top_match_percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
            matched_jobs_json LONGTEXT DEFAULT NULL,
            recommendations_json LONGTEXT DEFAULT NULL,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_analysis_resume
                FOREIGN KEY (resume_id) REFERENCES resumes(resume_id)
                ON DELETE CASCADE,
            CONSTRAINT fk_analysis_user
                FOREIGN KEY (user_id) REFERENCES users(user_id)
                ON DELETE CASCADE,
            CONSTRAINT fk_analysis_top_job
                FOREIGN KEY (top_matched_job_id) REFERENCES jobs(job_id)
                ON DELETE SET NULL,
            INDEX idx_analysis_user (user_id),
            INDEX idx_analysis_resume (resume_id)
        ) ENGINE=InnoDB
        """,
    ]

    conn = _mysql_connect(use_db=True)
    try:
        with conn.cursor() as cursor:
            for stmt in table_statements:
                cursor.execute(stmt)
        conn.commit()
    finally:
        conn.close()


def _init_sqlite_tables():
    """Create all 7 identical tables in local SQLite fallback database."""
    table_statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            phone TEXT DEFAULT NULL,
            headline TEXT DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS admin (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS resumes (
            resume_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            file_size_kb INTEGER NOT NULL DEFAULT 0,
            raw_text TEXT NOT NULL,
            candidate_name TEXT DEFAULT NULL,
            candidate_email TEXT DEFAULT NULL,
            candidate_phone TEXT DEFAULT NULL,
            education_text TEXT DEFAULT NULL,
            experience_text TEXT DEFAULT NULL,
            projects_text TEXT DEFAULT NULL,
            certifications_text TEXT DEFAULT NULL,
            github_url VARCHAR(255) DEFAULT NULL,
            github_projects_json LONGTEXT DEFAULT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS extracted_skills (
            skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
            resume_id INTEGER NOT NULL,
            skill_name TEXT NOT NULL,
            skill_category TEXT NOT NULL DEFAULT 'Technical',
            confidence_score REAL NOT NULL DEFAULT 1.00,
            FOREIGN KEY (resume_id) REFERENCES resumes(resume_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS jobs (
            job_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT 'Remote / Hybrid',
            job_type TEXT NOT NULL DEFAULT 'Full-Time',
            experience_level TEXT NOT NULL DEFAULT 'Entry Level / Fresher',
            salary_range TEXT DEFAULT NULL,
            description TEXT NOT NULL,
            education_required TEXT DEFAULT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_by_admin INTEGER DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by_admin) REFERENCES admin(admin_id) ON DELETE SET NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS job_skills (
            job_skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            skill_name TEXT NOT NULL,
            importance TEXT NOT NULL DEFAULT 'required' CHECK (importance IN ('required', 'preferred')),
            FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS resume_analysis (
            analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
            resume_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            overall_score REAL NOT NULL,
            skills_score REAL NOT NULL,
            education_score REAL NOT NULL,
            experience_score REAL NOT NULL,
            projects_score REAL NOT NULL,
            certifications_score REAL NOT NULL,
            completeness_score REAL NOT NULL,
            total_skills_count INTEGER NOT NULL DEFAULT 0,
            top_matched_job_id INTEGER DEFAULT NULL,
            top_match_percentage REAL NOT NULL DEFAULT 0.00,
            matched_jobs_json TEXT DEFAULT NULL,
            recommendations_json TEXT DEFAULT NULL,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (resume_id) REFERENCES resumes(resume_id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (top_matched_job_id) REFERENCES jobs(job_id) ON DELETE SET NULL
        )
        """,
    ]

    conn = _SQLiteConnectionWrapper(Config.SQLITE_PATH)
    try:
        with conn.cursor() as cursor:
            for stmt in table_statements:
                cursor.execute(stmt)
        conn.commit()
    finally:
        conn.close()


def _seed_default_admin():
    """Insert a default admin account if the admin table is empty."""
    existing = query_one("SELECT admin_id FROM admin LIMIT 1")
    if existing:
        return
    pw_hash = generate_password_hash(Config.DEFAULT_ADMIN_PASSWORD)
    execute_insert(
        """
        INSERT INTO admin (username, email, password_hash, full_name)
        VALUES (%s, %s, %s, %s)
        """,
        (
            Config.DEFAULT_ADMIN_USERNAME,
            Config.DEFAULT_ADMIN_EMAIL,
            pw_hash,
            "System Administrator",
        ),
    )


def _seed_sample_jobs():
    """Populate sample job roles and their required/preferred skills if empty."""
    existing = query_one("SELECT job_id FROM jobs LIMIT 1")
    if existing or not os.path.exists(Config.JOBS_DATASET_PATH):
        return

    admin_row = query_one("SELECT admin_id FROM admin LIMIT 1")
    admin_id = admin_row["admin_id"] if admin_row else None

    with open(Config.JOBS_DATASET_PATH, "r", encoding="utf-8") as f:
        jobs_data = json.load(f)

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            for job in jobs_data:
                cursor.execute(
                    """
                    INSERT INTO jobs (
                        title, company, location, job_type, experience_level,
                        salary_range, description, education_required, created_by_admin
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        job["title"],
                        job["company"],
                        job.get("location", "Remote"),
                        job.get("job_type", "Full-Time"),
                        job.get("experience_level", "Fresher"),
                        job.get("salary_range", "Competitive"),
                        job["description"],
                        job.get("education_required", "B.Tech / B.E."),
                        admin_id,
                    ),
                )
                job_id = cursor.lastrowid
                for skill in job.get("required_skills", []):
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'required')",
                        (job_id, skill),
                    )
                for skill in job.get("preferred_skills", []):
                    cursor.execute(
                        "INSERT INTO job_skills (job_id, skill_name, importance) VALUES (%s, %s, 'preferred')",
                        (job_id, skill),
                    )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
