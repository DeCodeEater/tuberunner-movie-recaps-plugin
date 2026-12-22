# TubeRunner Movie Recaps

A standalone **Antigravity niche extension plugin** and `recap` CLI for movie and TV recap channels, designed to work alongside **TubeRunner**.

## Prerequisites

- **Python 3.13+** and **[uv](https://docs.astral.sh/uv/)**
- **ffmpeg + ffprobe** on `PATH`

## Quickstart

Install **TubeRunner** (`tuberunner`) first if you want full channel workspace scaffolding, reference analysis, and YouTube Analytics (`tuberunner init --no-playbook`, `status`, `analyze`, `analytics`, `edit`).

### Install as an Antigravity Plugin + Global CLI

Clone the repository directly into your Antigravity plugins directory (or clone it elsewhere and create a symlink / Windows junction at that path):

- **macOS / Linux:** `~/.gemini/config/plugins/tuberunner-movie-recaps`
- **Windows:** `%USERPROFILE%\.gemini\config\plugins\tuberunner-movie-recaps`

Then install `recap` globally in editable mode so every channel workspace can invoke `recap` directly:

```bash
cd ~/.gemini/config/plugins/tuberunner-movie-recaps
uv sync
uv tool install --editable . --force
recap --help
```

Enable **tuberunner-movie-recaps** in Antigravity's **Plugins** panel (restart Antigravity if the newly added plugin directory is not listed yet).

## CLI Command Reference

| Command | Purpose |
|---|---|
| `recap split-movie <video>` | Split a movie into N dialogue-free parts (default 10) with time-shifted `.srt` subtitles |
| `recap subtitles search\|download` | Search and download `.srt` subtitles from OpenSubtitles |
| `recap shots <film> --start <s> --end <e> --out <prefix>` | Generate shot lists and labelled contact sheets for `footage-watcher` |
| `recap watch join <project> [--film <video>]` | Join `footage-watcher` part files into `WATCH.md`, `cuts.csv`, `luma.tsv`, and `broll_bank.tsv` |
| `recap index-scene <film> --ranges "<r1>,<r2>" --out-dir <dir> [--format shorts\|long-form]` | Index Tier-2 per-shot rows (`shots_catalog.tsv`) and sheets only for script-targeted scenes |
| `recap query-shots [--catalog ...] [--broll ...]` | Search Tier-2 scene shots and Tier-1 B-roll by keyword, character, category, scale, and spoiler ceiling |
| `recap validate-plan <shot_plan.json> [--format shorts\|long-form]` | Run zero-quota deterministic gates (`CUT_STRADDLE`, `TOO_DARK`, `DUP`, `SPOILER_LEAK`, `DURATION_MISMATCH`, `CROP_OUT_OF_BOUNDS`, `CLIP_TOO_LONG`, `CONTIGUOUS_RUN_TOO_LONG`, `FILM_AUDIO_DISALLOWED`) |
| `recap storyboard <shot_plan.json> --out-dir <dir>` | Render `IN \| MID \| OUT` storyboard JPEGs (cropped or letterboxed) paired with spoken narration clauses |
| `recap compile-plan <shot_plan.json> --out-dir <dir>` | Compile `shot_plan.json` into ChatCut `edit_item` batches (`hook` / `remaining` / `full`) and `timeline.json` |
| `recap chatcut-check <projectId> [--format shorts\|long-form]` | Check ChatCut timelines for `DUP`, `HOLD`, `REWIND?`, `STRADDLE`, `DARK`, `POLICY`, `RUN`, `AUDIO`, and VO `DRIFT` |
| `recap check-clips <timeline.json> [--format shorts\|long-form]` | Check a `timeline.json` for `DUP`, `HOLD`, `REWIND?`, `STRADDLE`, `DARK`, `POLICY`, `RUN`, `AUDIO`, and VO `DRIFT` |
| `recap analyze-titles <manifest.json\|titles.txt>` | Classify Movie Recaps title openers and structural archetypes |

## Plugin Layout

- `plugin.json` -- Antigravity plugin manifest
- `rules/AGENTS.md` -- Movie-recaps rules scoped to `niche: movie-recaps` workspaces
- `agents/footage-watcher.md` -- Parallel Tier-1 watcher producing `WATCH.md` and `broll_bank.tsv`
- `agents/shot-director.md` -- Isolated Tier-2 visual director producing verified `shot_plan.json` and compiled batches
- `skills/movie-splitter/` -- Zero-quota dialogue-free movie splitting workflow
- `skills/movie-recap-ingest/` -- Tier-1 OpenSubtitles, shot sheets, beat logs, and B-roll bank
- `skills/movie-recap-directing/` -- Tier-2 scene indexing, Editorial Modes, cropped storyboards, compilation, and QC
- `skills/movie-recaps-shorts/` -- Clean short-form Movie Recaps playbook template (`1:1` / `9:16` crop, Shorts pacing & copyright profile)
- `skills/movie-recaps-long-form/` -- Clean long-form Movie Recaps playbook template (`16:9` native-aspect `contain` framing & Content ID copyright profile)
- `src/tuberunner_recaps/` -- Domain subpackages (`core`, `splitter`, `ingest`, `directing`, `checks`, `research`) and `recap` CLI
- `docs/architecture/` -- System overview and Architecture Decision Records ([docs/architecture/README.md](docs/architecture/README.md))
