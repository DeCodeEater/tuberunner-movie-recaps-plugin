# TubeRunner Movie Recaps Rules

**Scope:** Apply these rules **only** when the active workspace's `channel.yaml` has `niche: movie-recaps` or specifies a `movie-recaps*` playbook. Ignore this file for all other niches (such as documentaries, tech reviews, or talking-head channels).

## Film-Recap Workflow Extensions

These rules layer movie-recap requirements onto TubeRunner core's `script-reviewer` and `video-editor`:

- **Watch before scripting or editing:** Use `footage-watcher` (`uv run recap shots` and `uv run recap watch join`) to build `WATCH.md` and `cuts.csv` before drafting scripts or picking shots. Never load raw feature-length video directly into main context.
- **No reused footage inside a cut:** Never show the same source moment twice or play the later half of a shot before its earlier half. Run `uv run recap chatcut-check` (or `uv run recap check-clips` for `timeline.json`) and resolve all `DUP` errors and `REWIND?` warnings before export.
- **Script review grounding:** For movie-recap channels, `script-reviewer` must verify factual claims, character names, and visual coverage against `WATCH.md` and `.srt` subtitles (when present) in addition to `BRIEF.md`, `brand/brand.md`, and the active playbook.
- **Video editing grounding:** For movie-recap channels, `video-editor` ranks candidate film clips in `media/shot_picks.tsv` from `WATCH.md` and places only clips listed there (spec: `movie-recap-production` skill, `references/shot-picks.md`), imports third-party source footage with `skipTranscription: true` in ChatCut, and runs `uv run recap chatcut-check` (or `uv run recap check-clips`) after every round of edits.
