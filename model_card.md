# 🎧 Model Card: Music Recommender Simulation

## 1. Model Name

**VibeMatch 1.0**, a small content-based music recommender simulation.

---

## 2. Goal / Task

VibeMatch 1.0 recommends songs by comparing a user preference profile with the attributes of each song in a small catalog. The profile describes one listener: a favorite genre, a favorite mood, target energy, valence and tempo values, and whether they like acoustic music. The system gives every song a score for how well it matches the profile, ranks the songs from best to worst, and returns the top five along with a short explanation of the points each song earned. It is a content-based recommender, so it uses only song attributes and the stated profile, not the behavior of other listeners.

---

## 3. Data Used

The catalog is `data/songs.csv`, which holds 18 fictional songs. The starter project provided 10 songs, and 8 more were added to cover missing genres and moods and to fill the gap in mid-energy songs. Each song has 10 columns: `id`, `title`, `artist`, `genre`, `mood`, `energy`, `tempo_bpm`, `valence`, `danceability` and `acousticness`. Energy, valence, danceability and acousticness are values from 0.0 to 1.0, and tempo is in beats per minute (60 to 168 in this catalog). The songs cover 15 genres and 13 moods. Lofi (3 songs) and pop (2 songs) are the only genres with more than one song.

The dataset is small and hand-labeled. The artists, titles and all feature values are invented, so they reflect one person's judgment and not measurements of real audio or real listening. Because there are so few songs, most genres and moods have exactly one example, which limits how much variety a top-five list can show. Danceability is stored but not used in scoring, and nothing in the data captures lyrics, language, artist popularity or listening history.

---

## 4. Algorithm Summary

Each song is compared with the user profile using six parts, and the points are added together. The maximum score is 6.0.

- **Genre:** 2.0 points if the song's genre exactly matches the favorite genre.
- **Mood:** 1.0 point if the song's mood exactly matches the favorite mood.
- **Energy:** up to 1.5 points, with more points the closer the song's energy is to the target.
- **Valence:** up to 1.0 point, with more points the closer the song's valence (how positive it sounds) is to the target.
- **Tempo:** up to 0.25 points, with more points the closer the song's tempo is to the target. A song 60 BPM or more away earns nothing. The 60 BPM tolerance is a design choice.
- **Acousticness:** 0.25 points when the song fits the listener's acoustic preference: low acousticness (0.35 or below) for a listener who does not like acoustic music, or high acousticness (0.65 or above) for one who does.

Genre and mood are all-or-nothing matches, while the numeric parts give partial credit for being close. The weights are design choices. Genre and mood carry the most weight, and tempo and acousticness carry little because they tend to follow energy.

To make recommendations, the system scores every song and sorts them from highest to lowest. If two songs have the same score, the one with the closer energy comes first, and if that is also tied, the one with the lower song ID comes first. Scores are kept at full precision for sorting and rounded only for display. The top five songs are returned by default. Each recommendation comes with a "Because:" explanation that lists the parts that earned points, for example "Genre match (+2.0); Mood match (+1.0); Energy similarity (+1.32)". Parts that earned nothing are left out.

---

## 5. Observed Behavior / Biases

This section summarizes the strengths and biases seen in testing. The detailed results for the four test profiles and the mood-removal experiment are in the Evaluation Process section.

### Strengths

- **Transparent:** every score is a sum of named parts, and the "Because:" line shows which parts earned points, so an unexpected result can be traced to specific numbers.
- **Deterministic:** the same profile and catalog always give the same ranking, because ties are settled by fixed rules and nothing is random.
- **Sensible for coherent profiles:** the High-Energy Pop, Chill Acoustic and Deep Intense Rock profiles each put the song that best fits them first (Sunrise City, Library Rain and Storm Runner), with scores close to the 6.0 maximum. The calm and intense profiles shared no songs in their top five.

### Limitations and Bias

The catalog is only 18 fictional, hand-labeled songs, so the results say little about how the recommender would behave on real music or real listeners, and most genres and moods appear only once. Genre and mood are matched as exact words, so related labels such as `intense` and `angry`, or `pop` and `indie pop`, get no credit for being similar. Because a genre-plus-mood match is worth 3.0 points, the same as the most a song can earn from all of its numeric features combined, those two labels can overpower the energy, valence, tempo and acousticness preferences. Mood and valence may also reward similar qualities twice, since a "happy" or "sad" label and a matching valence value both describe how bright a song sounds. Finally, the system does not resolve contradictory preferences: it adds up independent points, so a conflicting profile such as high energy plus a sad classical mood is settled silently by whichever weights are larger.

