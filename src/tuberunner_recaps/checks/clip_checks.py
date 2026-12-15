"""Film-recap clip checks: clip duration holds, duplicate source intervals, and same-shot rewinds."""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from tuberunner_recaps.core.media import load_json, timeline_video_spans
from tuberunner_recaps.core.profiles import ALLOWED_FORMATS, FormatProfile, resolve_format_profile

__all__ = [
    "MAX_CLIP_S",
    "_check_copyright_cuts",
    "_check_cut_straddles",
    "_check_dark_spans",
    "_check_duplicate_clips",
    "_check_plan_drift",
    "_check_policy_violations",
    "_check_rewinds",
    "_load_cuts",
    "_load_luma",
    "_resolve_check_policy",
    "check_timeline_clips",
    "main",
]

_CONTINUATION_S = 1 / 60  # half a frame at 30 fps: a gap this small means one clip split in two
MAX_CLIP_S = 2.0  # reference threshold for long-clip hold reporting

REWIND_MAX_BACK_S = 4.0  # without shot cuts: only short jumps back, likely inside one shot
REWIND_NEAR_S = 0.5  # without shot cuts: later clip must end near where earlier clip began
REWIND_MAX_BACK_WITH_CUTS_S = 10.0  # with shot cuts, pairs in different shots drop out
REWIND_WINDOW_CLIPS = 3  # how many clips ahead to compare


