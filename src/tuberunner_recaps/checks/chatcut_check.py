"""Check a ChatCut timeline for reused film footage, long holds, and possible same-shot rewinds.

ChatCut saves each project as plain files: project.chatcutproject/timelines/<id>.json holds the placed
items (startFrame, durationFrames, sourceIn in microseconds) and assets/video/<id>.json holds each
asset's file path. This reads them straight from disk, so it checks what is really in the editor,
including every change the user made by hand. Reused source intervals (DUP) fail it. Clip lengths are reported as shot length spread, with clips or near-continuous runs of MAX_CLIP_S or longer listed as HOLD lines. Possible same-shot
rewinds are a warning.

Which clips count: picture or sound placed from a third-party file. By default that is any video asset
whose file lies outside this repo (our own renders live inside it). Use --film
to name the film by a piece of its path instead. Film sound on the timeline (an audio item cut from a
film asset) is checked the same way and listed.

Usage (from the repo root):
  uv run recap chatcut-check <projectId | project folder | timeline.json>
      [--timeline <id>] [--film <path text>] [--fps 30] [--cuts cuts.json]
      [--report-only] [--json]

Clip ids are cN = Nth film clip in timeline order, counted from 1. --report-only prints the same
numbers but always exits 0 (for a cut that is logged rather than gated, e.g. a style test).
Speed changes and transitions are reported, never failed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from tuberunner_recaps.checks.clip_checks import (  # noqa: E402
    MAX_CLIP_S,
    _check_copyright_cuts,
    _check_cut_straddles,
    _check_dark_spans,
    _check_duplicate_clips,
    _check_plan_drift,
    _check_policy_violations,
    _check_rewinds,
    _load_cuts,
    _load_luma,
    _resolve_check_policy,
)
from tuberunner_recaps.core.media import load_json
from tuberunner_recaps.core.profiles import ALLOWED_FORMATS

_US = 1_000_000
REPO_ROOT = Path.cwd()
_SPEED_KEYS = ("speed", "playbackRate", "playbackSpeed", "rate")


def chatcut_projects_dir() -> Path:
    return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "ChatCut" / "projects"


def resolve(target: str, timeline_id: str | None) -> tuple[Path, Path]:
    """Return (project folder, timeline file) for a project id, a project folder or a timeline file."""
    p = Path(target)
    if p.suffix == ".json" and p.is_file():
        return p.parent.parent, p
    if p.is_dir():
        proj = p if p.name.endswith(".chatcutproject") else p / "project.chatcutproject"
    else:
        proj = chatcut_projects_dir() / target / "project.chatcutproject"
    if not proj.is_dir():
        raise SystemExit(f"No ChatCut project at {proj}")
    timelines = sorted((proj / "timelines").glob("*.json"))
    if timeline_id:
        hits = [t for t in timelines if t.stem.startswith(timeline_id)]
        if len(hits) != 1:
            raise SystemExit(f"Timeline {timeline_id!r} matches {len(hits)} files in {proj / 'timelines'}")
        return proj, hits[0]
    if not timelines:
        raise SystemExit(f"No timelines in {proj}")
    if len(timelines) > 1:
        print(f"Note: {len(timelines)} timelines; using the most recently saved. Pass --timeline to pick one.", file=sys.stderr)
    return proj, max(timelines, key=lambda t: t.stat().st_mtime)


def asset_paths(proj: Path) -> dict[str, str]:
    paths: dict[str, str] = {}
    for f in (proj / "assets" / "video").glob("*.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        paths[rec.get("id", f.stem)] = rec.get("path", "")
    return paths


def is_film(path: str, film: str | None) -> bool:
    if film:
        return film.lower() in path.lower()
    if not path:
        return False
    try:
        Path(path).resolve().relative_to(REPO_ROOT)
        return False  # our own render (overlay, captions)
    except ValueError:
        return True


def _source_seconds(item: dict[str, Any], seconds: float) -> float:
    """Film seconds a placed item runs through: its length times its speed, following a speed curve if it has one."""
    v = next((item[k] for k in _SPEED_KEYS if item.get(k)), 1.0)
    if not isinstance(v, dict):
        return seconds * (float(v) if isinstance(v, (int, float)) and v > 0 else 1.0)
    points = sorted((p["sourceTimestamp"] / _US, float(p["rate"])) for p in v.get("points") or [])
    if not points:
        return seconds * float(v.get("rate") or 1.0)
    at = start = item.get("sourceIn", 0) / _US
    step = 0.005
    for _ in range(round(seconds / step)):
        nxt = next((k for k, q in enumerate(points) if q[0] > at), len(points))
        if nxt in (0, len(points)):
            rate = points[min(nxt, len(points) - 1)][1]
        else:
            (t0, r0), (t1, r1) = points[nxt - 1], points[nxt]
            rate = r0 + (r1 - r0) * (at - t0) / (t1 - t0)
        at += step * rate
    return at - start


def load_spans(timeline: dict[str, Any], paths: dict[str, str], film: str | None, fps: float, kind: str) -> list[dict[str, Any]]:
    items = [it for it in timeline.get(kind, []) if is_film(paths.get(it.get("assetId", ""), ""), film)]
    items.sort(key=lambda it: (it.get("startFrame", 0), it.get("trackId", "")))
    spans = []
    prefix = "c" if kind == "videoItems" else "a"
    for i, it in enumerate(items, 1):
        dur = it.get("durationFrames", 0) / fps
        used = _source_seconds(it, dur)
        src_in = it.get("sourceIn", 0) / _US
        spans.append({
            "id": f"{prefix}{i}",
            "item_id": it.get("id", ""),
            "source": paths.get(it.get("assetId", ""), it.get("assetId", "")),
            "in": src_in,
            "out": src_in + used,
            "duration": dur,
            "timeline_start": it.get("startFrame", 0) / fps,
            "speed": used / dur if dur else 1.0,
        })
    return spans


def transitions(timeline: dict[str, Any], proj: Path, film_items: set[str]) -> dict[str, int]:
    """How many joins between two film clips use each transition, most used first."""
    names = {}
    for f in (proj / "assets" / "pixel-transition").glob("*.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        names[rec.get("id", f.stem)] = rec.get("name") or rec.get("id", f.stem)
    count: dict[str, int] = {}
    for t in timeline.get("pixelTransitionItems", []):
        if t.get("enabled", True) and {t.get("incomingItemId"), t.get("outgoingItemId")} <= film_items:
            name = names.get(t.get("assetId", ""), t.get("assetId", "?"))
            count[name] = count.get(name, 0) + 1
    return dict(sorted(count.items(), key=lambda kv: -kv[1]))


def _tc(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:05.2f}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target", help="ChatCut projectId, project folder, or timelines/<id>.json")
    ap.add_argument("--timeline", help="Timeline id (or prefix) when the project has several")
    ap.add_argument("--film", help="Text in the film's file path; default: any video asset outside this repo")
    ap.add_argument("--fps", type=float, default=30.0, help="Timeline frame rate (default 30)")
    ap.add_argument("--cuts", type=Path, help="Film shot-cut times (JSON {\"cuts\": [...]} or text), to sharpen the rewind warning and check cut straddles")
    ap.add_argument("--luma", type=Path, help="Keyframe luma.tsv from watch join, to check dark clips")
    ap.add_argument("--plan", type=Path, help="Optional shot_plan.json to verify VO/timeline sync drift")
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
    ap.add_argument("--forbid-film-audio", action="store_true", help="Fail if film audio items exist on the timeline")
    ap.add_argument("--report-only", action="store_true", help="Print the numbers but always exit 0")
    ap.add_argument("--json", action="store_true", help="Print the full result as JSON")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    proj, tl_path = resolve(args.target, args.timeline)
    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    paths = asset_paths(proj)
    spans = load_spans(timeline, paths, args.film, args.fps, "videoItems")
    audio = load_spans(timeline, paths, args.film, args.fps, "audioItems")
    if not spans and not audio:
        raise SystemExit("No film clips found. Check --film, or that the film is a video asset outside the repo.")

    cuts = _load_cuts(args.cuts) if args.cuts else None
    luma_samples = _load_luma(args.luma) if args.luma else None
    plan = load_json(args.plan) if args.plan else None

    policy = _resolve_check_policy(
        plan=plan,
        fmt=args.format,
        warn_clip_s=args.max_clip_s,
        hard_max_clip_s=args.hard_max_clip_s,
        min_source_gap_s=args.min_gap_s,
        max_contiguous_run_s=args.max_run_s,
        forbid_film_audio=args.forbid_film_audio,
    )
    eff_warn = policy["warn_clip_s"] if policy is not None else (args.max_clip_s if args.max_clip_s is not None else MAX_CLIP_S)
    eff_gap = policy["min_source_gap_s"] if policy is not None else 1.0

    long_clips, runs, stats = _check_copyright_cuts(spans, max_clip_s=eff_warn, min_gap_s=eff_gap)
    clip_violations, run_violations, audio_violations = _check_policy_violations(
        spans, long_clips, runs, policy, audio_spans=audio
    )
    joins = transitions(timeline, proj, {s["item_id"] for s in spans})
    dups = _check_duplicate_clips(spans)
    rewinds = _check_rewinds(spans, cuts)
    plan_drift = _check_plan_drift(spans, plan, max_drift_s=args.max_drift_s) if plan is not None else None
    allowed_cut_ids = set(plan_drift["allowed_cut_ids"]) if plan_drift else None
    straddles = _check_cut_straddles(spans, cuts, allowed_ids=allowed_cut_ids)
    dark_clips = _check_dark_spans(spans, luma_samples)
    a_long, a_runs, _ = _check_copyright_cuts(audio, max_clip_s=eff_warn, min_gap_s=eff_gap)
    speeds = [s for s in spans if abs(s["speed"] - 1.0) > 1e-6]
    ok = not dups and not clip_violations and not run_violations and not audio_violations
    if plan_drift is not None:
        ok = ok and not plan_drift["count_mismatch"] and not plan_drift["drifts"] and not straddles
    films = sorted({s["source"] for s in spans + audio})

    if args.json:
        print(json.dumps({"pass": ok, "policy": policy, "timeline": str(tl_path), "films": films, "clips": len(spans),
                          "film_audio_clips": len(audio), "stats": stats, "long_clips": long_clips,
                          "contiguous_runs": runs, "clip_violations": clip_violations,
                          "run_violations": run_violations, "audio_violations": audio_violations,
                          "duplicates": dups,
                          "cut_straddles": straddles, "dark_clips": dark_clips, "plan_drift": plan_drift,
                          "film_audio": {"long": a_long, "runs": a_runs},
                          "transitions": joins,
                          "speed_changed": [s["id"] for s in speeds], "possible_rewinds": rewinds}, indent=2))
        return 0 if ok or args.report_only else 1

    by_id = {s["id"]: s for s in spans + audio}
    end = max((s["timeline_start"] + s["duration"] for s in spans), default=0.0)
    print(f"{tl_path.parent.parent.name} / {timeline.get('name', tl_path.stem)}")
    print(f"Film: {', '.join(films)}")
    print(f"{len(spans)} film clips to {end:.2f} s; {len(audio)} film-audio clips.")
    durs = sorted(s["duration"] for s in spans)
    if durs:
        print(f"Clip length: min {durs[0]:.2f} s, median {durs[len(durs) // 2]:.2f} s, max {durs[-1]:.2f} s")
    if len(spans) > 1:
        mix = ", ".join(f"{k} {v}" for k, v in joins.items()) or "none"
        print(f"Transitions on {sum(joins.values()) / (len(spans) - 1):.0%} of the cuts between film clips: {mix}")
    for c in long_clips + a_long:
        s = by_id[c["id"]]
        print(f"  HOLD  {c['id']:>5} at {_tc(s['timeline_start'])}: {max(c['src_duration_s'], c['timeline_duration_s']):.2f} s")
    for r in runs + a_runs:
        print(f"  HOLD  {' '.join(r['ids'])}: {r['run_src_s']:.2f} s of near-continuous source")
    for cv in clip_violations:
        print(f"  POLICY {cv['id']:>5}: {max(cv['src_duration_s'], cv['timeline_duration_s']):.2f} s > {cv['limit_s']} s")
    for rv in run_violations:
        print(f"  RUN   {' '.join(rv['ids'])}: {rv['run_src_s']:.2f} s contiguous > {rv['limit_s']} s")
    for av in audio_violations:
        print(f"  AUDIO {av['id']:>5}: {av['reason']}")
    for d in dups:
        print(f"  DUP   {d.get('a_id')} / {d.get('b_id')}: {d['overlap_s']:.2f} s shown twice")
    for st in straddles:
        print(f"  STRADDLE {st['id']:>5}: straddles internal cut(s) {st['cuts']}")
    for dk in dark_clips:
        print(f"  DARK     {dk['id']:>5}: mean luma {dk['mean_luma']} ({dk['dark_share']:.0%} dark)")
    if plan_drift:
        if plan_drift["count_mismatch"]:
            print(f"  DRIFT    clip count {plan_drift['actual_count']} != planned {plan_drift['expected_count']} ({plan_drift['scope']})")
        for dr in plan_drift["drifts"]:
            print(
                f"  DRIFT    {dr['id']:>5} ({dr['clause_id']}): "
                f"tl={dr['timeline_drift_s']}s dur={dr['duration_drift_s']}s src={dr['source_in_drift_s']}s"
            )
    for s in speeds:
        print(f"  SPEED {s['id']:>5} at {_tc(s['timeline_start'])}: {s['speed']:.2f}x")
    for r in rewinds:
        later = "" if r["clips_apart"] == 1 else f" ({r['clips_apart']} clips later)"
        print(f"  REWIND? {r['a_id']:>5} -> {r['b_id']:<5} at {_tc(r['b_timeline_s'])}: jumps back {r['back_s']:.2f} s in the source{later}")
    if audio:
        print(f"  NOTE  {len(audio)} film-audio clip(s) on the timeline.")
    verdict = "PASS" if ok else ("REPORT" if args.report_only else "FAIL")
    print(f"{verdict}: {len(dups)} reused interval(s); {len(long_clips) + len(a_long) + len(runs) + len(a_runs)} hold(s) "
          f"of {eff_warn:g} s or more")
    return 0 if ok or args.report_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
