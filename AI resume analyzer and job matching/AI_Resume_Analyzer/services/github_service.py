"""
GitHub Project Resolver Service.

Extracts a candidate's GitHub username/URL and mentioned project titles from
their resume, fetches public repositories via the GitHub REST API, and matches
each resume project to its corresponding live GitHub repository.
"""

import difflib
import json
import re
import urllib.error
import urllib.parse
import urllib.request

_GITHUB_RESERVED = {
    "features", "enterprise", "pricing", "login", "join", "signup", "explore",
    "topics", "collections", "trending", "events", "sponsors", "about", "security",
    "settings", "orgs", "apps", "marketplace", "issues", "pulls", "search",
}

_STOP_TOKENS = {
    "a", "an", "the", "and", "or", "for", "of", "in", "on", "to", "with", "using",
    "based", "system", "application", "app", "project", "web", "website", "platform",
}

_ACTION_PREFIXES = (
    "developed ", "built ", "designed ", "created ", "implemented ", "engineered ",
    "achieved ", "integrated ", "used ", "worked ", "collaborated ", "deployed ",
    "trained ", "analyzed ", "reduced ", "improved ", "increased ", "technologies",
    "tech stack", "tools", "environment", "role:", "duration:", "description:",
)


def extract_github_info(raw_text: str, pdf_links: list = None) -> dict:
    """
    Extract GitHub username, profile URL, and any explicit repository URLs
    from resume text and PDF hyperlink annotations.
    """
    sources = [raw_text or ""]
    if pdf_links:
        sources.append("\n".join(pdf_links))
    combined = "\n".join(sources)

    # Match github.com/<username> or github.com/<username>/<repo>
    pattern = re.compile(
        r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)(?:/([A-Za-z0-9._-]+))?",
        re.IGNORECASE,
    )

    username = ""
    explicit_repos = []
    seen_repos = set()

    for match in pattern.finditer(combined):
        user_cand = match.group(1).strip()
        repo_cand = (match.group(2) or "").strip()

        if user_cand.lower() in _GITHUB_RESERVED:
            continue

        if not username:
            username = user_cand

        if repo_cand and not repo_cand.startswith("?"):
            repo_clean = repo_cand.rstrip(".,;:)")
            if repo_clean.lower() not in {"repositories", "stars", "followers", "following", "tab"}:
                key = f"{user_cand.lower()}/{repo_clean.lower()}"
                if key not in seen_repos:
                    seen_repos.add(key)
                    explicit_repos.append({
                        "username": user_cand,
                        "repo": repo_clean,
                        "url": f"https://github.com/{user_cand}/{repo_clean}",
                    })

    profile_url = f"https://github.com/{username}" if username else ""
    return {
        "username": username,
        "profile_url": profile_url,
        "explicit_repos": explicit_repos,
    }


def extract_project_names(projects_text: str, raw_text: str = "") -> list:
    """
    Extract distinct project titles mentioned in the resume's Projects section.
    """
    text_block = (projects_text or "").strip()
    if not text_block and raw_text:
        # Try scanning lines following a 'projects' keyword if section splitter missed it
        m = re.search(r"(?:key\s+|academic\s+|personal\s+)?projects\b[:\s]*\n([\s\S]{10,1200})", raw_text, re.IGNORECASE)
        if m:
            text_block = m.group(1)

    if not text_block:
        return []

    lines = [ln.strip() for ln in text_block.splitlines() if ln.strip()]
    titles = []
    seen_lower = set()

    for idx, line in enumerate(lines):
        # Remove leading numbering or bullet symbols: "1.", "1)", "•", "-", "*"
        cleaned = re.sub(r"^(?:\d+[.)]\s*|project\s*\d*\s*[:\-–]\s*|[•●▪◦\-*]+\s*)", "", line, flags=re.IGNORECASE).strip()
        # Strip trailing URL or pipe metadata like "My Project | Python, Flask"
        title_part = re.split(r"\s+\|\s+|\s+—\s+|\s+-\s+(?=[A-Z][a-z]+,)|\s+https?://", cleaned)[0].strip()
        title_part = re.sub(r"\s*\([^)]*(?:20\d{2}|present|github)[^)]*\)\s*$", "", title_part, flags=re.IGNORECASE).strip()

        lower_val = title_part.lower()
        if not title_part or len(title_part) < 3 or len(title_part) > 95:
            continue

        # Skip description sentences (too many words, ends with period, or starts with action verb)
        words = title_part.split()
        is_numbered_heading = bool(re.match(r"^(?:\d+[.)]\s*|project\s*\d*\s*[:\-])", line, re.IGNORECASE))
        if not is_numbered_heading:
            if len(words) > 9 or title_part.endswith("."):
                continue
            if any(lower_val.startswith(prefix) for prefix in _ACTION_PREFIXES):
                continue
            # Require at least one uppercase letter and avoid pure tech-stack comma lists
            if title_part.count(",") >= 2:
                continue

        if lower_val not in seen_lower:
            seen_lower.add(lower_val)
            titles.append(title_part)

        if len(titles) >= 10:
            break

    return titles


