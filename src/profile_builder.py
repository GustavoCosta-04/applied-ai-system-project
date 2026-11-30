"""Turn a plain-English request into the user-profile dict that score_song() expects.

Every field in the profile records *where* its value came from, so the assistant
can explain itself and the evaluation can check the reasoning, not only the
final answer. Priority, lowest to highest:

    default  <  retrieved knowledge docs  <  named catalog song  <  explicit words in the request
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.retriever import RetrievalResult

# Retrieved documents below this cosine score are treated as noise.
MIN_RELEVANCE = 0.12

DEFAULT_PROFILE: Dict[str, object] = {
    "favorite_genre": "",
    "favorite_mood": "",
    "target_energy": 0.5,
    "target_valence": 0.5,
    "target_tempo": 100.0,
    "likes_acoustic": False,
}

# Longest phrases first so "indie pop" wins over "pop" and "heavy metal" over "metal".
GENRE_ALIASES = [
    ("rhythm and blues", "r&b"), ("r and b", "r&b"), ("r&b", "r&b"), ("rnb", "r&b"),
    ("indie pop", "indie pop"), ("heavy metal", "metal"), ("hip hop", "hip-hop"),
    ("hip-hop", "hip-hop"), ("hiphop", "hip-hop"), ("lo-fi", "lofi"), ("lo fi", "lofi"),
    ("chillhop", "lofi"), ("lofi", "lofi"), ("synthwave", "synthwave"),
    ("retrowave", "synthwave"), ("classical", "classical"), ("orchestral", "classical"),
    ("reggaeton", "latin"), ("salsa", "latin"), ("latin", "latin"), ("country", "country"),
    ("ambient", "ambient"), ("jazz", "jazz"), ("folk", "folk"), ("metal", "metal"),
    ("rock", "rock"), ("rap", "hip-hop"), ("edm", "edm"), ("techno", "edm"),
    ("house music", "edm"), ("electronic dance", "edm"), ("soul", "r&b"), ("pop", "pop"),
]

# Genres people ask for that the 18-song catalog does not contain.
UNSUPPORTED_GENRES = [
    "k-pop", "kpop", "reggae", "opera", "blues", "punk", "gospel", "funk",
    "disco", "bluegrass", "grunge", "ska", "afrobeats", "bossa nova",
]

MOOD_WORDS = {
    "happy": "happy", "cheerful": "happy", "joyful": "happy",
    "chill": "chill", "calm": "chill", "mellow": "chill",
    "relaxed": "relaxed", "relaxing": "relaxed",
    "intense": "intense", "moody": "moody", "focused": "focused", "focus": "focused",
    "confident": "confident", "nostalgic": "nostalgic", "romantic": "romantic",
    "angry": "angry", "furious": "angry", "sad": "melancholy",
    "melancholy": "melancholy", "melancholic": "melancholy", "euphoric": "euphoric",
    "festive": "festive",
}

HIGH_ENERGY = ["high energy", "high-energy", "energetic", "upbeat", "pumped", "hype", "fast"]
LOW_ENERGY = ["low energy", "low-energy", "quiet", "soft", "slow", "gentle", "calm"]
NEGATIONS = ("no ", "not ", "without ", "anything but ", "except ", "hate ", "avoid ")


@dataclass
class ExplicitSignals:
    """Facts read directly from the request text (no retrieval involved)."""

    genre: Optional[str] = None
    mood: Optional[str] = None
    energy: Optional[float] = None
    tempo: Optional[float] = None
    acoustic: Optional[bool] = None
    avoid_genres: List[str] = field(default_factory=list)
    unsupported_genres: List[str] = field(default_factory=list)

    def any(self) -> bool:
        return any(v is not None for v in (self.genre, self.mood, self.energy, self.tempo, self.acoustic))


def _has_word(text: str, phrase: str) -> Optional[int]:
    match = re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", text)
    return match.start() if match else None


def _negated(text: str, position: int) -> bool:
    window = text[max(0, position - 14):position]
    return any(window.endswith(neg) for neg in NEGATIONS)


def extract_signals(query: str) -> ExplicitSignals:
    text = " " + query.lower() + " "
    sig = ExplicitSignals()

    consumed = text
    for phrase, genre in GENRE_ALIASES:
        pos = _has_word(consumed, phrase)
        if pos is None:
            continue
        if _negated(consumed, pos):
            if genre not in sig.avoid_genres:
                sig.avoid_genres.append(genre)
        elif sig.genre is None:
            sig.genre = genre
        # Blank the phrase out so "indie pop" does not also count as "pop".
        consumed = consumed[:pos] + " " * len(phrase) + consumed[pos + len(phrase):]

    for phrase in UNSUPPORTED_GENRES:
        pos = _has_word(consumed, phrase)
        if pos is not None and not _negated(consumed, pos):
            sig.unsupported_genres.append(phrase)

    for word, mood in MOOD_WORDS.items():
        pos = _has_word(text, word)
        if pos is not None and not _negated(text, pos):
            sig.mood = mood
            break

    if any(_has_word(text, p) is not None for p in HIGH_ENERGY):
        sig.energy = 0.88
    elif any(_has_word(text, p) is not None for p in LOW_ENERGY):
        sig.energy = 0.30

    bpm = re.search(r"(\d{2,3})\s*bpm", text)
    if bpm:
        sig.tempo = float(bpm.group(1))

    pos = _has_word(text, "acoustic")
    if pos is not None:
        sig.acoustic = not (_negated(text, pos) or _has_word(text, "non-acoustic") is not None)
    elif _has_word(text, "electronic") is not None:
        sig.acoustic = False
    return sig


@dataclass
class BuiltProfile:
    profile: Dict[str, object]
    sources: Dict[str, str]
    used_documents: List[RetrievalResult]
    signals: ExplicitSignals
    seed_song_id: Optional[int] = None


def build_profile(
    signals: ExplicitSignals,
    retrieved: List[RetrievalResult],
    song_reference: Optional[RetrievalResult] = None,
) -> BuiltProfile:
    profile = dict(DEFAULT_PROFILE)
    sources = {key: "default" for key in profile}

    # 1. Retrieved knowledge: categorical fields from the best doc, numeric fields
    #    as a relevance-weighted average of the useful docs.
    # Documents about a genre the user asked to avoid must not shape the profile
    # (found by reading the trace for "upbeat rock but no metal").
    useful = [
        r for r in retrieved
        if r.score >= MIN_RELEVANCE and r.document.hints["favorite_genre"] not in signals.avoid_genres
    ]
    if useful:
        top = useful[0].document
        for key in ("favorite_genre", "favorite_mood", "likes_acoustic"):
            profile[key] = top.hints[key]
            sources[key] = top.doc_id
        total = sum(r.score for r in useful)
        for key in ("target_energy", "target_valence", "target_tempo"):
            value = sum(float(r.document.hints[key]) * r.score for r in useful) / total
            profile[key] = round(value, 2)
            sources[key] = "+".join(r.document.doc_id for r in useful)

    # 2. A song named in the request ("like Storm Runner") overrides retrieval.
    seed_id = None
    if song_reference is not None:
        for key in DEFAULT_PROFILE:
            profile[key] = song_reference.document.hints[key]
            sources[key] = song_reference.document.doc_id
        seed_id = int(song_reference.document.hints["seed_song_id"])

    # 3. Words the user actually typed always win.
    explicit = {
        "favorite_genre": signals.genre,
        "favorite_mood": signals.mood,
        "target_energy": signals.energy,
        "target_tempo": signals.tempo,
        "likes_acoustic": signals.acoustic,
    }
    for key, value in explicit.items():
        if value is not None:
            profile[key] = value
            sources[key] = "your request"

    if profile["favorite_genre"] in signals.avoid_genres:
        profile["favorite_genre"] = ""
        sources["favorite_genre"] = "cleared (you asked to avoid it)"

    return BuiltProfile(profile, sources, useful, signals, seed_id)
