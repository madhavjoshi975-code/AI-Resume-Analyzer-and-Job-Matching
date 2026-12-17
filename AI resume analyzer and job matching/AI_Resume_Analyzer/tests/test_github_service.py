"""
Unit Tests for GitHub Project Resolver Service.
Tests GitHub username extraction, project name extraction, and fuzzy/token
matching against repositories without relying on external network availability.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.github_service import (
    extract_github_info,
    extract_project_names,
    resolve_github_projects,
)


def run_github_tests():
    sample_raw = (
        "Rahul Sharma\n"
        "Email: rahul.sharma@example.com | GitHub: github.com/rahulsharma\n"
        "PROJECTS\n"
        "1. AI-Based Resume Analyzer and Job Matching System\n"
        "Built an NLP app using Flask, MySQL, and Scikit-learn.\n"
        "2. Student Performance Predictor\n"
        "Trained regression models using Pandas and Matplotlib.\n"
    )
    sample_projects = (
        "1. AI-Based Resume Analyzer and Job Matching System\n"
        "Built an NLP app using Flask, MySQL, and Scikit-learn.\n"
        "2. Student Performance Predictor\n"
        "Trained regression models using Pandas and Matplotlib.\n"
    )

    gh = extract_github_info(sample_raw)
    assert gh["username"] == "rahulsharma"
    assert gh["profile_url"] == "https://github.com/rahulsharma"

    titles = extract_project_names(sample_projects)
    assert len(titles) == 2, f"Expected 2 titles, got {titles}"
    assert "AI-Based Resume Analyzer and Job Matching System" in titles
    assert "Student Performance Predictor" in titles

    fake_repos = [
        {
            "name": "ai-resume-analyzer-job-matcher",
            "html_url": "https://github.com/rahulsharma/ai-resume-analyzer-job-matcher",
            "description": "NLP resume analyzer & TF-IDF job matching using Flask",
            "language": "Python",
            "stars": 14,
            "forks": 3,
            "updated_at": "2026-11-18",
        },
        {
            "name": "student-performance-predictor",
            "html_url": "https://github.com/rahulsharma/student-performance-predictor",
            "description": "ML student grade predictor",
            "language": "Jupyter Notebook",
            "stars": 5,
            "forks": 1,
            "updated_at": "2026-10-02",
        },
    ]

    resolved = resolve_github_projects(
        sample_raw,
        sample_projects,
        repos_override=fake_repos,
    )
    assert resolved["github_username"] == "rahulsharma"
    assert len(resolved["projects"]) == 2
    assert resolved["projects"][0]["matched"] is True
    assert resolved["projects"][0]["repo_name"] == "ai-resume-analyzer-job-matcher"
    assert resolved["projects"][1]["matched"] is True
    assert resolved["projects"][1]["repo_name"] == "student-performance-predictor"

    # Test PDF annotation hyperlink extraction fallback
    gh_link_only = extract_github_info("Rahul Sharma\nGitHub | LinkedIn", pdf_links=["https://github.com/octocat"])
    assert gh_link_only["username"] == "octocat"

    print("[PASS] GitHub extraction & project-to-repo matching verified!")


if __name__ == "__main__":
    run_github_tests()
