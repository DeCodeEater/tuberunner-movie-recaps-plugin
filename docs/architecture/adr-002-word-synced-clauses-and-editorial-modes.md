# ADR-002: Word-Synced Clauses and Editorial Modes

## Status
Accepted

## Context
Mapping one film clip to an entire 4-6 second narration sentence causes two failure modes: the picture stays static while the narration moves on to a new action, and strict "same-scene only" rules prevent editors from cutting to establishing B-roll, world-rule montages, hook flash-forwards, or character reaction shots.

## Decision
Decompose every measured narration line into **`1.0-2.0s` word-synced visual clauses** in `shot_plan.json`, each tagged with an explicit **Editorial Mode**:
- `literal-action`: Exact character, prop, or physical beat named in the clause.
- `action-chain`: Cause -> impact -> reaction sequence across 2-3 rapid shots.
- `lore-montage`: Cross-scene B-roll from `broll_bank.tsv` illustrating world rules, backstory, or scale, bounded by `spoiler_ceiling_s`.
- `commentary-reaction`: Expressive character reaction or irony shot paired with narrator commentary.
- `hook-flashforward`: High-stakes visual hook pulled from later in the story window.
- `film-dialogue-clip`: Spoken source film line (`audio-video`, `speed: 1.0`).

## Trade-offs
- **Accepted:** Slightly more structured planning per script (~80-120 clauses for a Short).
- **Mitigation:** `recap query-shots` searches both `shots_catalog.tsv` and `broll_bank.tsv` by keyword, character, scale, and spoiler ceiling, and `shot-director` isolates all planning from the main conversation.
