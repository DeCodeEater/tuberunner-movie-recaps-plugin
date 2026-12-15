# Visual Editing and Pacing

## Corpus

- Competitors: `@Yandou-stories` (Saga Chapter archetype)
- Sample size: 33 videos measured (`metrics.json`), Top 10 inspected via contact sheets
- Date range: 2026 (`>= 100K` views)
- Last updated: 2026-12-14

## Measured Ranges

- **Canvas / Framing:** `100%` (`33/33`) use a **1:1 square** frame centered inside the 9:16 Shorts player; `87.9%` (`29/33`) are full-bleed center-cropped/reframed (`12.1%` use soft/blurred bars on wide shots).
- **Cut rhythm:** Median **29.7 cuts/min** (IQR `25.5–33.1`), median **62 cuts** per `133.8s` video.
- **Shot duration:** Median **1.68s** (mean `1.98s`), `p90 = 3.47s`, with only **6.5%** of shots exceeding **4.0s**.
- **Opening vs middle:** First 5s median **2.0 cuts** (`1.67s` avg shot; top openers hit `4 cuts`); 20%–80% middle averages **1.97s/shot**.
- **Max uncut clip:** Median **6.70s** (IQR `5.10–9.47s`).
- **Motion inside shots:** Only **10.4%** static (`89.6%` have shake/zoom/pan motion).
- **Color & sharpness:** Median luma std **46.7**, HSV saturation **79.5**, Laplacian variance **1871.8**.
- **Captions:** **100%** burned-in, positioned in the lower-middle of the 1:1 square at **`y = 57.4%–60.8%`** (`x = 25.3%–71.9%`), keeping clear of YouTube Shorts bottom title and right-side buttons.

## Patterns

- **Immediate visual shock at 0.0s:** Open on physical action, supernatural scale, or a visceral act—never a static talking-head scene.
- **Action + reaction intercutting:** Show the literal action described, punctuated by tight facial reaction close-ups.
- **1:1 full-bleed reframe without mirroring:** Crop in tight on subjects rather than using horizontal flips (background signs remain unmirrored).
- **Phrase-chunk captions:** Top 10 use 1–2 line all-caps white sans-serif with subtle drop shadow (`6–10` words), without word-by-word karaoke color highlights.

## Pitfalls

- Letting static or dialogue-only shots sit past **3.5–4.0s** without a cut, zoom, or reframe.
- Placing captions below `y = 65%` of a 1:1 frame (or bottom 25% of 9:16), where YouTube Shorts title/description overlays collide.
- Opening on a slow establishing shot or conversation with no visual hook in frames `0.0s-1.0s`.

## Copyright and Clip-Safety Profile (Shorts)

- **Framing & Canvas:** `1:1` square (`1080x1080`) or `9:16` vertical (`1080x1920`) pan-and-scan crop (`framing: "crop"`); no horizontal mirroring.
- **Hook Checkpoint:** `15.0s` (`hook_end_s: 15.0`).
- **Clip Duration & Trim Gaps:** Warn on clips `>= 3.5s` (`p90 = 3.47s`), hard-cap continuous-motion holds at `<= 6.5s` (unless explicitly approved), and require at least `1.0s` gap between near-contiguous clips from the same source.
- **Duplicate & Rewind Guard:** Zero overlapping `[src_in, src_out]` intervals (`DUP`), no internal camera cut straddles (`CUT_STRADDLE`), and no same-shot rewinds.
- **Film Audio:** Brief isolated spoken film dialogue clips (`>>` / `film-dialogue-clip`) are permitted at `1.0x` speed (`<= 5.0s` per clip) over a continuous BGM tension bed.
