# Film-Recap Cutting Craft

Format-specific style (rhythm, transitions, captions, mix) lives in the `movie-recaps-playbook` references and the channel's `brand/brand.md`. This file holds universal cutting principles for movie and TV recaps.

## Picture

- **Every clip shows its line.** The named character, place, or action is on screen while the line is spoken -- never a shot picked by film position alone. Clips come only from `media/shot_picks.tsv`; the fallback, rewrite and crop rules are in [Shot Picks](shot-picks.md).
- **No same-shot rewinds:** Never break up a long clip by playing its later half first and then jumping back to the earlier half. That plays the same shot twice for the viewer. Instead, trim the clip, use two forward pieces far enough apart in the source, or cut to a different shot. The checkers warn with `REWIND?`. Pass `--cuts cuts.csv` (from `recap watch join`) to drop pairs in different shots; detected cut lists miss some cuts, so confirm each warning by eye.
- **The steps of one action stay in order.** Do not reorder travel, arrivals, multi-step action, or cause-and-effect solely to satisfy a cutting rule. Cut in a matching shot from elsewhere in the source, or drop a beat.
- **After moving any clip within its shot, check the beat is still in frame.** A shift of a fraction of a second can lose the launch, reaction, or impact the narration names.

## Narration

- **Measure, never stretch.** Run `tuberunner edit tts` to measure each line's real length, then tighten the copy or extend the shots. Never speed up or time-compress the voiceover.
- **Instrumental beds only** under narration: no lyrics competing with the voice.

## Final Check

A passing checker only proves the clip intervals and file are sound. Before upload, review a single lightweight 480p-540p proxy of the finished export for the opening hook, framing, faces, and ending.
