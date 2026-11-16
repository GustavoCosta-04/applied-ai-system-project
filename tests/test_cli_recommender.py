"""Tests for the dictionary-based (CLI) recommender in src/recommender.py.

These cover load_songs, score_song, and recommend_songs. The class-based
Recommender is covered separately in tests/test_recommender.py.
"""

import copy
from pathlib import Path

import pytest

import src.recommender as recommender
from src.recommender import load_songs, recommend_songs, score_song

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SONGS_CSV = PROJECT_ROOT / "data" / "songs.csv"

NUMERIC_FLOAT_FIELDS = ("energy", "valence", "danceability", "acousticness")
TEXT_FIELDS = ("title", "artist", "genre", "mood")

# The finalized Phase 2 profile.
PROFILE = {
    "favorite_genre": "pop",
    "favorite_mood": "happy",
    "target_energy": 0.70,
    "target_valence": 0.80,
    "target_tempo": 115,
    "likes_acoustic": False,
}

EXPECTED_TOP_FIVE = [
    "Sunrise City",
    "Gym Hero",
    "Rooftop Lights",
    "Concrete Crown",
    "Fiesta Sin Fin",
]


def make_perfect_song(**overrides):
    """A song that matches PROFILE on all six scoring components."""
    song = {
        "id": 99,
        "title": "Perfect Match",
        "artist": "Test Artist",
        "genre": "pop",
        "mood": "happy",
        "energy": 0.70,
        "tempo_bpm": 115,
        "valence": 0.80,
        "danceability": 0.50,
        "acousticness": 0.10,
    }
    song.update(overrides)
    return song


@pytest.fixture
def songs():
    return load_songs(str(SONGS_CSV))


def find_song(songs, title):
    return next(s for s in songs if s["title"] == title)


# ---------------------------------------------------------------------------
# load_songs
# ---------------------------------------------------------------------------

def test_load_songs_loads_all_18_songs_from_real_csv(songs):
    assert len(songs) == 18
    assert sorted(s["id"] for s in songs) == list(range(1, 19))


def test_load_songs_real_csv_has_expected_keys_and_types(songs):
    expected_keys = {
        "id", "title", "artist", "genre", "mood", "energy",
        "tempo_bpm", "valence", "danceability", "acousticness",
    }
    for song in songs:
        assert set(song.keys()) == expected_keys
        assert isinstance(song["id"], int)
        assert isinstance(song["tempo_bpm"], int)
        for field in NUMERIC_FLOAT_FIELDS:
            assert isinstance(song[field], float), field
            assert 0.0 <= song[field] <= 1.0, field
        for field in TEXT_FIELDS:
            assert isinstance(song[field], str), field


def test_load_songs_real_csv_first_row_values(songs):
    first = songs[0]
    assert first["id"] == 1
    assert first["title"] == "Sunrise City"
    assert first["artist"] == "Neon Echo"
    assert first["genre"] == "pop"
    assert first["mood"] == "happy"
    assert first["energy"] == pytest.approx(0.82)
    assert first["tempo_bpm"] == 118


def test_load_songs_converts_types_from_small_temporary_csv(tmp_path):
    csv_file = tmp_path / "tiny.csv"
    csv_file.write_text(
        "id,title,artist,genre,mood,energy,tempo_bpm,valence,danceability,acousticness\n"
        "7,Test A,Artist A,jazz,calm,0.5,100,0.25,0.75,0.9\n"
        '3,"Hello, World",Artist B,rock,loud,1,160,0,1,0\n',
        encoding="utf-8",
    )

    loaded = load_songs(str(csv_file))

    assert len(loaded) == 2
    # Rows keep their file order; they are not sorted by id.
    assert [s["id"] for s in loaded] == [7, 3]

    first, second = loaded
    assert first == {
        "id": 7,
        "title": "Test A",
        "artist": "Artist A",
        "genre": "jazz",
        "mood": "calm",
        "energy": 0.5,
        "tempo_bpm": 100,
        "valence": 0.25,
        "danceability": 0.75,
        "acousticness": 0.9,
    }
    # Whole-number text such as "1" and "0" still becomes a float.
    assert second["title"] == "Hello, World"
    assert isinstance(second["energy"], float) and second["energy"] == 1.0
    assert isinstance(second["valence"], float) and second["valence"] == 0.0
    assert isinstance(second["acousticness"], float)
    assert isinstance(second["id"], int) and isinstance(second["tempo_bpm"], int)


def test_load_songs_header_only_csv_returns_empty_list(tmp_path):
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text(
        "id,title,artist,genre,mood,energy,tempo_bpm,valence,danceability,acousticness\n",
        encoding="utf-8",
    )
    assert load_songs(str(csv_file)) == []


