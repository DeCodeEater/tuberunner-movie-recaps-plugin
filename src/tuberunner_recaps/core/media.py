"""Shared stdlib, ffprobe/ffmpeg, and iGPU hardware-offload utilities."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path
from typing import Any, Sequence

__all__ = [
    "frame_count",
    "has_tool",
    "hwaccel_input_args",
    "load_json",
    "parse_fps",
    "probe_media",
    "run_cmd",
    "run_ffmpeg_decode",
    "save_json",
    "timeline_video_spans",
    "transcode_review_proxy",
]

_STANDARD_FPS = (
    (23.976, Fraction(24000, 1001)),
    (24.0, Fraction(24, 1)),
    (25.0, Fraction(25, 1)),
    (29.97, Fraction(30000, 1001)),
    (30.0, Fraction(30, 1)),
    (50.0, Fraction(50, 1)),
    (59.94, Fraction(60000, 1001)),
    (60.0, Fraction(60, 1)),
)


def has_tool(name: str) -> str | None:
    return shutil.which(name)


def run_cmd(
    cmd: Sequence[str | Path],
    *,
    timeout: float | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [str(p) for p in cmd],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[:500]
        raise RuntimeError(f"Command failed ({result.returncode}): {cmd[0]}: {detail}")
    return result


def hwaccel_input_args() -> list[str]:
    """Return ffmpeg input hardware-acceleration flags, unless disabled via env."""
    if os.environ.get("TUBERUNNER_NO_HWACCEL") == "1":
        return []
    if os.name == "nt":
        return ["-hwaccel", "d3d11va"]
    return ["-hwaccel", "auto"]


def run_ffmpeg_decode(
    args_after_hwaccel: Sequence[str | Path],
    *,
    timeout: float | None = None,
    check: bool = False,
    binary: bool = False,
) -> subprocess.CompletedProcess[Any]:
    """Run ffmpeg decode with hardware acceleration, retrying once in software on failure."""
    tail = [str(p) for p in args_after_hwaccel]
    hw_args = hwaccel_input_args()

    def _exec(cmd: list[str]) -> subprocess.CompletedProcess[Any]:
        if binary:
            return subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout,
            )
        return subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    res = _exec(["ffmpeg", "-hide_banner", *hw_args, *tail])
    if res.returncode != 0 and hw_args:
        res = _exec(["ffmpeg", "-hide_banner", *tail])

    if check and res.returncode != 0:
        raw_err = res.stderr if isinstance(res.stderr, str) else (res.stderr or b"").decode("utf-8", errors="replace")
        raw_out = res.stdout if isinstance(res.stdout, str) else (res.stdout or b"").decode("utf-8", errors="replace")
        detail = (raw_err or raw_out or "").strip()[:500]
        raise RuntimeError(f"Command failed ({res.returncode}): ffmpeg: {detail}")
    return res


def transcode_review_proxy(
    video: Path,
    out_mp4: Path,
    *,
    start: float | None = None,
    end: float | None = None,
    height: int = 540,
    fps: int = 20,
) -> Path:
    """Transcode a lightweight review proxy using QSV -> MediaFoundation -> libx264 fallback."""
    if not has_tool("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    seek_args: list[str] = []
    if start is not None and start > 0:
        seek_args.extend(["-ss", f"{start:.3f}"])
    dur_args: list[str] = []
    if end is not None:
        s_val = max(0.0, float(start or 0.0))
        if end > s_val:
            dur_args.extend(["-t", f"{end - s_val:.3f}"])

    base_vf = f"scale=-2:{int(height)},fps={int(fps)}"
    attempts: list[tuple[str, list[str], list[str], str]] = [
        ("h264_qsv", hwaccel_input_args(), ["-c:v", "h264_qsv", "-global_quality", "28"], f"{base_vf},format=nv12"),
        ("h264_mf", [], ["-c:v", "h264_mf", "-q:v", "28"], f"{base_vf},format=yuv420p"),
        ("libx264", [], ["-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p"], base_vf),
    ]
    last_err = ""
    for enc_name, pre_args, enc_args, vf in attempts:
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *pre_args,
            *seek_args,
            "-i",
            str(video),
            *dur_args,
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-vf",
            vf,
            *enc_args,
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            str(out_mp4),
        ]
        res = run_cmd(cmd)
        if res.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 0:
            return out_mp4
        last_err = f"{enc_name}: {(res.stderr or '').strip()[:300]}"
    raise RuntimeError(f"All encoders failed for review proxy {out_mp4.name}: {last_err}")


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: str | Path, payload: Any) -> Path:
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=dest.parent,
            prefix=f".{dest.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, dest)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dest


def parse_fps(value: Any, default: Fraction = Fraction(30, 1)) -> Fraction:
    if isinstance(value, Fraction):
        return value if value > 0 else default
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value, 1) if 0 < value <= 240 else default
    if isinstance(value, str):
        text = value.strip()
        if "/" in text:
            num_s, den_s = text.split("/", 1)
            try:
                num, den = int(num_s), int(den_s)
                if num > 0 and den > 0:
                    return Fraction(num, den)
            except ValueError:
                pass
        if text.isdigit():
            iv = int(text)
            return Fraction(iv, 1) if 0 < iv <= 240 else default
        try:
            value = float(text)
        except ValueError:
            return default
    try:
        flt = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(flt) or not (0 < flt <= 240):
        return default
    if abs(flt - round(flt)) < 1e-6:
        return Fraction(int(round(flt)), 1)
    nearest_nom, nearest_frac = min(_STANDARD_FPS, key=lambda item: abs(flt - item[0]))
    if abs(flt - nearest_nom) <= 0.05:
        return nearest_frac
    return Fraction(flt).limit_denominator(1001)


def frame_count(duration_s: float, fps: Fraction) -> int:
    dur = float(duration_s)
    return 0 if dur <= 0 else max(1, int(round(dur * float(fps))))


def timeline_video_spans(
    timeline: dict[str, Any], *, default_fps: Any = None
) -> tuple[list[dict[str, Any]], float]:
    spans: list[dict[str, Any]] = []
    cursor = 0.0
    fps = parse_fps((timeline.get("canvas") or {}).get("fps"), default=parse_fps(default_fps))
    for idx, clip in enumerate(timeline.get("video") or ()):
        src_in, src_out = float(clip["in"]), float(clip["out"])
        speed = float(clip.get("speed") or 1.0)
        if not 0.5 <= speed <= 2.0:
            raise ValueError(f"Video clip {clip.get('id', idx)} speed {speed} outside [0.5, 2.0]")
        dur = (src_out - src_in) / speed
        if dur <= 0:
            raise ValueError(f"Video clip {clip.get('id', idx)} has non-positive duration")
        out_dur = frame_count(dur, fps) / float(fps)
        spans.append(
            {
                "index": idx,
                "id": clip.get("id", f"v{idx + 1}"),
                "source": clip["source"],
                "in": src_in,
                "out": src_out,
                "duration": dur,
                "speed": speed,
                "timeline_start": round(cursor, 6),
                "timeline_end": round(cursor + out_dur, 6),
                "clip": clip,
            }
        )
        cursor += out_dur
    return spans, round(cursor, 6)


def _pos_float(val: Any) -> float | None:
    try:
        flt = float(val)
        return flt if math.isfinite(flt) and flt > 0 else None
    except (TypeError, ValueError):
        return None


def probe_media(path: str | Path) -> dict[str, Any]:
    media_path = Path(path)
    if not media_path.is_file():
        raise FileNotFoundError(f"Media file not found: {media_path}")
    if not has_tool("ffprobe"):
        raise RuntimeError("ffprobe not found on PATH")
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ],
        check=True,
    )
    raw = json.loads(res.stdout)
    fmt, streams = raw.get("format") or {}, raw.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    sub_streams = [
        {
            "index": s.get("index"),
            "codec_name": s.get("codec_name"),
            "language": (s.get("tags") or {}).get("language"),
        }
        for s in streams
        if s.get("codec_type") == "subtitle"
    ]
    duration_s = next(
        (
            v
            for cand in (
                fmt.get("duration"),
                (v_stream or {}).get("duration"),
                (a_stream or {}).get("duration"),
            )
            if (v := _pos_float(cand)) is not None
        ),
        0.0,
    )

    info: dict[str, Any] = {
        "path": str(media_path),
        "format_name": fmt.get("format_name"),
        "size_bytes": media_path.stat().st_size,
        "duration_s": round(duration_s, 4),
        "has_video": v_stream is not None,
        "has_audio": a_stream is not None,
        "subtitle_streams": sub_streams,
    }
    if v_stream is not None:
        avg_r = v_stream.get("avg_frame_rate")
        fps_frac = parse_fps(
            avg_r if avg_r not in (None, "", "0/0", "0/1") else v_stream.get("r_frame_rate")
        )
        info.update(
            {
                "width": int(v_stream.get("width") or 0),
                "height": int(v_stream.get("height") or 0),
                "fps": round(float(fps_frac), 3),
                "fps_rational": f"{fps_frac.numerator}/{fps_frac.denominator}",
                "codec_name": v_stream.get("codec_name"),
            }
        )
    if a_stream is not None:
        info.update(
            {
                "audio_codec": a_stream.get("codec_name"),
                "sample_rate": int(a_stream.get("sample_rate") or 0),
                "channels": int(a_stream.get("channels") or 0),
                "audio_duration_s": round(_pos_float(a_stream.get("duration")) or duration_s, 4),
            }
        )
    return info
