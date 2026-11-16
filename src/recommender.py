import csv
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

@dataclass
class Song:
    """
    Represents a song and its attributes.
    Required by tests/test_recommender.py
    """
    id: int
    title: str
    artist: str
    genre: str
    mood: str
    energy: float
    tempo_bpm: float
    valence: float
    danceability: float
    acousticness: float

@dataclass
class UserProfile:
    """
    Represents a user's taste preferences.
    Required by tests/test_recommender.py
    """
    favorite_genre: str
    favorite_mood: str
    target_energy: float
    likes_acoustic: bool

class Recommender:
    """
    OOP implementation of the recommendation logic.
    Required by tests/test_recommender.py
    """
    def __init__(self, songs: List[Song]):
        self.songs = songs

    def recommend(self, user: UserProfile, k: int = 5) -> List[Song]:
        # TODO: Implement recommendation logic
        return self.songs[:k]

    def explain_recommendation(self, user: UserProfile, song: Song) -> str:
        # TODO: Implement explanation logic
        return "Explanation placeholder"

def load_songs(csv_path: str) -> List[Dict]:
    """Load songs from a CSV file into a list of dictionaries with numeric fields converted."""
    print(f"Loading songs from {csv_path}...")

    # Resolve the path. Absolute paths are used as given. A relative path is
    # tried against the current working directory first, then against the
    # project root (the parent of src/), so "data/songs.csv" works no matter
    # where the program is launched from.
    path = Path(csv_path)
    if not path.is_absolute() and not path.exists():
        path = Path(__file__).resolve().parent.parent / path

    songs: List[Dict] = []
    # utf-8-sig also strips a leading byte-order mark if one is ever present.
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            songs.append({
                "id": int(row["id"]),
                "title": row["title"],
                "artist": row["artist"],
                "genre": row["genre"],
                "mood": row["mood"],
                "energy": float(row["energy"]),
                "tempo_bpm": int(row["tempo_bpm"]),
                "valence": float(row["valence"]),
                "danceability": float(row["danceability"]),
                "acousticness": float(row["acousticness"]),
            })
    return songs

def score_song(user_prefs: Dict, song: Dict) -> Tuple[float, List[str]]:
    """Score one song against the user's preferences and return (score, reasons)."""
    score = 0.0
    reasons: List[str] = []

    # 1. Genre: exact match -> +2.0
    if song["genre"] == user_prefs["favorite_genre"]:
        score += 2.0
        reasons.append("Genre match (+2.0)")

    # 2. Mood: exact match -> +1.0
    if song["mood"] == user_prefs["favorite_mood"]:
        score += 1.0
        reasons.append("Mood match (+1.0)")

    # 3. Energy: 1.5 * (1 - |difference|)
    energy_points = 1.5 * (1 - abs(song["energy"] - user_prefs["target_energy"]))
    score += energy_points
    if energy_points > 0:
        reasons.append(f"Energy similarity (+{energy_points:.2f})")

    # 4. Valence: 1.0 * (1 - |difference|)
    valence_points = 1.0 * (1 - abs(song["valence"] - user_prefs["target_valence"]))
    score += valence_points
    if valence_points > 0:
        reasons.append(f"Valence similarity (+{valence_points:.2f})")

    # 5. Tempo: 0.25 * max(0, 1 - |BPM difference| / 60)
    tempo_points = 0.25 * max(
        0, 1 - abs(song["tempo_bpm"] - user_prefs["target_tempo"]) / 60
    )
    score += tempo_points
    if tempo_points > 0:
        reasons.append(f"Tempo similarity (+{tempo_points:.2f})")

    # 6. Acousticness: +0.25 when it matches the user's preference
    #    (<= 0.35 if the user does not like acoustic, >= 0.65 if they do).
    if user_prefs["likes_acoustic"]:
        if song["acousticness"] >= 0.65:
            score += 0.25
            reasons.append("Acoustic sound (+0.25)")
    else:
        if song["acousticness"] <= 0.35:
            score += 0.25
            reasons.append("Low acousticness (+0.25)")

    # The score is returned at full precision; only the reason text is rounded.
    return score, reasons

def recommend_songs(user_prefs: Dict, songs: List[Dict], k: int = 5) -> List[Tuple[Dict, float, str]]:
    """Return the top k songs as (song, score, explanation), ranked by score with tie-breaks."""
    # Score every song, keeping the energy similarity needed for tie-breaking.
    scored = []
    for song in songs:
        score, reasons = score_song(user_prefs, song)
        energy_similarity = 1 - abs(song["energy"] - user_prefs["target_energy"])
        scored.append((song, score, reasons, energy_similarity))

    # Rank: highest score, then highest energy similarity, then lowest song ID.
    # The first two values are negated because sorted() sorts ascending.
    # sorted() returns a new list, so the caller's `songs` list is not changed.
    ranked = sorted(
        scored,
        key=lambda item: (-item[1], -item[3], item[0]["id"]),
    )

    # Keep the top k (max() guards against a negative k) and turn each
    # reasons list into one readable explanation string for main.py.
    return [
        (song, score, "; ".join(reasons))
        for song, score, reasons, _ in ranked[:max(k, 0)]
    ]
