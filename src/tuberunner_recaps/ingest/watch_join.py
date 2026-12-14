#!/usr/bin/env python3
"""Join the footage-watcher part files into WATCH.md and cuts.csv, and list what needs a judgment.

The watchers write one file per part (`media/watch/part_NN.md`). This script does
the copying and the checks that need no judgment, so no agent has to read and retype the whole film:

- WATCH.md: replaces only the block between the join markers (parts table, beat log, darkness, cut counts).
  Everything outside the block (cast sheet, key answers, strongest moments, re-watches) is left as it is.
- cuts.csv: hard cuts from the shot lists and the extra-cuts files.
- media/watch/review.md: only what needs a judgment (names not on the cast sheet, "unclear" and "depends on an
  earlier part" rows, candidate moments, quiet stretches, problems).

The part files stay the source: fix a row there and run this again. Run it from the repo root:

    uv run recap watch join <project> [--film <film>]

--film measures keyframe brightness once (saved to media/watch/luma.tsv, about 4–5 min for a 10-bit HEVC feature)
for the darkness notes. Later runs reuse luma.tsv, so pass --film only once.
Exits 1 if a watched part has a problem (gaps, bad rows).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from tuberunner_recaps.core.media import run_ffmpeg_decode
from tuberunner_recaps.ingest.broll_bank import collect_part_broll, write_broll_bank

BEGIN, END = "<!-- join.py: begin (generated, edit the part files instead) -->", "<!-- join.py: end -->"
BEAT_COLS = ["start", "end", "what", "who", "dialogue", "shots", "meaning", "tag"]
MOMENT_COLS = ["time", "what", "type", "why", "needs", "hook", "picture"]
GAP_S = 5.0  # a hole between beats longer than this is a coverage problem
EDGE_S = 1.0  # beats may sit this far outside their part's range
QUIET_S = 120.0  # a stretch this long with no candidate moment is worth a look as a flat stretch
WATCH_CUT_S = 0.3  # a cut seen on the watch this close to a measured one is the same cut
DARK_LUMA = 25.0  # mean brightness (0-255) under which a shot is hard to see
DARK_SHARE = 0.5  # a beat is "too dark" when at least this share of its keyframes is under DARK_LUMA


@dataclass
class Part:
    n: int
    start: float
    end: float
    file: Path
    watched: bool = False
    checked: bool = False
    beats: list[dict] = field(default_factory=list)
    moments: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def cells(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def md_tables(text: str) -> dict[str, list[dict]]:
    """Every markdown table, keyed by the lower-case heading above it."""
    out, heading, header, rows = {}, "", None, []
    for line in [*text.splitlines(), ""]:
        if line.lstrip().startswith("|"):
            c = cells(line)
            if header is None:
                header = [h.lower() for h in c]
            elif not all(re.fullmatch(r":?-{2,}:?", x) for x in c if x):
                rows.append(dict(zip(header, c + [""] * (len(header) - len(c)))))
            continue
        if header is not None:
            out.setdefault(heading, rows)
            header, rows = None, []
        if m := re.match(r"#+\s+(.*)", line):
            heading = m.group(1).strip().lower()
    return out


def num(x: str) -> float | None:
    try:
        return float(x.strip().rstrip("s").strip())
    except ValueError:
        return None


def read_part(p: Part) -> None:
    if not p.file.exists():
        return
    text = p.file.read_text(encoding="utf-8")
    p.watched = True
    p.checked = bool(re.search(r"^\s*-\s*checked:\s*\S", text, re.M | re.I))
    tables = md_tables(text)
    beats = next((v for k, v in tables.items() if k.startswith("beats")), None)
    if beats is None:
        p.problems.append(f"part {p.n:02d}: no '## Beats' table")
        beats = []
    for i, b in enumerate(beats, 1):
        s, e = num(b.get("start", "")), num(b.get("end", ""))
        if s is None or e is None or e <= s:
            p.problems.append(f"part {p.n:02d} beat {i}: bad times '{b.get('start')}'–'{b.get('end')}'")
            continue
        if s < p.start - EDGE_S or e > p.end + EDGE_S:
            p.problems.append(f"part {p.n:02d} beat {i}: {s:.1f}–{e:.1f} s is outside the part")
        p.beats.append({**b, "_s": s, "_e": e, "_part": p.n})
    p.beats.sort(key=lambda b: b["_s"])
    at = p.start
    for b in p.beats:
        if b["_s"] - at > GAP_S:
            p.problems.append(f"part {p.n:02d}: no beats for {at:.1f}–{b['_s']:.1f} s")
        at = max(at, b["_e"])
    if p.end - at > GAP_S:
        p.problems.append(f"part {p.n:02d}: no beats for {at:.1f}–{p.end:.1f} s")
    for m in next((v for k, v in tables.items() if k.startswith("candidate moments")), []):
        t = re.findall(r"\d+(?:\.\d+)?", m.get("time", ""))
        m["_s"] = float(t[0]) if t else p.start
        m["_part"] = p.n
        p.moments.append(m)


def read_cuts(watch: Path, parts: Sequence[Part]) -> tuple[list[float], dict[str, int]]:
    """Hard cuts in film seconds: shot-list starts (not the start of an unbroken stretch) plus extra cuts."""
    found: dict[float, str] = {}
    prev_end = None
    for p in parts:
        tsv = watch / f"part_{p.n:02d}_shots.tsv"
        if not tsv.exists():
            prev_end = None
            continue
        rows = list(csv.DictReader(tsv.open(encoding="utf-8"), delimiter="\t"))
        for i, r in enumerate(rows):
            t = float(r["start"])
            if i == 0 and (prev_end is None or abs(prev_end - t) > 0.001):
                continue
            found.setdefault(round(t, 3), "shots")
        prev_end = float(rows[-1]["end"]) if rows else None
    watched = []
    for p in parts:
        extra = watch / f"part_{p.n:02d}_extra_cuts.tsv"
        if extra.exists():
            for r in csv.DictReader(extra.open(encoding="utf-8"), delimiter="\t"):
                t, src = num(r.get("time", "")), (r.get("source") or "watch").strip()
                if t is None:
                    continue
                (watched.append(t) if src == "watch" else found.setdefault(round(t, 3), src))
    for t in sorted(watched):
        if all(abs(t - c) > WATCH_CUT_S for c in found):
            found[round(t, 3)] = "watch"
    counts: dict[str, int] = {}
    for src in found.values():
        counts[src] = counts.get(src, 0) + 1
    return sorted(found), counts


def measure_luma(film: Path, out: Path) -> None:
    """Mean brightness (0-255) of every keyframe, letterbox rows left out, saved as time<TAB>luma."""
    import numpy as np

    w, h = 96, 54
    args = ["-nostats", "-skip_frame", "nokey", "-i", str(film), "-map", "0:v:0", "-an",
            "-sn", "-vf", f"scale={w}:{h},format=gray,showinfo", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    res = run_ffmpeg_decode(args, check=True, binary=True)
    times = [float(t) for t in re.findall(rb"pts_time:\s*([\d.]+)", res.stderr)]
    frames = np.frombuffer(res.stdout, dtype=np.uint8)
    frames = frames[: len(frames) // (w * h) * w * h].reshape(-1, h, w).astype(float)
    n = min(len(times), len(frames))
    rows = np.median(frames[:n].mean(axis=2), axis=0) > 4  # letterbox rows stay black in nearly every frame
    luma = frames[:n][:, rows if rows.any() else slice(None), :].mean(axis=(1, 2))
    # With skip_frame, HEVC keyframes can come out of time order; each time still belongs to its own frame.
    pairs = sorted(zip(times[:n], luma))
    out.write_text("time\tluma\n" + "".join(f"{t:.2f}\t{v:.1f}\n" for t, v in pairs), encoding="utf-8")


def darkness(beats: Sequence[dict], luma_tsv: Path) -> list[str]:
    if not luma_tsv.exists():
        return ["Not measured yet: run `recap watch join` with `--film <film>`."]
    samples = [(float(r["time"]), float(r["luma"])) for r in csv.DictReader(luma_tsv.open(encoding="utf-8"), delimiter="\t")]
    lines = []
    for b in beats:
        vals = [v for t, v in samples if b["_s"] <= t < b["_e"]]
        if vals and sum(v < DARK_LUMA for v in vals) / len(vals) >= DARK_SHARE:
            lines.append(f"| {b['_s']:.1f} | {b['_e']:.1f} | {sum(vals) / len(vals):.0f} | "
                         f"{sum(v < DARK_LUMA for v in vals)}/{len(vals)} | {b.get('what', '')[:80]} |")
    head = [f"Keyframe brightness, letterbox left out [measured]. Beats where at least {DARK_SHARE:.0%} of keyframes "
            f"are under {DARK_LUMA:g} (0–255) are too dark to use:", "",
            "| start | end | mean luma | dark keyframes | what |", "|---|---|---|---|---|"]
    return head + lines if lines else ["No beat is mostly too dark [measured]."]


def table(cols: Sequence[str], rows: Sequence[dict]) -> list[str]:
    esc = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
    return ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols),
            *("| " + " | ".join(esc(r.get(c, "")) for c in cols) + " |" for r in rows)]


def cast_names(watch_md: str) -> set[str]:
    rows = next((v for k, v in md_tables(watch_md).items() if k.startswith("cast")), [])
    names = set()
    for r in rows:
        for n in re.split(r"[/,]| aka ", r.get("name", "")):
            if n.strip(" *"):
                names.add(n.strip(" *").lower())
    return names


def stray_names(beats: Sequence[dict], cast: set[str]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for b in beats:
        for who in re.split(r",|;|&| and ", re.sub(r"\(.*?\)", "", b.get("who", ""))):
            who = who.strip(" .*")
            if who[:1].isupper() and who.lower() not in cast and who.lower() not in ("nobody", "none", "unclear"):
                out.setdefault(who, []).append(b["_s"])
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Join footage-watcher part files into WATCH.md and cuts.csv.")
    ap.add_argument("project", type=Path)
    ap.add_argument("--film", type=Path, help="Film file; measures keyframe brightness for the darkness notes.")
    args = ap.parse_args(argv)

    proj, watch = args.project, args.project / "media" / "watch"
    watch_md = proj / "WATCH.md"
    if not watch_md.exists() or not (watch / "parts.json").exists():
        print(f"Needs {watch_md} (the setup stage) and {watch / 'parts.json'}.", file=sys.stderr)
        return 2
    parts = [Part(int(p["part"]), float(p["start"]), float(p["end"]), watch / f"part_{int(p['part']):02d}.md")
             for p in json.loads((watch / "parts.json").read_text(encoding="utf-8"))]
    for p in parts:
        read_part(p)
    done = [p for p in parts if p.watched]
    beats = sorted((b for p in done for b in p.beats), key=lambda b: b["_s"])
    problems = [x for p in done for x in p.problems]

    cut_lines = []
    cuts, counts = read_cuts(watch, parts)
    if cuts:
        (proj / "cuts.csv").write_text("".join(f"{c:.3f}\n" for c in cuts), encoding="utf-8")
        by = ", ".join(f"{v} from {k}" for k, v in sorted(counts.items()))
        cut_lines = [f"`cuts.csv`: {len(cuts)} hard cuts ({by}) [measured]. The `watch` ones are only good to "
                     "about 0.2 s; `shots` and `recheck` are frame-exact."]

    if args.film:
        measure_luma(args.film, watch / "luma.tsv")

    luma_tsv = watch / "luma.tsv"
    luma_samples: list[tuple[float, float]] | None = None
    if luma_tsv.exists():
        luma_samples = [
            (float(r["time"]), float(r["luma"]))
            for r in csv.DictReader(luma_tsv.open(encoding="utf-8"), delimiter="\t")
        ]

    broll_entries: list[dict] = []
    for p in done:
        b_rows, b_probs = collect_part_broll(
            p.n, p.start, p.end, p.file, watch, luma_samples=luma_samples
        )
        broll_entries.extend(b_rows)
        problems.extend(b_probs)
        p.problems.extend(b_probs)

    broll_lines: list[str] = []
    if done or broll_entries:
        b_counts = write_broll_bank(broll_entries, watch / "broll_bank.tsv")
        if broll_entries:
            by_cat = ", ".join(f"{v} {k}" for k, v in sorted(b_counts.items()))
            broll_lines = [f"`media/watch/broll_bank.tsv`: {len(broll_entries)} reusable B-roll entries ({by_cat})."]
        else:
            broll_lines = ["`media/watch/broll_bank.tsv`: 0 entries logged yet (add `## B-roll bank` tables in part files)."]

    text = watch_md.read_text(encoding="utf-8")
    status = [dict(part=f"{p.n:02d}", range=f"{p.start:.1f}–{p.end:.1f}", watched="yes" if p.watched else "no",
                   checked="yes" if p.checked else "no", beats=len(p.beats),
                   problems="; ".join(x.split(": ", 1)[1] for x in p.problems) or "")
              for p in parts]
    block = [BEGIN, "", "## Parts", "", *table(["part", "range", "watched", "checked", "beats", "problems"], status),
             "", "## Beat log", "", "All times are film seconds. Each row's `part` is the file to fix it in.", "",
             *table(["part", *BEAT_COLS], [{**b, "part": f"{b['_part']:02d}"} for b in beats]),
             "", "## Darkness", "", *darkness(beats, luma_tsv)]
    if broll_lines:
        block += ["", "## B-roll bank", "", *broll_lines]
    if cut_lines:
        block += ["", "## Cuts", "", *cut_lines]
    block += ["", END]
    if BEGIN in text and END in text:
        text = text[: text.index(BEGIN)] + "\n".join(block) + text[text.index(END) + len(END):]
    else:
        text = text.rstrip() + "\n\n" + "\n".join(block) + "\n"
    watch_md.write_text(text, encoding="utf-8")

    cast = cast_names(text)
    review = [f"# Review for the finish stage ({proj.name})", "",
              "Generated by `recap watch join`. Fix rows in the part files, then run it again.", ""]
    missing = [f"{p.n:02d}" for p in parts if not p.watched]
    unchecked = [f"{p.n:02d}" for p in done if not p.checked]
    review += ["## Parts", "", f"- Not watched: {', '.join(missing) or 'none'}",
               f"- Watched but not checked: {', '.join(unchecked) or 'none'}", ""]
    review += ["## Problems", "", *(f"- {x}" for x in problems or ["none"]), ""]
    if not cast:
        review += ["## Names", "", "- WATCH.md has no `## Cast sheet` table with a `name` column.", ""]
    else:
        stray = stray_names(beats, cast)
        review += ["## Names not on the cast sheet", "",
                   *([f"- {n}: {', '.join(f'{t:.1f}' for t in ts[:8])}{' …' if len(ts) > 8 else ''} s"
                      for n, ts in sorted(stray.items())] or ["- none"]), ""]
    body = lambda b: " ".join(str(v) for k, v in b.items() if not k.startswith("_")).lower()
    line = lambda b: f"- {b['_s']:.1f}–{b['_e']:.1f} s (part {b['_part']:02d}): {b.get('what', '')[:120]}"
    depends = [line(b) for b in beats if "depends on an earlier part" in body(b)]
    unclear = [line(b) for b in beats if "unclear" in body(b) and "depends on an earlier part" not in body(b)]
    review += ["## Depends on an earlier part", "", *(depends or ["- none"]), ""]
    review += ["## Unclear", "", *(unclear or ["- none"]), ""]
    moments = sorted((m for p in done for m in p.moments), key=lambda m: m["_s"])
    review += ["## Candidate moments", "",
               *(table(["part", *MOMENT_COLS], [{**m, "part": f"{m['_part']:02d}"} for m in moments])
                 if moments else ["- none"]), ""]
    if done:
        marks = [done[0].start, *(m["_s"] for m in moments), max(p.end for p in done)]
        quiet = [(a, b) for a, b in zip(marks, marks[1:]) if b - a >= QUIET_S]
        review += ["## Stretches with no candidate moment", "",
                   f"Over {QUIET_S:.0f} s each. Check them as flat stretches, don't copy them blind.", "",
                   *([f"- {a:.1f}–{b:.1f} s ({(b - a) / 60:.1f} min)" for a, b in quiet] or ["- none"])]
    (watch / "review.md").write_text("\n".join(review) + "\n", encoding="utf-8")

    print(f"{len(done)}/{len(parts)} parts watched, {len(done) - len(unchecked)} checked, {len(beats)} beats, "
          f"{len(moments)} candidate moments")
    print(f"Wrote {watch_md}, {watch / 'review.md'}" + (", cuts.csv" if cut_lines else ""))
    for x in problems[:10]:
        print(f"PROBLEM {x}")
    if len(problems) > 10:
        print(f"... {len(problems) - 10} more in review.md")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
