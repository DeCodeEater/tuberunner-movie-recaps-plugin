"""SRT/WebVTT subtitle parsing and SRT serialization."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence

__all__ = ["parse_srt", "seconds_to_srt_time", "write_srt"]

_SRT_TIME_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})"
)
_TRAILING_PUNCT = "。，、；：,.;:"


def seconds_to_srt_time(seconds: float) -> str:
    """Format seconds as `HH:MM:SS,mmm` using Decimal flooring."""
    total_ms = int(Decimal(str(max(0.0, float(seconds)))) * 1000)
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _parse_ts(h: str | None, m: str, s: str, ms: str) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_srt(path: str | Path) -> list[dict[str, Any]]:
    """Parse an SRT or WebVTT file into `[{"start", "end", "text"}]`."""
    raw = Path(path).read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
    cues: list[dict[str, Any]] = []
    for block in re.split(r"\r?\n\s*\r?\n", raw.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines or lines[0].upper().startswith("WEBVTT"):
            continue
        ts_idx = next((i for i, line in enumerate(lines) if _SRT_TIME_RE.search(line)), None)
        match = _SRT_TIME_RE.search(lines[ts_idx]) if ts_idx is not None else None
        if not match or ts_idx is None:
            continue
        start, end = _parse_ts(*match.groups()[:4]), _parse_ts(*match.groups()[4:])
        text = "\n".join(lines[ts_idx + 1 :]).strip()
        if text and end > start:
            cues.append({"start": round(start, 4), "end": round(end, 4), "text": text})
    return cues


def write_srt(
    cues: Sequence[dict[str, Any]],
    out_path: str | Path,
    *,
    strip_trailing_punct: bool = False,
) -> Path:
    """Write cues to a UTF-8 SRT file."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    idx = 0
    for cue in cues:
        text = str(cue.get("text") or "").strip()
        start, end = float(cue["start"]), float(cue["end"])
        if not text or end <= start:
            continue
        if strip_trailing_punct:
            text = text.rstrip(_TRAILING_PUNCT)
        idx += 1
        lines.extend(
            [str(idx), f"{seconds_to_srt_time(start)} --> {seconds_to_srt_time(end)}", text, ""]
        )
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
