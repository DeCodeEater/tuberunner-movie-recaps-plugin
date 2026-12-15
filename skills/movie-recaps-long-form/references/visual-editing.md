# Visual Editing and Pacing (Long-Form Movie Recaps)

## Corpus

- Competitors: not yet researched
- Sample size: 0
- Date range: n/a
- Last updated: n/a

## Measured Ranges

- Cut rhythm (cuts/min), median shot duration, and `< 3.0s` shot share: not yet measured.
- Transition mix (one-frame hard cuts vs micro cross-dissolves, fade-in/out, dip-to-black): not yet measured.
- Graphic violence censorship treatment (e.g., B&W desaturation cuts): not yet measured.
- End-card duration and watermark/name-tag placement: not yet measured.

## Patterns

- No patterns recorded yet.

## Pitfalls

- No pitfalls recorded yet.

## Copyright and Clip-Safety Profile (Long-Form)

Baseline `16:9` Content ID protection defaults (refine with competitor research; override per channel in `brand/brand.md`):

- **Framing & Canvas:** `16:9` (`1920x1080`) with `framing: "contain"` so source films keep their native aspect ratio (`2.39:1` / `1.85:1` / `16:9`) without pan-and-scan cropping or horizontal mirroring.
- **Hook Checkpoint:** `30.0s` (`hook_end_s: 30.0`).
- **Clip Duration & Trim Gaps:** Warn on clips `>= 2.0s`, hard-cap uninterrupted single clips at `<= 4.5s` (unless explicitly marked `allow_long_hold: true`), and require at least `3.0s` (`min_source_gap_s: 3.0`) between same-scene jump trims so contiguous source runs stay `<= 4.5s`.
- **Duplicate & Rewind Guard:** Zero overlapping `[src_in, src_out]` intervals (`DUP`), no internal camera cut straddles (`CUT_STRADDLE`), and no same-shot rewinds.
- **Film Audio:** Raw source film dialogue/score is muted by default (`allow_film_dialogue: false`) to minimize Content ID audio claims on `16:9` widescreen footage unless explicitly enabled in `brand/brand.md` or per clause.
