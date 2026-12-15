# ADR-004: Single-Source Shot Plan Compiler and Drift-Aware QC

## Status
Accepted

## Context
Having an LLM manually convert seconds into 30fps frames and microseconds for 100+ ChatCut `edit_item` calls wastes output tokens and introduces off-by-one math errors, crop-offset mistakes, and VO-to-picture drift when clips are trimmed or reordered.

## Decision
Make `shot_plan.json` the single source of truth and compile it deterministically with `recap compile-plan`:
- Compiles `--scope hook` (first `hook_end_s`, default `15.0s`), `--scope remaining`, and `--scope full` into chunked ChatCut `edit_item` `adds` JSON payloads (computing `startFrame`, `durationFrames`, `sourceIn` microseconds, `media: "video" | "audio-video"`, and canvas pan/scale `width`/`height`/`left`/`top` from `crop_x`/`crop_y`/`crop_w`/`crop_h`) AND Schema v3 `timeline.json`.
- Upgrade `recap chatcut-check` and `recap check-clips` with optional `--plan`, `--cuts`, and `--luma` flags to detect `DRIFT` (timeline/source drift against `shot_plan.json`), `STRADDLE`, and `DARK` clips after interactive edits.

## Trade-offs
- **Accepted:** Interactive edits in ChatCut that intentionally move or trim clips require updating `shot_plan.json` or passing `--report-only` when auditing intentional deviations.
- **Mitigation:** `--max-drift-s` (default `0.12s`) tolerates frame-rounding differences while catching real ripple drift.
