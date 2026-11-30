"""Retrieval layer for the VibeMatch Assistant (the "R" in RAG).

Two sources are searched for every request:

1. The knowledge base in ``knowledge/``: short Markdown documents that describe
   each genre in the catalog and common listening situations (studying, workout,
   rainy day, ...). Each document carries "profile hints" in its front matter
   (genre, mood, energy, valence, tempo, acoustic) that the profile builder uses.
2. The song catalog in ``data/songs.csv``: if the user names a song or artist
   ("something like Storm Runner"), that song's own attributes become the hints.

Ranking uses TF-IDF with cosine similarity, written in plain Python so the
project needs no extra installs and every score can be inspected and tested.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "for",
    "from", "get", "give", "good", "have", "i", "im", "in", "into", "is", "it",
    "its", "just", "like", "me", "music", "my", "need", "of", "on", "or", "play",
    "please", "rather", "really", "recommend", "recommendation", "some",
    "something", "song", "songs", "than", "that", "the", "their", "them", "then",
    "there", "these", "they", "this", "to", "track", "tracks", "up", "us", "very",
    "want", "we", "what", "when", "while", "who", "with", "would", "you", "your",
    "listen", "listening", "listener", "listeners", "around", "about", "often",
    "mostly", "usually", "typical", "bpm", "energy", "mood", "tempo",
}


def _stem(token: str) -> str:
    """Very small suffix stripper so 'studying'/'study' and 'drives'/'drive' meet."""
    for suffix in ("ying", "ing", "ies", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            if suffix in ("ying", "ies"):
                return token[: -len(suffix)] + "y"
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> List[str]:
    """Lowercase, split on non-letters, drop stopwords, stem."""
    words = re.findall(r"[a-z0-9&]+", text.lower().replace("-", " "))
    return [_stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


@dataclass
class Document:
    """One retrievable chunk of text plus the profile hints it carries."""

    doc_id: str
    title: str
    text: str
    hints: Dict[str, object]
    source: str  # "knowledge" or "catalog"
    tokens: List[str] = field(default_factory=list)


@dataclass
class RetrievalResult:
    document: Document
    score: float


def _parse_front_matter(raw: str) -> tuple[Dict[str, str], str]:
    """Split '---' front matter from the body. Returns (fields, body)."""
    if not raw.startswith("---"):
        return {}, raw
    _, header, body = raw.split("---", 2)
    fields: Dict[str, str] = {}
    for line in header.strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields, body.strip()


def _hints_from_fields(fields: Dict[str, str]) -> Dict[str, object]:
    return {
        "favorite_genre": fields["genre"],
        "favorite_mood": fields["mood"],
        "target_energy": float(fields["energy"]),
        "target_valence": float(fields["valence"]),
        "target_tempo": float(fields["tempo"]),
        "likes_acoustic": fields["acoustic"].lower() == "true",
    }


def load_knowledge_base(directory: Path = KNOWLEDGE_DIR) -> List[Document]:
    """Load every Markdown document under ``directory``."""
    docs: List[Document] = []
    for path in sorted(directory.rglob("*.md")):
        fields, body = _parse_front_matter(path.read_text(encoding="utf-8"))
        if not fields:
            continue
        docs.append(
            Document(
                doc_id=fields["id"],
                title=fields.get("title", path.stem),
                text=body,
                hints=_hints_from_fields(fields),
                source="knowledge",
            )
        )
    return docs


def catalog_documents(songs: List[Dict]) -> List[Document]:
    """Turn each catalog song into a document so it can be referenced by name."""
    docs = []
    for song in songs:
        docs.append(
            Document(
                doc_id=f"song-{song['id']}",
                title=f"{song['title']} by {song['artist']}",
                text=f"{song['title']} {song['artist']} {song['genre']} {song['mood']}",
                hints={
                    "favorite_genre": song["genre"],
                    "favorite_mood": song["mood"],
                    "target_energy": song["energy"],
                    "target_valence": song["valence"],
                    "target_tempo": float(song["tempo_bpm"]),
                    "likes_acoustic": song["acousticness"] >= 0.5,
                    "seed_song_id": song["id"],
                },
                source="catalog",
            )
        )
    return docs


class Retriever:
    """TF-IDF retriever over knowledge documents, plus exact name lookup in the catalog."""

    def __init__(self, documents: List[Document], songs: Optional[List[Dict]] = None):
        self.documents = documents
        self.songs = songs or []
        for doc in self.documents:
            doc.tokens = tokenize(f"{doc.title} {doc.title} {doc.text}")
        n_docs = len(self.documents)
        doc_freq: Counter = Counter()
        for doc in self.documents:
            doc_freq.update(set(doc.tokens))
        # Smoothed IDF; terms in every document still get a small positive weight.
        self.idf = {t: math.log((1 + n_docs) / (1 + df)) + 1 for t, df in doc_freq.items()}
        self._vectors = [self._vectorize(doc.tokens) for doc in self.documents]

    def _vectorize(self, tokens: List[str]) -> Dict[str, float]:
        counts = Counter(t for t in tokens if t in self.idf)
        vec = {t: (1 + math.log(c)) * self.idf[t] for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        return {t: v / norm for t, v in vec.items()} if norm else {}

    def search(self, query: str, k: int = 3) -> List[RetrievalResult]:
        """Return the top-k knowledge documents by cosine similarity (score > 0 only)."""
        qvec = self._vectorize(tokenize(query))
        if not qvec:
            return []
        results = []
        for doc, dvec in zip(self.documents, self._vectors):
            score = sum(w * dvec.get(t, 0.0) for t, w in qvec.items())
            if score > 0:
                results.append(RetrievalResult(doc, round(score, 4)))
        results.sort(key=lambda r: (-r.score, r.document.doc_id))
        return results[:k]

    def find_song_reference(self, query: str) -> Optional[RetrievalResult]:
        """If the query names a catalog song title (or a unique artist), return that song."""
        lowered = query.lower()
        for doc in catalog_documents(self.songs):
            title, artist = doc.title.lower().split(" by ", 1)
            if title in lowered:
                return RetrievalResult(doc, 1.0)
        for doc in catalog_documents(self.songs):
            title, artist = doc.title.lower().split(" by ", 1)
            if artist in lowered:
                return RetrievalResult(doc, 0.9)
        return None
