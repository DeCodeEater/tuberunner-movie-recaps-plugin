# Visual Editing and Pacing (Short-Form Movie Recaps)

## Corpus

- Competitors: not yet researched
- Sample size: 0
- Date range: n/a
- Last updated: n/a

## Measured Ranges

- Cut rhythm (cuts/min), median shot duration, and shot-motion share: not yet measured.
- Aspect/crop layout (`1:1` vs `9:16`), caption placement, and transition mix: not yet measured.
- Graphic violence censorship treatment: not yet measured.

## Patterns

- No patterns recorded yet.

## Pitfalls

- No pitfalls recorded yet.

## Copyright and Clip-Safety Profile (Shorts)

Baseline Shorts Content ID protection defaults (refine with competitor research; override per channel in `brand/brand.md`):

- **Framing & Canvas:** `1:1` (`1080x1080`) or `9:16` (`1080x1920`) with `framing: "crop"` for pan-and-scan framing on widescreen source films.
- **Hook Checkpoint:** `15.0s` (`hook_end_s: 15.0`).
- **Clip Duration & Trim Gaps:** Warn on clips `>= 3.5s`, hard-cap uninterrupted single clips at `<= 6.5s` (unless explicitly marked `allow_long_hold: true`), and require at least `1.0s` (`min_source_gap_s: 1.0`) between same-scene jump trims so contiguous source runs stay `<= 6.5s`.
- **Duplicate & Rewind Guard:** Zero overlapping `[src_in, src_out]` intervals (`DUP`), no internal camera cut straddles (`CUT_STRADDLE`), and no same-shot rewinds.
- **Film Audio:** Brief isolated film dialogue clips (`>> FILM CLIP`) are allowed by default (`allow_film_dialogue: true`, `<= 5.0s` at `1.0x` speed) unless restricted in `brand/brand.md`.
