---
name: movie-recaps-long-form
description: Niche playbook template for long-form (16:9) movie-recaps channels. Stores measured competitor benchmarks, narrative structure, 16:9 native-aspect visual editing rules, audio/BGM levels, and Content ID copyright-safety profiles.
---

# movie-recaps (long-form) Playbook

This playbook holds transferable craft and measured ranges for **long-form (`16:9`) movie-recaps** channels.
Populate each area below using TubeRunner's `channel-research` skill (and `recap analyze-titles <manifest.json|titles.txt>` for title opener and structural archetype breakdowns).

## Areas

- [Titles](references/titles.md)
- [Thumbnails](references/thumbnails.md)
- [Descriptions and Tags](references/description-tags.md)
- [Scripts and Narration](references/scripts.md)
- [Visual Editing and Pacing](references/visual-editing.md)
- [Audio and Background Music](references/audio-bgm.md)

## Status

| Area | Status | Corpus |
| --- | --- | --- |
| Titles | Not yet researched | — |
| Thumbnails | Not yet researched | — |
| Descriptions and Tags | Not yet researched | — |
| Scripts | Not yet researched | — |
| Visual Editing | Not yet researched | — |
| Audio and BGM | Not yet researched | — |

## How Long-Form Differs from Shorts

- **Canvas & Framing:** `16:9` (`1920x1080`) with `framing: "contain"` to preserve the source film's native aspect ratio (`2.39:1` / `1.85:1` / `16:9`) without pan-and-scan cropping.
- **Hook Checkpoint:** `30.0s` opening hook window (`hook_end_s: 30.0`), rather than `15.0s` for Shorts.
- **Stricter 16:9 Copyright Profile:** Shorter single-clip ceiling (`4.5s` hard cap, `2.0s` hold warning), wider same-scene trim gap (`>= 3.0s` between near-contiguous source picks), and raw film audio muted by default (`allow_film_dialogue: false`) to reduce Content ID matches on full-frame widescreen footage.

## Rules

- Tag every claim as `[measured]`, `[observed]`, or `[inferred]`.
- Keep source-specific plot spoilers or channel-private details out of the playbook; put channel choices in `brand/brand.md`.