def test_load_songs_relative_path_works_from_another_directory(tmp_path, monkeypatch):
    # "data/songs.csv" does not exist relative to tmp_path, so load_songs
    # falls back to the project root.
    monkeypatch.chdir(tmp_path)
    assert len(load_songs("data/songs.csv")) == 18


# ---------------------------------------------------------------------------
# score_song
# ---------------------------------------------------------------------------

def test_score_song_sunrise_city_expected_score(songs):
    score, _ = score_song(PROFILE, find_song(songs, "Sunrise City"))
    # 2.0 + 1.0 + 1.5*0.88 + 0.96 + 0.25*0.95 + 0.25
    assert score == pytest.approx(5.7675)


def test_score_song_returns_numeric_score_and_list_of_reasons(songs):
    result = score_song(PROFILE, find_song(songs, "Sunrise City"))

    assert isinstance(result, tuple) and len(result) == 2
    score, reasons = result
    assert isinstance(score, float)
    assert isinstance(reasons, list)
    assert reasons and all(isinstance(r, str) for r in reasons)


def test_score_song_sunrise_city_reasons(songs):
    _, reasons = score_song(PROFILE, find_song(songs, "Sunrise City"))
    assert reasons == [
        "Genre match (+2.0)",
        "Mood match (+1.0)",
        "Energy similarity (+1.32)",
        "Valence similarity (+0.96)",
        "Tempo similarity (+0.24)",
        "Low acousticness (+0.25)",
    ]


def test_score_song_keeps_full_precision(songs):
    score, _ = score_song(PROFILE, find_song(songs, "Sunrise City"))
    # Only the reason text is rounded, never the returned score.
    assert score != round(score, 2)


def test_score_song_maximum_score_is_6(songs):
    score, reasons = score_song(PROFILE, make_perfect_song())

    assert score == pytest.approx(6.0)
    assert len(reasons) == 6


def test_score_song_without_genre_or_mood_match_omits_those_reasons():
    song = make_perfect_song(genre="rock", mood="intense")
    score, reasons = score_song(PROFILE, song)

    assert score == pytest.approx(3.0)  # 6.0 minus genre (2.0) and mood (1.0)
    assert not any(r.startswith("Genre") for r in reasons)
    assert not any(r.startswith("Mood") for r in reasons)


@pytest.mark.parametrize(
    "acousticness, expected_bonus",
    [
        (0.00, 0.25),
        (0.35, 0.25),   # boundary is inclusive (<=)
        (0.36, 0.0),
        (0.50, 0.0),    # middle zone gets nothing
    ],
)
def test_score_song_acousticness_when_user_does_not_like_acoustic(acousticness, expected_bonus):
    base, _ = score_song(PROFILE, make_perfect_song(acousticness=0.50))  # no bonus
    score, reasons = score_song(PROFILE, make_perfect_song(acousticness=acousticness))

    assert score - base == pytest.approx(expected_bonus)
    assert ("Low acousticness (+0.25)" in reasons) == (expected_bonus > 0)


@pytest.mark.parametrize(
    "acousticness, expected_bonus",
    [
        (1.00, 0.25),
        (0.65, 0.25),   # boundary is inclusive (>=)
        (0.64, 0.0),
        (0.50, 0.0),    # middle zone gets nothing
    ],
)
def test_score_song_acousticness_when_user_likes_acoustic(acousticness, expected_bonus):
    prefs = dict(PROFILE, likes_acoustic=True)
    base, _ = score_song(prefs, make_perfect_song(acousticness=0.50))  # no bonus
    score, reasons = score_song(prefs, make_perfect_song(acousticness=acousticness))

    assert score - base == pytest.approx(expected_bonus)
    assert ("Acoustic sound (+0.25)" in reasons) == (expected_bonus > 0)


def test_score_song_tempo_gives_no_points_at_60_bpm_or_more_away():
    perfect, _ = score_song(PROFILE, make_perfect_song())
    score, reasons = score_song(PROFILE, make_perfect_song(tempo_bpm=175))  # 60 away

    assert score == pytest.approx(perfect - 0.25)
    assert not any(r.startswith("Tempo") for r in reasons)

    far, _ = score_song(PROFILE, make_perfect_song(tempo_bpm=300))  # far beyond 60
    assert far == pytest.approx(score)  # clamped at 0, never negative


# ---------------------------------------------------------------------------
# recommend_songs
# ---------------------------------------------------------------------------

