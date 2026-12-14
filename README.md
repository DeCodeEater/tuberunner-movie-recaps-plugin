# TubeRunner Movie Recaps

A standalone **Antigravity niche extension plugin** and `recap` CLI for movie and TV recap channels, designed to work alongside **TubeRunner**.

## Prerequisites

- **Python 3.13+** and **[uv](https://docs.astral.sh/uv/)**
- **ffmpeg + ffprobe** on `PATH`

## Quickstart

```bash
uv sync
uv run recap --help
```

## CLI Command Reference

| Command | Purpose |
|---|---|
| `recap split-movie <video>` | Split a movie into N dialogue-free parts (default 10) with time-shifted `.srt` subtitles |
| `recap subtitles search\|download` | Search and download `.srt` subtitles from OpenSubtitles |
| `recap shots <film> --start <s> --end <e> --out <prefix>` | Generate shot lists and labelled contact sheets for `footage-watcher` |
| `recap watch join <project>` | Join `footage-watcher` part beat logs into `WATCH.md` and `cuts.csv` |
| `recap chatcut-check <projectId>` | Check ChatCut timelines for `DUP` (reused footage), `HOLD` runs, and `REWIND?` warnings |
| `recap check-clips <timeline.json>` | Check a `timeline.json` for `DUP`, `HOLD` runs, and `REWIND?` warnings |
| `recap analyze-titles <manifest.json\|titles.txt>` | Classify Movie Recaps title openers and structural archetypes |

## Plugin Layout

- `plugin.json` -- Antigravity plugin manifest
- `rules/AGENTS.md` -- Movie-recaps rules scoped to `niche: movie-recaps` workspaces
- `agents/footage-watcher.md` -- Parallel source-film watcher producing `WATCH.md`
- `skills/movie-splitter/` -- Zero-quota dialogue-free movie splitting workflow
- `skills/movie-recap-production/` -- Film-recap cutting craft, clip checks, and subtitle lookup
- `skills/movie-recaps-playbook/` -- Blank 6-area Movie Recaps playbook template
- `src/tuberunner_recaps/` -- Installable Python package and `recap` CLI
