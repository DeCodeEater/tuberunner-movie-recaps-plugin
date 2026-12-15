# ADR-003: Deterministic Pre-Gates and Cropped Storyboard Verification

## Status
Accepted

## Context
Even when a timestamp looks plausible in text, three defects routinely slip into edits: (1) the clip straddles an internal camera cut, (2) the clip is near-black or poorly framed once cropped to `1:1` or `9:16`, or (3) the visual action peak happens slightly before or after the selected `[src_in, src_out]` window. Checking 100 clips by rendering full video proxies wastes both compute and vision-model quota.

## Decision
Split verification into two stages before any timeline placement:
1. **Zero-Quota Deterministic Gates (`recap validate-plan`):** Rejects `CUT_STRADDLE` against `cuts.csv`, `TOO_DARK` against `luma.tsv`, `DUP` overlaps, `SPOILER_LEAK` against `spoiler_ceiling_s`, crop aspect/bounds errors, and VO duration mismatches in pure Python.
2. **Cropped `IN | MID | OUT` Storyboard JPEGs (`recap storyboard`):** Extracts target-aspect-cropped `IN`, `MID`, and `OUT` frames for each clause and composites them into compact JPEGs with the exact spoken narration words and expected visual printed beside each row. `shot-director` audits these sheets in a single vision pass.

## Trade-offs
- **Accepted:** Static `IN/MID/OUT` frames do not test spoken lip-sync audio trim on `film-dialogue-clip` rows.
- **Mitigation:** `film-dialogue-clip` rows are timed from `.srt` word timestamps and verified in the single lightweight 480p-540p final export watch.
