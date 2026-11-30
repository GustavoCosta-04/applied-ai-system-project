# Presentation Outline (5–7 minutes)

Run the demo commands from the project folder. All of them work offline.

## 1. The problem (45 s)
- My Module 3 recommender only worked if you typed exact numbers: energy 0.38, tempo 76 BPM...
- People ask for music by situation and feeling: "something for studying", "date night".
- Goal: understand plain English, ground the answer in evidence, and know when *not* to answer.

## 2. What I built (1 min)
- Show the diagram (`diagrams/architecture.mmd`, which renders on GitHub).
- Flow: input guardrail → retrieve from 30 knowledge docs + the song catalog → decide whether there's enough evidence → build a profile → **original Module 3 scorer** → output check → cited answer + confidence.
- Key point: retrieval *changes the profile* that drives the ranking, not just the wording.

## 3. Live demo (2.5 min)
```bash
python -m src.assistant "chill music for studying"        # retrieval infers lofi, low energy, 79 BPM
python -m src.assistant "upbeat rock but no metal"        # explicit words + avoid list
python -m src.assistant "I want reggae"                   # honest warning, confidence 0.19
python -m src.assistant "what's the weather tomorrow"     # off-topic refusal
python -m src.assistant --no-rag "late night coding"      # baseline refuses...
python -m src.assistant "late night coding"               # ...RAG answers with synthwave
```
Point at the "Profile:" line: every value says where it came from.

## 4. Does it actually work? (1 min)
```bash
python -m src.evaluate --compare
```
- RAG: 17/17. Keyword-only baseline: 8/17. 63 pytest tests pass.

## 5. What went wrong and what I learned (1 min)
- The weather request first got party music: the word "weather" weakly matched two documents almost equally. The fix: look at the *margin* between the top two documents, not just the top score.
- My first fix broke "music for running", so it became a regression test.
- "No metal" passed its test, but the trace showed the metal document still shaping the profile. Reading intermediate steps catches bugs that output-only tests miss.
- Still imperfect: "tell me a joke" → country songs ("tells stories"). Word matching has limits; embeddings are the next step.

## 6. Responsible AI and closing (30 s)
- Limits: tiny fictional catalog, and the knowledge hints reflect my own taste assumptions.
- I used an AI coding agent and verified its work: some of its first answers were wrong, and testing caught them.
- Takeaway: most of the engineering in an AI system is deciding what evidence to trust and proving it works.
