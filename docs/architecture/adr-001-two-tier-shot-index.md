# ADR-001: Two-Tier Shot Index

## Status
Accepted

## Context
A feature film contains 1,500 to 2,500 individual camera shots. Logging every shot across the entire movie upfront during `footage-watcher` would burn massive vision quota on scenes that are never used in a 2-minute Short or 8-minute recap. Conversely, logging only 30-60s story beats in `WATCH.md` leaves the editor guessing timestamps for 1.0-1.9s clips, causing shot mismatches and mid-clip camera-cut straddles.

## Decision
Adopt a **Two-Tier Shot Index**:
1. **Tier 1 (Full Film, Low Quota):** During the initial watch pass, `footage-watcher` writes `WATCH.md` story beats plus a `## B-roll bank` table capturing reusable cross-scene motifs (world-building, spectacles, key objects, atmosphere, and strong character reactions) with `spoiler_after_s` act tags. `recap watch join` merges these into `media/watch/broll_bank.tsv`.
2. **Tier 2 (Targeted Scenes, High Precision):** After the script is approved, `recap index-scene` extracts `shots_catalog.tsv` and labelled scene contact sheets exclusively for the film windows referenced by the script.

## Trade-offs
- **Accepted:** Requires a quick second indexing step (`recap index-scene`) before directing a specific script.
- **Mitigation:** `recap index-scene` reuses `cuts.csv` and `luma.tsv` from Tier 1 so scene indexing completes in seconds and preserves manual annotations on `--refresh`.
