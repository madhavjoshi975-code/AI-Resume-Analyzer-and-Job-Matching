"""
AI Job Matching & Skill Gap Analysis Service.

Uses Scikit-learn TF-IDF Vectorization + Cosine Similarity combined with
weighted skill overlap (required skills weighted 2x, preferred skills 1x)
to rank job roles by compatibility and perform detailed skill gap analysis.
"""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from services.skill_extractor import preprocess_text


def match_resume_to_jobs(raw_resume_text: str, extracted_skills: list, jobs_with_skills: list) -> list:
    """
    Compare a resume against all active jobs in the MySQL database.

    Parameters:
        raw_resume_text: Full extracted text of the resume.
        extracted_skills: List of skill dicts from skill_extractor.extract_skills().
        jobs_with_skills: List of job dicts, each containing:
            job_id, title, company, location, job_type, experience_level,
            salary_range, description, education_required,
            required_skills (list[str]), preferred_skills (list[str]).

    Returns:
        List of ranked job match dictionaries sorted by match_percentage descending.
    """
    if not jobs_with_skills:
        return []

    resume_skill_names = {s["skill_name"] for s in extracted_skills}
    resume_skill_lower = {s.lower(): s for s in resume_skill_names}

    # Build preprocessed document corpus for TF-IDF (doc 0 = resume, docs 1..N = jobs)
    resume_doc = preprocess_text(
        raw_resume_text + " " + " ".join(resume_skill_names) * 2
    )
    if not resume_doc.strip():
        resume_doc = "resume"

    job_docs = []
    for job in jobs_with_skills:
        job_text = " ".join([
            job.get("title", ""),
            job.get("description", ""),
            job.get("education_required", "") or "",
            " ".join(job.get("required_skills", [])) * 2,
            " ".join(job.get("preferred_skills", [])),
        ])
        cleaned_job_doc = preprocess_text(job_text) or job.get("title", "job").lower()
        job_docs.append(cleaned_job_doc)

    # Compute TF-IDF matrix and Cosine Similarity
    corpus = [resume_doc] + job_docs
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=3000)
    tfidf_matrix = vectorizer.fit_transform(corpus)
    cos_similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

    ranked_matches = []
    for idx, job in enumerate(jobs_with_skills):
        tfidf_sim = float(cos_similarities[idx])  # 0.0 to 1.0

        req_skills = job.get("required_skills", [])
        pref_skills = job.get("preferred_skills", [])

        matched_required = [s for s in req_skills if s.lower() in resume_skill_lower]
        missing_required = [s for s in req_skills if s.lower() not in resume_skill_lower]

        matched_preferred = [s for s in pref_skills if s.lower() in resume_skill_lower]
        missing_preferred = [s for s in pref_skills if s.lower() not in resume_skill_lower]

        # Weighted skill match (required skills = weight 2, preferred skills = weight 1)
        total_weight = (len(req_skills) * 2) + len(pref_skills)
        matched_weight = (len(matched_required) * 2) + len(matched_preferred)
        skill_overlap_ratio = (matched_weight / total_weight) if total_weight > 0 else tfidf_sim

        # Hybrid AI Compatibility Score: 65% weighted skill match + 35% TF-IDF Cosine Similarity
        # Slight scaling on TF-IDF cosine similarity since full-document cosine values typically range 0.08 - 0.65
        normalized_tfidf = min(tfidf_sim / 0.55, 1.0)
        final_match_pct = round((0.65 * skill_overlap_ratio + 0.35 * normalized_tfidf) * 100, 2)
        final_match_pct = min(max(final_match_pct, 0.0), 100.0)

        gap_tips = _generate_skill_gap_tips(
            job.get("title", "Target Role"),
            missing_required,
            missing_preferred,
        )

        ranked_matches.append({
            "job_id": job["job_id"],
            "title": job["title"],
            "company": job["company"],
            "location": job.get("location", "Remote"),
            "job_type": job.get("job_type", "Full-Time"),
            "experience_level": job.get("experience_level", "Fresher"),
            "salary_range": job.get("salary_range", ""),
            "match_percentage": final_match_pct,
            "tfidf_similarity_pct": round(tfidf_sim * 100, 2),
            "skill_match_pct": round(skill_overlap_ratio * 100, 2),
            "matched_skills": matched_required + matched_preferred,
            "matched_required": matched_required,
            "matched_preferred": matched_preferred,
            "missing_required": missing_required,
            "missing_preferred": missing_preferred,
            "gap_recommendations": gap_tips,
        })

    ranked_matches.sort(key=lambda item: item["match_percentage"], reverse=True)
    return ranked_matches


def _generate_skill_gap_tips(job_title: str, missing_req: list, missing_pref: list) -> list:
    """Create role-specific employability tips for missing skills."""
    tips = []
    if missing_req:
        top_req = ", ".join(missing_req[:4])
        tips.append(
            f"Priority for {job_title}: Learn and add projects demonstrating {top_req}."
        )
    if missing_pref:
        top_pref = ", ".join(missing_pref[:3])
        tips.append(
            f"Bonus skills to boost your ranking: {top_pref}."
        )
    if not missing_req and not missing_pref:
        tips.append(
            f"Excellent alignment! You already meet all required and preferred skills for {job_title}."
        )
    return tips
