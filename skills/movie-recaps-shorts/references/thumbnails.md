# Thumbnails

## Corpus

- Competitors: `@Yandou-stories` (69 thumbnails). `@Radha80s` not yet researched
- Sample size: 69 thumbnails at 1280×720. Filter: 2026 uploads with ≥ 100,000 views (the same Yandou set as `scripts.md` and `titles.md`)
- Date range: 2026-04-21 → 2026-12-12
- Tool: contact sheets plus a PIL pass over pixels (side-panel brightness, luma and R–B warmth of the center panel), joined with views and first lines from `transcript-100k-plus.txt`
- Last updated: 2026-12-14

Survivor bias: every thumbnail cleared 100K views. Groups have n = 5–15, so medians are directional.

## Measured Ranges

- **Thumbnail type** `[observed]`: 69/69 are a **single frame from the Short itself**. None has headline text, arrows, circles, borders, logos or a composited cutout.
- **16:9 frame** `[measured]`: the 9:16 frame sits centered (~400px of 1280). The sides are either a **zoomed, darkened copy of the same frame** (52/69) or **black bars** (17/69).
  - Zoomed fill: median **600K** views. Black bars: median **306K**. Only **1/15** of the top 15 uses black bars.
  - It is unclear whether the fill comes from the creator's upload or from YouTube's processing.
- **Side fill** `[observed]`: the frame is scaled ~3×, darkened to ~35–40%, with no blur. The burned-in caption is enlarged with it and shows as large ghost text on both sides.
- **Brightness** `[measured]`: mean center-panel luma **97/255** (range 46–204). The look is dark overall.
- **Color** `[measured]`: **48/69 warm-dominant** (amber, bronze, gold), 15/69 cool (teal, cyan), 6 neutral.
- **Caption** `[observed]`: the video's burned-in subtitle, at **y ≈ 58–62%** of the frame (matches `visual-editing.md`).
  - White, bold geometric sans in uppercase, often slightly italic, ~3% of the frame height, with a soft dark shadow. One or two lines.
  - The frame often catches the line mid-reveal: some words white, the rest faint or not shown yet.
- **Caption as headline** `[measured]`: only 1/69 shows the title as the caption.

## Patterns

### 1. Thumbnail subject by title promise `[measured]` medians, `[observed]` subject rules

Groups are formed from the title's promise. The matching formula in `titles.md` is noted where one fits.

| Title promise | ≈ Formula | n | Median | Best | Put in the frame |
| --- | --- | ---: | ---: | ---: | --- |
| **Mythic premise** (a god, dragon or alien thing is coming or acting) | Scale / Superlative, Literal Logline | 12 | **1.42M** | 2.9M | **The entity itself**, as spectacle: face or eye level, glowing eyes, gold or cosmic grade |
| **Taboo object** | Rule / Prohibition | 5 | 833K | **7.5M** | The **forbidden object glowing**, or the **shocked face** of the person about to break the rule. Warmest and brightest group (luma 105) |
| **Transformation** (nobody → power, god → nobody) | Two-Beat Turn, Cryptic Teaser | 9 | 772K | 2.8M | **The face before the change.** Hide the transformed form. Warmest grade (R–B +52) |
| **Wrong target** | Wrong-Target | 5 | 574K | 4.9M | The "wrong one" at **full power**: monster, burning skull, a robot army |
| **Two-beat contrast** | Two-Beat Turn | 12 | 454K | **13.5M** | The protagonist in a **quiet, tense still** (a stare or brooding look); the title carries the punch |
| **Comedic premise** | Two-Beat Turn | 6 | 310K | 4.7M | An odd face or a CGI creature mid-reaction, in daylight. Brightest group (luma 114) |
| **Versus** | Versus | 15 | 184K | 5.5M | See §2. Results split into big hits and weak ones |
| **Mystery / reaction** ("what's in…", "everyone knew…") | Cryptic Teaser, Bare Question | 5 | **133K** | 1.2M | A plain reaction face. All 5 have black bars and the darkest grade (81). **Weakest group** |

### 2. Versus thumbnails `[observed]`

- **The 4 hits (3.9M-5.5M)** are **extreme close-ups with texture**: a battle helmet around the eyes, a tyrant on a spiked throne, a face half-covered by a gold mask. The overpowering side is shown as something to be in awe of.
- The **11 weaker ones (108K-935K)** show a plain actor face mid-reaction.
- This matches `titles.md`: Versus works when the opponent is something to look at.

### 3. Show it or hide it `[inferred]`

- **Transformation** titles promise a change, so the thumbnail **withholds** it. The human face creates the curiosity gap.
- **Wrong-target** and **mythic** titles promise power, so the thumbnail **delivers** it in full.
- Choose the frame based on which of the two the title is doing.

### 4. Pairing with the opening line `[observed]`

- **Mythic and Transformation:** the first second is usually an **in-character line or a taunt** spoken over the thumbnail subject.
- **Rule / Prohibition:** usually opens on visuals (4/5 have no captioned line at the start), so the title's warning does the talking.
- **Wrong-target:** opens with the threat already in motion.

### 5. Production recipe `[inferred]`

1. Pick the frame with **one face or creature, eyes in the upper third**, matched to the title promise (§1).
2. Grade with high clarity and crushed blacks. Push **amber** for fantasy, gods and transformation, or **teal** for sci-fi, robots and aliens.
3. Leave the burned-in caption visible at ~60% height. It is the only text and signals "story Short".
4. For the 16:9 version, center the 9:16 frame and fill the sides with the **same frame at ~3× scale and 35–40% brightness**.

## Pitfalls

- **Black bars** on the 16:9 version: median 306K vs 600K, and only 1 in the top 15. `[measured]`
- **Plain reaction faces with no visible "thing"** (no creature, armor, glow or object): the Mystery group sits at 133K, and so do most weaker Versus thumbnails. `[measured]`
- **Showing the transformed form** on a transformation title spends the curiosity gap. `[inferred]`
- **Adding headline text or YouTube clickbait graphics.** Nothing in the corpus uses them, and the burned-in caption already reads as text. `[observed]`
- Don't reuse competitor frames or characters. The patterns transfer; the specific images don't. `[inferred]`

## Gaps (not yet researched)

- `@Radha80s` thumbnails.
- Thumbnails under 100K views, to test whether the subject rules separate winners from losers.
- Whether the side fill comes from the creator's upload or from YouTube.