def fetch_github_repos(username: str, timeout: int = 6) -> tuple:
    """
    Fetch public repositories for a GitHub username via the public REST API.
    Returns (repos_list, status_code_str).
    """
    if not username:
        return [], "no_github"

    url = f"https://api.github.com/users/{urllib.parse.quote(username)}/repos?per_page=100&sort=updated"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ResumeAI-Project-Matcher/1.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not isinstance(data, list):
                return [], "offline"
            repos = []
            for item in data:
                if item.get("fork"):
                    # Keep forks too, just lower priority; include all public repos
                    pass
                repos.append({
                    "name": item.get("name", ""),
                    "full_name": item.get("full_name", ""),
                    "html_url": item.get("html_url", ""),
                    "description": item.get("description") or "",
                    "language": item.get("language") or "Repository",
                    "stars": int(item.get("stargazers_count") or 0),
                    "forks": int(item.get("forks_count") or 0),
                    "updated_at": (item.get("updated_at") or "")[:10],
                })
            return repos, "ok"
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return [], "not_found"
        if err.code in (403, 429):
            return [], "rate_limited"
        return [], "offline"
    except Exception:
        return [], "offline"


def _tokenize_title(text: str) -> set:
    """Split CamelCase, hyphens, underscores, and spaces into meaningful lowercase tokens."""
    expanded = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")
    raw_tokens = re.findall(r"[a-z0-9]+", expanded.lower())
    return {tok for tok in raw_tokens if len(tok) > 1 and tok not in _STOP_TOKENS}


def _compute_repo_similarity(project_title: str, repo: dict) -> float:
    """Compute similarity (0.0 to 1.0) between a resume project title and a GitHub repo."""
    repo_name = repo.get("name", "")
    repo_desc = repo.get("description", "")

    norm_proj = re.sub(r"[^a-z0-9]", "", project_title.lower())
    norm_repo = re.sub(r"[^a-z0-9]", "", repo_name.lower())

    if not norm_proj or not norm_repo:
        return 0.0

    # Exact normalized match (e.g., "Student Performance Predictor" vs "student-performance-predictor")
    if norm_proj == norm_repo:
        return 1.0
    if norm_repo in norm_proj or norm_proj in norm_repo:
        return 0.90

    proj_tokens = _tokenize_title(project_title)
    repo_tokens = _tokenize_title(repo_name)
    desc_tokens = _tokenize_title(repo_desc)

    token_recall = 0.0
    if proj_tokens and repo_tokens:
        overlap = len(proj_tokens & repo_tokens)
        token_recall = overlap / min(len(proj_tokens), len(repo_tokens))
        jaccard = overlap / len(proj_tokens | repo_tokens)
    else:
        jaccard = 0.0

    desc_overlap = 0.0
    if proj_tokens and desc_tokens:
        desc_overlap = len(proj_tokens & desc_tokens) / len(proj_tokens)

    seq_ratio = difflib.SequenceMatcher(None, norm_proj, norm_repo).ratio()

    score = max(
        0.55 * token_recall + 0.25 * jaccard + 0.20 * seq_ratio,
        0.45 * seq_ratio + 0.35 * desc_overlap + 0.20 * token_recall,
    )
    return round(min(score, 0.99), 2)


