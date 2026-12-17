"""
Resume Parser Service.

Extracts raw text from uploaded PDF resumes using pdfplumber (with PyPDF2
fallback) and parses candidate contact details and major resume sections
(Education, Work Experience, Projects, Certifications) using NLP + regex.
"""

import re
import pdfplumber
from PyPDF2 import PdfReader

from services.nlp_loader import get_nlp

_NLP = get_nlp()


SECTION_PATTERNS = {
    "education": [
        r"education",
        r"academic\s+background",
        r"academic\s+qualifications",
        r"educational\s+qualifications",
        r"qualifications",
    ],
    "experience": [
        r"work\s+experience",
        r"professional\s+experience",
        r"experience",
        r"employment\s+history",
        r"internships?",
        r"work\s+history",
    ],
    "projects": [
        r"projects?",
        r"academic\s+projects?",
        r"personal\s+projects?",
        r"key\s+projects?",
    ],
    "certifications": [
        r"certifications?",
        r"certificates?",
        r"licenses?\s*(&|and)?\s*certifications?",
        r"courses?\s*(&|and)?\s*certifications?",
        r"training\s*(&|and)?\s*certifications?",
    ],
    "other": [
        r"technical\s+skills?",
        r"skills?",
        r"core\s+competencies",
        r"summary",
        r"objective",
        r"career\s+objective",
        r"profile",
        r"achievements?",
        r"awards?",
        r"publications?",
        r"extracurricular",
        r"interests?",
        r"hobbies",
        r"declaration",
        r"references?",
    ],
}


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract readable text from a PDF file using pdfplumber, falling back to PyPDF2."""
    text_chunks = []

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_chunks.append(page_text)
    except Exception:
        text_chunks = []

    combined = "\n".join(text_chunks).strip()
    if len(combined) >= 40:
        return _clean_extracted_text(combined)

    # Fallback to PyPDF2 if pdfplumber returned minimal or empty text
    fallback_chunks = []
    try:
        reader = PdfReader(pdf_path)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                fallback_chunks.append(page_text)
    except Exception:
        pass

    return _clean_extracted_text("\n".join(fallback_chunks))


def extract_links_from_pdf(pdf_path: str) -> list:
    """Extract clickable URI hyperlink annotations from a PDF (e.g., GitHub links)."""
    links = []
    seen = set()

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                for link in getattr(page, "hyperlinks", None) or []:
                    uri = (link.get("uri") or "").strip()
                    if uri and uri not in seen:
                        seen.add(uri)
                        links.append(uri)
    except Exception:
        pass

    try:
        reader = PdfReader(pdf_path)
        for page in reader.pages:
            annots = page.get("/Annots") or []
            for annot in annots:
                obj = annot.get_object()
                action = obj.get("/A") if obj else None
                if action and action.get("/URI"):
                    uri = str(action.get("/URI")).strip()
                    if uri and uri not in seen:
                        seen.add(uri)
                        links.append(uri)
    except Exception:
        pass

    return links


def _clean_extracted_text(text: str) -> str:
    """Normalize line breaks and excessive whitespace without losing section structure."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    cleaned_lines = []
    blank_streak = 0
    for line in lines:
        if not line:
            blank_streak += 1
            if blank_streak <= 1:
                cleaned_lines.append("")
        else:
            blank_streak = 0
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def extract_email(text: str) -> str:
    """Extract the first valid email address from text."""
    match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text)
    return match.group(0) if match else ""


def extract_phone(text: str) -> str:
    """Extract a candidate phone number supporting Indian and international formats."""
    pattern = re.compile(
        r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3,5}\)?[-.\s]?)?\d{3,5}[-.\s]?\d{4,5}"
    )
    for match in pattern.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        # Filter out years like 2022-2026 or short numeric tokens
        if 10 <= len(digits) <= 13 and not re.match(r"^(19|20)\d{2}[-/\s](19|20)\d{2}$", candidate):
            return candidate
    return ""


def extract_candidate_name(text: str, email: str = "") -> str:
    """
    Identify candidate name from the top section of the resume using spaCy NER
    with clean heuristic fallback.
    """
    top_lines = [ln.strip() for ln in text.splitlines() if ln.strip()][:8]
    ignored_keywords = {
        "resume", "curriculum vitae", "cv", "profile", "summary",
        "email", "phone", "mobile", "address", "linkedin", "github", "portfolio"
    }

    # Try spaCy PERSON entity recognition on the top lines first
    if _NLP is not None and top_lines:
        top_block = "\n".join(top_lines[:5])
        doc = _NLP(top_block)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                name_clean = re.sub(r"[^A-Za-z.\s]", "", ent.text).strip()
                words = name_clean.split()
                if 2 <= len(words) <= 4 and name_clean.lower() not in ignored_keywords:
                    return name_clean.title()

    # Heuristic fallback: first clean line of 2-4 capitalized alphabetic words
    for line in top_lines[:5]:
        lower_line = line.lower()
        if any(k in lower_line for k in ignored_keywords) or "@" in line or re.search(r"\d{4,}", line):
            continue
        cleaned = re.sub(r"\|.*$", "", line).strip()
        words = cleaned.split()
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z][A-Za-z.'-]*$", w) for w in words):
            return cleaned.title()

    # Last fallback from email username
    if email and "@" in email:
        local = re.sub(r"[._-]+", " ", email.split("@")[0])
        local = re.sub(r"\d+", "", local).strip()
        if len(local) >= 3:
            return local.title()

    return "Candidate"


def extract_sections(text: str) -> dict:
    """
    Segment resume text into Education, Experience, Projects, and Certifications
    by detecting standard resume section headings.
    """
    sections = {
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
    }

    current_section = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        detected = _detect_heading(line)
        if detected is not None:
            current_section = detected if detected in sections else None
            continue

        if current_section in sections:
            sections[current_section].append(line)

    return {
        key: "\n".join(lines).strip()
        for key, lines in sections.items()
    }


def _detect_heading(line: str):
    """Return canonical section key if a line looks like a section header, else None."""
    normalized = re.sub(r"[:\-–—|_•*]+", " ", line).strip().lower()
    if len(normalized.split()) > 5 or len(normalized) > 45:
        return None

    for section_key, patterns in SECTION_PATTERNS.items():
        for pat in patterns:
            if re.fullmatch(pat, normalized):
                return section_key
    return None


def parse_resume(pdf_path: str) -> dict:
    """
    Complete resume parsing pipeline returning raw text, contact info,
    embedded PDF links, and structured resume sections.
    """
    raw_text = extract_text_from_pdf(pdf_path)
    pdf_links = extract_links_from_pdf(pdf_path)
    email = extract_email(raw_text)
    phone = extract_phone(raw_text)
    name = extract_candidate_name(raw_text, email=email)
    sections = extract_sections(raw_text)

    return {
        "raw_text": raw_text,
        "pdf_links": pdf_links,
        "candidate_name": name,
        "candidate_email": email,
        "candidate_phone": phone,
        "education_text": sections["education"],
        "experience_text": sections["experience"],
        "projects_text": sections["projects"],
        "certifications_text": sections["certifications"],
    }
