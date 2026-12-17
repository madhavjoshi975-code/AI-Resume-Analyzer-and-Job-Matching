"""
NLP Skill Extractor & Text Preprocessor Service.

Uses NLTK (tokenization, stopword removal, WordNet lemmatization) and spaCy
(PhraseMatcher + NLP pipeline) against a curated technical skills taxonomy
to extract and categorize skills accurately from resume text.
"""

import json
import os
import re
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

from config import Config
from services.nlp_loader import get_nlp

try:
    from spacy.matcher import PhraseMatcher
except Exception:
    PhraseMatcher = None


def _ensure_nltk_resources():
    """Download required NLTK corpora quietly if missing."""
    resources = [
        ("tokenizers/punkt", "punkt"),
        ("tokenizers/punkt_tab", "punkt_tab"),
        ("corpora/stopwords", "stopwords"),
        ("corpora/wordnet", "wordnet"),
    ]
    for path, pkg in resources:
        try:
            nltk.data.find(path)
        except LookupError:
            try:
                nltk.download(pkg, quiet=True)
            except Exception:
                pass


_ensure_nltk_resources()

try:
    _STOP_WORDS = set(stopwords.words("english"))
except Exception:
    _STOP_WORDS = {
        "the", "and", "or", "is", "are", "was", "were", "in", "on", "at",
        "to", "for", "of", "with", "a", "an", "by", "from", "as", "this", "that",
    }

_LEMMATIZER = WordNetLemmatizer()

# Reuse the single shared spaCy model instance for PhraseMatcher
_SPACY_NLP = get_nlp()


def load_skills_taxonomy() -> dict:
    """Load categorized skills and aliases from datasets/skills_taxonomy.json."""
    if not os.path.exists(Config.SKILLS_TAXONOMY_PATH):
        return {}
    with open(Config.SKILLS_TAXONOMY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _build_spacy_matcher(taxonomy: dict):
    """Build a spaCy PhraseMatcher for multi-word and single-word skill phrases."""
    if _SPACY_NLP is None or PhraseMatcher is None:
        return None, {}

    matcher = PhraseMatcher(_SPACY_NLP.vocab, attr="LOWER")
    alias_lookup = {}

    for category, skills in taxonomy.items():
        for entry in skills:
            canonical = entry["name"]
            for alias in entry.get("aliases", [canonical.lower()]):
                # Single-letter skills like C / R are handled by strict regex to avoid false positives
                if len(alias.strip()) <= 1:
                    continue
                alias_lower = alias.lower().strip()
                alias_lookup[alias_lower] = (canonical, category)
                matcher.add(canonical, [_SPACY_NLP.make_doc(alias_lower)])

    return matcher, alias_lookup


_TAXONOMY = load_skills_taxonomy()
_PHRASE_MATCHER, _ALIAS_LOOKUP = _build_spacy_matcher(_TAXONOMY)


def preprocess_text(text: str) -> str:
    """
    Preprocess text using NLTK:
    1. Lowercase & normalize symbols while keeping tech terms (c++, c#, .net, node.js)
    2. Tokenization (NLTK word_tokenize with regex fallback)
    3. Stopword removal
    4. Lemmatization
    Returns space-joined cleaned tokens suitable for TF-IDF vectorization.
    """
    if not text:
        return ""

    normalized = text.lower()
    normalized = re.sub(r"[^a-z0-9+#.\s-]", " ", normalized)

    try:
        tokens = word_tokenize(normalized)
    except Exception:
        tokens = re.findall(r"[a-z0-9+#.]+", normalized)

    cleaned_tokens = []
    for tok in tokens:
        tok = tok.strip(".-")
        if not tok or len(tok) < 2 and tok not in {"c", "r"}:
            continue
        if tok in _STOP_WORDS:
            continue
        try:
            lemma = _LEMMATIZER.lemmatize(tok)
        except Exception:
            lemma = tok
        cleaned_tokens.append(lemma)

    return " ".join(cleaned_tokens)


def extract_skills(text: str) -> list:
    """
    Extract technical and professional skills from resume text using:
    1. spaCy PhraseMatcher over normalized aliases
    2. Boundary-safe regex matching for special-character & short tokens (C, C++, C#, SQL)
    Returns a sorted list of unique dicts:
      [{"skill_name": str, "skill_category": str, "confidence_score": float}, ...]
    """
    if not text:
        return []

    found = {}  # canonical_name -> {"skill_name", "skill_category", "confidence_score"}
    lower_text = text.lower()

    # Step 1: spaCy PhraseMatcher pass
    if _SPACY_NLP is not None and _PHRASE_MATCHER is not None:
        doc = _SPACY_NLP(text[:100000])
        matches = _PHRASE_MATCHER(doc)
        for match_id, start, end in matches:
            span_text = doc[start:end].text.lower().strip()
            canonical_info = _ALIAS_LOOKUP.get(span_text)
            if canonical_info:
                canonical_name, category = canonical_info
                _register_skill(found, canonical_name, category, 0.95)

    # Step 2: Boundary-safe regex pass (catches C++, C#, Node.js, CI/CD, single-token aliases)
    for category, skills in _TAXONOMY.items():
        for entry in skills:
            canonical = entry["name"]
            for alias in entry.get("aliases", []):
                alias_l = alias.lower().strip()
                if not alias_l:
                    continue
                # Strict boundary check so "c" doesn't match inside words or "tf" inside "TF-IDF"
                pattern = r"(?<![A-Za-z0-9_-])" + re.escape(alias_l) + r"(?![A-Za-z0-9_-])"
                if alias_l in {"c", "r"}:
                    # Require explicit context for single-letter languages (e.g., "C, C++" or "C language")
                    pattern = r"(?:(?<=[\s,/|•])|^)" + re.escape(alias_l) + r"(?=[\s,/|•+]|$)"
                if re.search(pattern, lower_text):
                    # Check single-letter 'c' isn't just an initial like "C. Kumar"
                    if alias_l == "c" and not re.search(r"\b(?:c\s*,|\bc\+\+|\bc\s+programming|\bc\s+language)\b", lower_text):
                        continue
                    if alias_l == "r" and not re.search(r"\b(?:r\s+programming|rstudio|\br\s*,|\bpython\s*,\s*r)\b", lower_text):
                        continue
                    _register_skill(found, canonical, category, 1.00)

    # Sort deterministically by category then skill name
    return sorted(found.values(), key=lambda x: (x["skill_category"], x["skill_name"]))


def _register_skill(found: dict, canonical_name: str, category: str, confidence: float):
    """Store skill with highest observed confidence."""
    existing = found.get(canonical_name)
    if existing is None or confidence > existing["confidence_score"]:
        found[canonical_name] = {
            "skill_name": canonical_name,
            "skill_category": category,
            "confidence_score": round(confidence, 2),
        }
