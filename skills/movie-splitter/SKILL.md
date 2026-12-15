---
name: movie-splitter
description: Split a movie or long video into N parts (default 10) at dialogue-free pauses with time-shifted .srt subtitles for each part, running 100% locally via Python + FFmpeg with zero LLM quota. Use when the user wants to cut a movie into parts without cutting mid-dialogue.
---

# Movie Splitter (Zero-Quota)

Split any movie or long video into `N` parts (default `10`) at natural dialogue-free pauses, generating matching time-shifted `.srt` subtitles for every part.

## Zero-Quota Execution Rules

1. **Delegate everything to the CLI:** Run `recap split-movie <video> ...` in a single shell command (requires `recap` installed globally via `uv tool install --editable .`; set `OPENSUBTITLES_API_KEY` in environment if OpenSubtitles fallback is needed).
2. **Never read the video or full subtitles into context:** Do NOT extract frames, build contact sheets, inspect `.srt` files, or call any LLM/vision API to pick cut points. All gap detection, keyframe snapping, silence refinement, and subtitle slicing run deterministically in Python + FFmpeg.
3. **Verify cheaply:** Only read the concise stdout table or `<out_dir>/manifest.json` after the command finishes.
4. **Preview first if unsure:** Pass `--dry-run` to inspect planned cut timestamps and dialogue-free gap durations before writing video files.

## Quick Usage

Default (10 parts, fast stream copy, local/embedded subtitles first, OpenSubtitles fallback):

```bash
recap split-movie path/to/movie.mkv
```

Dry run (preview cuts without writing files):

```bash
recap split-movie path/to/movie.mkv --dry-run
```

## Subtitle Resolution Order

1. Explicit `--srt <file.srt>`
2. Sidecar `.srt` next to the movie (`<stem>.srt`, `<stem>.<lang>.srt`, `<stem>.eng.srt`)
3. Embedded text subtitle stream in the container (`subrip`, `ass`, `mov_text`, `webvtt`) extracted via `ffmpeg`
4. OpenSubtitles hash-matched fallback (requires `OPENSUBTITLES_API_KEY`; disable with `--no-opensubtitles`)

## Common Flags

| Flag | Purpose |
|---|---|
| `--parts N` | Number of output parts (default `10`) |
| `--out DIR` | Output directory (default `<video_stem>_parts/`) |
| `--srt PATH` | Explicit `.srt` file (skips auto-detection) |
| `--lang CODE` | Preferred subtitle language (default `en`) |
| `--window SEC` | Search window `+/-` seconds around each `1/N` boundary (default `60`) |
| `--min-gap SEC` | Preferred minimum dialogue-free pause duration (default `1.0`) |
| `--refine-silence` | Run FFmpeg `silencedetect` on the candidate gap window to pick the quietest moment |
| `--reencode` | Re-encode with Intel QSV hardware acceleration (or fallback) for frame-exact cuts |
| `--embed-subs` | Soft-mux each part's `.srt` into the output video |
| `--burn-subs` | Hardcode subtitles onto each part (implies `--reencode`) |
| `--title` / `--year` / `--imdb` | Optional hints if OpenSubtitles fallback is needed |
