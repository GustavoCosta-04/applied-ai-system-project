# AI Interactions Log

This file covers two things:

1. **The agentic workflow inside VibeMatch Assistant:** its multi-step decision chain and the saved intermediate reasoning traces (stretch: *Agentic Workflow Enhancement*).
2. **How an AI coding agent was used to build the project.**

---

## 1. VibeMatch's Multi-Step Decision Chain

Every request goes through nine steps in `src/assistant.py`. Each step records what it saw and decided. Three of them are **decision points** that change what happens next:

| Step | What it does | Decision it can make |
|---|---|---|
| `check_input` | Input guardrail | **Stop:** refuse empty, too long, wordless or prompt-injection requests |
| `extract_signals` | Reads explicit genre, mood, energy, BPM, acoustic, "no X" | |
| `retrieve` | Tool call: TF-IDF search of the knowledge base + catalog song lookup | |
| `decide` | Is there direct evidence, or a strong and unambiguous retrieval? | **Stop:** refuse off-topic requests |
| `build_profile` | Merges default < retrieved docs < named song < explicit words, recording the source of each field | Chooses which evidence wins each field |
| `recommend` | Tool call: the Module 3 `recommend_songs` scorer | |
| `check_output` | Output guardrail (catalog membership, duplicates, score range) | **Stop:** block a bad list |
| `generate` (+ `generate_llm`) | Template answer, or Gemini answer checked for hallucinated songs | **Fallback:** reject LLM text that fails the check |
| `score_confidence` | Understanding × match quality, plus warnings | Flags low confidence and missing genres |

Traces are appended to `logs/agent_trace.jsonl` on every run. A committed sample of eight runs is in **[`assets/agent_trace_sample.jsonl`](assets/agent_trace_sample.jsonl)**. Three traces are reproduced below.

### Trace A: "chill music for studying" (retrieval fills in what the user didn't say)

```json
{"step": "check_input", "ok": true, "reason": ""}
{"step": "extract_signals", "genre": null, "mood": "chill", "energy": null, "tempo": null, "acoustic": null, "avoid_genres": [], "unsupported_genres": []}
{"step": "retrieve", "documents": [["activity-studying", 0.385], ["genre-lofi", 0.1446]], "song_reference": null}
{"step": "decide", "on_topic": true, "relevant_docs": 2, "direct_evidence": true, "retrieval_is_clear": true}
{"step": "build_profile", "profile": {"favorite_genre": "lofi", "favorite_mood": "chill", "target_energy": 0.39, "target_valence": 0.59, "target_tempo": 78.91, "likes_acoustic": true}, "sources": {"favorite_genre": "activity-studying", "favorite_mood": "your request", "target_energy": "activity-studying+genre-lofi", "target_valence": "activity-studying+genre-lofi", "target_tempo": "activity-studying+genre-lofi", "likes_acoustic": "activity-studying"}}
{"step": "recommend", "picks": [["Midnight Coding", 5.92], ["Library Rain", 5.9], ["Focus Flow", 4.98]]}
{"step": "check_output", "problems": []}
{"step": "generate", "generated_by": "template"}
{"step": "score_confidence", "confidence": 0.99, "warnings": []}
```

The only explicit word was "chill". Genre, energy, tempo and acousticness all came from the two retrieved documents, and the `sources` map shows which document set each value.

### Trace B: "what's the weather tomorrow" (the decision step refuses)

```json
{"step": "check_input", "ok": true, "reason": ""}
{"step": "extract_signals", "genre": null, "mood": null, "energy": null, "tempo": null, "acoustic": null, "avoid_genres": [], "unsupported_genres": []}
{"step": "retrieve", "documents": [["activity-summer", 0.1715], ["activity-rainy-day", 0.1711]], "song_reference": null}
{"step": "decide", "on_topic": false, "relevant_docs": 2, "direct_evidence": false, "retrieval_is_clear": false}
```

There's no direct evidence, and the two weak matches are nearly tied (0.1715 vs 0.1711), so the chain stops before building a profile.

### Trace C: "upbeat rock but no metal" (the trace that exposed a bug)

```json
{"step": "extract_signals", "genre": "rock", "mood": null, "energy": 0.88, "tempo": null, "acoustic": null, "avoid_genres": ["metal"], "unsupported_genres": []}
{"step": "retrieve", "documents": [["genre-rock", 0.2775], ["genre-metal", 0.2519], ["genre-ambient", 0.0843]], "song_reference": null}
{"step": "build_profile", "profile": {"favorite_genre": "rock", "favorite_mood": "intense", "target_energy": 0.88, "target_valence": 0.48, "target_tempo": 150.0, "likes_acoustic": false}, "sources": {"favorite_genre": "your request", "favorite_mood": "genre-rock", "target_energy": "your request", "target_valence": "genre-rock", "target_tempo": "genre-rock", "likes_acoustic": "genre-rock"}}
{"step": "recommend", "picks": [["Storm Runner", 5.95], ["Gym Hero", 3.56], ["Night Drive Loop", 2.63]]}
```

**Before the fix**, the same trace showed `"target_valence": 0.36, "target_tempo": 158.56` with sources `"genre-rock+genre-metal"`. The metal document was shaping the profile even though the user said "no metal". The final answer still contained no metal songs, so the evaluation passed. Only the trace revealed the bad reasoning. Documents for avoided genres are now filtered out, and a test checks that no profile field cites a metal source.

---

## 2. Using an AI Coding Agent to Build the Project

**Tool:** Claude Code (Anthropic's agentic coding assistant), running locally with access to the repo, a terminal and a browser.

**Task given to the agent:** "Do the *Show What You Know: Applied AI System* assignment following the instructions and push it to GitHub." The agent read the assignment and grading rubric, proposed the Module 3 Music Recommender as the base, and I chose it from the options it gave.

**What the agent did, in order:**
1. Created the empty public repo, cloned the Module 3 project into it, re-pointed `origin` and pushed the original history, as the setup instructions describe.
2. Wrote the knowledge base (`knowledge/`, 30 docs) and `src/retriever.py`.
3. Wrote `src/profile_builder.py`, `src/guardrails.py`, `src/generator.py` and `src/assistant.py`.
4. Ran 20 hand-picked requests, found the "weather" false positive, and added the off-topic decision rule.
5. Wrote `tests/test_assistant.py` and `src/evaluate.py`, then ran both.
6. Wrote the README, model card, diagram and this file, checking each documented example by running it.

**What was verified or corrected (not accepted as first written):**

| What the agent first produced | What testing showed | What changed |
|---|---|---|
| Off-topic rule: top score ≥ 0.20 | Refused the valid request "music for running" (0.19) | Rule became score ≥ 0.25 **or** lead ≥ 0.04 over the runner-up, plus a regression test |
| Avoid list applied only to the song pool | The trace showed the metal *document* still shaping the profile | Avoided genres are filtered from retrieved docs too, plus a test |
| Test: "saxophone" retrieves `genre-jazz` first | The cooking doc also mentions saxophone and ranked first (still a jazz hint) | The test query was made specific; the code was right |
| Test: mood for "I feel sad" comes from retrieval | "sad" is an explicit word, so it correctly comes from the request | The test assertion was corrected |
| README: "tunes for a jog" works | It's refused: no document contains "jog" | The README now uses it as an honest example of TF-IDF's limits |
| README: "jazz for the gym" uses full gym energy | Energy is blended from two documents (0.64) | The README text was corrected |

**Design options considered and rejected:** an embeddings + vector-database retriever, and calling Gemini by default. Both were rejected for this project's size because they add installs, need an API key to grade, and make output non-deterministic. See *Design Decisions* in the README.
