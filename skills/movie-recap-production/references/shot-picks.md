# Shot Picks (`media/shot_picks.tsv`)

How film clips are chosen for narration lines. Shots picked by where they sit in the film, not by what they show, give a cut where the line says one thing and the screen shows another. Every other check can pass on such a cut, so the picks are made and written down before anything is placed.

## Rules

- **Pick by content.** The clip under a line shows the named character, the place, or the action that line describes, while the line is spoken. Never pick a shot because it is near the right point in the film.
- **Fallback: the same scene only.** If no shot shows the line, use the closest shot from the scene the line is drawn from (same place, people and moment). Never a shot from another scene.
- **No usable shot: rewrite the line.** If even a same-scene stand-in doesn't exist, send the line back to the script for a rewrite. Never force a mismatched shot onto it.
- **Ask about stand-ins that change the meaning.** A loose visual match is a normal `close` pick. A stand-in that could change what the line says (a look-alike character, an action that reads differently, a shot from another scene) goes to the user: the line, the footage options with film times, and a recommendation.
- **Check the crop.** The subject must still read once the frame is cropped to the channel's canvas (`brand/brand.md`). A pick that only works uncropped is not a pick.
- **Place only from this file.** Every film clip on the timeline comes from a row in `media/shot_picks.tsv`. Never place a timestamp chosen on the fly in the editor.

## The file

Tab-separated, one row per candidate, best first for each line. Write it from `WATCH.md` before placing any clip, opening the review proxies only for the windows it points to.

| Column | Holds |
|---|---|
| `row` | Script line id (for example `S1_01`, matching the voiceover sentence ids) |
| `start` | Shot start, film seconds |
| `end` | Shot end, film seconds |
| `fit` | `match` (shows the line), `close` (best same-scene stand-in), or `none` (nothing usable: the options go in `note`) |
| `on_screen` | Who and what is visible, by name |
| `face` | Where the face or subject sits in the frame, for the crop |
| `note` | Why this pick, and any drawback |

Send every `none` line and every meaning-changing stand-in to the user as one list before the cut is built.

## Who writes it

Writing the picks means looking at footage, so it needs a model that can view frames. A text-only pass writes the gap into the project's `HANDOFF.md` and stops, rather than guessing a plausible timestamp.

After placing clips, record in the project's edit plan which `shot_picks.tsv` row each clip came from, so a mismatch can be traced to its pick instead of guessed again.
