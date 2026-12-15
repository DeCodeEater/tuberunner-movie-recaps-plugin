# Scripts and Narration

## Corpus

- Competitors: `@Yandou-stories` (69 scripts), `@Radha80s` (64 scripts)
- Sample size: 133 caption transcripts. Filter: 2026 uploads with ≥ 100,000 views (full filtered set, not a sample)
- Date range: 2026-02-25 → 2026-12-12
- Tool: `tuberunner research scripts` (auto captions, `en-orig`; 14 Radha uploads are Spanish)
- Last updated: 2026-12-14

Survivor bias: every video in the set cleared 100K views. The numbers show what winners look like, not what separates them from failures.

## Measured Ranges

Runtimes fall into two groups, so the budgets are split. `[measured]`

| Budget | n | Duration | Words | Words/min |
| --- | ---: | --- | --- | --- |
| **Long Short (>90s)**, the main format | 104 | **133s** (P10 107 – P90 169) | **500** (387 – 578) | **221** (189 – 240) |
| Short cut (≤90s), mostly Spanish uploads | 29 | 60s (54 – 72) | 202 (178 – 266) | 203 (183 – 222) |
| Long, @Yandou-stories | 61 | 138s (103 – 177) | 487 (358 – 596) | 210 (183 – 232) |
| Long, @Radha80s | 43 | 130s (126 – 136) | 506 (472 – 541) | 235 (215 – 245) |

- **Sentence length** `[measured]`: median 11 words (P10 6 – P90 20). Archetype medians range from 11.0 to 13.7.
- **Tense** `[measured]`: past tense in 104/119 English scripts. Present tense is almost entirely one competitor's style (14/15).
- **Point of view** `[measured]`: third person in 130/133. First-person character narration appears in 3.
- **Pivot rate** `[measured]`: "but" appears 1.0–1.35 times per 100 words in every archetype, about once every 80–100 words.
- **Film dialogue clips** (`>>` markers) `[measured]`: present in 53/119 English scripts. Highest in Power Showcase (14/22) and Saga Chapter (20/35), lowest in Ingenuity Chain (1/10).
- **Viewer question at the end** `[measured]`: one competitor ends 72% of scripts with a viewer question. The other almost never does (1/69).
- (small n) The single biggest video in the corpus runs **~1.9 words/sec (~116 wpm)**, about half the median pace, and lets the footage carry it. `[measured]` (n=1)

## Patterns

### 1. Opening hooks `[measured]` (133 scripts)

| Hook pattern | n | Median views | Avg views | Share of views |
| --- | ---: | ---: | ---: | ---: |
| Superlative / Power Claim | 10 | **1.55M** | 2.37M | 15.8% |
| First-Person Character Intro | 3 (small n) | 1.42M | 1.87M | 3.7% |
| High-Stakes Rule / Premise | 11 | 800K | 1.32M | 9.7% |
| Discovery / Inciting Incident | 12 | 417K | 1.61M | 12.9% |
| In-Medias-Res Action | 91 | 329K | 922K | 56.0% |
| Curiosity / Question Hook | 6 | 271K | 468K | 1.9% |

- In-Medias-Res is the default (91/133) but **is never the best hook within any archetype**. In every archetype, a premise-type hook (Superlative / Rule / Discovery / First-Person) has the higher median. `[measured]`
- A question as the opening line is the weakest hook wherever it appears. `[measured]`
- The opening line and the title work as a pair: see `titles.md` → "Title–hook handshake".

### 2. The six script archetypes

Scripts are grouped by **story engine**: what moves the script from beat to beat. Beat positions are % of the script. Word budgets assume a ~500-word long Short.

| Archetype | n | Median views | Avg | Long-form median | Best hook | Best genres |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **Saga Chapter** | 36 | 501K | 1.12M | 615K | High-Stakes Rule (840K) · Superlative (826K) | Mythic fantasy, historical epic |
| **Survival Siege** | 25 | 230K | 1.15M | 289K | In-Medias-Res (default) · First-Person (small n) | Creature / monster horror |
| **Power Showcase / Origin** | 22 | 345K | 911K | 336K | Discovery (small n) · Curiosity (small n) | Superhero |
| **Ingenuity Chain** | 19 | 730K | 1.01M | **1.55M** (n=6, small n) | Superlative about the object or trick (small n) | Historical/war tactics, heist, prison break |
| **Deadly Rule / High-Concept** | 16 | 335K | 1.39M | 365K | High-Stakes Rule (small n) · Discovery (avg 2.81M) | Fantasy curse, sci-fi death game, time loop |
| **Trial Gauntlet** | 14 | 453K | 1.31M | 541K | Superlative (small n) · High-Stakes Rule (2.15M) | Martial arts, fantasy ritual |