def _check_copyright_cuts(
    spans: Sequence[dict[str, Any]],
    max_clip_s: float = MAX_CLIP_S,
    min_gap_s: float = 1.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Report uninterrupted clips >= max_clip_s and contiguous same-source runs >= max_clip_s."""
    long_clips: list[dict[str, Any]] = []
    contiguous_runs: list[dict[str, Any]] = []
    max_src = 0.0
    max_tl = 0.0

    run_ids: list[str] = []
    run_source: str | None = None
    run_src_s = 0.0
    run_tl_s = 0.0
    prev_in = prev_out = 0.0

    def _flush_run() -> None:
        if len(run_ids) >= 2 and (run_src_s >= max_clip_s or run_tl_s >= max_clip_s):
            contiguous_runs.append(
                {
                    "ids": list(run_ids),
                    "source": run_source,
                    "run_src_s": round(run_src_s, 3),
                    "run_timeline_s": round(run_tl_s, 3),
                }
            )

    for s in spans:
        cid = str(s.get("id", ""))
        src = str(s.get("source", ""))
        src_in = float(s["in"])
        src_out = float(s["out"])
        src_dur = src_out - src_in
        tl_dur = float(s["duration"])
        max_src = max(max_src, src_dur)
        max_tl = max(max_tl, tl_dur)
        if src_dur >= max_clip_s or tl_dur >= max_clip_s:
            long_clips.append(
                {
                    "id": cid,
                    "src_duration_s": round(src_dur, 3),
                    "timeline_duration_s": round(tl_dur, 3),
                }
            )

        gap = src_in - prev_out
        if run_source == src and src_in > prev_in and gap < min_gap_s:
            run_ids.append(cid)
            run_src_s += src_dur
            run_tl_s += tl_dur
        else:
            _flush_run()
            run_ids = [cid]
            run_source = src
            run_src_s = src_dur
            run_tl_s = tl_dur
        prev_in, prev_out = src_in, src_out

    _flush_run()
    stats = {
        "max_src_clip_s": round(max_src, 3),
        "max_timeline_clip_s": round(max_tl, 3),
        "max_clip_limit_s": max_clip_s,
        "clips_ge_limit": len(long_clips),
        "contiguous_runs_ge_limit": len(contiguous_runs),
    }
    return long_clips, contiguous_runs, stats


def _check_duplicate_clips(
    spans: Sequence[dict[str, Any]],
    min_overlap_s: float = 0.15,
) -> list[dict[str, Any]]:
    """Detect any pair of spans sharing the same source with overlapping [in, out] intervals."""
    duplicates: list[dict[str, Any]] = []
    for i, a in enumerate(spans):
        a_src = str(a.get("source", ""))
        a_in, a_out = float(a["in"]), float(a["out"])
        a_ts = float(a.get("timeline_start", 0.0))
        for j in range(i + 1, len(spans)):
            b = spans[j]
            if str(b.get("source", "")) != a_src:
                continue
            overlap = min(a_out, float(b["out"])) - max(a_in, float(b["in"]))
            if overlap > min_overlap_s:
                duplicates.append(
                    {
                        "a_id": str(a.get("id", "")),
                        "b_id": str(b.get("id", "")),
                        "source": a_src,
                        "overlap_s": round(overlap, 3),
                        "adjacent": j == i + 1,
                        "gap_timeline_s": round(float(b.get("timeline_start", 0.0)) - a_ts, 2),
                    }
                )
    return duplicates


def _check_rewinds(
    spans: Sequence[dict[str, Any]],
    cuts: Sequence[float] | None = None,
    max_back_s: float | None = None,
    window: int = REWIND_WINDOW_CLIPS,
) -> list[dict[str, Any]]:
    """Warn when a clip jumps back into footage a clip shortly before it showed from the same shot."""
    cut_list = sorted(float(c) for c in cuts) if cuts else None
    reach = (
        max_back_s
        if max_back_s is not None
        else (REWIND_MAX_BACK_WITH_CUTS_S if cut_list else REWIND_MAX_BACK_S)
    )
    hits: list[dict[str, Any]] = []
    for i, a in enumerate(spans):
        a_in = float(a["in"])
        for j in range(i + 1, min(i + 1 + window, len(spans))):
            b = spans[j]
            if str(b.get("source", "")) != str(a.get("source", "")):
                continue
            b_in = float(b["in"])
            back = a_in - b_in
            if back <= _CONTINUATION_S or back > reach:
                continue
            if cut_list is not None:
                k = bisect.bisect_right(cut_list, b_in + _CONTINUATION_S)
                if k < len(cut_list) and cut_list[k] <= a_in + _CONTINUATION_S:
                    continue
            elif a_in - float(b["out"]) > REWIND_NEAR_S:
                continue
            hits.append(
                {
                    "a_id": str(a.get("id", "")),
                    "b_id": str(b.get("id", "")),
                    "back_s": round(back, 3),
                    "clips_apart": j - i,
                    "b_timeline_s": round(float(b.get("timeline_start", 0.0)), 3),
                    "cuts_checked": cut_list is not None,
                }
            )
    return hits


def _load_cuts(path: str | Path) -> list[float]:
    """Shot-cut times from a JSON file ({"cuts": [...]} or a list) or a text file of numbers."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return [float(x) for x in text.split()]
    return [float(x) for x in (data.get("cuts", []) if isinstance(data, dict) else data)]


def _load_luma(path: str | Path) -> list[tuple[float, float]]:
    """Load keyframe luma samples from luma.tsv."""
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return [(float(r["time"]), float(r["luma"])) for r in csv.DictReader(fh, delimiter="\t")]


def _check_cut_straddles(
    spans: Sequence[dict[str, Any]],
    cuts: Sequence[float] | None,
    *,
    edge_s: float = 0.04,
    allowed_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Report placed clips whose [in, out] interval straddles an internal camera cut."""
    if not cuts:
        return []
    cut_list = sorted(float(c) for c in cuts)
    hits: list[dict[str, Any]] = []
    for s in spans:
        cid = str(s.get("id", ""))
        if allowed_ids and cid in allowed_ids:
            continue
        s_in, s_out = float(s["in"]), float(s["out"])
        lo = bisect.bisect_right(cut_list, s_in + edge_s)
        hi = bisect.bisect_left(cut_list, s_out - edge_s)
        internal = [round(c, 3) for c in cut_list[lo:hi]]
        if internal:
            hits.append({"id": cid, "timeline_start": s.get("timeline_start", 0.0), "cuts": internal})
    return hits


def _check_dark_spans(
    spans: Sequence[dict[str, Any]],
    luma_samples: Sequence[tuple[float, float]] | None,
    *,
    dark_luma: float = 25.0,
    dark_share: float = 0.5,
) -> list[dict[str, Any]]:
    """Report placed clips whose source window is mostly under dark_luma."""
    if not luma_samples:
        return []
    hits: list[dict[str, Any]] = []
    for s in spans:
        s_in, s_out = float(s["in"]), float(s["out"])
        vals = [v for t, v in luma_samples if s_in <= t < s_out]
        if vals:
            frac = sum(v < dark_luma for v in vals) / len(vals)
            mean_v = sum(vals) / len(vals)
            if frac >= dark_share or mean_v < dark_luma:
                hits.append(
                    {
                        "id": str(s.get("id", "")),
                        "mean_luma": round(mean_v, 1),
                        "dark_share": round(frac, 2),
                    }
                )
    return hits


def _check_plan_drift(
    spans: Sequence[dict[str, Any]],
    plan: dict[str, Any],
    *,
    scope: str = "auto",
    max_drift_s: float = 0.12,
) -> dict[str, Any]:
    """Compare placed timeline spans against shot_plan.json clauses."""
    all_clauses = [c for c in (plan.get("clauses") or ()) if not c.get("rewrite_needed")]
    profile = resolve_format_profile(plan)
    hook_end = float(plan.get("hook_end_s") if plan.get("hook_end_s") is not None else profile.hook_end_s)
    hook_clauses = [c for c in all_clauses if float(c.get("timeline_start", 0.0)) < hook_end - 1e-6]

    if scope == "hook" or (scope == "auto" and len(spans) == len(hook_clauses) and len(hook_clauses) < len(all_clauses)):
        expected = hook_clauses
        resolved_scope = "hook"
    else:
        expected = all_clauses
        resolved_scope = "full"

    count_mismatch = len(spans) != len(expected)
    drifts: list[dict[str, Any]] = []
    allowed_cut_ids: set[str] = set()

    for span, cl in zip(spans, expected):
        cid = str(span.get("id", ""))
        if cl.get("allow_internal_cut"):
            allowed_cut_ids.add(cid)
        exp_tl_s = float(cl["timeline_start"])
        exp_tl_dur = float(cl["timeline_end"]) - exp_tl_s
        exp_src_in = float(cl["src_in"])

        tl_delta = abs(float(span.get("timeline_start", 0.0)) - exp_tl_s)
        dur_delta = abs(float(span.get("duration", 0.0)) - exp_tl_dur)
        src_delta = abs(float(span["in"]) - exp_src_in)
        if tl_delta > max_drift_s or dur_delta > max_drift_s or src_delta > max_drift_s:
            drifts.append(
                {
                    "id": cid,
                    "clause_id": str(cl.get("clause_id", "")),
                    "timeline_drift_s": round(tl_delta, 3),
                    "duration_drift_s": round(dur_delta, 3),
                    "source_in_drift_s": round(src_delta, 3),
                }
            )

    return {
        "scope": resolved_scope,
        "expected_count": len(expected),
        "actual_count": len(spans),
        "count_mismatch": count_mismatch,
        "drifts": drifts,
        "allowed_cut_ids": sorted(allowed_cut_ids),
    }


def _resolve_check_policy(
    *,
    plan: dict[str, Any] | None = None,
    fmt: str | None = None,
    warn_clip_s: float | None = None,
    hard_max_clip_s: float | None = None,
    min_source_gap_s: float | None = None,
    max_contiguous_run_s: float | None = None,
    forbid_film_audio: bool = False,
) -> dict[str, Any] | None:
    """Resolve active copyright-policy thresholds when format, plan, or hard-limit flags are active."""
    has_explicit_hard = any(
        val is not None for val in (hard_max_clip_s, min_source_gap_s, max_contiguous_run_s)
    ) or forbid_film_audio
    if plan is None and fmt is None and not has_explicit_hard:
        return None
    profile: FormatProfile | None = (
        resolve_format_profile(plan, fmt=fmt) if (plan is not None or fmt is not None) else None
    )
    eff_warn = (
        warn_clip_s
        if warn_clip_s is not None
        else (profile.warn_clip_s if profile is not None else MAX_CLIP_S)
    )
    eff_hard = (
        hard_max_clip_s
        if hard_max_clip_s is not None
        else (profile.hard_max_clip_s if profile is not None else None)
    )
    eff_gap = (
        min_source_gap_s
        if min_source_gap_s is not None
        else (profile.min_source_gap_s if profile is not None else 1.0)
    )
    eff_run = (
        max_contiguous_run_s
        if max_contiguous_run_s is not None
        else (profile.max_contiguous_run_s if profile is not None else None)
    )
    allow_audio = (
        False
        if forbid_film_audio
        else (profile.allow_film_dialogue if profile is not None else True)
    )
    return {
        "format": profile.format if profile is not None else "custom",
        "warn_clip_s": eff_warn,
        "hard_max_clip_s": eff_hard,
        "min_source_gap_s": eff_gap,
        "max_contiguous_run_s": eff_run,
        "allow_film_dialogue": allow_audio,
    }


def _check_policy_violations(
    spans: Sequence[dict[str, Any]],
    long_clips: Sequence[dict[str, Any]],
    contiguous_runs: Sequence[dict[str, Any]],
    policy: dict[str, Any] | None,
    *,
    audio_spans: Sequence[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Evaluate hard clip holds, contiguous source runs, and disallowed film audio."""
    if policy is None:
        return [], [], []
    hard_lim = policy["hard_max_clip_s"]
    run_lim = policy["max_contiguous_run_s"]
    allow_audio = policy["allow_film_dialogue"]

    clip_violations: list[dict[str, Any]] = []
    if hard_lim is not None:
        by_id = {str(s.get("id", "")): s for s in spans}
        for c in long_clips:
            dur = max(float(c["src_duration_s"]), float(c["timeline_duration_s"]))
            clip_obj = (by_id.get(c["id"]) or {}).get("clip") or {}
            if not clip_obj.get("allow_long_hold") and dur > hard_lim:
                clip_violations.append({**c, "limit_s": hard_lim})

    run_violations: list[dict[str, Any]] = []
    if run_lim is not None:
        for r in contiguous_runs:
            dur = max(float(r["run_src_s"]), float(r["run_timeline_s"]))
            if dur > run_lim:
                run_violations.append({**r, "limit_s": run_lim, "min_gap_s": policy["min_source_gap_s"]})

    audio_violations: list[dict[str, Any]] = []
    if not allow_audio:
        if audio_spans:
            for a in audio_spans:
                audio_violations.append(
                    {
                        "id": str(a.get("id", "")),
                        "source": str(a.get("source", "")),
                        "duration_s": round(float(a.get("duration", 0.0)), 3),
                        "reason": "film-audio item disallowed by format profile",
                    }
                )
        for s in spans:
            clip_obj = s.get("clip") or {}
            if clip_obj.get("allow_film_dialogue"):
                continue
            if clip_obj.get("mode") == "film-dialogue-clip" or str(clip_obj.get("audio", "")).lower() == "keep":
                audio_violations.append(
                    {
                        "id": str(s.get("id", "")),
                        "source": str(s.get("source", "")),
                        "duration_s": round(float(s.get("duration", 0.0)), 3),
                        "reason": "raw film audio disallowed by format profile",
                    }
                )

    return clip_violations, run_violations, audio_violations


def check_timeline_clips(
    timeline: dict[str, Any],
    *,
    cuts: Sequence[float] | None = None,
    luma_samples: Sequence[tuple[float, float]] | None = None,
    plan: dict[str, Any] | None = None,
    fmt: str | None = None,
    max_drift_s: float = 0.12,
    max_clip_s: float | None = None,
    hard_max_clip_s: float | None = None,
    min_source_gap_s: float | None = None,
    max_contiguous_run_s: float | None = None,
    forbid_film_audio: bool = False,
) -> dict[str, Any]:
    """Run duplicate, hold, rewind, straddle, darkness, plan-drift, and copyright-policy checks on timeline.json."""
    spans, total_duration = timeline_video_spans(timeline)
    policy = _resolve_check_policy(
        plan=plan,
        fmt=fmt,
        warn_clip_s=max_clip_s,
        hard_max_clip_s=hard_max_clip_s,
        min_source_gap_s=min_source_gap_s,
        max_contiguous_run_s=max_contiguous_run_s,
        forbid_film_audio=forbid_film_audio,
    )
    eff_warn = policy["warn_clip_s"] if policy is not None else (max_clip_s if max_clip_s is not None else MAX_CLIP_S)
    eff_gap = policy["min_source_gap_s"] if policy is not None else 1.0
    long_clips, contiguous_runs, stats = _check_copyright_cuts(
        spans, max_clip_s=eff_warn, min_gap_s=eff_gap
    )
    clip_violations, run_violations, audio_violations = _check_policy_violations(
        spans, long_clips, contiguous_runs, policy
    )
    duplicates = _check_duplicate_clips(spans)
    rewinds = _check_rewinds(spans, cuts)
    plan_drift = _check_plan_drift(spans, plan, max_drift_s=max_drift_s) if plan is not None else None
    allowed_cut_ids = set(plan_drift["allowed_cut_ids"]) if plan_drift else None
    straddles = _check_cut_straddles(spans, cuts, allowed_ids=allowed_cut_ids)
    dark_clips = _check_dark_spans(spans, luma_samples)

    ok = not duplicates and not clip_violations and not run_violations and not audio_violations
    if plan_drift is not None:
        ok = ok and not plan_drift["count_mismatch"] and not plan_drift["drifts"] and not straddles

    return {
        "pass": ok,
        "policy": policy,
        "clip_count": len(spans),
        "total_duration_s": total_duration,
        "stats": stats,
        "long_clips": long_clips,
        "contiguous_runs": contiguous_runs,
        "clip_violations": clip_violations,
        "run_violations": run_violations,
        "audio_violations": audio_violations,
        "duplicates": duplicates,
        "possible_rewinds": rewinds,
        "cut_straddles": straddles,
        "dark_clips": dark_clips,
        "plan_drift": plan_drift,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap check-clips",
        description="Check a timeline.json for reused source clips (DUP), holds, rewinds, straddles, darkness, and VO drift.",
    )
    ap.add_argument("timeline", type=Path, help="Path to timeline.json")
    ap.add_argument("--cuts", type=Path, default=None, help="Shot-cut times (cuts.csv or JSON)")
    ap.add_argument("--luma", type=Path, default=None, help="Keyframe luma.tsv from watch join")
    ap.add_argument("--plan", type=Path, default=None, help="Optional shot_plan.json to verify VO/timeline sync drift")
    ap.add_argument(
        "--format",
        choices=ALLOWED_FORMATS,
        default=None,
        help="Format copyright profile (shorts or long-form)",
    )
    ap.add_argument("--max-drift-s", type=float, default=0.12, help="Allowed timeline/source drift in seconds")
    ap.add_argument("--max-clip-s", type=float, default=None, help="Hold warning threshold in seconds")
    ap.add_argument("--hard-max-clip-s", type=float, default=None, help="Hard-fail threshold for single clip duration")
    ap.add_argument("--min-gap-s", type=float, default=None, help="Minimum source gap (s) before clips count as a contiguous run")
    ap.add_argument("--max-run-s", type=float, default=None, help="Hard-fail threshold for contiguous source runs")
    ap.add_argument("--forbid-film-audio", action="store_true", help="Fail if raw film audio is kept on the timeline")
    ap.add_argument("--report-only", action="store_true", help="Exit 0 even if errors are found")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args(list(argv) if argv is not None else None)

    timeline = load_json(args.timeline)
    cuts = _load_cuts(args.cuts) if args.cuts else None
    luma_samples = _load_luma(args.luma) if args.luma else None
    plan = load_json(args.plan) if args.plan else None
    report = check_timeline_clips(
        timeline,
        cuts=cuts,
        luma_samples=luma_samples,
        plan=plan,
        fmt=args.format,
        max_drift_s=args.max_drift_s,
        max_clip_s=args.max_clip_s,
        hard_max_clip_s=args.hard_max_clip_s,
        min_source_gap_s=args.min_gap_s,
        max_contiguous_run_s=args.max_run_s,
        forbid_film_audio=args.forbid_film_audio,
    )

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["pass"] or args.report_only else 1

    print(f"Timeline: {args.timeline} ({report['clip_count']} clips, {report['total_duration_s']:.2f}s)")
    for c in report["long_clips"]:
        print(f"  HOLD     {c['id']:>5}: {max(c['src_duration_s'], c['timeline_duration_s']):.2f}s")
    for r in report["contiguous_runs"]:
        print(f"  HOLD     {' '.join(r['ids'])}: {r['run_src_s']:.2f}s contiguous source")
    for cv in report["clip_violations"]:
        print(f"  POLICY   {cv['id']:>5}: {max(cv['src_duration_s'], cv['timeline_duration_s']):.2f}s > {cv['limit_s']}s")
    for rv in report["run_violations"]:
        print(f"  RUN      {' '.join(rv['ids'])}: {rv['run_src_s']:.2f}s contiguous > {rv['limit_s']}s")
    for av in report["audio_violations"]:
        print(f"  AUDIO    {av['id']:>5}: {av['reason']}")
    for d in report["duplicates"]:
        print(f"  DUP      {d['a_id']} / {d['b_id']}: {d['overlap_s']:.2f}s shown twice")
    for st in report["cut_straddles"]:
        print(f"  STRADDLE {st['id']:>5}: straddles internal cut(s) {st['cuts']}")
    for dk in report["dark_clips"]:
        print(f"  DARK     {dk['id']:>5}: mean luma {dk['mean_luma']} ({dk['dark_share']:.0%} dark)")
    if report["plan_drift"]:
        pd = report["plan_drift"]
        if pd["count_mismatch"]:
            print(f"  DRIFT    clip count {pd['actual_count']} != planned {pd['expected_count']} ({pd['scope']})")
        for dr in pd["drifts"]:
            print(
                f"  DRIFT    {dr['id']:>5} ({dr['clause_id']}): "
                f"tl={dr['timeline_drift_s']}s dur={dr['duration_drift_s']}s src={dr['source_in_drift_s']}s"
            )
    for rw in report["possible_rewinds"]:
        print(f"  REWIND?  {rw['a_id']} -> {rw['b_id']}: jumps back {rw['back_s']:.2f}s")

    verdict = "PASS" if report["pass"] else ("REPORT" if args.report_only else "FAIL")
    holds = len(report["long_clips"]) + len(report["contiguous_runs"])
    warn_lim = report["stats"]["max_clip_limit_s"]
    print(f"{verdict}: {len(report['duplicates'])} duplicate(s), {holds} hold(s) >= {warn_lim:g}s")
    return 0 if report["pass"] or args.report_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
