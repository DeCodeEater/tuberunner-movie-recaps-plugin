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

__all__ = [
    "MAX_CLIP_S",
    "_check_copyright_cuts",
    "_check_cut_straddles",
    "_check_dark_spans",
    "_check_duplicate_clips",
    "_check_plan_drift",
    "_check_rewinds",
    "_load_cuts",
    "_load_luma",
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
    hook_end = float(plan.get("hook_end_s") if plan.get("hook_end_s") is not None else 15.0)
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


def check_timeline_clips(
    timeline: dict[str, Any],
    *,
    cuts: Sequence[float] | None = None,
    luma_samples: Sequence[tuple[float, float]] | None = None,
    plan: dict[str, Any] | None = None,
    max_drift_s: float = 0.12,
    max_clip_s: float = MAX_CLIP_S,
) -> dict[str, Any]:
    """Run duplicate, hold, rewind, straddle, darkness, and optional plan-drift checks on timeline.json."""
    spans, total_duration = timeline_video_spans(timeline)
    long_clips, contiguous_runs, stats = _check_copyright_cuts(spans, max_clip_s=max_clip_s)
    duplicates = _check_duplicate_clips(spans)
    rewinds = _check_rewinds(spans, cuts)
    plan_drift = _check_plan_drift(spans, plan, max_drift_s=max_drift_s) if plan is not None else None
    allowed_cut_ids = set(plan_drift["allowed_cut_ids"]) if plan_drift else None
    straddles = _check_cut_straddles(spans, cuts, allowed_ids=allowed_cut_ids)
    dark_clips = _check_dark_spans(spans, luma_samples)

    ok = not duplicates
    if plan_drift is not None:
        ok = ok and not plan_drift["count_mismatch"] and not plan_drift["drifts"] and not straddles

    return {
        "pass": ok,
        "clip_count": len(spans),
        "total_duration_s": total_duration,
        "stats": stats,
        "long_clips": long_clips,
        "contiguous_runs": contiguous_runs,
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
    ap.add_argument("--max-drift-s", type=float, default=0.12, help="Allowed timeline/source drift in seconds")
    ap.add_argument("--max-clip-s", type=float, default=MAX_CLIP_S, help="Hold threshold in seconds (default 2.0)")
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
        max_drift_s=args.max_drift_s,
        max_clip_s=args.max_clip_s,
    )

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["pass"] or args.report_only else 1

    print(f"Timeline: {args.timeline} ({report['clip_count']} clips, {report['total_duration_s']:.2f}s)")
    for c in report["long_clips"]:
        print(f"  HOLD     {c['id']:>5}: {max(c['src_duration_s'], c['timeline_duration_s']):.2f}s")
    for r in report["contiguous_runs"]:
        print(f"  HOLD     {' '.join(r['ids'])}: {r['run_src_s']:.2f}s contiguous source")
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
    print(f"{verdict}: {len(report['duplicates'])} duplicate(s), {holds} hold(s) >= {args.max_clip_s:g}s")
    return 0 if report["pass"] or args.report_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