#### 2.1 Saga Chapter: "here's the legend, told in order"
- **Promise** `[inferred]`: a famous character or world in two minutes. Retention comes from lore and iconic moments, not from suspense about the outcome.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–8 | ~40 | Legend claim or iconic moment: who this is plus one defining act |
  | 8–15 | ~35 | Consequence flash-forward: "No one knew this would…" |
  | 15–35 | ~100 | Lore block: origin, training, bloodline, how the world works |
  | 35–85 | ~250 | 3–4 set pieces in story order. Each: enemy move → hero's answer → short tactical or emotional note |
  | 85–100 | ~75 | Chapter close: resolve this chunk, or hand off to the next |
- **Prose** `[measured]`: the longest sentences (13.7 words). First context explanation comes at ~40%. Viewer questions are almost absent (0.01/100 words; 4/36 end with one). Film dialogue clips in 20/35.
- **Use for**: mythic fantasy (826K, n=17), historical epics (2.78M, n=2, small n), chosen-one franchises. Weaker for superhero (369K, n=12) and sci-fi (173K, n=3). `[measured]`
- **Series potential** `[observed]`: one source film yields 3–5 chapters; competitors run 2–5 chapters per franchise.

#### 2.2 Survival Siege: "it keeps coming"
- **Promise** `[inferred]`: someone survives something that won't stop. Driven by suspense and spectacle.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–5 | ~20 | Mid-attack open + the threat's power stated |
  | 5–30 | ~125 | Loop 1: improvised defense works partway → the threat regenerates or adapts |
  | 30–60 | ~150 | Loop 2: cut to the second character, defense fails harder, injury or cost |
  | 60–90 | ~150 | Loop 3: environment used as a weapon ("gets a crazy idea") → near-death |
  | 90–100 | ~50 | Last-second save **or** a bigger threat revealed (cliffhanger) |
- **Prose** `[measured]`: the highest pivot density in the corpus: "suddenly" 0.51, "just then / at the last second" 0.41, "the next second / instantly" 0.35 per 100 words. Highest "meanwhile" rate (0.13), as it cuts between characters. Most escalation words. Ends on a cliffhanger, rarely a question (0.04/100 words).
- **Use for**: creature or monster horror, survival sci-fi. **Natural disasters underperform** (177K median, n=5). A threat with a body beats a faceless force. `[measured]`
- Widest spread of any archetype (13.46M top vs 230K median) `[measured]`: it depends on exceptional footage `[inferred]`.

#### 2.3 Power Showcase / Origin: "watch what this power can do"
- **Promise** `[inferred]`: a power fantasy with a catch.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–5 | ~25 | Power-in-action open: threat → power triggers → threat neutralized |
  | 5–22 | ~85 | The power's rules established (the earliest explanation of any archetype, ~22%) |
  | 22–75 | ~265 | Demonstration ladder ×3: bigger opponent each round, and a *new-looking use* of the power each round |
  | 75–90 | ~75 | Counter-power or cost: weakness exploited, power spreads, loss of control |
  | 90–100 | ~50 | Peak transformation + power-fantasy question or versus question |
- **Prose** `[measured]`: the highest "but" rate (1.35/100 words). "The next second / instantly" 0.35. The most film dialogue clips (14/22), mostly catchphrases and transformation lines.
- **Use for**: superhero (430K, n=10), sci-fi transformations, mutants. `[measured]` The "attackers underestimated him" framing outperforms a plain origin story. `[observed]`

#### 2.4 Ingenuity Chain: "move, counter-move, and here's how it works"
- **Promise** `[inferred]`: the viewer learns a clever trick. The payoff is the mechanism, not the outcome.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–5 | ~20 | Superlative claim about the object or tactic, or a mid-move open |
  | 5–15 | ~50 | Stakes, or a one-line flashback (why this matters / why him) |
  | 15–55 | ~200 | Counter loop ×3: attacker tactic → defender counter → "sure enough, it failed" → attacker escalates the weapon class |
  | ~40–60 | ~60 | **Mechanism reveal**: "because these were no ordinary ___" (latest first explanation of any archetype, ~39%) |
  | 60–90 | ~120 | Reversal: the defender exploits the opening (reload, recovery), followed by a leader duel |
  | 90–100 | ~30 | Applause beat + "how would you beat it?" question |
- **Prose** `[measured]`: short plain sentences (11.6 words), past tense, fewest dialogue clips (1/10). The narration carries everything.
- **Use for**: historical and war tactics, heists, prison breaks, aviation or emergency procedures. `[measured]` It also compresses well into ~60s cuts (12/19 are ~60s). `[measured]`

#### 2.5 Deadly Rule / High-Concept: "here's the rule, watch people break it"
- **Promise** `[inferred]`: a world with one lethal rule, and what the viewer would do inside it.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–10 | ~50 | Rule + lethal cost in 2–3 sentences |
  | 10–25 | ~75 | The rule demonstrated on an object or bystander |
  | 25–75 | ~250 | Rounds of exploitation: strategies, alliances, betrayals; numbered attempts ("the first time… the fifth time…") |
  | 70–85 | ~75 | Hidden truth about the rule |
  | 85–100 | ~50 | Dilemma question **or** moral |
