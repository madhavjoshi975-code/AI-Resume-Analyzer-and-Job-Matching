-- ============================================================================
-- AI-Based Resume Analyzer and Job Matching System
-- Complete MySQL Database Schema & Sample Dataset
-- Compatible with MySQL 8.0+ and MariaDB 10.4+
-- ============================================================================

CREATE DATABASE IF NOT EXISTS ai_resume_analyzer
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ai_resume_analyzer;

-- ----------------------------------------------------------------------------
-- 1. Table: users
-- Stores registered candidates / job seekers
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(30) DEFAULT NULL,
    headline VARCHAR(200) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Table: admin
-- Stores system administrators who manage job listings and monitor users
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admin (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Table: resumes
-- Stores uploaded PDF metadata, extracted raw text, and parsed sections
-- ----------------------------------------------------------------------------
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
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Table: extracted_skills
-- Stores NLP-extracted technical & professional skills per resume
-- ----------------------------------------------------------------------------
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
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Table: jobs
-- Stores job opportunities managed by Admin
-- ----------------------------------------------------------------------------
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
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. Table: job_skills
-- Stores required and preferred skills for each job listing
-- ----------------------------------------------------------------------------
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
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. Table: resume_analysis
-- Stores AI scoring breakdown, top matched job, and recommendation history
-- ----------------------------------------------------------------------------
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
) ENGINE=InnoDB;

-- Note: Default admin & 15 sample jobs are automatically seeded by models/db.py
-- on first application run using datasets/jobs_dataset.json and Werkzeug password hashes.
