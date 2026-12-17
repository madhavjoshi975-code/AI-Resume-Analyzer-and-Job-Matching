"""
Shared spaCy NLP Model Loader.

Ensures `en_core_web_sm` is loaded only once per process instead of once
per service module, cutting startup time and memory usage significantly.
"""

try:
    import spacy
    _SHARED_NLP = spacy.load("en_core_web_sm")
except Exception:
    try:
        import spacy
        _SHARED_NLP = spacy.blank("en")
    except Exception:
        _SHARED_NLP = None


def get_nlp():
    """Return the shared spaCy Language pipeline instance (or None)."""
    return _SHARED_NLP
