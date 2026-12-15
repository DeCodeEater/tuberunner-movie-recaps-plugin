# Audio and Background Music

## Corpus

- Competitors: `@Yandou-stories` (Saga Chapter archetype)
- Sample size: 33 audio tracks measured (`metrics.json`), Top 5 audited via 20s 64k MP3 clips (`Y04, Y08, Y10, Y11, Y12`)
- Date range: 2026 (`>= 100K` views)
- Last updated: 2026-12-14

## Measured Ranges

- **Integrated loudness:** Median **-8.5 LUFS** (IQR `-9.8` to `-7.9 LUFS`), true peak **+0.8 dBTP**.
- **Voice-to-background ratio:** Median **+5.6 dB** (IQR `5.0–6.8 dB`; voice median `-6.9 dBFS` vs background bed `-12.2 dBFS`).
- **Dead-silence drops (`>=0.35s`):** **0** across all 33 Saga videos.
- **Impact & transient density:** Median **12.3 sub-bass booms/min** (`<120 Hz` >10 dB spikes) and **28.9 transients/min**.

## Patterns

- **Continuous tension bed (no dead silence):** Saga Chapter edits keep a dark orchestral/synth tension bed running continuously under the narration rather than cutting to dead silence.
- **Dry, mid-forward narration:** Voiceover sits `+5` to `+7 dB` above the music bed with crisp intelligibility and tight limiting.
- **Punctuated SFX accents:** Sub-bass impacts, transition whooshes, and brief foley hits (anvil strikes, horns, rumbles) accent key physical actions.
- **Minimal raw movie audio:** Top 5 openings/mid-windows avoid competing movie dialogue; when original film dialogue clips (`>>`) are used elsewhere in Saga scripts (`20/35` per archetype study), they are brief isolated sound bites.

## Pitfalls

- Letting background music creep within `< 3 dB` of narration or mask consonants.
- Leaving raw movie dialogue running underneath the narrator.
- Mixing too quietly (`< -14 LUFS`) for mobile Shorts playback.
