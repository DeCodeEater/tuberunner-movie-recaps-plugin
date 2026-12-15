---
name: movie-recap-directing
description: Creative shot directing, verification, and deterministic timeline compilation for Movie Recaps. Covers Tier-2 scene indexing (index-scene, query-shots), word-synced clause planning with Editorial Modes, deterministic pre-gates (validate-plan), cropped IN/MID/OUT storyboard rendering (storyboard), ChatCut/timeline.json compilation (compile-plan), and drift-aware timeline checks (chatcut-check, check-clips).
---

# Movie Recap Directing (Tier-2 Shot Selection & QC)

> Clip-check scripts adapted from the `video-recap` skill by PiteChen (Zen Story AI), MIT-licensed: see [LICENSE](LICENSE).

## CLI Tools

All tools run from any workspace via `recap ...` (requires `ffmpeg` / `ffprobe` on `PATH`):

| Command | Purpose |
|---|---|
| `recap index-scene <film> --ranges "<r1>,<r2>" --out-dir media/directing [--format shorts\|long-form]` | Index individual shots (`shots_catalog.tsv` + `scene_shots_NN.jpg`) only for script-targeted scenes. |
| `recap query-shots [--catalog ...] [--broll ...]` | Search Tier-2 scene shots and Tier-1 B-roll by keyword, character, category, scale, duration, and spoiler ceiling. |
| `recap validate-plan <shot_plan.json> [--format shorts\|long-form] [--cuts cuts.csv] [--luma luma.tsv] [--broll broll_bank.tsv]` | Zero-quota gates: `CUT_STRADDLE`, `TOO_DARK`, `DUP`, `SPOILER_LEAK`, `DURATION_MISMATCH`, `CROP_OUT_OF_BOUNDS`, `CLIP_TOO_LONG`, `CONTIGUOUS_RUN_TOO_LONG`, `FILM_AUDIO_DISALLOWED`, and `REWRITE_BLOCKER`. |
| `recap storyboard <shot_plan.json> --out-dir media/directing/storyboard` | Render `IN \| MID \| OUT` JPEGs (cropped for `crop`, letterboxed for `contain`) with printed spoken words for one-shot vision review. |
| `recap compile-plan <shot_plan.json> --out-dir media/directing/compiled --scope hook\|remaining\|full` | Deterministically compile ChatCut `edit_item` batch JSON and Schema v3 `timeline.json`. |
| `recap chatcut-check <projectId> [--format shorts\|long-form] [--plan shot_plan.json] [--cuts cuts.csv] [--luma luma.tsv]` | Check ChatCut timelines for `DUP`, `HOLD`, `REWIND?`, `STRADDLE`, `DARK`, `DRIFT`, `POLICY`, `RUN`, and `AUDIO`. |
| `recap check-clips <timeline.json> [--format shorts\|long-form] [--plan shot_plan.json] [--cuts cuts.csv] [--luma luma.tsv]` | Run the same checks on `timeline.json`. |

## References

- [Editorial Modes](references/editorial-modes.md): how to split narration into `1.0-2.0s` word-synced clauses and pick shots creatively across 6 Editorial Modes.
- [Shot Plan and Storyboard](references/shot-plan-and-storyboard.md): `shot_plan.json` schema, cropped `IN/MID/OUT` storyboard audit, ChatCut batch placement, and rewrite blockers.

## Working Safely in ChatCut

1. Delegate shot selection and storyboard inspection to `shot-director` so contact sheets never bloat the main thread.
2. Pause before timeline placement **only** if `validate-plan` reports a `rewrite_needed` blocker or a meaning-changing stand-in needs user input.
3. Import third-party source footage with `skipTranscription: true`.
4. Place the compiled `--scope hook` batch first for user approval (`15s` for Shorts, `30s` for long-form), then `--scope remaining`.
5. Run `recap chatcut-check <projectId> --format <shorts|long-form> --plan shot_plan.json --cuts cuts.csv --luma media/watch/luma.tsv` after every round of edits.
