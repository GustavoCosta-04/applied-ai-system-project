# 🎵 Music Recommender Simulation

## Project Summary

**VibeMatch 1.0** is a small, content-based music recommender. A listener is described by a taste profile (favorite genre and mood, target energy, valence and tempo, and whether they like acoustic music), and VibeMatch scores each of the 18 fictional songs in `data/songs.csv` against that profile. Genre and mood earn points for an exact match, energy, valence and tempo earn points for being close to the target, and a small bonus is given when a song's acousticness fits the listener's preference (6.0 points at most). The songs are ranked from highest to lowest score, and the top five are shown with a "Because:" line listing the components that earned points. Running `python -m src.main` tries four profiles: High-Energy Pop, Chill Acoustic, Deep Intense Rock, and an adversarial profile with conflicting preferences. The sections below describe the design, show the output, and cover the experiments and limitations. The full write-up is in the [model card](model_card.md).

---

## How The System Works

This is a **content-based** recommender. It compares each song's own attributes to a user's stated taste, gives every song a score, and recommends the highest-scoring songs. It does not use other listeners' behavior.

### 1. Dataset

- The catalog (`data/songs.csv`) contains **18 songs**.
- Each song has these columns: `id`, `title`, `artist`, `genre`, `mood`, `energy`, `tempo_bpm`, `valence`, `danceability`, `acousticness`.
- `energy`, `valence`, `danceability`, and `acousticness` use values from **0.0 to 1.0**.
- `tempo_bpm` is measured in **beats per minute (BPM)**.
- `genre` and `mood` are text labels (for example `pop` and `happy`).

### 2. User Profile

The user's taste is stored as a small set of preferences:

```python
user_profile = {
    "favorite_genre": "pop",
    "favorite_mood": "happy",
    "target_energy": 0.70,
    "target_valence": 0.80,
    "target_tempo": 115,
    "likes_acoustic": False
}
```

- `favorite_genre`: the genre the user prefers. A song gets credit only for an exact match.
- `favorite_mood`: the mood the user prefers. A song gets credit only for an exact match.
- `target_energy`: the energy level the user wants, from 0.0 (calm) to 1.0 (intense). Songs closer to it score higher.
- `target_valence`: how positive or cheerful the user wants the music to sound, from 0.0 (dark) to 1.0 (bright). Songs closer to it score higher.
- `target_tempo`: the speed the user wants, in BPM. Songs closer to it score higher.
- `likes_acoustic`: whether the user prefers acoustic-sounding songs (`True`) or more electronic/produced ones (`False`).

### 3. Final Algorithm Recipe

Each song is compared to the user profile using six components. The points are added together.

| # | Component | Rule | Max points |
|---|---|---|---|
| 1 | Genre | **+2.0** if the song's genre exactly matches `favorite_genre` | 2.00 |
| 2 | Mood | **+1.0** if the song's mood exactly matches `favorite_mood` | 1.00 |
| 3 | Energy | **1.5 × (1 − \|song energy − target energy\|)** | 1.50 |
| 4 | Valence | **1.0 × (1 − \|song valence − target valence\|)** | 1.00 |
| 5 | Tempo | **0.25 × max(0, 1 − \|song BPM − target BPM\| / 60)** | 0.25 |
| 6 | Acousticness | If `likes_acoustic` is `False`: **+0.25** when acousticness ≤ 0.35. If `True`: **+0.25** when acousticness ≥ 0.65. | 0.25 |
| | **Maximum score** | | **6.00** |

How to read the numeric rules:

- For energy and valence, `1 − |difference|` is a similarity between 0 and 1. A perfect match gives 1.0 (full points), and a bigger gap gives fewer points.
- Tempo is in BPM, not 0 to 1, so the gap is divided by 60 to put it on a 0 to 1 scale. A song 60 BPM or more away from the target gets 0 tempo points. **The 60 BPM tolerance is a design choice**, not a fixed rule of music. A different value would change the results.
- Energy, tempo, and acousticness tend to move together in this dataset, so tempo and acousticness get small weights (0.25 each). Energy is the main numeric signal.
- Half of the 6.0 points come from the categorical matches (genre and mood) and half from the numeric ones.

