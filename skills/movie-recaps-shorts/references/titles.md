# Titles

## Corpus

- Competitors: `@Yandou-stories` (69 titles), `@Radha80s` (64 titles)
- Sample size: 133 titles. Filter: 2026 uploads with ≥ 100,000 views (same set as `scripts.md`). Feature tests use the 115 English titles
- Date range: 2026-02-25 → 2026-12-12
- Tool: title metadata from `tuberunner research scripts` headers. The `tuberunner research titles` full-catalog scan has not been run yet
- Last updated: 2026-12-14

Survivor bias: there are no titles below 100K views in the set, so the lifts compare winners with winners.

## Measured Ranges

Hashtags are stripped before measuring. `[measured]`

| | @Yandou-stories | @Radha80s |
| --- | --- | --- |
| Words | **6** (P10 5 – P90 9) | 12 (8 – 14) |
| Characters | **33** (26 – 48) | 66 (46 – 83) |
| Case and ending | Title Case, ends with `.` | Mixed. `!` and `?` are common |
| Dominant formulas | Two-Beat Turn, Cryptic Teaser, Versus | Literal Logline, Fact + Mystery Question, Logline + Twist |
| Hashtags in title | A fixed set until ~19 Oct 2026, none after | A per-video set with a genre tag |

`[inferred]` The short-tagline style (Yandou) has the higher median per video. The plot-summary style (Radha) relies on the question at the end of the script for engagement.

## Patterns

### 1. Title formulas `[measured]`

| Formula | Template | n | Median | Avg | Share of views | Labelled example |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **Rule / Prohibition** | "Don't / Never [verb] the [cursed thing]" · "[Rule], and [lethal cost]" | 8 | **1.83M** | 2.61M | 13.9% | *Don't Touch the Cursed Treasure* (7.50M) |
| **Scale / Superlative** | "A [thing] bigger than [huge thing] is coming" · "The [last / worst / strongest] ___" | 7 | 730K | 924K | 4.3% | *A Ship Bigger Than the Moon Is Coming.* (2.20M) |
| **Two-Beat Turn** | "[Setup]. [Reversal]." or staccato "[A]. [B]. [C]." | 20 | 690K | 1.80M | **24.0%** | *Instant Freeze. Instant Regeneration. No Escape.* (13.46M) |
| **Wrong-Target** | "[They] messed with / picked a fight with the Wrong [X]." | 5 | 574K | 2.07M | 6.9% | *Cops Picked a Fight With the Wrong Guy.* (4.27M) |
| **Cryptic Teaser** | ≤ 7-word statement, no plot context | 22 | 372K | 691K | 10.1% | *He Wasn't a Nobody After All* (2.28M) |
| **Fact + Mystery Question** | "[Surprising fact], so why / what / how [paradox]?" | 11 | 361K | 1.38M | 10.1% | *What Secret Made These Shields Strong Enough to Stop Bullets?* (6.67M) |
| **Versus** | "One [underdog] vs. [overwhelming force]." | 16 | 339K | 1.34M | 14.3% | *One Man vs. a King's Army.* (4.07M) |
| **Literal Logline** | "[He / character] [did the plot event]." | 32 | 272K | 536K | 11.4% | — |
| **Logline + Twist** | "[Event], but / — / until [reversal]!" | 8 | 270K | 753K | 4.0% | — |
| **Bare Question** | A question with no fact attached | 4 | 134K | 313K | 0.8% | — |

Examples are competitor titles quoted only to illustrate each pattern. Never reuse them.

### 2. Title–hook handshake `[measured]`

Either the title or the script's first sentence must carry the premise. The best performers do both.

| Title formula | With a premise-type hook (Superlative / Rule / Discovery / First-Person) | With an In-Medias-Res hook |
| --- | --- | --- |
| Fact + Mystery Question | 2.6M – 6.7M (n=3, small n) | 253K (n=8) |
| Cryptic Teaser | 1.4M – 2.3M (n=5) | 297K (n=15) |
| Literal Logline | 736K – 800K (n=5) | **242K (n=26)**, the weakest large combination |
| Rule / Prohibition | 6.53M (Discovery, n=2, small n) | 948K (n=6) |
| **Two-Beat Turn** | mixed | **983K (n=11)**, the only formula that holds up with a mid-action open |

- A question or teaser title → the first sentence must **state the title's fact immediately**. `[observed]`
- A Two-Beat Turn title already holds the setup and the reversal, so the script can open mid-action. `[observed]`

