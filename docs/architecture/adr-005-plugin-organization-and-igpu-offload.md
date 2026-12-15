# ADR-005: Plugin Organization and Windows iGPU Offloading

## Status
Accepted

## Context
Previously, `movie-recap-production` bundled ingestion, directing, and timeline QC into one skill, `footage-watcher` was the only subagent, `recap` could only run via `uv run` inside the plugin repo, and FFmpeg frame/cut/luma commands decoded 1080p 10-bit HEVC on a 2-core CPU (`i5-7200U`).

## Decision
1. **Agents & Skills:** Separate into 2 subagents (`footage-watcher`, `shot-director`) and 4 focused skills (`movie-splitter`, `movie-recap-ingest`, `movie-recap-directing`, `movie-recaps-playbook`), isolating all contact-sheet and storyboard images inside subagent contexts.
2. **Package Layout:** Organize `src/tuberunner_recaps/` into domain subpackages (`core`, `splitter`, `ingest`, `directing`, `checks`, `research`) with thin top-level shims for backwards compatibility.
3. **Global CLI & Live Plugin Link:** Install `recap` globally as an editable `uv tool` and link `~/.gemini/config/plugins/tuberunner-movie-recaps` via a Windows Directory Junction to the repository.
4. **iGPU Offload:** Centralize FFmpeg decoding in `core.media.run_ffmpeg_decode` (`-hwaccel d3d11va` on Windows with automatic software fallback) and review proxies in `transcode_review_proxy` (`h264_qsv` -> `h264_mf` -> `libx264`).

## Trade-offs
- **Accepted:** Editable tool install and Windows Junction link the live Antigravity environment directly to the checked-out branch.
- **Mitigation:** Feature work stays on dedicated branches with passing `pytest` gates before pushing.
