"""Lightweight academic paper section heading detection."""

import re

# Leading section numbering patterns such as "1.", "2.1", "II.", "A."
_NUMBER_PREFIX_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?|[IVXLC]+\.|[A-Z]\.)\s+",
    re.IGNORECASE,
)

# Canonical section headings mapped from normalized lowercase variants.
_KNOWN_SECTIONS: dict[str, str] = {
    "abstract": "Abstract",
    "introduction": "Introduction",
    "background": "Background",
    "related work": "Related Work",
    "related works": "Related Work",
    "literature review": "Literature Review",
    "methodology": "Methodology",
    "methods": "Methodology",
    "materials and methods": "Methodology",
    "proposed method": "Methodology",
    "proposed methodology": "Methodology",
    "proposed approach": "Methodology",
    "experimental setup": "Experimental Setup",
    "experiments": "Experiments",
    "evaluation": "Evaluation",
    "results": "Results",
    "results and discussion": "Results and Discussion",
    "discussion": "Discussion",
    "limitations": "Limitations",
    "limitations and future work": "Limitations",
    "conclusion": "Conclusion",
    "conclusions": "Conclusion",
    "conclusion and future work": "Conclusion",
    "conclusions and future work": "Conclusion",
    "future work": "Future Work",
    "acknowledgements": "Acknowledgements",
    "acknowledgments": "Acknowledgements",
    "references": "References",
    "bibliography": "References",
}


def detect_section_heading(line: str) -> str | None:
    """Return a normalized section name if a line clearly represents a paper heading.

    Returns None when a line cannot be reliably identified as a heading so callers
    never invent or guess section metadata.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return None

    # Sentences ending in terminal punctuation are body text, not headings.
    if stripped.endswith((".", "?", "!", ";", ",")):
        return None

    cleaned = stripped.rstrip(":").strip()
    without_number = _NUMBER_PREFIX_RE.sub("", cleaned).strip()
    normalized = re.sub(r"\s+", " ", without_number).lower()

    return _KNOWN_SECTIONS.get(normalized)
