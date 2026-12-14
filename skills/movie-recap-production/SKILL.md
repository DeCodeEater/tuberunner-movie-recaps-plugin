---
name: movie-recap-production
description: Movie Recaps production toolbox for TubeRunner. Covers ChatCut and timeline.json duplicate/hold/rewind clip checks (chatcut-check, check-clips), film shot-sheet generation (shots), beat-log joining (watch join), OpenSubtitles lookup (subtitles), and Movie Recaps title archetype analysis (analyze-titles). Use when producing or auditing a movie/TV recap video.
---

# Movie Recap Production Toolbox

> Editing scripts adapted from the `video-recap` skill by PiteChen (Zen Story AI), MIT-licensed: see [LICENSE](LICENSE).

## CLI Tools

All tools run via `uv run recap ...` (requires `ffmpeg` / `ffprobe` on `PATH`):

| Command | Purpose |
|---|---|
| `recap chatcut-check <projectId>` | **Duplicate & cut check on ChatCut timelines.** Fails on `DUP` (reused footage), reports shot spread, `HOLD` runs, `REWIND?` warnings, and transitions. |
| `recap check-clips <timeline.json>` | Duplicate, hold, and rewind checks on a `timeline.json` before rendering. |
| `recap shots <film> --start <s> --end <e> --out <prefix>` | Generate shot lists and labelled contact sheets for `footage-watcher`. |
| `recap watch join <project-dir> [--film <video>]` | Join `footage-watcher` part files into `WATCH.md` and `cuts.csv`. |
| `recap subtitles search\|download ...` | Search and download `.srt` subtitles from OpenSubtitles. |
| `recap analyze-titles <manifest.json\|titles.txt>` | Classify Movie Recaps title openers and structural archetypes. |

## References

- [Editorial Craft](references/editorial-craft.md): film-recap cutting craft, beat alignment, and rewind avoidance.
- [Shot Picks](references/shot-picks.md): how clips are matched to narration lines, and the `media/shot_picks.tsv` format.

## Working Safely in ChatCut

1. Read the current ChatCut timeline before making changes and diff against your last placement so manual user edits are never overwritten.
2. Import third-party source footage with `skipTranscription: true`.
3. After removing or trimming a clip, verify later clips remain aligned with their narration lines.
4. Run `uv run recap chatcut-check <projectId>` after every round of edits, including manual user passes.
