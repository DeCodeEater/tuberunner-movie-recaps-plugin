# TubeRunner Movie Recaps Architecture

This document describes the architecture of the `tuberunner-movie-recaps` Antigravity plugin and `recap` CLI.

## Design Goals

1. **Zero shot-to-narration mismatch:** Every narration clause (`1.0-2.0s`) is paired with a specific, cut-bounded, luminance-checked, and storyboard-verified film clip before timeline placement.
2. **Creative directing without hallucinated timestamps:** Editors can use literal action, action chains, cross-scene lore montages, wry commentary reactions, hook flash-forwards, and spoken film clips without violating spoiler ceilings or reusing footage.
3. **Minimal LLM quota burn:** Raw 1080p video never enters the main conversation. Subagents (`footage-watcher` and `shot-director`) isolate contact sheets and storyboard images, while deterministic Python CLIs handle cut detection, luma measurement, validation, storyboard rendering, and timeline compilation.
4. **Hardware offload on Windows iGPU:** Media decoding and review proxy encoding default to Intel Quick Sync / Direct3D 11 (`-hwaccel d3d11va`, `h264_qsv`) with automatic software fallback.

## Component Map

```text
src/tuberunner_recaps/
|-- core/        # Media probing, D3D11VA/QSV helpers, frame grabs, SRT parsing
|-- splitter/    # Dialogue-free movie splitting with time-shifted subtitles
|-- ingest/      # OpenSubtitles lookup, shot sheet extraction, watch join + B-roll bank
|-- directing/   # Scene shot catalog, shot plan validation, cropped storyboards, compiler
|-- checks/      # ChatCut & timeline.json DUP, HOLD, REWIND, STRADDLE, DARK, DRIFT checks
|-- research/    # Movie Recaps title opener and structural archetype analyzer
`-- cli.py       # Unified `recap` CLI entrypoint
```

## End-to-End Pipeline

1. **Ingest (`footage-watcher` + `movie-recap-ingest`):**
   - `recap split-movie` or `recap shots` prepares manageable parts and shot contact sheets.
   - `footage-watcher` logs story beats and a global `## B-roll bank` per part.
   - `recap watch join --film <video>` builds `WATCH.md`, `cuts.csv`, `luma.tsv`, and `media/watch/broll_bank.tsv`.
2. **Directing (`shot-director` + `movie-recap-directing`):**
   - `recap index-scene` indexes per-shot rows (`shots_catalog.tsv`) only for the scene windows used by the approved script.
   - `shot-director` splits measured narration lines into `1-2s` clauses in `shot_plan.json` using Editorial Modes and `recap query-shots`.
   - `recap validate-plan` runs deterministic Python gates (cut straddles, darkness, duplicates, rewinds, spoiler ceiling, crop bounds, VO duration match).
   - `recap storyboard` renders cropped `IN | MID | OUT` JPEGs with printed spoken words for a single-pass vision audit.
3. **Compilation & Verification (`recap compile-plan` + `recap chatcut-check`):**
   - `recap compile-plan` outputs frame- and microsecond-exact ChatCut `edit_item` batches (`--scope hook | remaining | full`) and `timeline.json`.
   - `recap chatcut-check --plan shot_plan.json --cuts cuts.csv --luma media/watch/luma.tsv` verifies placed timelines for `DUP`, `HOLD`, `REWIND?`, `STRADDLE`, `DARK`, and VO `DRIFT`.

## Architecture Decision Records

- [ADR-001: Two-Tier Shot Index](adr-001-two-tier-shot-index.md)
- [ADR-002: Word-Synced Clauses and Editorial Modes](adr-002-word-synced-clauses-and-editorial-modes.md)
- [ADR-003: Deterministic Pre-Gates and Cropped Storyboard Verification](adr-003-deterministic-gates-and-cropped-storyboard.md)
- [ADR-004: Single-Source Shot Plan Compiler and Drift-Aware QC](adr-004-single-source-shot-plan-compiler.md)
- [ADR-005: Plugin Organization and Windows iGPU Offloading](adr-005-plugin-organization-and-igpu-offload.md)
- [ADR-006: Dual-Format Playbooks and Copyright Profiles](adr-006-dual-format-playbooks-and-copyright-profiles.md)
