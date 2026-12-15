---
name: movie-recap-ingest
description: Tier-1 source film ingestion for Movie Recaps. Covers OpenSubtitles lookup (subtitles), hardware-accelerated shot-sheet generation (shots), and joining parallel footage-watcher part logs into WATCH.md, cuts.csv, luma.tsv, and broll_bank.tsv (watch join). Use before scripting or shot directing.
---

# Movie Recap Ingest (Tier-1 Watch)

> Shot-sheet and beat-log tooling adapted from the `video-recap` skill by PiteChen (Zen Story AI), MIT-licensed: see [LICENSE](LICENSE).

## CLI Tools

All tools run from any workspace via `recap ...` (requires `ffmpeg` / `ffprobe` on `PATH`):

| Command | Purpose |
|---|---|
| `recap subtitles search\|download ...` | Search and download `.srt` subtitles from OpenSubtitles (`--video` hash match preferred). |
| `recap shots <film> --start <s> --end <e> --out <prefix>` | Generate shot lists (`_shots.tsv`), labelled contact sheets (`_shots_NN.jpg`), and optional `--recheck` dark-cut candidates. |
| `recap watch join <project-dir> [--film <video>]` | Join `media/watch/part_NN.md` beat logs and `## B-roll bank` tables into `WATCH.md`, `cuts.csv`, `luma.tsv`, `broll_bank.tsv`, and `review.md`. |

## References

- [B-Roll Bank Spec](references/broll-bank.md): how to log reusable cross-scene motifs, environments, objects, and character reactions with `spoiler_after_s` ceilings during Tier-1 watch.

## Tier-1 Rules

1. **Never load raw 1080p source video into main context.** Use `recap shots` contact sheets and, only when audio/motion is unclear, a short 480p-540p review proxy.
2. **Capture both story beats and reusable B-roll in one pass.** While reading `part_NN_shots_*.jpg`, log story beats under `## Beats` and standout reusable shots under `## B-roll bank` so `shot-director` never has to re-watch the entire film for montages or reaction cutaways.
3. **Measure luma once:** Pass `--film <source_video>` on the first `recap watch join` run to generate `media/watch/luma.tsv` (reused automatically on later runs).
