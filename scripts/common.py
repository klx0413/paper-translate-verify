"""Shared helpers for the paper-translate-verify skill.

Standard library only (Python 3.8+). No third-party imports, no network.
"""
import json
import os
import re
import sys


# ---------------------------------------------------------------------------
# Paths / JSON
# ---------------------------------------------------------------------------

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, obj):
    ensure_dir(os.path.dirname(os.path.abspath(path)) or ".")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
    return path


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def write_text(path, text):
    ensure_dir(os.path.dirname(os.path.abspath(path)) or ".")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


# ---------------------------------------------------------------------------
# Token extractors (used by segment.py and audit.py)
# ---------------------------------------------------------------------------

_FULLWIDTH = str.maketrans(
    "０１２３４５６７８９（）［］｛｝，．：",
    "0123456789()[]{},.:",
)


def normalize_text(text):
    """Map fullwidth punctuation/digits to ASCII; keep original otherwise."""
    return text.translate(_FULLWIDTH)


_NUM_TOKEN = re.compile(
    r"\d{1,3}(?:[,\u00a0\s]\d{3})+(?:\.\d+)?"
    r"|\d+(?:\.\d+)?"
)


def extract_numbers(text):
    """Return numeric tokens (integers, decimals, and 1,000-style groupings)."""
    t = normalize_text(text)
    return _NUM_TOKEN.findall(t)


def number_multiset(text):
    """Canonical sorted list of numbers with grouping separators removed."""
    out = []
    for n in extract_numbers(text):
        out.append(re.sub(r"[,\s\u00a0]", "", n))
    return sorted(out)


_UNIT_STOP = {
    "per", "the", "a", "an", "in", "of", "and", "or", "to", "for", "with",
    "from", "at", "by", "on", "as", "than", "when", "where", "which", "that",
    "this", "these", "those", "is", "are", "was", "were", "be", "been", "have",
    "has", "had", "not", "no", "only", "each", "both", "all", "some", "any",
    "such", "between", "among", "under", "over", "after", "before", "using",
    "used", "shown", "figure", "table", "study", "results", "method",
    "section", "model", "one", "two", "three", "vs", "versus", "about",
    "approximately", "around", "nearly", "less", "more", "than",
}


def extract_number_units(text):
    """Return number followed by a unit symbol, e.g. '10 mg/L', '3.2 K', '5 %'."""
    t = normalize_text(text)
    pat = re.compile(
        r"(\d+(?:\.\d+)?)\s*([A-Za-z\u00b5\u03bc\u00b0%\u2030]+"
        r"(?:/[A-Za-z\u00b5\u03bc\u00b0]+)*)"
    )
    out = []
    for m in pat.finditer(t):
        if m.group(2).lower() in _UNIT_STOP:
            continue
        out.append({"value": m.group(1), "unit": m.group(2)})
    return out


CITATION_RE = re.compile(
    r"\\cite[tp]?\{[^}]*\}"
    r"|\[\d+(?:\s*[,;\u2013-]\s*\d+)*\]"
    r"|\((?:[A-Z][A-Za-z\-]+(?:\s+(?:and|&)\s+[A-Z][A-Za-z\-]+)?,\s*\d{4}[a-z]?(?:;\s*\d{4}[a-z]?)*\))"
)


def extract_citations(text):
    t = normalize_text(text)
    return [m.group(0) for m in CITATION_RE.finditer(t)]


FORMULA_RE = re.compile(
    r"(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$|\\\[[\s\S]*?\\\]|\\\([^\)]+?\\\))"
)


def extract_formulas(text):
    return [m.group(0) for m in FORMULA_RE.finditer(text)]


_NEGATION_CUES = [
    "cannot", "can not", "does not", "do not", "did not", "is not", "are not",
    "was not", "were not", "has not", "have not", "had not", "no ", "none",
    "never", "neither", "nor", "without", "not", "unlikely", "fails to",
    "rather than", "instead of", "only if", "unless", "although", "though",
    "however", "nevertheless", "whereas", "despite", "in contrast", "lack",
    "absent", "insufficient", "rarely", "seldom",
]


def extract_negation_cues(text):
    """Return cue tokens present in the (case-folded) source text."""
    low = " " + normalize_text(text).lower() + " "
    found = []
    for cue in _NEGATION_CUES:
        if cue in low:
            found.append(cue)
    return found


def extract_abbreviations(text):
    """Extract 'Term (TLA)' abbreviation definitions."""
    return re.findall(r"\b([A-Z][A-Za-z\- ]{2,40})\s+\(([A-Z]{2,10})\)", text)


def extract_term_candidates(text, min_len=3, min_count=1):
    """Rough domain-term candidates: repeated multi-word lowercase n-grams.

    Deliberately conservative: candidates are hints, not locked translations.
    The model must confirm a candidate exists in the source before locking it.
    """
    t = normalize_text(text)
    # keep words with letters, hyphen, digits (e.g. 'T-cell', 'NaCl')
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]*", t.lower())
    freq = {}
    for w in words:
        if len(w) >= min_len and w not in _STOPWORDS:
            freq[w] = freq.get(w, 0) + 1
    candidates = sorted([w for w, c in freq.items() if c >= min_count])
    return candidates


_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "were", "are", "was", "have",
    "has", "had", "from", "into", "than", "then", "them", "they", "their",
    "these", "those", "which", "where", "when", "while", "also", "such", "each",
    "other", "between", "among", "through", "during", "under", "over", "after",
    "before", "more", "most", "some", "any", "our", "its", "their", "there",
    "here", "using", "used", "based", "shown", "figure", "table", "study",
    "results", "result", "method", "methods", "section", "sections", "data",
    "model", "models", "one", "two", "three", "however", "therefore", "thus",
    "due", "well", "may", "can", "could", "would", "should", "will", "about",
    "above", "below", "both", "all", "not", "but", "because", "example",
}


# ---------------------------------------------------------------------------
# Envelope helpers
# ---------------------------------------------------------------------------

ENVELOPE_FIELDS = [
    "case_id", "status", "status_reason", "sources", "uncertainty",
    "change_records", "limits",
]

TRACK_FIELDS = [
    "source_language", "target_language", "glossary", "segments", "audit",
    "verification",
]


def envelope(case_id, status, status_reason="", sources=None,
             uncertainty=None, change_records=None, limits=None):
    return {
        "case_id": case_id,
        "status": status,
        "status_reason": status_reason,
        "sources": sources if sources is not None else [],
        "uncertainty": uncertainty if uncertainty is not None else [],
        "change_records": change_records if change_records is not None else [],
        "limits": limits if limits is not None else [],
    }