### 3. Best formula per script archetype `[measured]`

Archetypes are defined in `scripts.md` §2.

| Archetype | Use | Median (n) | Avoid | Median (n) |
| --- | --- | --- | --- | --- |
| Saga Chapter | Versus (person vs. army or pantheon) · Rule / Prohibition | 935K (7) · 1.99M (2, small n) | Two-Beat Turn | 285K (8) |
| Survival Siege | Two-Beat Turn · Scale / Superlative | 1.66M (3) · 2.20M (1, small n) | **Versus** · Cryptic Teaser | 163K (7) · 116K (3) |
| Power Showcase | **Wrong-Target** · Two-Beat Turn | **4.27M (3)** · 757K (4) | Fact + Mystery Q · Literal Logline | 132K (5) · 115K (3) |
| Ingenuity Chain | Fact + Mystery Q ("What secret made…?") · Two-Beat Turn | 6.67M (1, small n) · 1.78M (2, small n) | Literal Logline | 393K (10) |
| Deadly Rule | **Rule / Prohibition** | **2.59M (5)** | Bare Question | 134K (2, small n) |
| Trial Gauntlet | Two-Beat Turn (on the emotional reveal) · Scale / Superlative | 2.51M (2, small n) · 1.93M (1, small n) | **Literal Logline** | 165K (6) |

`[observed]` **Versus depends on the opponent.** It works against a person, army or god (Saga: 935K median) and fails against a faceless force such as a disaster or machine (Survival: 163K median).

### 4. Feature lifts `[measured]` (English titles, n=115)

| Feature | With | Without | Notes |
| --- | ---: | ---: | --- |
| **Contains a specific number** | **1.94M** (n=7) | 327K | Holds in both competitors. Counts, odds, times, money, durations |
| ≤ 7 words | 475K (n=54) | 325K | |
| ≥ 13 words | 293K (n=17) | 376K | |
| Two or more sentences | 421K (n=36) | 329K | Supports Two-Beat Turn |
| Title Case | 421K (n=68) | 289K | Partly confounded with the competitor |
| Ends with `?` | 253K (n=14) | 373K | The exception is a question attached to a fact, paired with a premise hook |
| Ends with `!` | **182K** (n=11) | 376K | |
| Names the character or franchise | **230K** (n=23) | 376K | Keep the IP in the script, not the title |
| Starts "He / She / They / This man" | 340K (n=34) | 388K | Slight drag |

### 5. How the title is paid off in the script `[observed]`

- Every title is paid off inside the video at a specific beat: the threat's or rule's mechanics (first 10%), the mechanism reveal (~50%), the emotional twist (~65%), or the final line.
- The strongest titles **lift the idea of the script's turning point** (the twist or mechanism), not the opening scene. Literal loglines describe the opening scene, and they are the weakest large group. `[inferred]`

### 6. Change over time `[observed]`

- One competitor dropped hashtags from titles from ~19 Oct 2026. Those 14 titles have a higher median (829K vs 354K), but they are all its newest uploads, so **timing and the format change are confounded**. No rule yet.

### 7. Draft-and-check workflow `[inferred]`

1. Pick the formula from §3 that matches the script's archetype.
2. Pull the idea from the script's turning point (§5), in original words. Never copy a competitor title.
3. Aim for ≤ 7 words, Title Case, ending with `.`, no `!`, no franchise or character name.
4. Add a specific number if the story has one.
5. Check the handshake (§2): if the title is a question or teaser, the first spoken sentence must state its fact.

## Pitfalls

- **A question with no fact attached** (134K median). `[measured]`
- **Spoiling the outcome in a twist clause** ("…but failed the final trial!"). Logline + Twist has a 270K median. `[measured]`/`[inferred]`
- **Long, detail-heavy loglines** (≥ 13 words, 293K). `[measured]`
- **Exclamation marks** (182K). `[measured]`
- **Franchise or character names in the title** (230K). `[measured]`
- **Versus against a disaster or machine** (163K). `[measured]`
- **A vague teaser + a mid-action open**: no premise anywhere (297K). `[measured]`

## Gaps (not yet researched)

- A full-catalog scan (`tuberunner research titles`, top-N vs recent-N) has not been run. Results come from the ≥ 100K 2026 subset only.
- Pairing with thumbnails has not been measured (thumbnails not yet researched).