---

## 6. Evaluation Process

The recommender was evaluated by running it on four hand-written user profiles with `python -m src.main` and reviewing each top-five list and its "Because:" explanation to see whether the results matched what the profile describes. No numeric accuracy metrics were computed, because an 18-song fictional catalog is too small for them to mean much. The project also has 36 automated tests, all passing. Of these, 34 cover the function-based recommender (`load_songs`, `score_song` and `recommend_songs`) and check that it follows the scoring formula, and 2 are the original starter tests for the class-based placeholder `Recommender`. The automated tests show that the code follows the design, but not that the design gives good recommendations, so the profile comparison below is the main evaluation.

### Profiles tested

| # | Profile | Genre | Mood | Energy | Valence | Tempo (BPM) | Likes acoustic |
|---|---|---|---|---|---|---|---|
| 1 | High-Energy Pop | pop | happy | 0.90 | 0.85 | 125 | No |
| 2 | Chill Acoustic | lofi | chill | 0.30 | 0.60 | 75 | Yes |
| 3 | Deep Intense Rock | rock | intense | 0.92 | 0.45 | 150 | No |
| 4 | Adversarial: High Energy, Sad Mood | classical | melancholy | 0.90 | 0.25 | 160 | No |

### Results (top five, with scores out of a possible 6.0)

**1. High-Energy Pop**
1. Sunrise City (5.84)
2. Gym Hero (4.85)
3. Rooftop Lights (3.75)
4. Pulse Garden (2.90)
5. Fiesta Sin Fin (2.75)

**2. Chill Acoustic**
1. Library Rain (5.91)
2. Midnight Coding (5.77)
3. Focus Flow (4.82)
4. Spacewalk Thoughts (3.86)
5. Porch Light Songs (2.82)

**3. Deep Intense Rock**
1. Storm Runner (5.95)
2. Gym Hero (3.59)
3. Ashes of Tomorrow (2.62)
4. Night Drive Loop (2.54)
5. Pulse Garden (2.45)

**4. Adversarial: High Energy, Sad Mood**
1. Moonlit Sonata (4.37)
2. Ashes of Tomorrow (2.83)
3. Storm Runner (2.72)
4. Night Drive Loop (2.33)
5. Gym Hero (2.32)

### Observed Results

**High-Energy Pop worked well.** Sunrise City ranked first. Only two pop songs exist, so after Sunrise City and Gym Hero the list is filled by songs that match mostly on numbers, and the scores drop from 4.85 to 3.75 to 2.90.

**Chill Acoustic worked well.** Library Rain ranked first, and all five recommended songs earned the acoustic bonus. The top three are all lofi, which is partly because the catalog has three lofi songs.

**Deep Intense Rock gave a sensible first result, but a questionable second.** Storm Runner is clearly right at 5.95. Gym Hero (a cheerful pop workout song) ranked above Ashes of Tomorrow (a dark metal song) because its mood is exactly `intense`, while Ashes of Tomorrow is labeled `angry`. Their energy, tempo and acousticness scores were nearly identical, so one matching label decided the order. To a listener the two words are almost the same, but the system treats them as unrelated.

**The adversarial profile exposed the clearest weakness.** Moonlit Sonata ranked first at 4.37 even though its energy is 0.18 and the target is 0.90. Its exact genre and mood matches added 3 points, which outweighed its poor energy and tempo fit (it earned 0.42 for energy and nothing for tempo or acousticness). Ashes of Tomorrow, which is loud, dark and fast, finished second at 2.83 only because its labels did not match.

### Comparing the profiles

- **High-Energy Pop vs. Chill Acoustic:** these are opposite ends of the energy range, and their top-five lists share no songs. Both profiles had a clear first choice that scored close to the maximum (5.84 and 5.91).
- **High-Energy Pop vs. Deep Intense Rock:** Gym Hero is second in both, but it scores 4.85 for the pop listener (genre match) and 3.59 for the rock listener (only a mood match). Pulse Garden also appears in both lists. One song can serve two different tastes just through its numbers.
- **High-Energy Pop vs. Adversarial:** only Gym Hero appears in both. The pop list falls from a top score of 5.84 to 2.75, while the adversarial list has a high first score (4.37) followed by a flat group of songs between 2.32 and 2.83 that match only on numbers.
- **Chill Acoustic vs. Deep Intense Rock:** no songs in common, as expected from 0.30 versus 0.92 target energy. This is a good sign that the numeric features separate calm music from intense music.
- **Chill Acoustic vs. Adversarial:** a coherent profile can reach a near-perfect score (5.91), while the adversarial one tops out at 4.37 because no song satisfies both its labels and its numbers.
- **Deep Intense Rock vs. Adversarial:** four of the five songs overlap (Storm Runner, Gym Hero, Ashes of Tomorrow and Night Drive Loop), because the energy and tempo targets are similar. The difference comes from the labels: Storm Runner falls from first place (5.95) to third (2.72) once its genre and mood no longer match, and Moonlit Sonata appears only because of its labels.

