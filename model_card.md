# 🧾 Model Card: VibeMatch Assistant

## 1. System Overview

| | |
|---|---|
| **Name** | VibeMatch Assistant (extends VibeMatch 1.0, my Module 3 *Music Recommender Simulation*) |
| **Task** | Turn a plain-English music request into ranked song recommendations from an 18-song catalog, with cited reasons, a confidence score and warnings |
| **AI feature** | Retrieval-augmented generation: TF-IDF retrieval over 30 knowledge documents plus the song catalog. Retrieved hints build the listener profile, and the answer cites them. Optional Gemini answer writing, with a hallucination check. |
| **Reliability features** | Input guardrails, off-topic refusal, output guardrails, confidence scoring, step-by-step trace logging, 63 pytest tests, a 17-case evaluation harness |
| **Intended use** | A classroom demonstration of how retrieval, guardrails and evaluation make an AI recommender more trustworthy |
| **Not intended for** | Real music services, decisions about real people, or any use that assumes the catalog reflects real music or real listeners |

## 2. Data

- **Catalog:** `data/songs.csv`, 18 fictional songs with hand-assigned genre, mood, energy, tempo, valence, danceability and acousticness. 15 genres, most with only one song.
- **Knowledge base:** `knowledge/`, 30 short documents I wrote for this project (one per catalog genre, plus 15 listening activities such as studying, workout, rainy day and heartbreak). Each has hand-chosen "profile hints" (genre, mood, energy, valence, tempo, acoustic) in its front matter.

The hints are **my own judgments** of what each genre and activity usually sounds like, not values learned from listening data.

## 3. How It Works (plain language)

1. Check the request is a real, reasonable music request.
2. Pick out anything the user said directly ("rock", "sad", "120 bpm", "no metal").
3. Search the knowledge documents for the best matches, and check whether the request names a catalog song.
4. If there's no direct evidence and the search result is weak and ambiguous, refuse.
5. Build a profile. The user's own words win; otherwise use the named song, then the retrieved documents, then defaults. Record where each value came from.
6. Score every song with the original Module 3 formula and rank them.
7. Check the output, write an answer that cites the documents, and attach a confidence score and warnings.

## 4. Evaluation Results

- **pytest:** 63/63 passing (36 original, 27 new).
- **Evaluation harness** (`python -m src.evaluate --compare`): **RAG 17/17** vs **keyword-only baseline 8/17**. Average confidence on answered requests: 0.89 (RAG) vs 0.68 (baseline). Full table: [`assets/eval_report.md`](assets/eval_report.md).
- The baseline failed mainly on requests that describe a situation ("date night", "rainy day vibes", "help me fall asleep") instead of naming a genre. It refused them or guessed badly.

### RAG impact: before and after

| Request | Without retrieval (`--no-rag`) | With retrieval |
|---|---|---|
| "late night coding" | Refused: no genre or mood words found | Night Drive Loop (synthwave), 5.86/6, cites `activity-coding` |
| "something to get pumped up at the gym" | Night Drive Loop (energy 0.75); "pumped" set energy, but the genre and mood were unknown | Gym Hero (energy 0.93), cites `activity-workout` |
| "acoustic songs for camping" | Dust Road Lullaby (country): only "acoustic" was understood | Porch Light Songs (folk), cites `activity-camping` and `genre-folk` |

Adding the song catalog as a second retrieval source also made "something like Storm Runner" work. The baseline refuses it.

---

## 5. Limitations and Biases

- **Tiny, hand-made data.** 18 songs and 30 documents I wrote myself. Most genres have one song, so a genre match can only ever reward that one song, and "something like Storm Runner" can't return any other rock.
- **My taste is built into the knowledge base.** I decided that "studying" means lofi and "workout" means pop at 0.93 energy. Someone who studies to metal, or works out to jazz, is pushed toward my assumptions unless they say otherwise explicitly. The hints also reflect a mostly Western, English-language view of genres and activities.
- **Word matching, not meaning.** TF-IDF only matches shared words. "Tunes for a jog" is refused because no document says "jog". "Tell me a joke" is *answered* with country songs because the country document says the genre "tells stories". Embeddings would fix many of these cases, but not all.
- **Noisy secondary documents.** For "late night coding", the "Date night" document is also retrieved (because of "night"), and the third pick's reason cites it even though it's irrelevant.
- **Confidence can be overconfident.** "Something like Storm Runner" gets 0.80 even though no other rock exists. The warning is correct, but the number reads higher than the result deserves.
- **Exact-match labels in the scorer** (carried over from Module 3): "intense" and "angry", or "pop" and "indie pop", get no partial credit.
- **The Gemini path is untested against the live API in this repo.** It's covered by tests with a mocked response, and any failure falls back to the template, but its wording quality hasn't been evaluated.

