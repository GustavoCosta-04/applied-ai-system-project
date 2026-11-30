"""VibeMatch Assistant: ask for music in plain English, get grounded picks.

Pipeline (each step is recorded in the trace written to logs/agent_trace.jsonl):

    1. check_input      guardrail on the raw request
    2. extract_signals  read genre/mood/energy/tempo/acoustic words from the text
    3. retrieve         search the knowledge base + look for a named catalog song
    4. decide           refuse if nothing music-related was found
    5. build_profile    merge defaults, retrieved hints, named song, explicit words
    6. recommend        the original Module 3 scorer (src/recommender.py)
    7. check_output     guardrail on the ranked list
    8. generate         template answer, or Gemini answer that must pass a guardrail
    9. score_confidence how much to trust the answer, with warnings

Usage:
    python -m src.assistant "chill music for studying"
    python -m src.assistant            # interactive mode
    python -m src.assistant --llm "..."  # let Gemini write the answer (needs GEMINI_API_KEY)
    python -m src.assistant --no-rag "..."  # baseline without retrieval, for comparison
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src import generator, guardrails
from src.profile_builder import MIN_RELEVANCE, build_profile, extract_signals
from src.recommender import load_songs, recommend_songs
from src.retriever import PROJECT_ROOT, Retriever, load_knowledge_base

LOG_DIR = PROJECT_ROOT / "logs"
TRACE_FILE = LOG_DIR / "agent_trace.jsonl"
LOW_CONFIDENCE = 0.55
STRONG_RELEVANCE = 0.25  # a top doc this strong is trusted on its own...
MIN_MARGIN = 0.04        # ...otherwise it must lead the runner-up by this much

log = logging.getLogger("vibematch")


def setup_logging(level: int = logging.INFO) -> None:
    """Log to logs/vibematch.log (always) without cluttering the console."""
    if log.handlers:
        return
    LOG_DIR.mkdir(exist_ok=True)
    handler = logging.FileHandler(LOG_DIR / "vibematch.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(handler)
    log.setLevel(level)


@dataclass
class AssistantResponse:
    query: str
    status: str  # "ok" or "refused"
    message: str
    recommendations: List[Dict] = field(default_factory=list)
    profile: Dict = field(default_factory=dict)
    sources: Dict = field(default_factory=dict)
    retrieved: List[Dict] = field(default_factory=list)
    confidence: float = 0.0
    warnings: List[str] = field(default_factory=list)
    generated_by: str = "template"
    trace: List[Dict] = field(default_factory=list)


class VibeMatchAssistant:
    def __init__(self, use_rag: bool = True, use_llm: bool = False, write_trace: bool = True):
        setup_logging()
        self.songs = load_songs(str(PROJECT_ROOT / "data" / "songs.csv"))
        self.retriever = Retriever(load_knowledge_base(), self.songs)
        self.use_rag = use_rag
        self.use_llm = use_llm
        self.write_trace = write_trace

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _step(trace: List[Dict], name: str, **details) -> None:
        trace.append({"step": name, **details})
        log.info("%s %s", name, json.dumps(details, default=str))

    def _finish(self, response: AssistantResponse) -> AssistantResponse:
        if self.write_trace:
            LOG_DIR.mkdir(exist_ok=True)
            record = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "use_rag": self.use_rag, **asdict(response)}
            record.pop("message")
            with open(TRACE_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, default=str) + "\n")
        return response

    # ------------------------------------------------------------------ pipeline
    def ask(self, query: str, k: int = 5) -> AssistantResponse:
        trace: List[Dict] = []

        ok, reason = guardrails.check_input(query)
        self._step(trace, "check_input", ok=ok, reason=reason)
        if not ok:
            log.warning("refused input: %s", reason)
            return self._finish(AssistantResponse(str(query), "refused", reason, trace=trace))

        signals = extract_signals(query)
        self._step(trace, "extract_signals", **asdict(signals))

        retrieved, song_ref = [], None
        if self.use_rag:
            retrieved = self.retriever.search(query, k=3)
            song_ref = self.retriever.find_song_reference(query)
        self._step(
            trace, "retrieve",
            documents=[(r.document.doc_id, r.score) for r in retrieved],
            song_reference=song_ref.document.title if song_ref else None,
        )

        relevant = [r for r in retrieved if r.score >= MIN_RELEVANCE]
        has_direct_evidence = signals.any() or song_ref is not None or bool(signals.unsupported_genres)
        # When retrieval is the ONLY evidence, it must be strong OR clearly ahead of
        # the runner-up. Found in testing: "what's the weather tomorrow" weakly and
        # almost equally matched the summer and rainy-day docs (0.172 vs 0.171)
        # through the word "weather". A plain score cut-off also refused
        # "music for running" (0.19, no runner-up), so the margin matters too.
        runner_up = relevant[1].score if len(relevant) > 1 else 0.0
        retrieval_is_clear = bool(relevant) and (
            relevant[0].score >= STRONG_RELEVANCE or relevant[0].score - runner_up >= MIN_MARGIN
        )
        on_topic = has_direct_evidence or retrieval_is_clear
        self._step(trace, "decide", on_topic=on_topic, relevant_docs=len(relevant),
                   direct_evidence=has_direct_evidence, retrieval_is_clear=retrieval_is_clear)
        if not on_topic:
            msg = ("I can only help with music recommendations, and I couldn't connect that request to any "
                   "genre, mood or activity I know. Try something like 'upbeat songs for a road trip'.")
            return self._finish(AssistantResponse(query, "refused", msg, retrieved=self._docs(retrieved), trace=trace))

        built = build_profile(signals, retrieved, song_ref)
        self._step(trace, "build_profile", profile=built.profile, sources=built.sources)

        pool = [s for s in self.songs if s["genre"] not in signals.avoid_genres and s["id"] != built.seed_song_id]
        recs = recommend_songs(built.profile, pool, k=k)
        self._step(trace, "recommend", picks=[(s["title"], round(score, 2)) for s, score, _ in recs])

        problems = guardrails.check_recommendations(recs, self.songs)
        self._step(trace, "check_output", problems=problems)
        if problems:
            log.error("output guardrail failed: %s", problems)
            return self._finish(AssistantResponse(
                query, "refused", "Something went wrong building recommendations: " + "; ".join(problems),
                trace=trace))

        message = generator.template_answer(query, built.profile, built.sources, built.used_documents, recs)
        generated_by = "template"
        if self.use_llm:
            llm_text = generator.gemini_answer(generator.build_llm_prompt(query, built.used_documents, recs))
            llm_problems = (
                guardrails.check_generated_text(llm_text, [s["title"] for s, _, _ in recs], [s["title"] for s in self.songs])
                if llm_text else ["no LLM response"]
            )
            self._step(trace, "generate_llm", problems=llm_problems)
            if not llm_problems:
                message, generated_by = llm_text, "gemini"
        self._step(trace, "generate", generated_by=generated_by)

        confidence, warnings = self._confidence(signals, built, recs, song_ref)
        self._step(trace, "score_confidence", confidence=confidence, warnings=warnings)

        return self._finish(AssistantResponse(
            query=query, status="ok", message=message,
            recommendations=[
                {"id": s["id"], "title": s["title"], "artist": s["artist"], "genre": s["genre"],
                 "mood": s["mood"], "energy": s["energy"], "score": round(score, 2), "explanation": expl}
                for s, score, expl in recs
            ],
            profile=built.profile, sources=built.sources, retrieved=self._docs(retrieved),
            confidence=confidence, warnings=warnings, generated_by=generated_by, trace=trace,
        ))

    @staticmethod
    def _docs(results) -> List[Dict]:
        return [{"id": r.document.doc_id, "title": r.document.title, "score": r.score} for r in results]

    @staticmethod
    def _confidence(signals, built, recs, song_ref) -> Tuple[float, List[str]]:
        """0-1 trust score: how clearly we understood the request x how well the catalog matched it."""
        warnings = []
        if signals.any() or song_ref is not None:
            understanding = 1.0
        elif built.used_documents:
            understanding = min(1.0, built.used_documents[0].score / 0.35)
        else:
            understanding = 0.2
        match_quality = recs[0][1] / guardrails.MAX_SCORE if recs else 0.0
        confidence = 0.5 * understanding + 0.5 * match_quality

        if signals.unsupported_genres and not signals.genre:
            confidence *= 0.6
            warnings.append(
                f"The catalog has no {', '.join(signals.unsupported_genres)} songs, so these are the closest matches."
            )
        genre = built.profile["favorite_genre"]
        if genre and not any(s["genre"] == genre for s, _, _ in recs[:3]):
            warnings.append(f"No {genre} song made the top 3; the catalog's {genre} options may not fit the other preferences.")
        confidence = round(min(confidence, 1.0), 2)
        if confidence < LOW_CONFIDENCE:
            warnings.append("Low confidence: try naming a genre, mood or activity to get better picks.")
        return confidence, warnings


def format_response(resp: AssistantResponse) -> str:
    if resp.status != "ok":
        return f"[REFUSED] {resp.message}"
    out = [resp.message, "", f"Confidence: {resp.confidence:.2f}  (answer written by: {resp.generated_by})"]
    out += [f"Warning: {w}" for w in resp.warnings]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="VibeMatch Assistant: music picks from plain English.")
    parser.add_argument("query", nargs="*", help="what you want to listen to")
    parser.add_argument("--llm", action="store_true", help="let Gemini write the answer (needs GEMINI_API_KEY)")
    parser.add_argument("--no-rag", action="store_true", help="baseline: skip retrieval")
    parser.add_argument("-k", type=int, default=5, help="number of songs (default 5)")
    args = parser.parse_args(argv)

    assistant = VibeMatchAssistant(use_rag=not args.no_rag, use_llm=args.llm)
    if args.query:
        print(format_response(assistant.ask(" ".join(args.query), k=args.k)))
        return
    print("VibeMatch Assistant - describe what you want to hear (blank line to quit).")
    while True:
        try:
            query = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not query:
            break
        print(format_response(assistant.ask(query, k=args.k)))


if __name__ == "__main__":
    main(sys.argv[1:])