### Notable Findings

- A single exact-match label can matter more than a close numeric fit. A genre-plus-mood match is worth 3.0 points, the same as the most any song can earn from energy, valence, tempo and acousticness together, so it can decide the ranking on its own.
- The algorithm adds independent scoring components and never resolves conflicting preferences. For the adversarial profile it did not notice that "high energy" and "classical, melancholy" rarely go together. It simply let the larger weights win.
- The explanations only show components that earned points. Moonlit Sonata's explanation reads "Genre match (+2.0); Mood match (+1.0); Energy similarity (+0.42); Valence similarity (+0.95)". It does not show that tempo and acousticness earned nothing, and "Energy similarity" sounds more positive than a 0.18 versus 0.90 mismatch deserves.

### Experiment: Removing Mood

To see how much the mood feature matters, the mood bonus was temporarily turned off and the rankings were compared. This was done on a scratch copy of the project, by changing the mood condition to `if False:` in the copy. The real project code was never modified. Every other scoring component, the four profiles, and the tie-breaking rules were left exactly the same, so the only difference between the two runs is the +1.0 mood bonus. The only songs whose scores changed were the ones whose mood matched the profile, and each of them lost exactly 1.0 point.

**High-Energy Pop**

| # | Original | Without mood |
|---|---|---|
| 1 | Sunrise City (5.84) | **Gym Hero (4.85)** |
| 2 | Gym Hero (4.85) | **Sunrise City (4.84)** |
| 3 | Rooftop Lights (3.75) | **Pulse Garden (2.90)** |
| 4 | Pulse Garden (2.90) | **Fiesta Sin Fin (2.75)** |
| 5 | Fiesta Sin Fin (2.75) | **Rooftop Lights (2.75)** |

**Chill Acoustic**

| # | Original | Without mood |
|---|---|---|
| 1 | Library Rain (5.91) | Library Rain (4.91) |
| 2 | Midnight Coding (5.77) | **Focus Flow (4.82)** |
| 3 | Focus Flow (4.82) | **Midnight Coding (4.77)** |
| 4 | Spacewalk Thoughts (3.86) | Spacewalk Thoughts (2.86) |
| 5 | Porch Light Songs (2.82) | Porch Light Songs (2.82) |

**Deep Intense Rock**

| # | Original | Without mood |
|---|---|---|
| 1 | Storm Runner (5.95) | Storm Runner (4.95) |
| 2 | Gym Hero (3.59) | **Ashes of Tomorrow (2.62)** |
| 3 | Ashes of Tomorrow (2.62) | **Gym Hero (2.59)** |
| 4 | Night Drive Loop (2.54) | Night Drive Loop (2.54) |
| 5 | Pulse Garden (2.45) | Pulse Garden (2.45) |

**Adversarial: High Energy, Sad Mood**

| # | Original | Without mood |
|---|---|---|
| 1 | Moonlit Sonata (4.37) | Moonlit Sonata (3.37) |
| 2 | Ashes of Tomorrow (2.83) | Ashes of Tomorrow (2.83) |
| 3 | Storm Runner (2.72) | Storm Runner (2.72) |
| 4 | Night Drive Loop (2.33) | Night Drive Loop (2.33) |
| 5 | Gym Hero (2.32) | Gym Hero (2.32) |

In the "Without mood" columns, bold marks a song whose position changed.

**What the experiment showed**

- **The same five songs stayed in every top five.** Removing mood changed the order, not which songs were recommended.
- **Deep Intense Rock:** Ashes of Tomorrow moved above Gym Hero because Gym Hero lost its +1.0 mood bonus. This corrects the ordering that looked questionable in the original results, but the difference between the two songs is only 0.03, so the new order is fragile.
- **Adversarial:** Moonlit Sonata stayed first. Its +2.0 genre bonus was still enough to keep it ahead even without its mood bonus, although its lead over Ashes of Tomorrow shrank from about 1.5 points to about 0.5. This shows that the genre label alone can carry a song that is a poor fit on energy.
- **High-Energy Pop:** Gym Hero edged above Sunrise City by only 0.005. That is arguably worse for a happy-pop listener, since the top result is now an `intense` workout song instead of the `happy` pop song they asked for. Rooftop Lights, a happy song, fell from third to fifth.
- **Chill Acoustic:** Focus Flow moved above Midnight Coding. That is also arguably less relevant, because the listener asked for `chill` and Focus Flow's mood is `focused`.