### 4. Ranking and Recommendations

1. **Every song in the catalog receives a score** using the recipe above.
2. **Songs are sorted by descending score**, so the best match comes first.
3. **Ties are resolved** by higher energy similarity first, then by lower song ID. This gives one consistent order every time.
4. **The default output is the top 5 songs.**
5. **Each recommendation includes an explanation** that lists the components that earned points (for example, genre match, mood match, energy close to target), so the user can see why a song was chosen.

Scores are kept at full precision for ranking and rounded only when displayed.

### 5. Potential Biases and Limitations

- **Exact genre matching** can disadvantage related genres. For example, `indie pop` earns no genre points for a `pop` fan.
- **The genre weight (2.0) is the largest single weight,** so it may prioritize genre over mood or overall musical feel. A song in the right genre but the wrong mood can outrank a better-feeling song in a neighboring genre.
- **Energy, tempo, and acousticness are correlated** in this dataset, so they may partly double-count similar characteristics.
- **Mood and valence can overlap.** A "happy" mood and a high valence both reward bright-sounding songs.
- **The similarity formula can compress score differences.** Songs that are far from the target still keep a large share of the points, so many songs end up with similar scores.
- **A single user profile cannot represent everyone's musical preferences.** Real taste changes with context and can span several genres and moods.
- **The small dataset (18 songs)** limits the variety and reliability of the recommendations. Most genres and moods appear only once.

---

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

   Only `pytest` is needed to run the tests. `pandas` and `streamlit` are listed in `requirements.txt` but the current code does not use them.

3. Run the app from the project root:

   ```bash
   python -m src.main
   ```

### Running Tests

Run the automated tests from the project root with:

```bash
python -m pytest -v
```

The tests for the working recommender (`load_songs`, `score_song` and `recommend_songs`) are in `tests/test_cli_recommender.py`. `tests/test_recommender.py` holds the two starter tests for the class-based `Recommender`, which is still a placeholder. `python -m pytest` works anywhere pytest is installed, and running `pytest` directly also works when it is on your PATH.

---

## Sample Recommendation Output

Output of `python -m src.main`, which runs the four profiles defined in `src/main.py` and shows the top five songs for each:

