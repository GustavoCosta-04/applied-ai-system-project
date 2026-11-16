# 🎵 Music Recommender Simulation

## Project Summary

In this project you will build and explain a small music recommender system.

Your goal is to:

- Represent songs and a user "taste profile" as data
- Design a scoring rule that turns that data into recommendations
- Evaluate what your system gets right and wrong
- Reflect on how this mirrors real world AI recommenders

Replace this paragraph with your own summary of what your version does.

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

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
python -m src.main
```

### Running Tests

Run the starter tests with:

```bash
pytest
```

You can add more tests in `tests/test_recommender.py`.

---

## Sample Recommendation Output

Output of `python -m src.main` for the example profile above (pop, happy, energy 0.70, valence 0.80, tempo 115 BPM, `likes_acoustic = False`):

```text
Loading songs from data/songs.csv...

Top recommendations:

Sunrise City by Neon Echo - Score: 5.77
Because: Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.32); Valence similarity (+0.96); Tempo similarity (+0.24); Low acousticness (+0.25)

Gym Hero by Max Pulse - Score: 4.55
Because: Genre match (+2.0); Energy similarity (+1.15); Valence similarity (+0.97); Tempo similarity (+0.18); Low acousticness (+0.25)

Rooftop Lights by Indigo Parade - Score: 3.86
Because: Mood match (+1.0); Energy similarity (+1.41); Valence similarity (+0.99); Tempo similarity (+0.21); Low acousticness (+0.25)

Concrete Crown by Kid Meridian - Score: 2.69
Because: Energy similarity (+1.47); Valence similarity (+0.82); Tempo similarity (+0.15); Low acousticness (+0.25)

Fiesta Sin Fin by Los Amaneceres - Score: 2.63
Because: Energy similarity (+1.29); Valence similarity (+0.89); Tempo similarity (+0.20); Low acousticness (+0.25)
```

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or demo video link here -->

---

## Experiments You Tried

Use this section to document the experiments you ran. For example:

- What happened when you changed the weight on genre from 2.0 to 0.5
- What happened when you added tempo or valence to the score
- How did your system behave for different types of users

---

## Limitations and Risks

Summarize some limitations of your recommender.

Examples:

- It only works on a tiny catalog
- It does not understand lyrics or language
- It might over favor one genre or mood

You will go deeper on this in your model card.

---

## Reflection

Read and complete `model_card.md`:

[**Model Card**](model_card.md)

Write 1 to 2 paragraphs here about what you learned:

- about how recommenders turn data into predictions
- about where bias or unfairness could show up in systems like this



