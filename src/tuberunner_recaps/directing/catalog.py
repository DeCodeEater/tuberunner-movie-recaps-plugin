"""Tier-2 scene-targeted shot catalog indexing and cross-tier shot querying."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Sequence

from tuberunner_recaps.core.frames import _extract_single_frame, _probe_font
from tuberunner_recaps.core.media import parse_fps, probe_media, run_cmd
from tuberunner_recaps.core.profiles import ALLOWED_FORMATS, resolve_format_profile
from tuberunner_recaps.ingest.broll_bank import load_broll_bank
from tuberunner_recaps.ingest.shots import find_cuts, shot_rows

__all__ = [
    "CATALOG_COLS",
    "default_crop_x",
    "index_scenes",
    "parse_canvas",
    "parse_ranges",
    "query_shots",
]

CATALOG_COLS = [
    "shot_id",
    "range_idx",
    "start",
    "end",
    "duration",
    "mean_luma",
    "dark",
    "usable",
    "who",
    "action",
    "scale",
    "crop_x",
    "note",
]

_DARK_LUMA = 25.0


def parse_canvas(spec: str) -> tuple[int, int]:
    """Parse `WxH` string like `1080x1920` or `1080x1080`."""
    parts = spec.lower().replace("*", "x").split("x", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid canvas {spec!r}; expected WxH (e.g. 1080x1920)")
    w, h = int(parts[0].strip()), int(parts[1].strip())
    if w <= 0 or h <= 0:
        raise ValueError(f"Canvas dimensions must be positive: {spec!r}")
    return w, h


def parse_ranges(spec: str) -> list[tuple[float, float]]:
    """Parse comma-separated `start-end` ranges, validate, sort, and merge overlaps."""
    raw_items = [item.strip() for item in spec.split(",") if item.strip()]
    if not raw_items:
        raise ValueError("No ranges provided")
    parsed: list[tuple[float, float]] = []
    for item in raw_items:
        if "-" not in item:
            raise ValueError(f"Invalid range {item!r}; expected start-end")
        a_str, b_str = item.split("-", 1)
        a, b = float(a_str.strip()), float(b_str.strip())
        if a < 0 or b <= a:
            raise ValueError(f"Range must satisfy 0 <= start < end: {item!r}")
        parsed.append((a, b))
    parsed.sort()
    merged: list[tuple[float, float]] = [parsed[0]]
    for a, b in parsed[1:]:
        prev_a, prev_b = merged[-1]
        if a <= prev_b:
            merged[-1] = (prev_a, max(prev_b, b))
        else:
            merged.append((a, b))
    return merged


def default_crop_x(src_w: int, src_h: int, canvas_w: int, canvas_h: int) -> int:
    """Compute centered crop X offset when source is wider than target canvas aspect."""
    if src_w <= 0 or src_h <= 0 or canvas_w <= 0 or canvas_h <= 0:
        return 0
    if (src_w / src_h) <= (canvas_w / canvas_h):
        return 0
    crop_w = round(src_h * canvas_w / canvas_h)
    return max(0, (src_w - crop_w) // 2)


def _load_cuts_csv(path: Path) -> list[float]:
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return sorted(float(tok) for tok in text.replace(",", " ").split() if tok.strip())
    items = data.get("cuts", []) if isinstance(data, dict) else data
    return sorted(float(x) for x in items)


def _load_luma_tsv(path: Path) -> list[tuple[float, float]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [(float(r["time"]), float(r["luma"])) for r in csv.DictReader(fh, delimiter="\t")]


def _write_scene_sheets(
    video: Path,
    shots: Sequence[dict[str, str]],
    out_dir: Path,
    *,
    cols: int = 5,
    rows: int = 6,
    width: int = 320,
) -> list[Path]:
    font = _probe_font()
    per = cols * rows
    sheets: list[Path] = []
    for page, i in enumerate(range(0, len(shots), per), 1):
        batch = shots[i : i + per]
        sheet = out_dir / f"scene_shots_{page:02d}.jpg"
        with tempfile.TemporaryDirectory(prefix="scene_sheets_") as tmp:
            def _grab(idx_row: tuple[int, dict[str, str]]) -> None:
                k, row = idx_row
                s_val, e_val = float(row["start"]), float(row["end"])
                mid = 0.5 * (s_val + e_val)
                _extract_single_frame(
                    video,
                    mid,
                    Path(tmp) / f"tile_{k:04d}.jpg",
                    width=width,
                    label=f"{row['shot_id']}  {mid:.1f}s",
                    font_path=font,
                )

            with ThreadPoolExecutor(4) as pool:
                list(pool.map(_grab, enumerate(batch)))

            run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-framerate",
                    "1",
                    "-i",
                    str(Path(tmp) / "tile_%04d.jpg"),
                    "-vf",
                    f"tile={cols}x{-(-len(batch) // cols)}:padding=2:margin=2:color=black",
                    "-frames:v",
                    "1",
                    "-q:v",
                    "5",
                    str(sheet),
                ],
                check=True,
            )
        sheets.append(sheet)
    return sheets


def index_scenes(
    video: Path,
    ranges: Sequence[tuple[float, float]],
    out_dir: Path,
    *,
    cuts_path: Path | None = None,
    luma_path: Path | None = None,
    canvas: tuple[int, int] = (1080, 1920),
    framing: str = "crop",
    min_usable_s: float = 0.45,
    refresh: bool = True,
    write_contact_sheets: bool = True,
) -> dict[str, Any]:
    """Index every shot in script-targeted scene ranges into shots_catalog.tsv and sheets."""
    info = probe_media(video)
    src_w = int(info.get("width") or 0)
    src_h = int(info.get("height") or 0)
    fps = float(parse_fps(info.get("fps_rational") or info.get("fps", 24.0)))
    duration_s = float(info.get("duration_s") or 0.0)
    crop_x_def = 0 if framing == "contain" else default_crop_x(src_w, src_h, canvas[0], canvas[1])

    all_cuts = _load_cuts_csv(cuts_path) if cuts_path and cuts_path.is_file() else None
    luma_samples = _load_luma_tsv(luma_path) if luma_path and luma_path.is_file() else None

    out_dir.mkdir(parents=True, exist_ok=True)
    catalog_tsv = out_dir / "shots_catalog.tsv"

    preserved: dict[tuple[float, float], dict[str, str]] = {}
    if refresh and catalog_tsv.is_file():
        with catalog_tsv.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                try:
                    key = (round(float(row["start"]), 2), round(float(row["end"]), 2))
                except (KeyError, ValueError):
                    continue
                preserved[key] = row

    catalog_rows: list[dict[str, str]] = []
    shot_counter = 0

    for range_idx, (raw_start, raw_end) in enumerate(ranges, 1):
        r_start = max(0.0, raw_start)
        r_end = min(raw_end, duration_s) if duration_s > 0 else raw_end
        if r_end <= r_start:
            continue

        range_cuts = [c for c in all_cuts if r_start < c < r_end] if all_cuts is not None else []
        if not range_cuts:
            range_cuts, _ = find_cuts(video, r_start, r_end, fps)

        for _, a, b in shot_rows(range_cuts, r_start, r_end):
            shot_counter += 1
            dur = b - a
            mean_luma_str = ""
            dark_str = "no"
            is_dark = False
            if luma_samples:
                vals = [v for t, v in luma_samples if a <= t < b]
                if vals:
                    mean_luma = sum(vals) / len(vals)
                    mean_luma_str = f"{mean_luma:.1f}"
                    if mean_luma < _DARK_LUMA:
                        is_dark = True
                        dark_str = "yes"

            usable_str = "yes"
            note_parts: list[str] = []
            if dur < min_usable_s:
                usable_str = "no"
                note_parts.append("too short")
            if is_dark:
                usable_str = "no"
                note_parts.append("too dark")

            row: dict[str, str] = {
                "shot_id": f"S{shot_counter:04d}",
                "range_idx": str(range_idx),
                "start": f"{a:.3f}",
                "end": f"{b:.3f}",
                "duration": f"{dur:.3f}",
                "mean_luma": mean_luma_str,
                "dark": dark_str,
                "usable": usable_str,
                "who": "",
                "action": "",
                "scale": "",
                "crop_x": str(crop_x_def),
                "note": "; ".join(note_parts),
            }

            prev = preserved.get((round(a, 2), round(b, 2)))
            if prev:
                for col in ("who", "action", "scale", "crop_x", "note"):
                    if prev.get(col, "").strip():
                        row[col] = prev[col].strip()
                if prev.get("usable", "").strip() in ("yes", "no"):
                    row["usable"] = prev["usable"].strip()

            catalog_rows.append(row)

    with catalog_tsv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CATALOG_COLS, delimiter="\t")
        writer.writeheader()
        writer.writerows(catalog_rows)

    sheets: list[Path] = []
    if write_contact_sheets and catalog_rows:
        sheets = _write_scene_sheets(video, catalog_rows, out_dir)

    usable_count = sum(1 for r in catalog_rows if r["usable"] == "yes")
    return {
        "catalog_tsv": str(catalog_tsv),
        "shot_count": len(catalog_rows),
        "usable_count": usable_count,
        "sheets": [str(p) for p in sheets],
        "source_width": src_w,
        "source_height": src_h,
        "default_crop_x": crop_x_def,
    }


def query_shots(
    catalog_tsv: Path | None = None,
    broll_tsv: Path | None = None,
    *,
    text: str | None = None,
    who: str | None = None,
    category: str | None = None,
    scale: str | None = None,
    min_dur: float = 0.0,
    max_spoiler_s: float | None = None,
    only_usable: bool = True,
) -> list[dict[str, str]]:
    """Search Tier-2 shots_catalog.tsv and/or Tier-1 broll_bank.tsv."""
    results: list[dict[str, str]] = []
    text_q = text.strip().lower() if text else None
    who_q = who.strip().lower() if who else None
    cat_q = category.strip().lower() if category else None
    scale_q = scale.strip().upper() if scale else None

    if catalog_tsv and catalog_tsv.is_file() and not cat_q:
        with catalog_tsv.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if only_usable and row.get("usable", "yes").strip().lower() != "yes":
                    continue
                dur = float(row.get("duration") or (float(row["end"]) - float(row["start"])))
                if dur < min_dur:
                    continue
                if scale_q and row.get("scale", "").strip().upper() != scale_q:
                    continue
                if who_q and who_q not in row.get("who", "").lower():
                    continue
                if max_spoiler_s is not None and float(row["start"]) > max_spoiler_s:
                    continue
                if text_q:
                    blob = " ".join(
                        [row.get("who", ""), row.get("action", ""), row.get("note", ""), row.get("shot_id", "")]
                    ).lower()
                    if text_q not in blob:
                        continue
                results.append({"tier": "scene", "ref": row["shot_id"], **row})

    if broll_tsv and broll_tsv.is_file():
        for row in load_broll_bank(broll_tsv):
            s_val, e_val = float(row["start"]), float(row["end"])
            dur = e_val - s_val
            if dur < min_dur:
                continue
            if cat_q and row.get("category", "").strip().lower() != cat_q:
                continue
            if scale_q and row.get("scale", "").strip().upper() != scale_q:
                continue
            if who_q and who_q not in row.get("who", "").lower():
                continue
            if max_spoiler_s is not None:
                spoiler_after = float(row.get("spoiler_after_s") or 0.0)
                if spoiler_after > max_spoiler_s:
                    continue
            if text_q:
                blob = " ".join(
                    [
                        row.get("category", ""),
                        row.get("who", ""),
                        row.get("visual", ""),
                        row.get("note", ""),
                        row.get("broll_id", ""),
                    ]
                ).lower()
                if text_q not in blob:
                    continue
            results.append({"tier": "broll", "ref": row["broll_id"], "duration": f"{dur:.3f}", **row})

    return results


def main_index_scene(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap index-scene",
        description="Index every shot in script-targeted scene ranges into shots_catalog.tsv and contact sheets.",
    )
    ap.add_argument("video", type=Path, help="Source film path")
    ap.add_argument("--ranges", required=True, help="Comma-separated film-second ranges, e.g. 284-315,1418.7-2871.5")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory, e.g. media/directing")
    ap.add_argument("--cuts", type=Path, default=None, help="Optional cuts.csv from watch join")
    ap.add_argument("--luma", type=Path, default=None, help="Optional luma.tsv from watch join")
    ap.add_argument(
        "--format",
        choices=ALLOWED_FORMATS,
        default=None,
        help="Target format profile (shorts or long-form) used to default canvas and framing",
    )
    ap.add_argument("--canvas", default=None, help="Target canvas WxH (defaults to format canvas or 1080x1920)")
    ap.add_argument("--min-usable-s", type=float, default=0.45, help="Minimum usable shot length in seconds")
    ap.add_argument("--no-refresh", action="store_true", help="Do not preserve prior annotations in shots_catalog.tsv")
    ap.add_argument("--no-sheets", action="store_true", help="Skip generating scene_shots_NN.jpg sheets")
    ap.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = ap.parse_args(list(argv) if argv is not None else None)

    ranges = parse_ranges(args.ranges)
    profile = resolve_format_profile(fmt=args.format) if args.format else None
    canvas = (
        parse_canvas(args.canvas)
        if args.canvas
        else (profile.default_canvas if profile is not None else (1080, 1920))
    )
    framing = profile.framing if profile is not None else ("contain" if canvas[0] > canvas[1] else "crop")
    report = index_scenes(
        args.video,
        ranges,
        args.out_dir,
        cuts_path=args.cuts,
        luma_path=args.luma,
        canvas=canvas,
        framing=framing,
        min_usable_s=args.min_usable_s,
        refresh=not args.no_refresh,
        write_contact_sheets=not args.no_sheets,
    )
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(
        f"Indexed {report['shot_count']} shots ({report['usable_count']} usable, "
        f"default crop_x={report['default_crop_x']}) -> {report['catalog_tsv']}"
    )
    for sheet in report["sheets"]:
        print(f"  {sheet}")
    return 0


def main_query_shots(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap query-shots",
        description="Query Tier-2 shots_catalog.tsv and/or Tier-1 broll_bank.tsv.",
    )
    ap.add_argument("--catalog", type=Path, default=None, help="Path to shots_catalog.tsv")
    ap.add_argument("--broll", type=Path, default=None, help="Path to broll_bank.tsv")
    ap.add_argument("--text", default=None, help="Case-insensitive keyword match across descriptions/notes")
    ap.add_argument("--who", default=None, help="Filter by character name")
    ap.add_argument("--category", default=None, help="Filter B-roll by category")
    ap.add_argument("--scale", default=None, help="Filter by shot scale (EWS, WS, MS, MCU, CU, ECU)")
    ap.add_argument("--min-dur", type=float, default=0.0, help="Minimum shot duration in seconds")
    ap.add_argument("--max-spoiler-s", type=float, default=None, help="Exclude shots above this spoiler ceiling")
    ap.add_argument("--include-unusable", action="store_true", help="Include dark/short scene shots")
    ap.add_argument("--json", action="store_true", help="Emit JSON results")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if not args.catalog and not args.broll:
        ap.error("Pass at least one of --catalog or --broll")

    rows = query_shots(
        args.catalog,
        args.broll,
        text=args.text,
        who=args.who,
        category=args.category,
        scale=args.scale,
        min_dur=args.min_dur,
        max_spoiler_s=args.max_spoiler_s,
        only_usable=not args.include_unusable,
    )
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows:
        desc = r.get("action") or r.get("visual") or r.get("note") or ""
        print(
            f"[{r['tier']}] {r['ref']:>5}  {float(r['start']):7.2f}-{float(r['end']):7.2f}s "
            f"({float(r['duration']):.2f}s)  who={r.get('who', '')}  {desc}"
        )
    print(f"Total: {len(rows)} match(es)")
    return 0