```text
Loading songs from data/songs.csv...

======================================================================
Profile 1: High-Energy Pop
genre=pop, mood=happy, energy=0.9, valence=0.85, tempo=125, likes_acoustic=False
======================================================================

Top recommendations:

Sunrise City by Neon Echo - Score: 5.84
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.38); Valence similarity (+0.99); Tempo similarity (+0.22); Low acousticness (+0.25)

Gym Hero by Max Pulse - Score: 4.85
Because: Genre match (+2.0); Energy similarity (+1.46); Valence similarity (+0.92); Tempo similarity (+0.22); Low acousticness (+0.25)

Rooftop Lights by Indigo Parade - Score: 3.75
Because: Mood match (+1.0); Energy similarity (+1.29); Valence similarity (+0.96); Tempo similarity (+0.25); Low acousticness (+0.25)

Pulse Garden by Kinetic Bloom - Score: 2.90
Because: Energy similarity (+1.44); Valence similarity (+0.97); Tempo similarity (+0.24); Low acousticness (+0.25)

Fiesta Sin Fin by Los Amaneceres - Score: 2.75
Because: Energy similarity (+1.41); Valence similarity (+0.94); Tempo similarity (+0.15); Low acousticness (+0.25)


======================================================================
Profile 2: Chill Acoustic
genre=lofi, mood=chill, energy=0.3, valence=0.6, tempo=75, likes_acoustic=True
======================================================================

Top recommendations:

Library Rain by Paper Lanterns - Score: 5.91
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.42); Valence similarity (+1.00); Tempo similarity (+0.24); Acoustic sound (+0.25)

Midnight Coding by LoRoom - Score: 5.77
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.32); Valence similarity (+0.96); Tempo similarity (+0.24); Acoustic sound (+0.25)

Focus Flow by LoRoom - Score: 4.82
Because: Genre match (+2.0); Energy similarity (+1.35); Valence similarity (+0.99); Tempo similarity (+0.23); Acoustic sound (+0.25)

Spacewalk Thoughts by Orbit Bloom - Score: 3.86
Because: Mood match (+1.0); Energy similarity (+1.47); Valence similarity (+0.95); Tempo similarity (+0.19); Acoustic sound (+0.25)

Porch Light Songs by Willow and Pine - Score: 2.82
Because: Energy similarity (+1.46); Valence similarity (+0.92); Tempo similarity (+0.20); Acoustic sound (+0.25)


======================================================================
Profile 3: Deep Intense Rock
genre=rock, mood=intense, energy=0.92, valence=0.45, tempo=150, likes_acoustic=False
======================================================================

Top recommendations:

Storm Runner by Voltline - Score: 5.95
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.48); Valence similarity (+0.97); Tempo similarity (+0.24); Low acousticness (+0.25)

Gym Hero by Max Pulse - Score: 3.59
Because: Mood match (+1.0); Energy similarity (+1.48); Valence similarity (+0.68); Tempo similarity (+0.17); Low acousticness (+0.25)

Ashes of Tomorrow by Iron Requiem - Score: 2.62
Because: Energy similarity (+1.43); Valence similarity (+0.77); Tempo similarity (+0.17); Low acousticness (+0.25)

Night Drive Loop by Neon Echo - Score: 2.54
Because: Energy similarity (+1.24); Valence similarity (+0.96); Tempo similarity (+0.08); Low acousticness (+0.25)

Pulse Garden by Kinetic Bloom - Score: 2.45
Because: Energy similarity (+1.47); Valence similarity (+0.57); Tempo similarity (+0.16); Low acousticness (+0.25)


======================================================================
Profile 4: Adversarial: High Energy, Sad Mood
genre=classical, mood=melancholy, energy=0.9, valence=0.25, tempo=160, likes_acoustic=False
======================================================================

Top recommendations:

Moonlit Sonata by Elena Voss - Score: 4.37
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+0.42); Valence similarity (+0.95)

Ashes of Tomorrow by Iron Requiem - Score: 2.83
Because: Energy similarity (+1.40); Valence similarity (+0.97); Tempo similarity (+0.22); Low acousticness (+0.25)

Storm Runner by Voltline - Score: 2.72
Because: Energy similarity (+1.48); Valence similarity (+0.77); Tempo similarity (+0.22); Low acousticness (+0.25)

Night Drive Loop by Neon Echo - Score: 2.33
Because: Energy similarity (+1.27); Valence similarity (+0.76); Tempo similarity (+0.04); Low acousticness (+0.25)

Gym Hero by Max Pulse - Score: 2.32
Because: Energy similarity (+1.46); Valence similarity (+0.48); Tempo similarity (+0.13); Low acousticness (+0.25)
```

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or demo video link here -->

---

## Experiments You Tried

### Profile testing

`python -m src.main` runs four hand-written profiles. The first result for each, and one notable detail:

| Profile | Top result | Notable detail |
|---|---|---|
| High-Energy Pop | Sunrise City (5.84) | Gym Hero (pop, but `intense`) is second at 4.85 |
| Chill Acoustic | Library Rain (5.91) | Midnight Coding is second at 5.77, and all five results earn the acoustic bonus |
| Deep Intense Rock | Storm Runner (5.95) | Gym Hero (3.59) ranks above Ashes of Tomorrow (2.62) because its mood `intense` matches exactly and `angry` does not |
| Adversarial: High Energy, Sad Mood | Moonlit Sonata (4.37) | It ranks first even though its energy is 0.18 against a target of 0.90, because its genre and mood matches add 3 points |

### Experiment: removing the mood component

To see how much the mood feature matters, the mood bonus was temporarily disabled and the four profiles were run again. This was done on a scratch copy of the project, by changing the mood condition to `if False:` in the copy. The scoring code in `src/recommender.py` was not changed, and the mood bonus is still part of the final scoring. Every other component, the profiles, and the tie-breaking rules stayed the same.

