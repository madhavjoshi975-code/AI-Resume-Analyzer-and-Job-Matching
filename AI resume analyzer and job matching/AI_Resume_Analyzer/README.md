# AI-Based Resume Analyzer and Job Matching System

A complete, production-structured **B.Tech 3rd-Year Minor Project** built using **Python Flask, MySQL, NLTK, spaCy, Scikit-learn (TF-IDF + Cosine Similarity), Bootstrap 5, and Chart.js**.

---

## 1. Project Overview

Students and job seekers often struggle to understand how well their resume matches industry job descriptions or which technical skills they are missing. **ResumeAI** automates this process by:
1. Extracting structured text and contact details from uploaded **PDF resumes** (`pdfplumber` + `PyPDF2`).
2. Identifying technical skills using **NLTK** preprocessing and **spaCy** `PhraseMatcher` + boundary-safe pattern matching.
3. Scoring the resume out of **100** across 6 weighted dimensions (Skills, Experience, Education, Projects, Certifications, Completeness).
4. Matching the candidate's profile against active jobs in **MySQL** using **TF-IDF Vectorization + Cosine Similarity** combined with weighted skill overlap.
5. Performing **Skill Gap Analysis** and presenting interactive charts on a responsive **Bootstrap 5** dashboard.
6. Providing a protected **Admin Panel** to manage job opportunities, skill requirements, and registered users.

---

## 2. Folder Structure

```text
AI_Resume_Analyzer/
├── app.py                        # Flask application entry point
├── config.py                     # Environment & database configuration
├── requirements.txt              # Python dependencies
├── database.sql                  # Complete MySQL schema (7 tables)
├── .env.example                  # Template for environment variables
├── README.md                     # Documentation & setup guide
├── models/
│   └── db.py                     # PyMySQL helpers + auto table & seed initialization
├── routes/
│   ├── auth_routes.py            # User register, login, logout, session guard
│   ├── main_routes.py            # Landing page, dashboard, upload, analysis, jobs
│   └── admin_routes.py           # Admin login, job CRUD, user monitoring
├── services/
│   ├── resume_parser.py          # PDF text extraction, NER name, contact & sections
│   ├── skill_extractor.py        # NLTK preprocessing + spaCy PhraseMatcher
│   ├── resume_scorer.py          # 100-point weighted resume scoring & recommendations
│   └── job_matcher.py            # TF-IDF + Cosine Similarity + Skill Gap engine
├── templates/                    # Jinja2 HTML5 + Bootstrap 5 templates
├── static/
│   ├── css/style.css             # Professional blue/white/dark theme
│   ├── js/main.js                # Drag-drop PDF upload & Chart.js rendering
│   └── images/logo.svg           # Brand SVG icon
├── uploads/                      # Secure UUID-named uploaded PDFs
├── datasets/
│   ├── skills_taxonomy.json      # Categorized skills & aliases dictionary
│   ├── jobs_dataset.json         # 15 sample IT/AI/Software job listings
│   ├── generate_sample_resume.py # Script to generate sample test PDF
│   └── sample_resume_rahul_sharma.pdf
└── tests/
    └── test_ai_pipeline.py       # Automated AI/ML pipeline verification script
```

---

## 3. System Architecture

```mermaid
flowchart TB
    U[User / Admin Browser<br/>HTML5, Bootstrap 5, Chart.js] -->|HTTP Requests / Session Cookies| F[Flask Web Server<br/>auth_routes, main_routes, admin_routes]
    F --> P[Resume Parser<br/>pdfplumber + PyPDF2 + spaCy NER]
    F --> S[Skill Extractor<br/>NLTK + spaCy PhraseMatcher]
    F --> R[Resume Scorer<br/>Weighted 100-Point Engine]
    F --> M[Job Matcher<br/>Scikit-learn TF-IDF + Cosine Similarity]
    F <-->|PyMySQL Parameterized Queries| DB[(MySQL Database<br/>7 Tables)]
    F --> FS[(Local Secure Storage<br/>uploads/*.pdf)]
```

---

