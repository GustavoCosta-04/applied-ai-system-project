"""Write the answer the user sees, grounded in the retrieved documents.

Default: a deterministic template (reproducible, no API key needed).
Optional: Google Gemini writes the answer from the same retrieved context when
GEMINI_API_KEY is set and --llm is passed. The LLM text is checked by
guardrails.check_generated_text(); if it fails, the template answer is used.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from typing import Dict, List, Optional, Tuple

from src.retriever import RetrievalResult

log = logging.getLogger("vibematch.generator")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _song_reason(song: Dict, profile: Dict, docs: List[RetrievalResult]) -> str:
    """One grounded sentence tying a song back to the knowledge it was chosen with."""
    for result in docs:
        hints = result.document.hints
        if song["genre"] == hints["favorite_genre"]:
            return f"{song['genre']} is what \"{result.document.title}\" [{result.document.doc_id}] suggests"
        if song["mood"] == hints["favorite_mood"]:
            return f"its {song['mood']} mood fits \"{result.document.title}\" [{result.document.doc_id}]"
    gap = abs(song["energy"] - float(profile["target_energy"]))
    return f"its energy ({song['energy']:.2f}) is within {gap:.2f} of your target"


def template_answer(
    query: str,
    profile: Dict,
    sources: Dict[str, str],
    docs: List[RetrievalResult],
    recommendations: List[Tuple[Dict, float, str]],
) -> str:
    lines = [f'Request: "{query}"']
    if docs:
        found = ", ".join(f"{r.document.title} [{r.document.doc_id}, {r.score:.2f}]" for r in docs)
        lines.append(f"Retrieved: {found}")
    else:
        lines.append("Retrieved: nothing relevant in the knowledge base; using your words only.")
    lines.append(
        "Profile: genre={g} ({gs}), mood={m} ({ms}), energy={e:.2f}, valence={v:.2f}, "
        "tempo={t:.0f} BPM, acoustic={a}".format(
            g=profile["favorite_genre"] or "any", gs=sources["favorite_genre"],
            m=profile["favorite_mood"] or "any", ms=sources["favorite_mood"],
            e=float(profile["target_energy"]), v=float(profile["target_valence"]),
            t=float(profile["target_tempo"]), a=profile["likes_acoustic"],
        )
    )
    lines.append("")
    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        lines.append(f"{rank}. {song['title']} by {song['artist']} ({song['genre']}, {song['mood']}) - {score:.2f}/6.00")
        lines.append(f"   Why: {_song_reason(song, profile, docs)}. Score parts: {explanation}")
    return "\n".join(lines)


def build_llm_prompt(query: str, docs: List[RetrievalResult], recommendations) -> str:
    context = "\n\n".join(f"[{r.document.doc_id}] {r.document.title}: {r.document.text}" for r in docs)
    picks = "\n".join(
        f"- {song['title']} by {song['artist']} (genre {song['genre']}, mood {song['mood']}, "
        f"energy {song['energy']}, score {score:.2f}/6; {expl})"
        for song, score, expl in recommendations
    )
    return (
        "You are VibeMatch, a music assistant. Using ONLY the context and the ranked picks below, "
        "write a short friendly answer (under 150 words) to the listener's request. Mention every "
        "pick by its exact title, in order, with one reason each, and cite the context id in square "
        "brackets when you use it. Do not invent songs, artists or facts.\n\n"
        f"Listener request: {query}\n\nContext:\n{context or '(none)'}\n\nRanked picks:\n{picks}"
    )


def gemini_answer(prompt: str, timeout: float = 20.0) -> Optional[str]:
    """Call Gemini's REST API. Returns None (and logs why) on any problem."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        log.info("GEMINI_API_KEY not set; skipping LLM generation")
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 400},
    }).encode("utf-8")
    request = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as exc:  # network, quota, malformed response...
        log.warning("Gemini call failed: %s", exc)
        return None
