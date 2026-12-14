"""Self-contained frame extraction and scdet cut-detection helpers."""

from __future__ import annotations

import bisect
import re
from pathlib import Path

from tuberunner_recaps.core.media import has_tool, run_cmd, run_ffmpeg_decode

__all__ = [
    "SCORE_FLOOR",
    "_escape_drawtext",
    "_extract_single_frame",
    "_probe_font",
    "detect_cuts",
    "parse_scdet",
]

DEFAULT_HARD_SCORE, DEFAULT_SOFT_SCORE = 10.0, 4.0
ISOLATION_RATIO, ISOLATION_WINDOW_S, SCORE_FLOOR = 2.0, 0.3, 2.0
EDGE_S = 0.05

_SCDET_RE = re.compile(
    r"lavfi\.scd\.score\s*[:=]\s*(-?\d+(?:\.\d+)?)\s*,?\s*lavfi\.scd\.time\s*[:=]\s*(-?\d+(?:\.\d+)?)"
)

_FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
)


def _probe_font() -> str | None:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    fc_match = has_tool("fc-match")
    if fc_match:
        try:
            res = run_cmd([fc_match, "-f", "%{file}", "sans"], timeout=10)
            path = (res.stdout or "").strip()
            if res.returncode == 0 and path and Path(path).is_file():
                return path
        except Exception:
            return None
    return None


def _escape_drawtext(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _extract_single_frame(
    video: Path,
    t_s: float,
    out_img: Path,
    *,
    width: int | None = None,
    height: int | None = None,
    crop: tuple[int, int, int, int] | None = None,
    label: str | None = None,
    font_path: str | None = None,
) -> bool:
    """Extract one frame via fast input seek + hwaccel decode; falls back to unlabelled if drawtext fails."""
    filters: list[str] = []
    if crop is not None:
        x, y, w, h = crop
        filters.append(f"crop={w}:{h}:{x}:{y}")
    if width and width > 0 and height and height > 0:
        filters.append(f"scale={int(width)}:{int(height)}")
    elif width and width > 0:
        filters.append(f"scale={int(width)}:-2")
    elif height and height > 0:
        filters.append(f"scale=-2:{int(height)}")

    if label and font_path:
        esc_font = _escape_drawtext(font_path)
        esc_txt = _escape_drawtext(label)
        dt = (
            f"drawtext=fontfile='{esc_font}':text='{esc_txt}':x=6:y=6:"
            "fontsize=16:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
        )
        vf = ",".join([*filters, dt])
        res = run_ffmpeg_decode(
            [
                "-y",
                "-loglevel",
                "error",
                "-ss",
                f"{max(0.0, t_s):.4f}",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-vf",
                vf,
                "-q:v",
                "3",
                str(out_img),
            ]
        )
        if res.returncode == 0 and out_img.is_file() and out_img.stat().st_size > 0:
            return True

    args: list[str] = [
        "-y",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, t_s):.4f}",
        "-i",
        str(video),
        "-frames:v",
        "1",
    ]
    if filters:
        args.extend(["-vf", ",".join(filters)])
    args.extend(["-q:v", "3", str(out_img)])
    run_ffmpeg_decode(args, check=True)
    return False


def parse_scdet(stderr: str, duration: float | None = None) -> list[list[float]]:
    """Extract sorted [time_s, score] pairs from ffmpeg scdet stderr."""
    scores: dict[float, float] = {}
    for match in _SCDET_RE.finditer(stderr or ""):
        score, t = float(match.group(1)), round(float(match.group(2)), 3)
        if t <= EDGE_S or (duration is not None and t >= duration - EDGE_S):
            continue
        scores[t] = max(score, scores.get(t, score))
    return [[t, round(scores[t], 3)] for t in sorted(scores)]


def _side_peaks(series: list[list[float]], times: list[float], idx: int, adjacent: float) -> float:
    t = series[idx][0]
    lo = bisect.bisect_left(times, t - ISOLATION_WINDOW_S - 1e-9)
    hi = bisect.bisect_right(times, t + ISOLATION_WINDOW_S + 1e-9)
    before = max((v for u, v in series[lo:idx] if t - u > adjacent), default=0.0)
    after = max((v for u, v in series[idx + 1 : hi] if u - t > adjacent), default=0.0)
    return max(before, after)


def detect_cuts(
    scores: list[list[float]],
    fps: float | None,
    *,
    hard: float = DEFAULT_HARD_SCORE,
    soft: float = DEFAULT_SOFT_SCORE,
) -> tuple[list[float], list[list[float]]]:
    """Return (cut_times_s, review_windows) using hard + isolated-soft scdet thresholds."""
    adjacent = 1.5 / fps if fps else 0.06
    times = [t for t, _ in scores]
    cuts: list[tuple[float, float]] = []
    suppressed: list[float] = []
    for idx, (t, score) in enumerate(scores):
        if score < soft:
            continue
        if score < hard and score < ISOLATION_RATIO * _side_peaks(scores, times, idx, adjacent):
            suppressed.append(t)
            continue
        if cuts and t - cuts[-1][0] <= adjacent:
            if score > cuts[-1][1]:
                cuts[-1] = (t, score)
            continue
        cuts.append((t, score))
    cut_times = [t for t, _ in cuts]
    windows: list[list[float]] = []
    for t in sorted(set(suppressed)):
        if any(abs(t - c) <= adjacent for c in cut_times):
            continue
        if windows and t - windows[-1][1] <= 0.5:
            windows[-1][1] = t
        else:
            windows.append([t, t])
    return cut_times, windows
