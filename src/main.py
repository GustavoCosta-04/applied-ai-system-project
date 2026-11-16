"""
Command line runner for the Music Recommender Simulation.

This file helps you quickly run and test your recommender.

You will implement the functions in recommender.py:
- load_songs
- score_song
- recommend_songs
"""

from src.recommender import load_songs, recommend_songs


# The original default profile, kept available for reference.
DEFAULT_PROFILE = {
    "favorite_genre": "pop",
    "favorite_mood": "happy",
    "target_energy": 0.70,
    "target_valence": 0.80,
    "target_tempo": 115,
    "likes_acoustic": False
}

# Phase 4 evaluation profiles: (display name, preferences).
PROFILES = [
    ("High-Energy Pop", {
        "favorite_genre": "pop",
        "favorite_mood": "happy",
        "target_energy": 0.90,
        "target_valence": 0.85,
        "target_tempo": 125,
        "likes_acoustic": False
    }),
    ("Chill Acoustic", {
        "favorite_genre": "lofi",
        "favorite_mood": "chill",
        "target_energy": 0.30,
        "target_valence": 0.60,
        "target_tempo": 75,
        "likes_acoustic": True
    }),
    ("Deep Intense Rock", {
        "favorite_genre": "rock",
        "favorite_mood": "intense",
        "target_energy": 0.92,
        "target_valence": 0.45,
        "target_tempo": 150,
        "likes_acoustic": False
    }),
    ("Adversarial: High Energy, Sad Mood", {
        "favorite_genre": "classical",
        "favorite_mood": "melancholy",
        "target_energy": 0.90,
        "target_valence": 0.25,
        "target_tempo": 160,
        "likes_acoustic": False
    }),
]


def main() -> None:
    songs = load_songs("data/songs.csv")

    for number, (name, user_prefs) in enumerate(PROFILES, start=1):
        recommendations = recommend_songs(user_prefs, songs, k=5)

        print("\n" + "=" * 70)
        print(f"Profile {number}: {name}")
        print(
            f"genre={user_prefs['favorite_genre']}, mood={user_prefs['favorite_mood']}, "
            f"energy={user_prefs['target_energy']}, valence={user_prefs['target_valence']}, "
            f"tempo={user_prefs['target_tempo']}, likes_acoustic={user_prefs['likes_acoustic']}"
        )
        print("=" * 70)

        print("\nTop recommendations:\n")
        for rec in recommendations:
            # You decide the structure of each returned item.
            # A common pattern is: (song, score, explanation)
            song, score, explanation = rec
            print(f"{song['title']} by {song['artist']} - Score: {score:.2f}")
            print(f"Because: {explanation}")
            print()


if __name__ == "__main__":
    main()