## 6. Misuse and How It's Prevented

This is a low-stakes system, but it could still be misused or misread:

- **Prompt injection** ("ignore previous instructions...") is refused before any processing, and the LLM prompt tells the model to use only the supplied context. *Limit:* the injection check is a pattern list, so a reworded attack could pass it. The LLM output check (it must mention exactly the picked songs) still stops the most likely harm, which is invented content.
- **Using it as a general chatbot:** off-topic requests are refused, and the system can only ever output songs from its own catalog.
- **Treating the output as fact:** every answer shows its sources, a confidence score and warnings, so a user can see when it's guessing.
- **Abuse of resources or logs:** requests over 300 characters are rejected. Logs record only the request text and the system's decisions. No personal data is collected, but users should still not type private information, because requests are written to `logs/`.

## 7. What Surprised Me While Testing

- **One word can fake relevance.** "What's the weather tomorrow" was answered with party music, because "weather" appears in both the summer and rainy-day documents. The two scores were almost identical (0.172 vs 0.171), and that near-tie turned out to be the useful signal.
- **Fixing one failure caused another.** My first fix (a minimum score) refused "music for running". The rule that works compares the top document with the runner-up. Neither a too-strict nor a too-loose threshold is free: "tell me a joke" still gets through.
- **A correct-looking answer can hide a wrong reason.** "Upbeat rock but no metal" passed its test (no metal songs), but the trace showed the metal *document* was still shaping the profile's tempo and mood. Reading intermediate steps caught a bug that checking only the final output missed.
- **Some of the tests were wrong, not the code.** Two early test expectations (that "saxophone" alone would retrieve the jazz document, and that "sad" would come from retrieval) failed because the system was right: the cooking document also mentions saxophone, and "sad" is an explicit word, so it correctly took priority.

---

## 8. AI Collaboration

**What I took away from working with an AI agent:** it was fast at producing code, tests and documentation, but it wasn't automatically right. Several of its first versions (a threshold, two test expectations, two README claims) were wrong in ways that only showed up when the code was actually run or a trace was read. The lesson for me is that working with AI shifts my job toward specifying the goal clearly, asking for evidence, and verifying every claim against real output before trusting it.

**How I used AI.** I used Claude Code (Anthropic's coding agent) throughout this project. I gave it the assignment instructions and the grading rubric, and it suggested which earlier project to extend, proposed the design, wrote the code, tests and documentation, ran the evaluation, and committed in steps. I chose the base project and reviewed the results, traces and evaluation report.

**A suggestion I accepted:** extending the Module 3 *Music Recommender* and keeping its tested scoring function unchanged, adding the AI layer *in front* of it (retrieval that builds the profile) instead of rewriting the ranking. This kept the 36 original tests valid and every recommendation explainable, and it made the RAG-vs-baseline comparison fair, because the only difference between the two modes is retrieval.

**A suggestion I did not accept as written:** the first version of the off-topic rule required the top retrieved document to score at least 0.20. It fixed the "weather" bug, but testing showed it also refused the legitimate request "music for running" (0.19). It was revised to a *score-or-margin* rule, and both requests became permanent regression tests. Several of the AI's claims were also corrected after checking them by running the code. Its first README draft said "tunes for a jog" would work and that "jazz for the gym" would use full gym energy. Both were false, so the text was rewritten to match the real behavior.

**A design choice rejected as a poor fit:** an embeddings/vector-database setup (and making the Gemini call the default) was considered but not used. For 30 short documents it would add installs, an API-key requirement for graders, and non-deterministic output, for little gain. TF-IDF scored 17/17 on the evaluation and can be fully tested offline. Gemini is kept as an opt-in, guarded option.

## 9. Future Improvements

- Replace TF-IDF with sentence embeddings so synonyms ("jog", "run") match, and re-run the same evaluation to measure the change.
- Calibrate confidence against the evaluation set, so a 0.80 actually means about 80% of answers pass.
- Ignore retrieved documents far below the top match when writing reasons (the "date night" noise).
- Grow the catalog so every genre has several songs, and let users give feedback that adjusts the knowledge hints.
