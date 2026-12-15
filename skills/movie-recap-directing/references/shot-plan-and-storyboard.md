# Shot Plan Schema, Cropped Storyboards, and Compilation

`shot_plan.json` is the single source of truth between `shot-director` and timeline assembly.

## 1. `shot_plan.json` Contract

```json
{
  "schema_version": 1,
  "project": "project-01",
  "format": "shorts",
  "framing": "crop",
  "source_video": "media/source.mkv",
  "source_width": 1920,
  "source_height": 800,
  "canvas": { "width": 1080, "height": 1920, "fps": 30 },
  "hook_end_s": 15.0,
  "spoiler_ceiling_s": 2500.0,
  "policy": {
    "warn_clip_s": 3.5,
    "hard_max_clip_s": 6.5,
    "min_source_gap_s": 1.0,
    "max_contiguous_run_s": 6.5,
    "allow_film_dialogue": true
  },
  "clauses": [
    {
      "clause_id": "C001",
      "line_id": "S1_01",
      "text": "He stepped into the glowing ring.",
      "mode": "hook-flashforward",
      "timeline_start": 0.0,
      "timeline_end": 1.45,
      "shot_ref": "S0012",
      "source": "s1",
      "src_in": 1472.1,
      "src_out": 1473.55,
      "speed": 1.0,
      "crop_x": 735,
      "crop_y": 0,
      "crop_w": 450,
      "crop_h": 800,
      "on_screen": "Hero steps into glowing blue ring center-frame",
      "why": "Immediate hook spectacle",
      "allow_spoiler": true
    }
  ]
}
```

For `format: "long-form"`, set `"framing": "contain"`, `"canvas": {"width": 1920, "height": 1080, "fps": 30}`, and `"hook_end_s": 30.0` (optional per-clause `"transition"` and `"desaturate": true` for B&W graphic cuts are preserved into compiled batches).

### Key Timing Rules

- **Contiguous video coverage:** Set each clause's `timeline_start` and `timeline_end` so video clips tile contiguously across short narrator breath pauses (`0.1-0.2s`), preventing black flashes on `V1`.
- **Duration match:** `(src_out - src_in) / speed` must match `(timeline_end - timeline_start)` within 1 frame.
- **Blocked lines:** If a line lacks usable footage, set `"rewrite_needed": true`, `"src_in": null`, `"src_out": null`, and explain the gap in `"why"`. `validate-plan` exits `2` and `compile-plan` refuses to build until resolved.

## 2. Deterministic Pre-Gates (`recap validate-plan`)

Run before opening any storyboard image:

```bash
recap validate-plan shot_plan.json --format <shorts|long-form> --cuts cuts.csv --luma media/watch/luma.tsv --broll media/watch/broll_bank.tsv
```

- `CUT_STRADDLE`: `[src_in, src_out]` crosses a camera cut in `cuts.csv` (trim inside the shot, or set `allow_internal_cut: true` only for intentional fast-cut action).
- `TOO_DARK`: mean luma `< 25.0` or `>= 50%` dark keyframes in `luma.tsv`.
- `DUP`: overlapping `[src_in, src_out]` interval used twice.
- `SPOILER_LEAK`: `src_in` or B-roll `spoiler_after_s` exceeds `spoiler_ceiling_s` without `allow_spoiler: true`.
- `CROP_OUT_OF_BOUNDS` / `CROP_ASPECT_MISMATCH`: invalid crop box for the target canvas (`CROP_ASPECT_MISMATCH` applies only in `crop` mode).
- `CLIP_TOO_LONG` / `CONTIGUOUS_RUN_TOO_LONG` / `FILM_AUDIO_DISALLOWED`: format copyright-policy violations (`shorts` vs `long-form` thresholds).

## 3. Cropped `IN | MID | OUT` Storyboard Audit (`recap storyboard`)

```bash
recap storyboard shot_plan.json --out-dir media/directing/storyboard
```

Inspect `storyboard_01.jpg`, ... inside `shot-director`:

1. **Framing check:** Is the named character's face or action centered inside the cropped `IN | MID | OUT` tiles? If cut off, adjust `crop_x` (or `crop_y`).
2. **Action peak check:** Does the action actually happen between `IN` and `OUT`, or did it already end before `IN`? Shift `src_in`/`src_out` inside the shot's cut boundaries.
3. **Word-to-picture check:** Read the printed `Spoken:` text beside the 3 cropped frames. Does the visual clearly support those exact words?

## 4. Deterministic Compilation & Placement (`recap compile-plan`)

```bash
recap compile-plan shot_plan.json --out-dir media/directing/compiled --scope hook --video-asset-id <ASSET_ID>
recap compile-plan shot_plan.json --out-dir media/directing/compiled --scope remaining --video-asset-id <ASSET_ID>
recap compile-plan shot_plan.json --out-dir media/directing/compiled --scope full --video-asset-id <ASSET_ID>
```

- Place `chatcut_batch_hook.json` `batches[].adds` into ChatCut via `edit_item` first and pause for user approval of the hook (`15s` Shorts / `30s` Long-Form).
- After hook approval, place `chatcut_batch_remaining.json` `batches[].adds` into ChatCut.
- After every ChatCut pass (including manual user trims), run:
  ```bash
  recap chatcut-check <projectId> --format <shorts|long-form> --plan shot_plan.json --cuts cuts.csv --luma media/watch/luma.tsv
  ```
  Resolve all `DUP`, `STRADDLE`, `DARK`, `DRIFT`, `POLICY`, `RUN`, `AUDIO`, and `REWIND?` findings before export.