## 4. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    users ||--o{ resumes : uploads
    users ||--o{ resume_analysis : owns
    resumes ||--o{ extracted_skills : contains
    resumes ||--o{ resume_analysis : produces
    admin ||--o{ jobs : creates
    jobs ||--o{ job_skills : requires
    jobs ||--o{ resume_analysis : top_match

    users {
        int user_id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        varchar phone
        varchar headline
    }
    resumes {
        int resume_id PK
        int user_id FK
        varchar original_filename
        varchar stored_filename
        longtext raw_text
        varchar candidate_name
        varchar candidate_email
        varchar candidate_phone
    }
    extracted_skills {
        int skill_id PK
        int resume_id FK
        varchar skill_name
        varchar skill_category
        decimal confidence_score
    }
    jobs {
        int job_id PK
        varchar title
        varchar company
        varchar location
        varchar job_type
        text description
        tinyint is_active
        int created_by_admin FK
    }
    job_skills {
        int job_skill_id PK
        int job_id FK
        varchar skill_name
        enum importance
    }
    resume_analysis {
        int analysis_id PK
        int resume_id FK
        int user_id FK
        decimal overall_score
        int total_skills_count
        int top_matched_job_id FK
        decimal top_match_percentage
    }
    admin {
        int admin_id PK
        varchar username UK
        varchar email UK
        varchar password_hash
    }
```

---

## 5. Data Flow Diagram (DFD - Level 1)

```mermaid
flowchart LR
    C((Candidate)) -->|1. Upload PDF| UP[Upload & Validate PDF]
    UP -->|2. Save PDF| ST[(uploads/)]
    UP -->|3. Raw Text & Sections| NLP[NLTK + spaCy Skill Extraction]
    NLP -->|4. Extracted Skills| DB1[(extracted_skills & resumes)]
    NLP -->|5. Skills & Sections| SC[100-Point AI Scorer]
    NLP -->|6. Preprocessed Text| JM[TF-IDF + Cosine Similarity Matcher]
    JDB[(jobs & job_skills)] -->|7. Job Descriptions| JM
    SC -->|8. Score & Tips| DB2[(resume_analysis)]
    JM -->|9. Ranked Matches & Skill Gaps| DB2
    DB2 -->|10. Dashboard & Charts| C
```

---

## 6. Explanation of AI/ML Algorithms

1. **PDF Text Extraction & Section Segmentation (`services/resume_parser.py`)**:
   - Uses `pdfplumber` (layout-aware) with `PyPDF2` fallback.
   - Extracts candidate name via **spaCy Named Entity Recognition (`PERSON`)** and regex patterns for email, phone, and headings (`Education`, `Experience`, `Projects`, `Certifications`).
2. **NLP Text Preprocessing & Skill Extraction (`services/skill_extractor.py`)**:
   - **Tokenization & Stopword Removal**: `nltk.tokenize.word_tokenize` + `nltk.corpus.stopwords` + `WordNetLemmatizer`.
   - **Skill Extraction**: Uses **spaCy `PhraseMatcher`** (`attr="LOWER"`) paired with boundary-safe regex matching over `datasets/skills_taxonomy.json` (75+ categorized technical skills and aliases).
3. **Weighted Resume Scoring (`services/resume_scorer.py`)**:
   - Evaluates 6 weighted categories summing to **100 points**: Skills (30), Experience & Action Verbs (20), Education (15), Projects (15), Certifications (10), Completeness & Contact Info (10).
4. **TF-IDF + Cosine Similarity Job Matching (`services/job_matcher.py`)**:
   - Builds a corpus containing the preprocessed resume and all active job descriptions using Scikit-learn's `TfidfVectorizer(ngram_range=(1, 2))`.
   - Computes `cosine_similarity(resume_vector, job_vectors)` and combines it (35% weight) with weighted required/preferred skill overlap (65% weight) to rank jobs accurately and report missing skills.

---

## 7. Step-by-Step Installation & Setup (VS Code)

### Step 1: Open Project in VS Code
1. Open **VS Code**.
2. Go to **File → Open Folder** and select `AI_Resume_Analyzer`.
3. Open a terminal in VS Code (`Ctrl + ~`).

### Step 2: Install Python Dependencies
```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### Step 3: Configure MySQL & Environment Variables
1. Make sure **MySQL Server 8.0** (or XAMPP MySQL) is running on port `3306`.
2. Copy `.env.example` to `.env`:
   ```bash
   copy .env.example .env
   ```
3. Open `.env` and set your MySQL password:
   ```env
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=YOUR_MYSQL_PASSWORD
   DB_NAME=ai_resume_analyzer
   ```
4. *(Optional)* You can also import `database.sql` manually in MySQL Workbench or let `app.py` create the database, all 7 tables, the default admin, and 15 sample jobs automatically on startup!

### Step 4: Run the Application
```bash
python app.py
```
Open your browser and visit: **http://127.0.0.1:5000**

### Default Admin Credentials
- **Admin Login URL**: `http://127.0.0.1:5000/admin/login`
- **Username**: `admin` (or `admin@resumeai.local`)
- **Password**: `Admin@123` *(configurable via `.env`)*

---

## 8. Testing Instructions

1. **Test the AI/ML Pipeline (no DB required)**:
   ```bash
   python tests/test_ai_pipeline.py
   ```
2. **Test the Full Web Application**:
   - Register a new user at `/register` and log in at `/login`.
   - Upload `datasets/sample_resume_rahul_sharma.pdf` at `/upload`.
   - Verify the **100-point score**, **extracted skills**, **Chart.js graphs**, **job match percentages**, and **skill gap recommendations**.
   - Log into `/admin/login`, add/edit a job listing, and verify the updated job appears in `/jobs` and `/dashboard`.

---

## 9. Troubleshooting

| Issue | Fix |
|---|---|
| `Access denied for user 'root'@'localhost'` | Update `DB_PASSWORD` in `.env` to match your local MySQL root password. |
| `Can't connect to MySQL server on '127.0.0.1'` | Start the `MYSQL80` Windows service or start MySQL in XAMPP Control Panel. |
| `Can't find model 'en_core_web_sm'` | Run `python -m spacy download en_core_web_sm`. |
| `Could not extract readable text from this PDF` | Ensure the PDF contains selectable text (not a scanned image/photo). Use `datasets/sample_resume_rahul_sharma.pdf` to test. |