**Conclusion.** Removing mood did not consistently improve recommendation quality. It fixed one questionable ordering (rock) but made two others arguably worse (pop and chill), and it did not change the adversarial result at all. The experiment shows that changing a feature can shift rankings without making them more accurate. The mood label was not the only problem: the questionable rock ordering came from exact-match labels like `intense` versus `angry`, and the adversarial result came from the large genre bonus.

**Caveat.** This was a qualitative evaluation of four profiles and 18 fictional songs. Relevance was assessed by comparing each result with what the profile describes, and it was not measured against real listener preferences or ground-truth ratings, so the conclusions should be treated as observations about this small system and not as general findings.

---

## 7. Intended Use and Non-Intended Use

### Intended use

VibeMatch 1.0 is a classroom prototype for exploring how a simple, content-based recommender turns data into a ranked list. It is meant for experimenting with user profiles and scoring weights on a small catalog and for seeing how each score can be explained. It assumes a listener can be described by one favorite genre, one favorite mood, a few target numbers and an acoustic preference, and that these preferences stay the same.

### Non-intended use

- It is not a validated real-world music service. Its results have not been compared with real listener preferences or ratings.
- It should not be used to recommend music to real users, or to make decisions about which artists or songs get exposure.
- It is not suited to listeners whose tastes cross several genres or moods or contradict each other, because the system does not resolve contradictory preferences.
- It has only been tried on 18 songs, so nothing here shows how it would work on a large catalog.

---

## 8. Ideas for Improvement

1. **Give partial credit for related labels.** A small table of related moods and genres (for example `intense` and `angry`, or `pop` and `indie pop`) would let near matches earn some of the genre or mood points. In the evaluation, Gym Hero outranked Ashes of Tomorrow for the Deep Intense Rock profile mainly because `intense` matched exactly and `angry` did not.
2. **Calibrate the weights.** A genre-plus-mood match is worth 3.0 points, the same as all of the numeric parts combined, and the mood-removal experiment showed that changing one weight can reorder results without making them more accurate. The weights should be tuned against more profiles or ratings from real listeners, not by intuition alone.
3. **Make explanations show weak or zero parts and flag conflicts.** Today only the parts that earned points appear, so Moonlit Sonata's explanation does not show that tempo and acousticness earned nothing. Listing weak or missing parts, and warning when a profile's preferences conflict, would make the explanations more honest.

---

## 9. Personal Reflection

**Biggest learning point.** One result that stood out was the adversarial profile: Moonlit Sonata ranked first even though its energy is 0.18 against a target of 0.90, because its exact genre and mood matches added 3 points. The mood-removal experiment then showed that changing one weight can reorder results without making them clearly better. Together, these results show that the weights and the exact-match labels largely decide what a simple scorer recommends.

**How the AI coding assistant was used.** An AI coding assistant (Claude Code) was used to inspect the starter project, propose the test profiles and scoring design, implement `load_songs`, `score_song` and `recommend_songs`, write the automated tests, and run the mood-removal experiment on a scratch copy of the project. The work was done in steps, with each design reviewed and approved before code was written. It was checked by running the command-line program and the 36 automated tests and by reviewing diffs and `git diff --check` before committing. Checking mattered: an import error in the starter `main.py` had to be fixed before the program would run, and a few of the assistant's own scratch calculations contained errors (for example, decimals being truncated or a wrong expected value) that were caught and corrected before the results were used.

**How a simple algorithm produces recommendation-like results.** The system uses six weighted rules and no listener data. It compares each song with the profile, adds the points into a score, sorts the songs, and explains each result by listing the parts that earned points. For clear profiles such as High-Energy Pop, Chill Acoustic and Deep Intense Rock, this produced a best match with a score close to the 6.0 maximum, which is what gives the output a recommendation-like quality. The limitations appear when labels and numbers disagree: exact-match genre and mood labels can outweigh numeric fit (the adversarial profile), related labels such as `intense` and `angry` are treated as unrelated, and the system adds up points without recognizing contradictory preferences.

**What to improve next.** The evaluation supports three next steps, described under Ideas for Improvement: partial credit for related labels, weights calibrated against more profiles or real listener ratings, and explanations that show weak or zero parts.

*This reflection is based on the project's results and records. The author's own reactions and experiences have not been supplied, so none are claimed.*
