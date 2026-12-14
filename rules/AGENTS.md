# TubeRunner Movie Recaps Rules

**Scope:** Apply these rules **only** when the active workspace's `channel.yaml` has `niche: movie-recaps` or specifies a `movie-recaps*` playbook. Ignore this file for all other niches (such as documentaries, tech reviews, or talking-head channels).

## Film-Recap Workflow Extensions

These rules layer movie-recap requirements onto TubeRunner core's `script-reviewer` and `video-editor`:

- **Tier-1 watch before scripting or editing:** Use `footage-watcher` (`recap shots` and `recap watch join --film <video>`) to build `WATCH.md`, `cuts.csv`, `luma.tsv`, and `media/watch/broll_bank.tsv` before drafting scripts or picking shots. Never load raw feature-length video directly into main context.
- **Tier-2 directing and storyboard audit:** Delegate visual shot selection to `shot-director` (`recap index-scene` -> `shot_plan.json` with 1-2s word-synced clauses and Editorial Modes -> `recap validate-plan` -> `recap storyboard` cropped `IN/MID/OUT` review -> `recap compile-plan`), isolating contact-sheet and storyboard images from the main editing thread.
- **Approval checkpoints and ChatCut placement:** Pause before timeline placement only if a clause lacks honest visual support and needs a script rewrite; otherwise place the compiled 15s Hook batch (`--scope hook`) first for user approval, then the remaining batch (`--scope remaining`), importing third-party film assets with `skipTranscription: true`.
- **Script review grounding:** For movie-recap channels, `script-reviewer` must verify factual claims, character names, and visual coverage against `WATCH.md` and `.srt` subtitles (when present) in addition to `BRIEF.md`, `brand/brand.md`, and the active playbook.
- **No reused footage, cut straddles, or sync drift:** Never show the same source moment twice or play the later half of a shot before its earlier half. Run `recap chatcut-check <projectId> --plan shot_plan.json --cuts cuts.csv --luma media/watch/luma.tsv` (or `recap check-clips`) after every round of edits and resolve all `DUP`, `STRADDLE`, `DARK`, `DRIFT`, and `REWIND?` issues before export.
