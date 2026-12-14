#!/usr/bin/env python3
"""List every shot in a film range and save one labelled picture per shot, so short shots aren't missed on a watch.

Writes <out>_shots.tsv (n, start, end, len in film seconds) and <out>_shots_NN.jpg contact sheets.
Each tile is labelled with its shot number and the tile's own film time. A shot gets its middle frame, and a
long one gets a frame about every 3 s, which also catches cuts ffmpeg missed inside it. Unlike
`frames.py --shots`, it keeps shots of any length and needs no probe.json.

    uv run recap shots <film> --start 1980 --end 2580 --out <project>/media/watch/part_01

--recheck [SECONDS] looks again inside every shot at least that long (default 8 s) for cuts ffmpeg missed, mostly in
dark scenes. It compares each frame's layout with the frame before, with brightness and contrast evened out, so light
sweeps and flashes don't count. It writes candidates, not answers: <out>_recheck.tsv and <out>_recheck.jpg (a
before/after pair per candidate, brightened). About half are false (logo animations, white-outs, lights switching), so
look at each pair and copy only real cuts to <out>_extra_cuts.tsv with source = recheck. It also misses some quick
cuts, so it doesn't replace the watch.
"""

from __future__ import annotations

import argparse
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Sequence

import numpy as np

from tuberunner_recaps._common import parse_fps, probe_media, run_cmd
from tuberunner_recaps._frames_util import _escape_drawtext, _extract_single_frame, _probe_font
from tuberunner_recaps._frames_util import SCORE_FLOOR, detect_cuts, parse_scdet

__all__ = ["find_cuts", "layout_change", "main", "picture_times", "recheck", "recheck_spikes", "shot_rows",
           "write_sheets"]

PICTURE_EVERY_S = 3.0
RECHECK_W, RECHECK_H = 64, 36
RECHECK_MIN_SCORE, RECHECK_RATIO, RECHECK_WINDOW_S = 0.35, 3.0, 0.3
RECHECK_MIN_CONTRAST = 3.0  # 8-bit units; below this the frame is near-black and its layout is noise
RECHECK_EDGE_S = 0.25  # ignore spikes this close to a shot's own ends: those cuts are already listed


def find_cuts(video: Path, start: float, end: float, fps: float) -> tuple[list[float], list[list[float]]]:
    """Cuts inside (start, end) in film seconds, plus windows ffmpeg wasn't sure about (often fades or fast motion)."""
    res = run_cmd([
        "ffmpeg", "-hide_banner", "-nostats", "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{end - start:.3f}",
        "-map", "0:v:0", "-an", "-sn", "-vf", f"scale=320:-2,scdet=threshold={SCORE_FLOOR:g}", "-f", "null", "-",
    ], check=True)
    cuts, unsure = detect_cuts(parse_scdet(res.stderr, end - start), fps)
    return [round(start + c, 3) for c in cuts], [[round(start + a, 2), round(start + b, 2)] for a, b in unsure]


def shot_rows(cuts: Sequence[float], start: float, end: float) -> list[tuple[int, float, float]]:
    """(n, start, end) for every shot in the range, with no gaps and no minimum length."""
    edges = [start, *sorted({c for c in cuts if start < c < end}), end]
    return [(i, a, b) for i, (a, b) in enumerate(zip(edges, edges[1:]), 1)]


def picture_times(shots: Sequence[tuple[int, float, float]]) -> list[tuple[int, float]]:
    """(shot n, film time) for each picture: evenly spread, at least one per shot."""
    out = []
    for n, a, b in shots:
        k = max(1, math.ceil((b - a) / PICTURE_EVERY_S - 0.5))
        out += [(n, a + (b - a) * (i + 0.5) / k) for i in range(k)]
    return out


def write_sheets(video: Path, shots: Sequence[tuple[int, float, float]], out: Path, *,
                 cols: int = 5, rows: int = 6, width: int = 320) -> list[Path]:
    font, per, sheets = _probe_font(), cols * rows, []
    pictures = picture_times(shots)
    for page, i in enumerate(range(0, len(pictures), per), 1):
        batch = pictures[i:i + per]
        sheet = out.with_name(f"{out.name}_shots_{page:02d}.jpg")
        with tempfile.TemporaryDirectory(prefix="shots_") as tmp:
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(lambda kt: _extract_single_frame(
                    video, kt[1][1], Path(tmp) / f"tile_{kt[0]:04d}.jpg", width=width,
                    label=f"#{kt[1][0]}  {kt[1][1]:.1f}s", font_path=font), enumerate(batch)))
            run_cmd(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-framerate", "1",
                     "-i", str(Path(tmp) / "tile_%04d.jpg"),
                     "-vf", f"tile={cols}x{-(-len(batch) // cols)}:padding=2:margin=2:color=black",
                     "-frames:v", "1", "-q:v", "5", str(sheet)], check=True)
        sheets.append(sheet)
    return sheets


