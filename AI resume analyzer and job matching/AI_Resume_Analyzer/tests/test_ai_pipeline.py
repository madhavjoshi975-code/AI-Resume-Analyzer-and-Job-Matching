"""
Automated Verification Script for the AI/NLP Pipeline
(Resume Parser, Skill Extractor, Resume Scorer, TF-IDF Job Matcher).
"""

import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.resume_parser import parse_resume
from services.skill_extractor import extract_skills, preprocess_text
from services.resume_scorer import score_resume
from services.job_matcher import match_resume_to_jobs


def run_pipeline_checks():
    sample_pdf = os.path.join(os.path.dirname(__file__), "..", "datasets", "sample_resume_rahul_sharma.pdf")
    jobs_file = os.path.join(os.path.dirname(__file__), "..", "datasets", "jobs_dataset.json")

    parsed = parse_resume(sample_pdf)
    assert parsed["candidate_name"] == "Rahul Sharma", f"Unexpected name: {parsed['candidate_name']}"
    assert parsed["candidate_email"] == "rahul.sharma@example.com"
    assert "+91 9876543210" in parsed["candidate_phone"]
    assert parsed["education_text"]
    assert parsed["experience_text"]
    assert parsed["projects_text"]
    assert parsed["certifications_text"]

    tokens_str = preprocess_text(parsed["raw_text"])
    assert len(tokens_str.split()) > 30

    skills = extract_skills(parsed["raw_text"])
    skill_names = {s["skill_name"] for s in skills}
    for expected in ("Python", "Flask", "MySQL", "Scikit-learn", "NLTK", "spaCy", "Bootstrap"):
        assert expected in skill_names, f"Missing expected skill: {expected}"

    score = score_resume(parsed, skills)
    assert 70 <= score["overall_score"] <= 100, f"Unexpected score: {score['overall_score']}"

    with open(jobs_file, "r", encoding="utf-8") as f:
        jobs = json.load(f)
    for idx, job in enumerate(jobs, 1):
        job["job_id"] = idx

    matches = match_resume_to_jobs(parsed["raw_text"], skills, jobs)
    assert len(matches) == len(jobs)
    assert matches[0]["match_percentage"] >= matches[-1]["match_percentage"]

    print(f"Candidate: {parsed['candidate_name']} | {parsed['candidate_email']} | {parsed['candidate_phone']}")
    print(f"Extracted Skills ({len(skills)}): {', '.join(sorted(skill_names))}")
    print(f"Overall AI Score: {score['overall_score']} / 100")
    print("Top 5 Matched Jobs:")
    for m in matches[:5]:
        print(
            f"  - {m['title']} ({m['company']}): {m['match_percentage']}% "
            f"[TF-IDF={m['tfidf_similarity_pct']}%, Skill={m['skill_match_pct']}%, Missing={m['missing_required']}]"
        )
    print("ALL AI/ML PIPELINE CHECKS PASSED!")


if __name__ == "__main__":
    run_pipeline_checks()
