# Tier-1 Global B-Roll & Motif Bank (`broll_bank.tsv`)

During Tier-1 watching, `footage-watcher` logs reusable shots from across the movie under `## B-roll bank` in each `media/watch/part_NN.md` (or in `media/watch/part_NN_broll.tsv`). `recap watch join` validates and merges these into `media/watch/broll_bank.tsv` with sequential IDs (`B001`, `B002`, ...).

## Why This Exists

Lore explanations, world-rule openings, pacing bridges, and wry narrator commentary often need clean visual metaphors, establishing shots, or expressive character reactions that live outside the current scene. Logging them once during the watch pass lets `shot-director` query them instantly with `recap query-shots --broll media/watch/broll_bank.tsv` without burning extra vision quota.

## Columns in `## B-roll bank`

| Column | Required | Values / Notes |
|---|---|---|
| `start` | yes | Film seconds (inside the part range). |
| `end` | yes | Film seconds (`end > start`). |
| `category` | yes | One of `world`, `spectacle`, `action`, `object`, `reaction`, `atmosphere`. |
| `who` | yes | Named character(s) visible, or `None`. |
| `visual` | yes | Concise description of what is actually on screen. |
| `scale` | yes | Shot scale: `EWS`, `WS`, `MS`, `MCU`, `CU`, or `ECU`. |
| `crop_x` | optional | Horizontal crop offset if obvious; leave blank to use default center crop. |
| `spoiler_after_s` | yes | Earliest film second after which this shot is safe to show without spoiling later twists (`0` if safe anywhere, e.g. early establishing shot). |
| `note` | optional | Lighting, motion direction, or editorial caveat. |

## Category Guide

- `world`: Cityscapes, landscapes, maps, crowds, architecture, or daily life establishing the setting.
- `spectacle`: Explosions, monsters, storms, chases, or large-scale set pieces usable for hooks or escalation montages.
- `action`: Clean physical beats (running, drawing a weapon, doors slamming, vehicles) that bridge transitions.
- `object`: Close-ups of props, clues, devices, weapons, or documents.
- `reaction`: Expressive close-ups (shock, disbelief, smirk, dread, exhaustion) for `commentary-reaction` clauses.
- `atmosphere`: Weather, clocks, empty hallways, or tension-building cutaways.
