# Editorial Modes and Film-Recap Cutting Craft

Format-specific pacing, transitions, captions, and audio mix live in the active `movie-recaps` playbook and `brand/brand.md`. This guide defines how `shot-director` pairs spoken narration with film footage so every cut feels intentional, dynamic, and visually accurate.

## Core Principles

1. **Split sentences into 1.0-2.0s visual clauses:** A 5-second narration sentence almost always contains 2-4 distinct visual ideas (subject, action, object, reaction). Never hold one static 5-second shot across multiple beats; cut on the exact spoken clause.
2. **Tile video contiguously:** Video clauses on `V1` tile edge-to-edge across short narrator breath pauses (`0.1-0.2s`) so the picture never flashes black between lines.
3. **Every clip earns its words:** Whether literal or associative, the viewer must immediately understand why this shot is on screen while those exact words are spoken.
4. **No same-shot rewinds:** Never play the later half of a single camera shot and then jump back to its earlier half. Trim the shot, use two forward pieces, or cut away to a different shot.
5. **Respect cause and effect:** Within an action beat, keep physical steps in causal order unless intentionally using `hook-flashforward`.
6. **Verify the framing:** In `crop` mode (Shorts `1:1` or `9:16`), confirm the named subject, prop, or reaction reads clearly inside the target crop. In `contain` mode (Long-Form `16:9`), keep native film aspect uncropped unless a clause explicitly sets `framing: "crop"`.

## The 6 Editorial Modes

Tag every clause in `shot_plan.json` with one of these modes:

| Mode | When to Use | Footage Source | Rules |
|---|---|---|---|
| `literal-action` | Narration names a specific character, prop, or physical action happening in the scene. | `shots_catalog.tsv` (same scene) | Subject and action peak must be visible inside `IN/MID/OUT` of the cropped frame. |
| `action-chain` | Fast physical sequence where 1 beat spans cause -> impact -> reaction. | `shots_catalog.tsv` (2-3 rapid shots, `0.6-1.4s` each) | Keep chronological order; cut just before or on the impact peak. |
| `lore-montage` | Backstory, world rules, scale, or multi-step exposition where one scene lacks enough coverage. | `broll_bank.tsv` + `shots_catalog.tsv` | Cross-scene B-roll allowed as long as `spoiler_after_s <= spoiler_ceiling_s`. |
| `commentary-reaction` | Narrator delivers wry commentary, irony, or judgment ("Clearly, he hadn't thought this through"). | `shots_catalog.tsv` or `broll_bank.tsv` (`category=reaction`) | Pair with an expressive face, aftermath beat, or ironic contrast shot. |
| `hook-flashforward` | Opening hook (`0-15s` Shorts, `0-30s` Long-Form) teasing the wildest spectacle or turning point before rewinding to setup. | `broll_bank.tsv` (`spectacle`) or climax shots | Mark `allow_spoiler: true` only when the hook intentionally flashes forward; never reuse the exact same `[src_in, src_out]` interval later in the cut (`DUP`). |
| `film-dialogue-clip` | Spoken movie line (`>> FILM CLIP`) playing original movie audio. | `.srt` word timestamps + `shots_catalog.tsv` | Must use `speed: 1.0` and compiles to `media: "audio-video"`. Allowed by default in `shorts`; disallowed in `long-form` unless `brand/brand.md` or clause sets `allow_film_dialogue: true`. |

## When No Honest Shot Exists

- If a literal line has no matching shot in `shots_catalog.tsv` or safe `broll_bank.tsv`, **do not** force an unrelated shot onto it.
- Set `rewrite_needed: true` on that clause, explain what footage actually exists nearby, and escalate to the user/scriptwriter for a micro-rewrite before compiling.