def test_recommend_songs_ranks_every_song_by_score(songs):
    ranked = recommend_songs(PROFILE, songs, k=len(songs))

    assert len(ranked) == 18
    assert sorted(song["id"] for song, _, _ in ranked) == list(range(1, 19))
    scores = [score for _, score, _ in ranked]
    assert scores == sorted(scores, reverse=True)


def test_recommend_songs_top_five_order(songs):
    top = recommend_songs(PROFILE, songs, k=5)
    assert [song["title"] for song, _, _ in top] == EXPECTED_TOP_FIVE


def test_recommend_songs_top_five_scores(songs):
    top = recommend_songs(PROFILE, songs, k=5)
    assert [round(score, 2) for _, score, _ in top] == [5.77, 4.55, 3.86, 2.69, 2.63]


def test_recommend_songs_k_values(songs):
    assert len(recommend_songs(PROFILE, songs, k=5)) == 5
    assert recommend_songs(PROFILE, songs, k=0) == []
    assert len(recommend_songs(PROFILE, songs, k=1)) == 1
    assert len(recommend_songs(PROFILE, songs, k=1000)) == 18  # larger than dataset


def test_recommend_songs_default_k_is_five(songs):
    assert len(recommend_songs(PROFILE, songs)) == 5


def test_recommend_songs_empty_song_list_returns_empty_list():
    assert recommend_songs(PROFILE, [], k=5) == []


def test_recommend_songs_does_not_modify_original_list(songs):
    snapshot = copy.deepcopy(songs)
    ids_before = [id(song) for song in songs]

    recommend_songs(PROFILE, songs, k=5)
    recommend_songs(PROFILE, songs, k=len(songs))

    assert songs == snapshot  # contents unchanged
    assert [id(song) for song in songs] == ids_before  # same objects, same order


def test_recommend_songs_each_result_has_song_score_and_explanation(songs):
    for result in recommend_songs(PROFILE, songs, k=5):
        assert isinstance(result, tuple) and len(result) == 3
        song, score, explanation = result
        assert isinstance(song, dict) and "title" in song and "id" in song
        assert isinstance(score, float)
        assert isinstance(explanation, str) and explanation.strip() != ""


def test_recommend_songs_score_and_explanation_match_score_song(songs):
    for song, score, explanation in recommend_songs(PROFILE, songs, k=5):
        expected_score, expected_reasons = score_song(PROFILE, song)
        assert score == expected_score  # full precision, not rounded
        assert explanation == "; ".join(expected_reasons)


def test_recommend_songs_top_explanation_text(songs):
    song, _, explanation = recommend_songs(PROFILE, songs, k=1)[0]
    assert song["title"] == "Sunrise City"
    assert explanation == (
        "Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.32); "
        "Valence similarity (+0.96); Tempo similarity (+0.24); Low acousticness (+0.25)"
    )


def test_recommend_songs_tie_on_everything_breaks_by_lower_id():
    # Identical songs except for id: same score, same energy similarity.
    songs = [make_perfect_song(id=12), make_perfect_song(id=3), make_perfect_song(id=7)]
    ranked = recommend_songs(PROFILE, songs, k=3)
    assert [song["id"] for song, _, _ in ranked] == [3, 7, 12]


def test_recommend_songs_score_tie_breaks_by_energy_similarity_then_id(monkeypatch):
    # Real scoring rarely produces exact ties, so force every score to be
    # equal. That isolates the tie-breaking rules in the sort key.
    monkeypatch.setattr(recommender, "score_song", lambda prefs, song: (3.0, ["forced tie"]))
    # Songs with the same energy value have exactly equal energy similarity,
    # so only the id decides their order. Ids are deliberately out of order.
    songs = [
        make_perfect_song(id=9, energy=0.70),  # best similarity, ties with id 5
        make_perfect_song(id=7, energy=0.60),  # middle similarity, ties with id 4
        make_perfect_song(id=4, energy=0.60),
        make_perfect_song(id=2, energy=0.10),  # worst similarity
        make_perfect_song(id=5, energy=0.70),
    ]
    ranked = recommend_songs(PROFILE, songs, k=5)
    # Best energy similarity first; equal similarity falls back to lower id.
    assert [song["id"] for song, _, _ in ranked] == [5, 9, 4, 7, 2]


def test_recommend_songs_higher_score_beats_better_energy_and_lower_id(monkeypatch):
    monkeypatch.setattr(
        recommender,
        "score_song",
        lambda prefs, song: (2.5 if song["id"] == 2 else 2.0, []),
    )
    songs = [make_perfect_song(id=1, energy=0.70), make_perfect_song(id=2, energy=0.10)]
    ranked = recommend_songs(PROFILE, songs, k=2)
    assert [song["id"] for song, _, _ in ranked] == [2, 1]
