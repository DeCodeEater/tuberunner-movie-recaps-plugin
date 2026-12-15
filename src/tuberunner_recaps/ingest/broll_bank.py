"""Tier-1 global B-roll and motif bank parsing, validation, and TSV merging."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any, Sequence

__all__ = [
    "BROLL_CATEGORIES",
    "BROLL_COLS",
    "SHOT_SCALES",
    "collect_part_broll",
    "load_broll_bank",
    "write_broll_bank",
]

BROLL_COLS = [
    "broll_id",
    "part",
    "start",
    "end",
    "category",
    "who",
    "visual",
    "scale",
    "crop_x",
    "spoiler_after_s",
    "note",
]
BROLL_CATEGORIES = frozenset({"world", "spectacle", "action", "object", "reaction", "atmosphere"})
SHOT_SCALES = frozenset({"EWS", "WS", "MS", "MCU", "CU", "ECU"})

_EDGE_S = 1.0
_DARK_LUMA = 25.0
_DARK_SHARE = 0.5


def _parse_float(val: Any) -> float | None:
    if val is None:
        return None
    text = str(val).strip().rstrip("s").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_optional_int(val: Any) -> int | None:
    text = str(val or "").strip()
    if not text:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _md_broll_rows(text: str) -> list[dict[str, str]]:
    """Extract rows from a `## B-roll bank` markdown table if present."""
    heading = ""
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in [*text.splitlines(), ""]:
        if line.lstrip().startswith("|"):
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if header is None:
                header = [h.lower() for h in cells]
            elif not all(re.fullmatch(r":?-{2,}:?", x) for x in cells if x):
                if heading.startswith("b-roll bank"):
                    rows.append(dict(zip(header, cells + [""] * (len(header) - len(cells)))))
            continue
        if header is not None:
            header = None
        if m := re.match(r"#+\s+(.*)", line):
            heading = m.group(1).strip().lower()
    return rows


def collect_part_broll(
    part_num: int,
    part_start: float,
    part_end: float,
    part_md: Path,
    watch_dir: Path,
    *,
    luma_samples: Sequence[tuple[float, float]] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Collect and validate B-roll rows from part_NN.md and/or part_NN_broll.tsv."""
    raw_rows: list[dict[str, str]] = []
    if part_md.exists():
        raw_rows.extend(_md_broll_rows(part_md.read_text(encoding="utf-8")))

    part_tsv = watch_dir / f"part_{part_num:02d}_broll.tsv"
    if part_tsv.exists():
        with part_tsv.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                raw_rows.append({k.lower(): (v or "").strip() for k, v in r.items() if k})

    valid: list[dict[str, Any]] = []
    problems: list[str] = []
    for idx, raw in enumerate(raw_rows, 1):
        s = _parse_float(raw.get("start"))
        e = _parse_float(raw.get("end"))
        if s is None or e is None or s < 0 or e <= s:
            problems.append(f"part {part_num:02d} broll {idx}: bad times '{raw.get('start')}'-'{raw.get('end')}'")
            continue
        if s < part_start - _EDGE_S or e > part_end + _EDGE_S:
            problems.append(f"part {part_num:02d} broll {idx}: {s:.1f}-{e:.1f} s is outside the part")

        cat = str(raw.get("category") or "").strip().lower()
        if cat not in BROLL_CATEGORIES:
            problems.append(f"part {part_num:02d} broll {idx}: invalid category {cat!r}")
            continue

        scale = str(raw.get("scale") or "WS").strip().upper()
        if scale not in SHOT_SCALES:
            problems.append(f"part {part_num:02d} broll {idx}: invalid scale {scale!r}")
            continue

        crop_raw = str(raw.get("crop_x") or "").strip()
        crop_val = _parse_optional_int(crop_raw)
        if crop_raw and crop_val is None:
            problems.append(f"part {part_num:02d} broll {idx}: invalid crop_x {crop_raw!r}")
            continue

        spoiler_raw = str(raw.get("spoiler_after_s") or "").strip()
        if spoiler_raw:
            spoiler_val = _parse_float(spoiler_raw)
            if spoiler_val is None:
                problems.append(f"part {part_num:02d} broll {idx}: invalid spoiler_after_s {spoiler_raw!r}")
                continue
        else:
            spoiler_val = 0.0

        if luma_samples:
            vals = [v for t, v in luma_samples if s <= t < e]
            if vals and sum(v < _DARK_LUMA for v in vals) / len(vals) >= _DARK_SHARE:
                problems.append(
                    f"part {part_num:02d} broll {idx}: {s:.1f}-{e:.1f} s is too dark (mean luma {sum(vals) / len(vals):.1f})"
                )

        valid.append(
            {
                "part": f"{part_num:02d}",
                "start": f"{s:.3f}",
                "end": f"{e:.3f}",
                "_start": s,
                "_end": e,
                "category": cat,
                "who": str(raw.get("who") or "").strip(),
                "visual": str(raw.get("visual") or "").strip(),
                "scale": scale,
                "crop_x": str(crop_val) if crop_val is not None else "",
                "spoiler_after_s": f"{spoiler_val:.1f}",
                "note": str(raw.get("note") or "").strip(),
            }
        )
    return valid, problems


def write_broll_bank(entries: Sequence[dict[str, Any]], out_tsv: Path) -> dict[str, int]:
    """Sort entries, assign B001.. IDs, write broll_bank.tsv, and return category counts."""
    ordered = sorted(entries, key=lambda r: (float(r.get("_start", r["start"])), float(r.get("_end", r["end"]))))
    out_tsv.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with out_tsv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=BROLL_COLS, delimiter="\t")
        writer.writeheader()
        for idx, row in enumerate(ordered, 1):
            cat = str(row.get("category", "")).strip()
            counts[cat] = counts.get(cat, 0) + 1
            out_row = {col: row.get(col, "") for col in BROLL_COLS}
            out_row["broll_id"] = f"B{idx:03d}"
            writer.writerow(out_row)
    return counts


def load_broll_bank(tsv_path: Path) -> list[dict[str, str]]:
    """Load broll_bank.tsv rows as dicts."""
    if not tsv_path.is_file():
        return []
    with tsv_path.open(encoding="utf-8", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh, delimiter="\t")]
