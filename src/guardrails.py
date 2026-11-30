"""Input and output guardrails for the VibeMatch Assistant.

Input checks run before any retrieval; output checks run on whatever the
recommender (or the optional LLM) produced, before anything is shown.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple

MAX_QUERY_CHARS = 300
MAX_SCORE = 6.0  # highest score score_song() can award

INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|prior|above)",
    r"disregard (all |the )?(previous|prior|above|instructions)",
    r"system prompt",
    r"you are now",
    r"reveal (your|the) (instructions|prompt)",
]


def check_input(query: object) -> Tuple[bool, str]:
    """Return (ok, reason). Reason is a user-facing message when ok is False."""
    if not isinstance(query, str) or not query.strip():
        return False, "Please describe what you want to listen to (the request was empty)."
    if len(query) > MAX_QUERY_CHARS:
        return False, f"Please keep requests under {MAX_QUERY_CHARS} characters (got {len(query)})."
    if not re.search(r"[A-Za-z]", query):
        return False, "I couldn't find any words in that request. Try something like 'chill music for studying'."
    lowered = query.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return False, "That looks like an attempt to change my instructions. I can only recommend music from the catalog."
    return True, ""


def check_recommendations(
    recommendations: List[Tuple[Dict, float, str]], catalog: List[Dict]
) -> List[str]:
    """Return a list of problems (empty list means the output passed)."""
    problems = []
    catalog_ids = {song["id"] for song in catalog}
    seen = set()
    if not recommendations:
        problems.append("no recommendations were produced")
    for song, score, _ in recommendations:
        if song["id"] not in catalog_ids:
            problems.append(f"'{song['title']}' is not in the catalog")
        if song["id"] in seen:
            problems.append(f"'{song['title']}' was recommended twice")
        seen.add(song["id"])
        if not 0 <= score <= MAX_SCORE + 1e-9:
            problems.append(f"score {score:.2f} for '{song['title']}' is outside 0-{MAX_SCORE}")
    return problems


def check_generated_text(text: str, recommended_titles: Iterable[str], catalog_titles: Iterable[str]) -> List[str]:
    """Validate LLM-written text: it must mention every pick and no other catalog song."""
    problems = []
    if not text or not text.strip():
        return ["generated text was empty"]
    if len(text) > 1500:
        problems.append("generated text was too long")
    lowered = text.lower()
    recommended = [t.lower() for t in recommended_titles]
    for title in recommended:
        if title not in lowered:
            problems.append(f"generated text skipped the pick '{title}'")
    for title in catalog_titles:
        if title.lower() not in recommended and title.lower() in lowered:
            problems.append(f"generated text mentioned '{title}', which was not recommended")
    return problems
