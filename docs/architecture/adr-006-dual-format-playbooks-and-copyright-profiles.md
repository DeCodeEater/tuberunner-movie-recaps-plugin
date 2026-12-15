# ADR-006: Dual-Format Playbooks and Copyright Profiles

## Status
Accepted

## Context
Short-form (`1:1` / `9:16`) and long-form (`16:9`) movie recaps differ fundamentally in both editing style and Content ID copyright risk:
1. Shorts rely on pan-and-scan `crop` framing (`1080x1080` or `1080x1920`), a `15s` opening hook, wider continuous-motion holds (`<= 6.5s`), `1.0s` same-source trim gaps, and brief isolated film dialogue clips (`>>`).
2. Long-form (`1920x1080`) preserves native widescreen film framing (`contain` letterboxing rather than cropping off 26% of `2.39:1` frames), uses a `30s` opening hook, enforces stricter `16:9` Content ID limits (`2.0s` hold warning, `4.5s` hard single-clip cap, `>= 3.0s` same-scene source trim gap, `<= 4.5s` contiguous run), and mutes raw film audio by default (`allow_film_dialogue: false`).

Previously, `tuberunner-movie-recaps` shipped a single blank `movie-recaps-playbook` (`format: both`) and hardcoded vertical pan-and-scan cropping and `2.0s` / `1.0s` thresholds inside its directing and check modules.

## Decision
1. **Split Format Playbooks:** Replace `skills/movie-recaps-playbook` with two dedicated playbook skills:
   - `skills/movie-recaps-shorts` (populated with sanitized measured Shorts benchmarks and Shorts copyright profile).
   - `skills/movie-recaps-long-form` (clean long-form template with `16:9` sections and Content ID copyright-safety profile).
2. **Declarative `FormatProfile` (`src/tuberunner_recaps/core/profiles.py`):** Centralize `shorts` and `long-form` defaults (`default_canvas`, `framing: crop | contain`, `hook_end_s`, `warn_clip_s`, `hard_max_clip_s`, `min_source_gap_s`, `max_contiguous_run_s`, `allow_film_dialogue`, `max_dialogue_clip_s`), overridable via `shot_plan.json` `policy` or CLI `--format`.
3. **`contain` Widescreen Support & Hard Copyright Gates:** Update `shot_plan.py`, `catalog.py`, `storyboard.py`, `compiler.py`, `clip_checks.py`, and `chatcut_check.py` to support `contain` framing (zero crop-aspect distortion) and fail deterministically on `CLIP_TOO_LONG`, `CONTIGUOUS_RUN_TOO_LONG`, and `FILM_AUDIO_DISALLOWED` when a format profile or explicit policy flags are active.

## Trade-offs
- **Accepted:** Legacy `check-clips` / `chatcut-check` calls with no `--format` or `--plan` retain the original permissive `pass = not duplicates` contract so existing un-configured workflows are not broken.
- **Mitigation:** `rules/AGENTS.md`, `shot-director`, and `movie-recap-directing` require passing `--format <shorts|long-form>` on every directing and timeline QC command.
