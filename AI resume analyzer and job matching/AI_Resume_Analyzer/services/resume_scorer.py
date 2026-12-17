"""
AI Resume Scoring Service.

Evaluates a parsed resume out of 100 across 6 weighted dimensions:
  1. Skills (30 pts)
  2. Work Experience / Internships (20 pts)
  3. Education (15 pts)
  4. Projects (15 pts)
  5. Certifications (10 pts)
  6. Resume Completeness & Quality (10 pts)
Also generates personalized, actionable improvement recommendations.
"""

import re


ACTION_VERBS = {
    "developed", "built", "designed", "implemented", "created", "engineered",
    "optimized", "automated", "deployed", "integrated", "analyzed", "trained",
    "architected", "led", "managed", "improved", "reduced", "increased", "tested",
}

DEGREE_KEYWORDS = {
    "b.tech", "btech", "b.e", "be ", "m.tech", "mtech", "mca", "bca",
    "b.sc", "bsc", "m.sc", "msc", "bachelor", "master", "computer science",
    "information technology", "artificial intelligence", "data science", "cgpa", "gpa",
}


def score_resume(parsed_resume: dict, extracted_skills: list) -> dict:
    """
    Calculate sub-scores and overall score (out of 100) plus tailored recommendations.
    Returns percentages (0-100) for each category as well as weighted overall score.
    """
    raw_text = parsed_resume.get("raw_text", "")
    lower_text = raw_text.lower()
    education_text = parsed_resume.get("education_text", "")
    experience_text = parsed_resume.get("experience_text", "")
    projects_text = parsed_resume.get("projects_text", "")
    certifications_text = parsed_resume.get("certifications_text", "")

    recommendations = []

    # 1. Skills Score (Max 30 pts)
    num_skills = len(extracted_skills)
    categories_covered = len({s["skill_category"] for s in extracted_skills})
    # Up to 12+ skills = 22 pts, up to 4+ categories = 8 pts
    skills_raw = min(num_skills / 12.0, 1.0) * 22.0 + min(categories_covered / 4.0, 1.0) * 8.0
    skills_pct = round((skills_raw / 30.0) * 100, 2)
    if num_skills < 6:
        recommendations.append(
            "Add more relevant technical skills (aim for 8–14 core skills covering languages, frameworks, databases, and tools)."
        )
    elif categories_covered < 3:
        recommendations.append(
            "Diversify your skillset across backend, databases, and version-control/cloud tools to stand out for full-stack and AI roles."
        )

    # 2. Experience Score (Max 20 pts)
    exp_basis = experience_text.lower() if experience_text else ""
    if not exp_basis and re.search(r"\b(internship|intern|work experience|software engineer|developer)\b", lower_text):
        exp_basis = lower_text

    exp_words = len(exp_basis.split()) if experience_text else (25 if exp_basis else 0)
    verb_hits = sum(1 for v in ACTION_VERBS if re.search(r"\b" + v + r"\b", lower_text))
    has_metrics = bool(re.search(r"\b\d+\s*%|\b\d+\+?\s*(users|requests|records|hours|projects)\b", lower_text))

    exp_raw = 0.0
    if experience_text:
        exp_raw += 8.0 + min(exp_words / 80.0, 1.0) * 6.0
    elif exp_basis:
        exp_raw += 6.0
    exp_raw += min(verb_hits / 5.0, 1.0) * 4.0
    if has_metrics:
        exp_raw += 2.0
    exp_raw = min(exp_raw, 20.0)
    experience_pct = round((exp_raw / 20.0) * 100, 2)

    if not experience_text:
        recommendations.append(
            "Include an Experience / Internships section detailing any internships, freelance work, or open-source contributions."
        )
    if not has_metrics:
        recommendations.append(
            "Quantify your impact with metrics (e.g., 'Improved query latency by 35%' or 'Built API serving 500+ test records')."
        )

    # 3. Education Score (Max 15 pts)
    edu_basis = (education_text + " " + lower_text[:1500]).lower()
    degree_hits = sum(1 for kw in DEGREE_KEYWORDS if kw in edu_basis)
    edu_raw = 0.0
    if education_text:
        edu_raw += 8.0
    if degree_hits >= 1:
        edu_raw += min(degree_hits * 2.5, 7.0)
    edu_raw = min(edu_raw, 15.0)
    education_pct = round((edu_raw / 15.0) * 100, 2)
    if edu_raw < 10.0:
        recommendations.append(
            "Clearly list your Education section with degree name (e.g., B.Tech CSE), institution, graduation year, and CGPA/percentage."
        )

    # 4. Projects Score (Max 15 pts)
    proj_words = len(projects_text.split()) if projects_text else 0
    proj_raw = 0.0
    if projects_text:
        proj_raw = 7.0 + min(proj_words / 70.0, 1.0) * 8.0
    elif "project" in lower_text:
        proj_raw = 5.0
    proj_raw = min(proj_raw, 15.0)
    projects_pct = round((proj_raw / 15.0) * 100, 2)
    if proj_raw < 10.0:
        recommendations.append(
            "Add 2–3 strong technical projects with a clear problem statement, tech stack used, and outcomes."
        )

    # 5. Certifications Score (Max 10 pts)
    cert_words = len(certifications_text.split()) if certifications_text else 0
    cert_raw = 0.0
    if certifications_text:
        cert_raw = 6.0 + min(cert_words / 30.0, 1.0) * 4.0
    elif re.search(r"\b(certified|certification|coursera|udemy|nptel|aws|google)\b", lower_text):
        cert_raw = 4.0
    cert_raw = min(cert_raw, 10.0)
    certifications_pct = round((cert_raw / 10.0) * 100, 2)
    if cert_raw < 6.0:
        recommendations.append(
            "Add industry-recognized certifications (NPTEL, Coursera, AWS, Google, or HackerRank) to strengthen credibility."
        )

    # 6. Completeness & Formatting Score (Max 10 pts)
    word_count = len(raw_text.split())
    comp_raw = 0.0
    if parsed_resume.get("candidate_name") and parsed_resume.get("candidate_name") != "Candidate":
        comp_raw += 2.0
    if parsed_resume.get("candidate_email"):
        comp_raw += 2.0
    if parsed_resume.get("candidate_phone"):
        comp_raw += 2.0
    if 200 <= word_count <= 1000:
        comp_raw += 2.5
    elif word_count >= 100:
        comp_raw += 1.5
    if any(k in lower_text for k in ("github.com", "linkedin.com")):
        comp_raw += 1.5
    else:
        recommendations.append("Include clickable GitHub and LinkedIn profile links at the top of your resume.")

    comp_raw = min(comp_raw, 10.0)
    completeness_pct = round((comp_raw / 10.0) * 100, 2)

    overall_score = round(
        skills_raw + exp_raw + edu_raw + proj_raw + cert_raw + comp_raw,
        2,
    )
    overall_score = min(max(overall_score, 0.0), 100.0)

    if not recommendations:
        recommendations.append(
            "Your resume is well-structured and comprehensive! Tailor your top skills and project keywords to each target job description."
        )

    return {
        "overall_score": overall_score,
        "skills_score": skills_pct,
        "experience_score": experience_pct,
        "education_score": education_pct,
        "projects_score": projects_pct,
        "certifications_score": certifications_pct,
        "completeness_score": completeness_pct,
        "word_count": word_count,
        "recommendations": recommendations,
    }