| Profile | What changed without mood |
|---|---|
| High-Energy Pop | Same five songs. Gym Hero (4.85) edged above Sunrise City (4.84) by 0.005, and Rooftop Lights fell from third to fifth. |
| Chill Acoustic | Same five songs. Library Rain stayed first, and Focus Flow moved above Midnight Coding. |
| Deep Intense Rock | Same five songs. Ashes of Tomorrow moved above Gym Hero, by a margin of only 0.03. |
| Adversarial: High Energy, Sad Mood | Same order. Moonlit Sonata stayed first (4.37 became 3.37), and its lead over Ashes of Tomorrow shrank from about 1.5 points to about 0.5. |

**Result:** removing mood changed the order of results but did not consistently improve how relevant they were. It fixed one questionable ordering (rock), made two others arguably worse (pop and chill), and left the adversarial result in place because the genre bonus alone still carried Moonlit Sonata. Relevance was judged subjectively on four profiles and 18 fictional songs, not against real listener data. The full before-and-after tables are in the [model card](model_card.md).

---

## Limitations and Risks

- **Tiny, fictional dataset.** The catalog has 18 hand-labeled songs, and most genres and moods appear only once, so the results say little about real music or real listeners.
- **Exact-match genre and mood.** Related labels such as `intense` and `angry`, or `pop` and `indie pop`, get no credit for being similar. This is why Gym Hero outranked Ashes of Tomorrow for the rock profile.
- **Subjective scoring weights.** The weights (and the 60 BPM tempo tolerance) are design choices, not values fitted to data. A genre-plus-mood match is worth 3.0 points, the same as everything numeric combined, so the labels can overpower the numeric preferences.
- **Unused feature.** Danceability is stored in the dataset but is not used in scoring.
- **Overlapping features.** Mood and valence can reward the same bright or dark quality twice.
- **Conflicting preferences are not detected.** The system adds up independent points, so a contradictory profile is settled silently by whichever weights are larger.
- **Explanations show only positive parts.** Components that earned nothing do not appear in the "Because:" line.
- **One profile per listener.** A single set of preferences cannot represent mixed or changing tastes, and nothing has been validated against real listener ratings.
- **Starter class left unfinished.** The class-based `Recommender` from the starter code is still a placeholder. The CLI uses the function-based `load_songs`, `score_song` and `recommend_songs`.

See the [model card](model_card.md) for more detail.

---

## Reflection

The full model card is in [**Model Card**](model_card.md). This section summarizes the work and what the results show.

**What was built and evaluated.** The starter project had placeholder functions. It now has a CSV loader, a six-component scoring function, and a ranking function that returns the top five songs with explanations, along with an 18-song dataset (8 songs added to the starter's 10), 34 added automated tests (36 in total), a four-profile evaluation, and the mood-removal experiment.

**How the recommender turns data into predictions.** Each song's attributes are compared with a profile (exact matches for genre and mood, closeness for the numeric features), the weighted points are added into a score, and the songs are sorted by that score. The profile tests show that the weights and the labels largely determine the output: with the adversarial profile, genre and mood matches placed a low-energy song first for a high-energy request.

**Where bias or unfairness could show up.** In this project the evidence points to four places: dataset coverage (lofi has 3 songs, pop has 2, and most other genres have 1, so a genre match can reward only a few songs), exact-match labels that treat near-synonyms as unrelated, weights that favor labels over numeric fit, and a single profile that cannot represent mixed tastes.

**Role of the AI assistant.** An AI coding assistant (Claude Code) was used to inspect the starter code, propose the profiles and scoring design, implement the functions, write the tests, and run the mood-removal experiment on a scratch copy. The work was done in reviewed steps and checked by running the tests and the command-line program and by reviewing diffs before committing. Some of the assistant's own scratch calculations contained errors that were caught and corrected before the results were used.

**Next improvements.** The evaluation supports partial credit for related labels, weights calibrated against more profiles or real listener ratings, and explanations that show weak or zero components. These are described under "Ideas for Improvement" in the model card.

*This reflection is based on the project's results and records. The author's own reactions and experiences have not been supplied, so none are claimed.*