def layout_change(frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For frames shaped (n, pixels): 1 - correlation of each frame with the one before (n-1 values, 0 = same
    layout, about 1 = unrelated), and each frame's contrast (pixel standard deviation). Each frame is evened out to
    mean 0 and spread 1 first, so a change in brightness alone scores near 0."""
    f = frames.astype(np.float64)
    sd = f.std(axis=1)
    z = (f - f.mean(axis=1, keepdims=True)) / np.maximum(sd, 1e-9)[:, None]
    return 1.0 - (z[1:] * z[:-1]).mean(axis=1), sd[1:]


def recheck_spikes(times: Sequence[float], scores: Sequence[float], contrast: Sequence[float], fps: float, *,
                   lo: float, hi: float) -> list[tuple[float, float, float]]:
    """(time, score, biggest neighbour) for each lone spike: high, at least RECHECK_RATIO times every other score
    within RECHECK_WINDOW_S (the frames next to it excepted), and not near-black. A cut is one sharp spike; a camera
    move, flash or fade rises and falls over several frames."""
    win = max(1, int(RECHECK_WINDOW_S * fps))
    out = []
    for i, (t, d) in enumerate(zip(times, scores)):
        if d < RECHECK_MIN_SCORE or contrast[i] < RECHECK_MIN_CONTRAST or not lo + RECHECK_EDGE_S <= t <= hi - RECHECK_EDGE_S:
            continue
        near = [scores[j] for j in range(max(0, i - win), min(len(scores), i + win + 1)) if abs(j - i) > 1]
        side = max(near, default=0.0)
        if d >= RECHECK_RATIO * max(side, 0.03) and d >= max(scores[max(0, i - 1):i + 2]):
            out.append((round(float(t), 3), round(float(d), 3), round(float(side), 3)))
    return out


def recheck(video: Path, shots: Sequence[tuple[int, float, float]], fps: float, min_len: float) -> list[tuple]:
    """(time, shot n, score, neighbour) for possible cuts inside every shot at least min_len long."""
    out = []
    for n, a, b in shots:
        if b - a < min_len:
            continue
        raw = subprocess.run([
            "ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{b - a:.3f}", "-map", "0:v:0",
            "-an", "-sn", "-vf", f"scale={RECHECK_W}:{RECHECK_H}:flags=area,format=gray16le", "-f", "rawvideo", "-",
        ], stdin=subprocess.DEVNULL, capture_output=True, check=True).stdout
        frames = np.frombuffer(raw, "<u2").reshape(-1, RECHECK_W * RECHECK_H)
        if len(frames) < 3:
            continue
        scores, sd = layout_change(frames)
        times = a + np.arange(1, len(frames)) / fps
        out += [(t, n, d, side) for t, d, side in recheck_spikes(times, scores, sd / 256, fps, lo=a, hi=b)]
    return out


def write_recheck_sheet(video: Path, found: Sequence[tuple], sheet: Path) -> None:
    """Two brightened pictures per candidate: 0.15 s before (B) and 0.1 s after (A)."""
    font = _probe_font()
    with tempfile.TemporaryDirectory(prefix="recheck_") as tmp:
        k = 0
        for t, *_ in found:
            for tag, dt in (("B", -0.15), ("A", 0.1)):
                vf = "scale=240:-2,lutyuv=y='clip((val-16)*3+16,0,255)'"
                if font:
                    vf += (f",drawtext=fontfile='{_escape_drawtext(font)}':text='{_escape_drawtext(f'{t:.3f} {tag}')}'"
                           ":x=4:y=4:fontsize=14:fontcolor=yellow:box=1:boxcolor=black@0.6")
                run_cmd(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.0, t + dt):.3f}", "-i", str(video),
                         "-map", "0:v:0", "-frames:v", "1", "-vf", vf, "-q:v", "4", str(Path(tmp) / f"t_{k:04d}.jpg")],
                        check=True)
                k += 1
        run_cmd(["ffmpeg", "-y", "-v", "error", "-framerate", "1", "-i", str(Path(tmp) / "t_%04d.jpg"),
                 "-vf", f"tile=6x{-(-k // 6)}:padding=2:margin=2:color=black", "-frames:v", "1", "-q:v", "5",
                 str(sheet)], check=True)


def picture_end(video: Path, duration: float, fps: float) -> float:
    """Where the picture really ends. Some files run on with sound only (War of the Worlds: 65 s past the last frame),
    and grabbing a frame there fails, so read the last video packets instead of trusting the file's length."""
    res = run_cmd(["ffprobe", "-v", "error", "-select_streams", "v:0", "-read_intervals", f"{max(0.0, duration - 300):.3f}%",
                   "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(video)])
    times = [float(x) for x in res.stdout.split() if x.replace(".", "", 1).isdigit()]
    return min(duration, max(times) + 1.0 / fps) if times else duration


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="One labelled picture for every shot in a film range.")
    ap.add_argument("video", type=Path)
    ap.add_argument("--start", type=float, required=True, help="Film seconds.")
    ap.add_argument("--end", type=float, required=True, help="Film seconds.")
    ap.add_argument("--out", type=Path, required=True, help="Output prefix, e.g. media/watch/part_01.")
    ap.add_argument("--recheck", type=float, nargs="?", const=8.0, metavar="SECONDS",
                    help="Also look for missed cuts inside shots at least this long (default 8). Candidates only.")
    ap.add_argument("--recheck-only", action="store_true",
                    help="Recheck the shots in an existing <out>_shots.tsv; don't redo the list or the sheets.")
    args = ap.parse_args(argv)
    if args.recheck_only and args.recheck is None:
        args.recheck = 8.0

    info = probe_media(args.video)
    fps = float(parse_fps(info.get("fps_rational") or info.get("fps", 24.0)))
    duration = float(info.get("duration_s") or args.end)
    pic_end = picture_end(args.video, duration, fps)
    if pic_end < duration - 1.0 and args.end > pic_end:
        print(f"The picture ends at {pic_end:.3f} s; the file runs on to {duration:.3f} s with sound only. "
              f"Stopping at {pic_end:.3f} s.")
    end = min(args.end, pic_end)
    if not 0 <= args.start < end:
        ap.error(f"empty range {args.start}-{end}")
    tsv = args.out.with_name(f"{args.out.name}_shots.tsv")

    if args.recheck_only:
        if not tsv.is_file():
            ap.error(f"--recheck-only needs {tsv}")
        lines = tsv.read_text(encoding="utf-8").splitlines()[1:]
        shots = [(int(n), float(a), float(b)) for n, a, b, *_ in (ln.split("\t") for ln in lines if ln.strip())]
    else:
        cuts, unsure = find_cuts(args.video, args.start, end, fps)
        shots = shot_rows(cuts, args.start, end)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tsv.write_text("n\tstart\tend\tlen\n" + "".join(f"{n}\t{a:.3f}\t{b:.3f}\t{b - a:.3f}\n" for n, a, b in shots),
                       encoding="utf-8")
        sheets = write_sheets(args.video, shots, args.out)

        short = sum(b - a < 1.0 for _, a, b in shots)
        print(f"{len(shots)} shots ({short} under 1 s) -> {tsv}")
        for s in sheets:
            print(f"  {s}  {s.stat().st_size // 1024} KB")
        busy = [f"{a:.0f}-{b:.0f}" for a, b in unsure if b - a >= 2.0]
        if busy:
            print("Fast motion or fades, cuts may be missing here (film seconds): " + ", ".join(busy))

    if args.recheck is not None:
        found = recheck(args.video, shots, fps, args.recheck)
        rtsv = args.out.with_name(f"{args.out.name}_recheck.tsv")
        rtsv.write_text("time\tshot\tscore\tneighbour\n" + "".join(f"{t:.3f}\t{n}\t{d}\t{s}\n" for t, n, d, s in found),
                        encoding="utf-8")
        long_n = sum(b - a >= args.recheck for _, a, b in shots)
        print(f"Recheck: {len(found)} candidates in {long_n} shots of {args.recheck:g} s or more -> {rtsv}")
        if found:
            sheet = args.out.with_name(f"{args.out.name}_recheck.jpg")
            write_recheck_sheet(args.video, found, sheet)
            print(f"  {sheet}  (B = before, A = after; copy real cuts to {args.out.name}_extra_cuts.tsv)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