- **Prose** `[measured]`: the shortest sentences (11.0 words). The highest "however / unexpectedly" rate (0.16/100 words). 1.7 round markers per script. The rule sits in sentence 1 in 7/16.
- **Use for**: fantasy curses (6.53M median, n=2, small n), sci-fi death games and dystopias (417K, n=6), time loops. `[measured]` Top-heavy: avg 1.39M vs median 335K, so concept strength matters more than execution. `[inferred]`

#### 2.6 Trial Gauntlet: "pass every test"
- **Promise** `[inferred]`: impossible tests beaten in clever ways, with progress the viewer can feel.
- **Beat map** `[observed]`:
  | % | Words | Beat |
| --- | ---: | --- |
  | 0–8 | ~40 | The test's brutal rule and punishment |
  | 8–20 | ~60 | Someone else fails first → the protagonist steps up |
  | 20–75 | ~275 | Stages ×3–5: test → unusual method (often an everyday object or animal) → pass; each stage harder, each with a different rule |
  | 75–90 | ~75 | Final trial: failure, death or reversal |
  | 90–100 | ~50 | Identity or legacy reveal + trivia or preference question |
- **Prose** `[measured]`: the highest "finally / in the end" rate (0.44/100 words), the most round markers (1.9 per script), the most explanations (1.2 per script). The highest end-question rate (12/14), mostly trivia ("Do you know who he was?") or a preference vote.
- **Use for**: martial arts (n=9), fantasy rituals (small n), puzzle adventures, demigod or academy tests. `[measured]` An emotional reveal as the final beat can outperform the win itself. `[observed]` (n=1)

### 3. Endings

| Archetype | Ends with a viewer question | Dominant ending `[observed]` |
| --- | ---: | --- |
| Trial Gauntlet | 12/14 | Trivia or preference question |
| Deadly Rule | 9/16 | Dilemma ("What would you choose?") or moral |
| Ingenuity Chain | 8/19 | "How would you beat it?" / "What was the flaw?" |
| Power Showcase | 10/22 | "If you had this power…" / "Who's stronger?" |
| Survival Siege | 7/25 | Cliffhanger or narrow escape |
| Saga Chapter | 4/36 | Chapter close or handoff |

`[inferred]` Archetypes built around solving something end on a question. Spectacle archetypes end on a cliffhanger.

### 4. Phrase bank: transferable building blocks `[observed]`
- **Explanation pivots**: "Turns out…" · "It turned out…" · "because this was no ordinary ___" · "The only way to ___ was…"
- **Instant beats**: "The next second, …" · "In an instant, …" · "Before he could react, …"
- **Rescue and peril**: "Just then, …" · "At the critical moment, …" · "right at the brink of death…"
- **Dramatic irony**: "But what he didn't expect was…" · "He never expected…" · "completely unaware that…"
- **Loop closers (Ingenuity, Trial)**: "Sure enough, …" · "The ___ tactic failed as well." · "He easily passed the first test."
- **Cross-cut**: "Meanwhile, …"
- **Escalation**: "But this was only the beginning." · "…something far deadlier was lurking…"

## Pitfalls

- **No premise in the title or the first line**: a vague or literal title with a mid-action open is the weakest combination (242K median, n=26). `[measured]` See `titles.md`.
- **Faceless threats in Survival Siege** (volcano, generic machine, bees: 177K median). `[measured]`
- **Survival loops that never escalate**: no "it regenerates / adapts" beat. `[inferred]`
- **Power Showcase with no opponent ladder**: a pure origin story or loss of powers. `[observed]`
- **Tricks shown but never explained** in Ingenuity Chain. The mechanism-reveal beat is the payoff. `[inferred]`
- **Rules that take more than ~3 sentences to explain**, or many unnamed characters in death-game scripts. `[inferred]`
- **Training montages with no stakes or opponent**, and stages that all look alike, in Trial Gauntlet. `[inferred]`
- **Lesser-known IP in Saga Chapter with no superlative or rule anchor.** `[observed]`
- **Opening on a question** (271K median, the weakest hook). `[measured]`

## Gaps (not yet researched)

- ~~Safety lexicon~~ and ~~character naming~~: measured for @Yandou-stories only (2026-12-14). Headlines `[measured]`: plain "killed / died" at ~2.5 per 1,000 words, no euphemisms, no sexual or drug terms. Naming splits into real names (35/69), descriptor-only (15/69, avg 1.94M, 4 of the top 10) and stock stand-in names like Jack or John (6/69, 0.25M median). @Radha80s is not yet measured.
- Commentary share vs pure retelling: neither competitor adds visible opinion beyond the closing question `[observed]`. Not measured formally.
- Top-watched vs most-recent comparison: not run. The corpus is a 2026 ≥ 100K filter, not an era split.
