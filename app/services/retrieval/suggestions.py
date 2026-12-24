"""Lightweight, content-derived suggested questions without LLM calls or passage leakage.

Inspects only authorized ready chunks locally and returns generic, safe question
templates based on section headings and structural cues. Never emits raw document
text, personal data, numbers, or credentials.
"""
from __future__ import annotations

import re
from threading import Lock
from typing import Iterable

_cache: dict[tuple[str, int], list[str]] = {}
_cache_lock = Lock()

_DEFAULT_SUGGESTIONS = [
    "Summarize the main points.",
    "What topics are covered?",
    "Explain the key takeaways in plain language.",
]

# Each rule maps a generic structural/topical signal found in headings or body
# text to a safe, domain-neutral question template (zero verbatim document text).
_SIGNALS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(skills?|technolog(?:y|ies)|programming languages?|tech stack|tools?)\b", re.I), "Which skills and technologies are listed?"),
    (re.compile(r"\b(experience|employment|career|work history|worked at|engineer at)\b", re.I), "What work experience is described?"),
    (re.compile(r"\b(projects?|portfolio|built|developed)\b", re.I), "What projects are highlighted?"),
    (re.compile(r"\b(education|university|degree|certification)\b", re.I), "What education or credentials are mentioned?"),
    (re.compile(r"\b(prerequisite|requirement|eligib|must\b|mandatory|required)\b", re.I), "What are the main requirements?"),
    (re.compile(r"\b(install|setup|getting started|quickstart|configure|deploy)\b", re.I), "What are the setup steps?"),
    (re.compile(r"\b(deadline|due date|expire|expiry|schedule|cron|within \d+|calendar days?)\b", re.I), "What are the important deadlines or schedules?"),
    (re.compile(r"\b(approv|responsible|owner|sign[- ]off|manager|director|who\b)\b", re.I), "Who is responsible for approval or ownership?"),
    (re.compile(r"\b(non[- ]compliance|penalty|unapproved|violation|deviation|quarantine|fail(?:ed|ure))\b", re.I), "What happens if requirements are not met?"),
    (re.compile(r"\b(revenue|margin|profit|budget|cost|quarter|q[1-4]|forecast|bookings?)\b", re.I), "Which key figures or metrics are reported?"),
    (re.compile(r"\b(risk|limitation|challenge|issue|warning|error|troubleshoot)\b", re.I), "What risks or issues are described?"),
    (re.compile(r"\b(command|cli|docker|kubectl|databricks|redis|port\s+\d+|endpoint|api)\b", re.I), "Which key commands or configuration details are documented?"),
    (re.compile(r"\b(policy|rule|guideline|agreement|compliance|procedure|protocol)\b", re.I), "Summarize the main rules or procedure."),
    (re.compile(r"\b(conclusion|summary|recommend|finding|takeaway|overview)\b", re.I), "Summarize the main findings."),
)


def derive_suggestions(payloads: Iterable[dict], *, filename: str = "", max_items: int = 3) -> list[str]:
    """Generate up to `max_items` safe question templates from authorized chunk payloads."""
    sections = []
    bodies = []
    for pl in payloads:
        if not isinstance(pl, dict):
            continue
        sec = (pl.get("section") or pl.get("slide_title") or "").strip()
        txt = (pl.get("text") or pl.get("content") or "")[:1200]
        if sec and sec.lower() not in ("general", "document"):
            sections.append(sec)
        if txt:
            bodies.append(txt)

    heading_blob = f"{filename}\n" + "\n".join(sections)
    body_blob = "\n".join(bodies[:8])

    chosen: list[str] = []
    # Prefer signals matched in headings/metadata first, then body text.
    for blob in (heading_blob, body_blob):
        if not blob.strip():
            continue
        for pattern, template in _SIGNALS:
            if template in chosen:
                continue
            if pattern.search(blob):
                chosen.append(template)
                if len(chosen) >= max_items:
                    return chosen

    for fallback in _DEFAULT_SUGGESTIONS:
        if fallback not in chosen:
            chosen.append(fallback)
        if len(chosen) >= max_items:
            break
    return chosen[:max_items]


def cached_suggestions(uid: str, chunks: int, loader) -> list[str]:
    """Cache safe generic templates per immutable ready upload revision."""
    key = (uid, chunks)
    with _cache_lock:
        if key in _cache:
            return list(_cache[key])
    try:
        items = derive_suggestions(loader())
    except Exception:
        return list(_DEFAULT_SUGGESTIONS)
    with _cache_lock:
        _cache[key] = list(items)
    return list(items)
