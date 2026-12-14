"""Split a movie into N parts at dialogue-free pauses with time-shifted subtitles.

Zero-LLM-quota design: resolves local/embedded subtitles first (with optional
OpenSubtitles fallback), finds dialogue-free gaps from subtitle timestamps,
snaps cuts to keyframes in stream-copy mode (or exact midpoints / silence-refined
moments with --reencode), and writes per-part .srt files plus manifest.json.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

from tuberunner_recaps.core.media import has_tool, probe_media, run_cmd, save_json
from tuberunner_recaps.core.subtitles import parse_srt, write_srt

__all__ = [
    "CutDecision",
    "DialogueGap",
    "PartPlan",
    "build_parser",
    "cut_part",
    "find_dialogue_gaps",
    "main",
    "plan_cuts",
    "probe_keyframes_in_window",
    "probe_silence_in_window",
    "resolve_subtitles",
    "slice_subtitles",
    "split_movie",
]

TEXT_SUBTITLE_CODECS = frozenset({"subrip", "srt", "ass", "ssa", "mov_text", "webvtt", "text"})
_LANG_ALIASES: dict[str, tuple[str, ...]] = {
    "en": ("en", "eng", "english"),
    "es": ("es", "spa", "spanish"),
    "fr": ("fr", "fre", "fra", "french"),
    "de": ("de", "ger", "deu", "german"),
    "it": ("it", "ita", "italian"),
    "pt": ("pt", "por", "portuguese"),
    "ja": ("ja", "jpn", "japanese"),
    "ko": ("ko", "kor", "korean"),
    "zh": ("zh", "chi", "zho", "chinese"),
}
_SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


@dataclass(frozen=True)
class DialogueGap:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)

    @property
    def midpoint(self) -> float:
        return (self.start + self.end) / 2.0


@dataclass(frozen=True)
class CutDecision:
    index: int
    target: float
    cut_time: float
    gap_start: float
    gap_end: float
    gap_duration: float
    method: str


@dataclass(frozen=True)
class PartPlan:
    part_number: int
    start: float
    end: float
    duration: float
    video_path: str
    srt_path: str
    subtitle_count: int
    cut_in_gap_duration: float | None


KeyframeProbeFn = Callable[[float, float], list[float]]
SilenceProbeFn = Callable[[float, float], list[tuple[float, float]]]


def _lang_matches(stream_lang: str | None, target_lang: str) -> bool:
    if not stream_lang:
        return False
    norm = stream_lang.strip().lower()
    t = target_lang.strip().lower()
    if norm == t:
        return True
    aliases = _LANG_ALIASES.get(t[:2], (t,))
    return norm in aliases or norm[:2] == t[:2]


def _sidecar_candidates(video: Path, lang: str) -> list[Path]:
    cands = [
        video.with_suffix(".srt"),
        video.with_name(f"{video.stem}.{lang}.srt"),
    ]
    for alias in _LANG_ALIASES.get(lang.lower()[:2], ()):
        cands.append(video.with_name(f"{video.stem}.{alias}.srt"))
    seen: set[Path] = set()
    unique: list[Path] = []
    for cand in cands:
        if cand not in seen:
            seen.add(cand)
            unique.append(cand)
    return unique


def resolve_subtitles(
    video: Path,
    *,
    srt_path: Path | None = None,
    lang: str = "en",
    extract_dir: Path | None = None,
    title: str | None = None,
    year: int | None = None,
    imdb_id: str | None = None,
    no_opensubtitles: bool = False,
    subtitle_streams: Sequence[dict[str, Any]] | None = None,
) -> tuple[Path, str]:
    """Resolve subtitles locally (explicit -> sidecar -> embedded) or via OpenSubtitles."""
    if srt_path is not None:
        if not srt_path.is_file():
            raise FileNotFoundError(f"Subtitle file not found: {srt_path}")
        if not parse_srt(srt_path):
            raise RuntimeError(f"Subtitle file has no valid cues: {srt_path}")
        return srt_path, "explicit"

    for cand in _sidecar_candidates(video, lang):
        if cand.is_file() and parse_srt(cand):
            return cand, "sidecar"

    streams = list(subtitle_streams) if subtitle_streams is not None else list(probe_media(video).get("subtitle_streams") or [])
    text_streams = [
        s for s in streams
        if str(s.get("codec_name") or "").lower() in TEXT_SUBTITLE_CODECS
    ]
    if text_streams:
        chosen = next((s for s in text_streams if _lang_matches(s.get("language"), lang)), text_streams[0])
        dest_dir = extract_dir if extract_dir is not None else Path(tempfile.mkdtemp(prefix="tuberunner_subs_"))
        dest_dir.mkdir(parents=True, exist_ok=True)
        out_srt = dest_dir / "_source.srt"
        if not has_tool("ffmpeg"):
            raise RuntimeError("ffmpeg not found on PATH; cannot extract embedded subtitles")
        run_cmd(
            ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-map", f"0:{chosen['index']}", "-c:s", "srt", str(out_srt)],
            check=True,
        )
        if out_srt.is_file() and parse_srt(out_srt):
            return out_srt, "embedded"

    if no_opensubtitles:
        raise RuntimeError(
            f"No local or embedded subtitles found for {video.name} and OpenSubtitles fallback is disabled (--no-opensubtitles)."
        )

    if not os.environ.get("OPENSUBTITLES_API_KEY"):
        raise RuntimeError(
            f"No local or embedded subtitles found for {video.name}, and OPENSUBTITLES_API_KEY is not set. "
            "Pass --srt <file.srt>, place a sidecar .srt next to the movie, or set OPENSUBTITLES_API_KEY in .env."
        )

    from tuberunner_recaps.ingest.opensubtitles import main as opensubtitles_main

    dest_dir = extract_dir if extract_dir is not None else Path(tempfile.mkdtemp(prefix="tuberunner_subs_"))
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_srt = dest_dir / "_source.srt"
    dl_args = ["download"]
    if title:
        dl_args.append(title)
    dl_args.extend(["--video", str(video), "--lang", lang, "--out", str(out_srt), "--force"])
    if year is not None:
        dl_args.extend(["--year", str(year)])
    if imdb_id:
        dl_args.extend(["--imdb", imdb_id])

    rc = opensubtitles_main(dl_args)
    if rc != 0 or not out_srt.is_file() or not parse_srt(out_srt):
        raise RuntimeError(
            f"OpenSubtitles fallback failed to fetch subtitles for {video.name}. "
            "Pass --srt <file.srt> or --title/--year/--imdb."
        )
    return out_srt, "opensubtitles"


def find_dialogue_gaps(cues: Sequence[dict[str, Any]], duration: float) -> list[DialogueGap]:
    """Return sorted dialogue-free intervals within [0, duration]."""
    if duration <= 0:
        return []
    intervals: list[tuple[float, float]] = []
    for cue in sorted(cues, key=lambda c: (float(c["start"]), float(c["end"]))):
        s = max(0.0, min(duration, float(cue["start"])))
        e = max(0.0, min(duration, float(cue["end"])))
        if e <= s:
            continue
        if intervals and s <= intervals[-1][1]:
            intervals[-1] = (intervals[-1][0], max(intervals[-1][1], e))
        else:
            intervals.append((s, e))

    gaps: list[DialogueGap] = []
    cursor = 0.0
    for s, e in intervals:
        if s > cursor:
            gaps.append(DialogueGap(start=round(cursor, 4), end=round(s, 4)))
        cursor = max(cursor, e)
    if duration > cursor:
        gaps.append(DialogueGap(start=round(cursor, 4), end=round(duration, 4)))
    return gaps


def probe_keyframes_in_window(video: Path, start: float, end: float) -> list[float]:
    """Query keyframe timestamps inside [start, end] using targeted ffprobe read_intervals."""
    if not has_tool("ffprobe"):
        raise RuntimeError("ffprobe not found on PATH")
    win_start = max(0.0, start)
    win_len = max(0.1, end - win_start)
    res = run_cmd([
        "ffprobe", "-v", "error",
        "-read_intervals", f"{win_start:.3f}%+{win_len:.3f}",
        "-skip_frame", "nokey",
        "-select_streams", "v:0",
        "-show_entries", "frame=pts_time",
        "-of", "csv=p=0",
        str(video),
    ])
    if res.returncode != 0:
        return []
    kfs: set[float] = set()
    for line in res.stdout.splitlines():
        token = line.strip().rstrip(",")
        if not token:
            continue
        try:
            ts = float(token)
        except ValueError:
            continue
        if win_start <= ts <= end:
            kfs.add(round(ts, 4))
    return sorted(kfs)


def probe_silence_in_window(
    video: Path,
    start: float,
    end: float,
    *,
    noise_db: float = -35.0,
    min_dur: float = 0.25,
) -> list[tuple[float, float]]:
    """Run ffmpeg silencedetect on [start, end] only and return absolute silence intervals."""
    if not has_tool("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH")
    win_start = max(0.0, start)
    win_len = max(0.1, end - win_start)
    res = run_cmd([
        "ffmpeg", "-v", "info",
        "-ss", f"{win_start:.3f}",
        "-t", f"{win_len:.3f}",
        "-i", str(video),
        "-vn",
        "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_dur:.2f}",
        "-f", "null", "-",
    ])
    silences: list[tuple[float, float]] = []
    cur_start: float | None = None
    for line in res.stderr.splitlines():
        m_s = _SILENCE_START_RE.search(line)
        if m_s:
            cur_start = win_start + float(m_s.group(1))
            continue
        m_e = _SILENCE_END_RE.search(line)
        if m_e:
            s_abs = cur_start if cur_start is not None else win_start
            e_abs = min(end, win_start + float(m_e.group(1)))
            if e_abs > s_abs:
                silences.append((round(s_abs, 4), round(e_abs, 4)))
            cur_start = None
    if cur_start is not None and end > cur_start:
        silences.append((round(cur_start, 4), round(end, 4)))
    return silences


def _clip_gaps_to_window(gaps: Sequence[DialogueGap], win_start: float, win_end: float) -> list[DialogueGap]:
    clipped: list[DialogueGap] = []
    for gap in gaps:
        if gap.end <= win_start or gap.start >= win_end:
            continue
        s = max(win_start, gap.start)
        e = min(win_end, gap.end)
        if e > s:
            clipped.append(DialogueGap(start=round(s, 4), end=round(e, 4)))
    return clipped


def _pick_best_gap(pool: Sequence[DialogueGap], target: float) -> DialogueGap:
    return min(pool, key=lambda g: (abs(g.midpoint - target), -g.duration))


def plan_cuts(
    duration: float,
    cues: Sequence[dict[str, Any]],
    *,
    parts: int = 10,
    window: float = 60.0,
    min_gap: float = 1.0,
    reencode: bool = False,
    refine_silence: bool = False,
    keyframe_probe_fn: KeyframeProbeFn | None = None,
    silence_probe_fn: SilenceProbeFn | None = None,
) -> list[CutDecision]:
    """Plan `parts - 1` dialogue-free cut timestamps near each 1/parts boundary."""
    if parts < 1:
        raise ValueError("parts must be >= 1")
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if parts == 1:
        return []

    gaps = find_dialogue_gaps(cues, duration)
    decisions: list[CutDecision] = []
    prev_cut = 0.0

    for idx in range(1, parts):
        target = round(duration * idx / parts, 4)
        min_bound = prev_cut + 1.0
        max_bound = duration - max(1.0, (parts - idx) * 0.5)
        if max_bound <= min_bound:
            cut_t = round(prev_cut + (duration - prev_cut) / (parts - idx + 1), 4)
            decisions.append(CutDecision(idx, target, cut_t, cut_t, cut_t, 0.0, "fallback_target"))
            prev_cut = cut_t
            continue

        win_start = max(min_bound, target - window)
        win_end = min(max_bound, target + window)
        if win_end <= win_start:
            win_start, win_end = min_bound, max_bound

        clipped = _clip_gaps_to_window(gaps, win_start, win_end)
        preferred = [g for g in clipped if g.duration >= min_gap]
        pool = preferred if preferred else clipped

        if not pool:
            cut_t = round(min(max_bound, max(min_bound, target)), 4)
            decisions.append(CutDecision(idx, target, cut_t, cut_t, cut_t, 0.0, "fallback_target"))
            prev_cut = cut_t
            continue

        chosen: CutDecision | None = None
        if not reencode and keyframe_probe_fn is not None:
            kfs = [kf for kf in keyframe_probe_fn(win_start, win_end) if win_start <= kf <= win_end]
            kf_matches: list[tuple[float, DialogueGap, bool]] = []
            for kf in kfs:
                for gap in pool:
                    if gap.start <= kf <= gap.end:
                        margin_ok = (kf >= gap.start + 0.05 and kf <= gap.end - 0.05) if gap.duration >= 0.2 else True
                        kf_matches.append((kf, gap, margin_ok))
            if kf_matches:
                kf, gap, _ = min(
                    kf_matches,
                    key=lambda item: (
                        0 if item[2] else 1,
                        abs(item[0] - target),
                        -item[1].duration,
                    ),
                )
                chosen = CutDecision(
                    index=idx,
                    target=target,
                    cut_time=round(kf, 4),
                    gap_start=gap.start,
                    gap_end=gap.end,
                    gap_duration=round(gap.duration, 4),
                    method="keyframe_in_gap",
                )

        if chosen is None:
            best_gap = _pick_best_gap(pool, target)
            cut_t = best_gap.midpoint
            method = "gap_midpoint" if reencode else "gap_midpoint_no_kf"
            if refine_silence and silence_probe_fn is not None and best_gap.duration >= 0.3:
                silences = silence_probe_fn(best_gap.start, best_gap.end)
                if silences:
                    s_start, s_end = max(silences, key=lambda iv: iv[1] - iv[0])
                    cut_t = (s_start + s_end) / 2.0
                    method = "silence_in_gap"
            chosen = CutDecision(
                index=idx,
                target=target,
                cut_time=round(cut_t, 4),
                gap_start=best_gap.start,
                gap_end=best_gap.end,
                gap_duration=round(best_gap.duration, 4),
                method=method,
            )

        decisions.append(chosen)
        prev_cut = chosen.cut_time

    return decisions


def slice_subtitles(
    cues: Sequence[dict[str, Any]],
    part_start: float,
    part_end: float,
) -> list[dict[str, Any]]:
    """Slice and time-shift subtitle cues for [part_start, part_end] so part starts at 0.0."""
    part_dur = max(0.0, part_end - part_start)
    sliced: list[dict[str, Any]] = []
    for cue in cues:
        s = float(cue["start"])
        e = float(cue["end"])
        if e <= part_start + 0.01 or s >= part_end - 0.01:
            continue
        rel_s = max(0.0, s - part_start)
        rel_e = min(part_dur, e - part_start)
        if rel_e - rel_s >= 0.02:
            sliced.append({"start": round(rel_s, 4), "end": round(rel_e, 4), "text": cue["text"]})
    return sliced


def _escape_ffmpeg_subtitles_path(path: Path) -> str:
    raw = str(path.resolve()).replace("\\", "/")
    raw = raw.replace(":", r"\:").replace("'", r"\'")
    return raw


def cut_part(
    video: Path,
    out_video: Path,
    start: float,
    end: float,
    *,
    has_audio: bool = True,
    part_srt: Path | None = None,
    has_subtitles: bool = False,
    reencode: bool = False,
    embed_subs: bool = False,
    burn_subs: bool = False,
) -> None:
    """Cut [start, end] from video using stream copy (default) or QSV-offloaded re-encode."""
    if not has_tool("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH")
    dur = max(0.05, end - start)
    out_video.parent.mkdir(parents=True, exist_ok=True)
    use_reencode = reencode or burn_subs

    if not use_reencode:
        cmd: list[str] = [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{start:.6f}",
            "-i", str(video),
            "-t", f"{dur:.6f}",
        ]
        if embed_subs and has_subtitles and part_srt is not None:
            cmd.extend(["-i", str(part_srt)])
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "0:a?"])
        if embed_subs and has_subtitles and part_srt is not None:
            sub_codec = "mov_text" if out_video.suffix.lower() == ".mp4" else "srt"
            cmd.extend(["-map", "1:0", "-c:v", "copy", "-c:a", "copy", "-c:s", sub_codec])
        else:
            cmd.extend(["-c", "copy"])
        cmd.extend(["-avoid_negative_ts", "make_zero", str(out_video)])
        run_cmd(cmd, check=True)
        return

    vf_parts: list[str] = []
    if burn_subs and has_subtitles and part_srt is not None:
        vf_parts.append(f"subtitles='{_escape_ffmpeg_subtitles_path(part_srt)}'")

    attempts: list[tuple[str, list[str], list[str]]] = [
        ("h264_qsv", ["-hwaccel", "d3d11va"], ["-c:v", "h264_qsv", "-global_quality", "22"]),
        ("h264_mf", [], ["-c:v", "h264_mf", "-q:v", "22"]),
        ("libx264", [], ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]),
    ]
    last_err: Exception | None = None
    for enc_name, pre_args, enc_args in attempts:
        cmd = ["ffmpeg", "-y", "-v", "error", *pre_args, "-ss", f"{start:.6f}", "-i", str(video), "-t", f"{dur:.6f}"]
        if embed_subs and has_subtitles and part_srt is not None:
            cmd.extend(["-i", str(part_srt)])
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "0:a?"])

        filters = list(vf_parts)
        if enc_name == "h264_qsv":
            filters.append("format=nv12")
        if filters:
            cmd.extend(["-vf", ",".join(filters)])

        cmd.extend(enc_args)
        if has_audio:
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        if embed_subs and has_subtitles and part_srt is not None:
            sub_codec = "mov_text" if out_video.suffix.lower() == ".mp4" else "srt"
            cmd.extend(["-map", "1:0", "-c:s", sub_codec])
        cmd.append(str(out_video))

        res = run_cmd(cmd)
        if res.returncode == 0:
            return
        last_err = RuntimeError(f"{enc_name} failed: {(res.stderr or '').strip()[:300]}")
    raise RuntimeError(f"All video encoders failed for {out_video.name}: {last_err}")


def split_movie(
    video_path: str | Path,
    *,
    parts: int = 10,
    out_dir: str | Path | None = None,
    srt_path: str | Path | None = None,
    lang: str = "en",
    window: float = 60.0,
    min_gap: float = 1.0,
    refine_silence: bool = False,
    reencode: bool = False,
    embed_subs: bool = False,
    burn_subs: bool = False,
    dry_run: bool = False,
    title: str | None = None,
    year: int | None = None,
    imdb_id: str | None = None,
    no_opensubtitles: bool = False,
) -> dict[str, Any]:
    """Split `video_path` into `parts` dialogue-free segments with per-part .srt files."""
    video = Path(video_path).resolve()
    if not video.is_file():
        raise FileNotFoundError(f"Video file not found: {video}")
    if parts < 1:
        raise ValueError("--parts must be >= 1")

    media = probe_media(video)
    duration = float(media["duration_s"])
    if duration <= 0:
        raise RuntimeError(f"Could not determine duration for {video}")
    has_audio = bool(media.get("has_audio", True))
    sub_streams = media.get("subtitle_streams") or []

    dest_dir = Path(out_dir).resolve() if out_dir is not None else video.parent / f"{video.stem}_parts"
    extract_dir = None if dry_run else dest_dir

    resolved_srt, sub_source = resolve_subtitles(
        video,
        srt_path=Path(srt_path).resolve() if srt_path is not None else None,
        lang=lang,
        extract_dir=extract_dir,
        title=title,
        year=year,
        imdb_id=imdb_id,
        no_opensubtitles=no_opensubtitles,
        subtitle_streams=sub_streams,
    )
    cues = parse_srt(resolved_srt)
    use_reencode = reencode or burn_subs

    cuts = plan_cuts(
        duration,
        cues,
        parts=parts,
        window=window,
        min_gap=min_gap,
        reencode=use_reencode,
        refine_silence=refine_silence,
        keyframe_probe_fn=(None if use_reencode else lambda s, e: probe_keyframes_in_window(video, s, e)),
        silence_probe_fn=(lambda s, e: probe_silence_in_window(video, s, e)) if refine_silence else None,
    )

    boundaries = [0.0, *(c.cut_time for c in cuts), duration]
    ext = ".mp4" if use_reencode else (video.suffix or ".mp4")
    width = max(2, len(str(parts)))

    part_plans: list[PartPlan] = []
    for idx in range(parts):
        p_num = idx + 1
        p_start = boundaries[idx]
        p_end = boundaries[idx + 1]
        stem = f"part_{p_num:0{width}d}"
        out_vid = dest_dir / f"{stem}{ext}"
        out_srt = dest_dir / f"{stem}.srt"
        part_cues = slice_subtitles(cues, p_start, p_end)
        gap_dur = cuts[idx].gap_duration if idx < len(cuts) else None

        if not dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
            write_srt(part_cues, out_srt)
            cut_part(
                video,
                out_vid,
                p_start,
                p_end,
                has_audio=has_audio,
                part_srt=out_srt,
                has_subtitles=bool(part_cues),
                reencode=use_reencode,
                embed_subs=embed_subs,
                burn_subs=burn_subs,
            )

        part_plans.append(
            PartPlan(
                part_number=p_num,
                start=round(p_start, 4),
                end=round(p_end, 4),
                duration=round(p_end - p_start, 4),
                video_path=str(out_vid),
                srt_path=str(out_srt),
                subtitle_count=len(part_cues),
                cut_in_gap_duration=gap_dur,
            )
        )

    manifest: dict[str, Any] = {
        "source_video": str(video),
        "subtitle_source": sub_source,
        "subtitle_file": str(resolved_srt),
        "total_duration": round(duration, 4),
        "parts_requested": parts,
        "mode": "reencode" if use_reencode else "stream_copy",
        "dry_run": dry_run,
        "cuts": [asdict(c) for c in cuts],
        "parts": [asdict(p) for p in part_plans],
    }
    if not dry_run:
        save_json(dest_dir / "manifest.json", manifest)
    return manifest


def _fmt_hms(seconds: float) -> str:
    total = int(round(max(0.0, seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recap split-movie",
        description="Split a movie into N parts at dialogue-free pauses with per-part subtitles (zero LLM quota).",
    )
    parser.add_argument("video", help="Path to the input movie/video file")
    parser.add_argument("--parts", type=int, default=10, help="Number of parts to split into (default: 10)")
    parser.add_argument("--out", default=None, help="Output directory (default: <video_stem>_parts)")
    parser.add_argument("--srt", default=None, help="Explicit .srt subtitle file (skips auto-detection)")
    parser.add_argument("--lang", default="en", help="Preferred subtitle language code (default: en)")
    parser.add_argument("--window", type=float, default=60.0, help="Search window +/- seconds around each boundary (default: 60)")
    parser.add_argument("--min-gap", type=float, default=1.0, help="Preferred minimum dialogue-free gap in seconds (default: 1.0)")
    parser.add_argument("--refine-silence", action="store_true", help="Refine cut point inside the gap using FFmpeg silencedetect")
    parser.add_argument("--reencode", action="store_true", help="Re-encode with Intel QSV (or fallback) for frame-exact cuts")
    parser.add_argument("--embed-subs", action="store_true", help="Soft-mux the part .srt inside each output video")
    parser.add_argument("--burn-subs", action="store_true", help="Hardcode subtitles into each part (implies --reencode)")
    parser.add_argument("--dry-run", action="store_true", help="Plan cuts and print summary without writing output files")
    parser.add_argument("--title", default=None, help="Movie title hint for OpenSubtitles fallback")
    parser.add_argument("--year", type=int, default=None, help="Release year hint for OpenSubtitles fallback")
    parser.add_argument("--imdb", default=None, help="IMDb ID hint (e.g. tt1675434) for OpenSubtitles fallback")
    parser.add_argument("--no-opensubtitles", action="store_true", help="Disable OpenSubtitles fallback if no local subtitles exist")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        manifest = split_movie(
            args.video,
            parts=args.parts,
            out_dir=args.out,
            srt_path=args.srt,
            lang=args.lang,
            window=args.window,
            min_gap=args.min_gap,
            refine_silence=args.refine_silence,
            reencode=args.reencode,
            embed_subs=args.embed_subs,
            burn_subs=args.burn_subs,
            dry_run=args.dry_run,
            title=args.title,
            year=args.year,
            imdb_id=args.imdb,
            no_opensubtitles=args.no_opensubtitles,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    tag = "[DRY RUN] " if manifest["dry_run"] else ""
    print(f"{tag}Split {Path(manifest['source_video']).name} ({_fmt_hms(manifest['total_duration'])}) into {manifest['parts_requested']} parts")
    print(f"  subtitles: {manifest['subtitle_source']} ({manifest['subtitle_file']})")
    print(f"  mode:      {manifest['mode']}")
    for part in manifest["parts"]:
        gap_str = f"gap={part['cut_in_gap_duration']:.2f}s" if part["cut_in_gap_duration"] is not None else "end"
        print(
            f"  part {part['part_number']:>2}: {_fmt_hms(part['start'])} -> {_fmt_hms(part['end'])} "
            f"({part['duration']:.1f}s) | cues={part['subtitle_count']:>4} | {gap_str} | {Path(part['video_path']).name}"
        )
    if not manifest["dry_run"] and manifest["parts"]:
        out_root = Path(manifest["parts"][0]["video_path"]).parent
        print(f"  manifest:  {out_root / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
