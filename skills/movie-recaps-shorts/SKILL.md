---
name: movie-recaps-shorts
description: Niche playbook template for short-form (Shorts) movie-recaps channels. Stores measured competitor benchmarks, narrative structure, cropped visual editing rules, audio/BGM levels, and copyright-safety profiles.
---

# movie-recaps (shorts) Playbook

This playbook holds transferable craft and measured ranges for **short-form (`Shorts`) movie-recaps** channels.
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

## How Shorts Differs from Long-Form

- **Canvas & Framing:** `1:1` (`1080x1080`) or `9:16` (`1080x1920`) with `framing: "crop"` for pan-and-scan framing on widescreen source films.
- **Hook Checkpoint:** `15.0s` opening hook window (`hook_end_s: 15.0`), rather than `30.0s` for long-form.
- **Shorts Copyright Profile:** `3.5s` hold warning, `6.5s` hard single-clip cap, `>= 1.0s` same-scene trim gap, and brief isolated film dialogue clips allowed by default (`allow_film_dialogue: true`, `<= 5.0s` at `1.0x` speed).

## Rules

- Tag every claim as `[measured]`, `[observed]`, or `[inferred]`.
- Keep source-specific plot spoilers or channel-private details out of the playbook; put channel choices in `brand/brand.md`.