def resolve_github_projects(
    raw_text: str,
    projects_text: str,
    pdf_links: list = None,
    username_override: str = "",
    repos_override: list = None,
) -> dict:
    """
    Full pipeline:
      1. Extract GitHub username & explicit repo URLs from resume (or override).
      2. Extract project titles mentioned in the resume.
      3. Fetch public GitHub repos (unless repos_override is provided).
      4. Match each mentioned project title to the best GitHub repository.
    """
    gh_info = extract_github_info(raw_text, pdf_links=pdf_links)
    username = (username_override or "").strip() or gh_info["username"]
    if username.startswith("http"):
        m = re.search(r"github\.com/([A-Za-z0-9-]+)", username, re.IGNORECASE)
        username = m.group(1) if m else username

    profile_url = f"https://github.com/{username}" if username else ""
    mentioned_titles = extract_project_names(projects_text, raw_text=raw_text)

    if not username:
        return {
            "github_username": "",
            "github_url": "",
            "api_status": "no_github",
            "total_public_repos": 0,
            "mentioned_titles": mentioned_titles,
            "projects": [
                {
                    "mentioned_name": title,
                    "matched": False,
                    "match_score": 0,
                    "repo_name": None,
                    "repo_url": "",
                    "description": "No GitHub profile link detected in resume.",
                    "language": "",
                    "stars": 0,
                    "forks": 0,
                    "updated_at": "",
                }
                for title in mentioned_titles
            ],
            "all_repos_preview": [],
        }

    if repos_override is not None:
        repos, status = repos_override, "ok"
    else:
        repos, status = fetch_github_repos(username)

    explicit_by_lower = {r["repo"].lower(): r for r in gh_info["explicit_repos"]}
    resolved_projects = []

    for title in mentioned_titles:
        best_repo = None
        best_score = 0.0

        # Check explicit repo links first
        for r_lower, r_info in explicit_by_lower.items():
            sim = _compute_repo_similarity(title, {"name": r_info["repo"], "description": ""})
            if sim >= 0.45:
                best_score = max(sim, 0.95)
                best_repo = {
                    "name": r_info["repo"],
                    "html_url": r_info["url"],
                    "description": "Directly linked in resume",
                    "language": "GitHub",
                    "stars": 0,
                    "forks": 0,
                    "updated_at": "",
                }

        # Match against fetched live public repos
        for repo in repos:
            sim = _compute_repo_similarity(title, repo)
            if sim > best_score:
                best_score = sim
                best_repo = repo

        is_matched = best_repo is not None and best_score >= 0.38
        search_q = urllib.parse.quote(title.split()[0] if title.split() else title)
        fallback_search_url = f"https://github.com/{urllib.parse.quote(username)}?tab=repositories&q={search_q}"

        if is_matched:
            resolved_projects.append({
                "mentioned_name": title,
                "matched": True,
                "match_score": round(best_score * 100, 1),
                "repo_name": best_repo["name"],
                "repo_url": best_repo["html_url"],
                "description": best_repo.get("description") or "Public GitHub repository",
                "language": best_repo.get("language") or "Code",
                "stars": best_repo.get("stars", 0),
                "forks": best_repo.get("forks", 0),
                "updated_at": best_repo.get("updated_at", ""),
            })
        else:
            resolved_projects.append({
                "mentioned_name": title,
                "matched": False,
                "match_score": round(best_score * 100, 1),
                "repo_name": None,
                "repo_url": fallback_search_url,
                "description": (
                    "No exact public repository name match found — click to search this user's repositories."
                    if status == "ok"
                    else f"GitHub repositories could not be fetched ({status}); click to browse on GitHub."
                ),
                "language": "",
                "stars": 0,
                "forks": 0,
                "updated_at": "",
            })

    # If the resume had explicit github.com/user/repo links that weren't in Projects text
    if not resolved_projects and gh_info["explicit_repos"]:
        for r_info in gh_info["explicit_repos"]:
            resolved_projects.append({
                "mentioned_name": r_info["repo"],
                "matched": True,
                "match_score": 100.0,
                "repo_name": r_info["repo"],
                "repo_url": r_info["url"],
                "description": "Directly linked in resume",
                "language": "GitHub",
                "stars": 0,
                "forks": 0,
                "updated_at": "",
            })

    return {
        "github_username": username,
        "github_url": profile_url,
        "api_status": "matched" if status == "ok" else status,
        "total_public_repos": len(repos),
        "mentioned_titles": mentioned_titles,
        "projects": resolved_projects,
        "all_repos_preview": repos[:6],
    }
