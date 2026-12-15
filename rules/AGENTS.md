# TubeRunner Movie Recaps Rules

**Scope:** Apply these rules **only** when the active workspace's `channel.yaml` has `niche: movie-recaps` or specifies a `movie-recaps*` playbook. Ignore this file for all other niches (such as documentaries, tech reviews, or talking-head channels).

## Step 0: Format & Playbook Resolution

Before scripting, reviewing, or directing a movie-recap project:

1. **Resolve the video format (`shorts` or `long-form`):** Read `Format:` from the project's `BRIEF.md` first, falling back to `channel.yaml` `format`. If `channel.yaml` is `format: both` and `BRIEF.md` does not specify a format, ask the user before proceeding.
2. **Load the matching format playbook:**
   - `shorts` -> `movie-recaps-shorts` (`1:1` or `9:16` pan-and-scan crop, `15.0s` hook window, `1.0s` min same-source gap, `<= 6.5s` max continuous hold, brief `>>` film dialogue allowed).
   - `long-form` -> `movie-recaps-long-form` (`16:9` `contain` native-aspect framing, `30.0s` hook window, `2.0s` hold warning / `4.5s` hard single-clip cap, `>= 3.0s` same-scene trim gap, raw film audio muted by default).
3. **Apply `brand/brand.md` overrides on top** (and encode any intentional channel overrides in `shot_plan.json`'s `policy` block).

## Film-Recap Workflow Extensions

These rules layer movie-recap requirements onto TubeRunner core's `script-reviewer` and `video-editor`:

- **Tier-1 watch before scripting or editing:** Use `footage-watcher` (`recap shots` and `recap watch join --film <video>`) to build `WATCH.md`, `cuts.csv`, `luma.tsv`, and `media/watch/broll_bank.tsv` before drafting scripts or picking shots. Never load raw feature-length video directly into main context.
- **Tier-2 directing and storyboard audit:** Delegate visual shot selection to `shot-director` (`recap index-scene --format <shorts|long-form>` -> `shot_plan.json` with 1-2s word-synced clauses and Editorial Modes -> `recap validate-plan --format <shorts|long-form>` -> `recap storyboard` `IN/MID/OUT` review -> `recap compile-plan`), isolating contact-sheet and storyboard images from the main editing thread.
- **Approval checkpoints and ChatCut placement:** Pause before timeline placement only if a clause lacks honest visual support and needs a script rewrite; otherwise place the compiled Hook batch (`--scope hook`, `15s` for Shorts or `30s` for long-form) first for user approval, then the remaining batch (`--scope remaining`), importing third-party film assets with `skipTranscription: true`.
- **Script review grounding:** For movie-recap channels, `script-reviewer` must resolve the project's format (`movie-recaps-shorts` vs `movie-recaps-long-form`) and verify factual claims, character names, and visual coverage against `WATCH.md` and `.srt` subtitles (when present) in addition to `BRIEF.md`, `brand/brand.md`, and the active playbook.
- **No reused footage, cut straddles, sync drift, or copyright-profile breaks:** Never show the same source moment twice or play the later half of a shot before its earlier half. Run `recap chatcut-check <projectId> --format <shorts|long-form> --plan shot_plan.json --cuts cuts.csv --luma media/watch/luma.tsv` (or `recap check-clips --format <shorts|long-form>`) after every round of edits and resolve all `DUP`, `STRADDLE`, `DARK`, `DRIFT`, `POLICY`, `RUN`, `AUDIO`, and `REWIND?` issues before export.
