"""Shot plan schema, crop normalization, and deterministic pre-gates."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from tuberunner_recaps.checks.clip_checks import (
    _check_copyright_cuts,
    _check_duplicate_clips,
    _check_rewinds,
    _load_cuts,
)
from tuberunner_recaps.core.media import load_json
from tuberunner_recaps.core.profiles import (
    ALLOWED_FORMATS,
    ALLOWED_FRAMINGS,
    resolve_format_profile,
)
from tuberunner_recaps.directing.catalog import _load_luma_tsv, default_crop_x
from tuberunner_recaps.ingest.broll_bank import load_broll_bank

__all__ = [
    "EDITORIAL_MODES",
    "load_shot_plan",
    "normalize_clause_crop",
    "validate_shot_plan",
]

EDITORIAL_MODES = (
    "literal-action",
    "action-chain",
    "lore-montage",
    "commentary-reaction",
    "hook-flashforward",
    "film-dialogue-clip",
)


def normalize_clause_crop(
    clause: dict[str, Any],
    *,
    source_width: int,
    source_height: int,
    canvas_width: int,
    canvas_height: int,
    framing: str = "crop",
) -> tuple[int, int, int, int]:
    """Return (crop_x, crop_y, crop_w, crop_h), filling defaults when omitted."""
    if source_width <= 0 or source_height <= 0 or canvas_width <= 0 or canvas_height <= 0:
        raise ValueError("Source and canvas dimensions must be positive")

    effective_framing = str(clause.get("framing") or framing).strip().lower()
    if (
        effective_framing == "contain"
        and clause.get("crop_w") is None
        and clause.get("crop_h") is None
    ):
        crop_w = source_width
        crop_h = source_height
        crop_x = int(clause["crop_x"]) if clause.get("crop_x") is not None else 0
        crop_y = int(clause["crop_y"]) if clause.get("crop_y") is not None else 0
        return crop_x, crop_y, crop_w, crop_h

    src_ratio = source_width / source_height
    dst_ratio = canvas_width / canvas_height

    if clause.get("crop_w") is not None and clause.get("crop_h") is not None:
        crop_w = int(clause["crop_w"])
        crop_h = int(clause["crop_h"])
    elif src_ratio >= dst_ratio:
        crop_h = source_height
        crop_w = min(source_width, round(source_height * dst_ratio))
    else:
        crop_w = source_width
        crop_h = min(source_height, round(source_width / dst_ratio))

    if clause.get("crop_x") is not None:
        crop_x = int(clause["crop_x"])
    else:
        crop_x = (
            default_crop_x(source_width, source_height, canvas_width, canvas_height)
            if src_ratio >= dst_ratio
            else max(0, (source_width - crop_w) // 2)
        )

    if clause.get("crop_y") is not None:
        crop_y = int(clause["crop_y"])
    else:
        crop_y = max(0, (source_height - crop_h) // 2)

    return crop_x, crop_y, crop_w, crop_h


def load_shot_plan(path: str | Path) -> dict[str, Any]:
    """Load shot_plan.json and normalize default source/crop fields in memory."""
    plan = load_json(path)
    if not isinstance(plan, dict):
        raise ValueError("shot_plan.json must be a JSON object")
    profile = resolve_format_profile(plan)
    canvas = plan.get("canvas") or {}
    default_cw, default_ch = (
        profile.default_canvas if plan.get("format") else (1080, 1920)
    )
    cw = int(canvas.get("width") or default_cw)
    ch = int(canvas.get("height") or default_ch)
    sw = int(plan.get("source_width") or 0)
    sh = int(plan.get("source_height") or 0)
    if sw > 0 and sh > 0:
        for clause in plan.get("clauses") or ():
            if clause.get("rewrite_needed"):
                continue
            cx, cy, c_w, c_h = normalize_clause_crop(
                clause,
                source_width=sw,
                source_height=sh,
                canvas_width=cw,
                canvas_height=ch,
                framing=profile.framing,
            )
            clause.setdefault("crop_x", cx)
            clause.setdefault("crop_y", cy)
            clause.setdefault("crop_w", c_w)
            clause.setdefault("crop_h", c_h)
    return plan


def validate_shot_plan(
    plan: dict[str, Any],
    *,
    cuts: Sequence[float] | None = None,
    luma_samples: Sequence[tuple[float, float]] | None = None,
    broll_rows: Sequence[dict[str, str]] | None = None,
    fmt: str | None = None,
    cut_edge_s: float = 0.04,
    dark_luma: float = 25.0,
    strict_rewinds: bool = False,
) -> dict[str, Any]:
    """Run zero-quota deterministic gates on shot_plan.json."""
    rewrite_blockers: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    profile = resolve_format_profile(plan, fmt=fmt)

    canvas = plan.get("canvas") or {}
    cw = int(canvas.get("width") or 0)
    ch = int(canvas.get("height") or 0)
    fps = float(canvas.get("fps") or 30.0)
    sw = int(plan.get("source_width") or 0)
    sh = int(plan.get("source_height") or 0)
    if cw <= 0 or ch <= 0 or fps <= 0:
        errors.append({"code": "INVALID_CANVAS", "message": "canvas width, height, and fps must be positive"})
    if sw <= 0 or sh <= 0:
        errors.append({"code": "INVALID_SOURCE_DIMS", "message": "source_width and source_height must be positive"})

    spoiler_ceiling = plan.get("spoiler_ceiling_s")
    spoiler_lim = float(spoiler_ceiling) if spoiler_ceiling is not None else None
    broll_by_id = {str(r.get("broll_id", "")).strip(): r for r in (broll_rows or ())}
    cut_list = sorted(float(c) for c in cuts) if cuts else []

    clauses = list(plan.get("clauses") or ())
    if not clauses:
        errors.append({"code": "EMPTY_PLAN", "message": "shot_plan.json contains no clauses"})

    spans: list[dict[str, Any]] = []
    prev_tl_end = 0.0

    for idx, cl in enumerate(clauses):
        cid = str(cl.get("clause_id") or f"C{idx + 1:03d}")
        mode = str(cl.get("mode") or "")
        src_in = cl.get("src_in")
        src_out = cl.get("src_out")

        if cl.get("rewrite_needed") is True or src_in is None or src_out is None:
            rewrite_blockers.append(
                {
                    "code": "REWRITE_BLOCKER",
                    "clause_id": cid,
                    "line_id": cl.get("line_id", ""),
                    "text": cl.get("text", ""),
                    "why": cl.get("why", "No usable shot mapped"),
                }
            )
            continue

        if mode not in EDITORIAL_MODES:
            errors.append({"code": "INVALID_MODE", "clause_id": cid, "mode": mode})

        tl_start = float(cl["timeline_start"])
        tl_end = float(cl["timeline_end"])
        if tl_start < 0 or tl_end <= tl_start:
            errors.append({"code": "INVALID_TIMELINE_RANGE", "clause_id": cid, "start": tl_start, "end": tl_end})
        if tl_start < prev_tl_end - 1e-4:
            errors.append(
                {
                    "code": "TIMELINE_OVERLAP",
                    "clause_id": cid,
                    "timeline_start": tl_start,
                    "prev_timeline_end": prev_tl_end,
                }
            )
        prev_tl_end = max(prev_tl_end, tl_end)

        s_in = float(src_in)
        s_out = float(src_out)
        speed = float(cl.get("speed") if cl.get("speed") is not None else 1.0)
        if s_in < 0 or s_out <= s_in:
            errors.append({"code": "INVALID_SOURCE_RANGE", "clause_id": cid, "src_in": s_in, "src_out": s_out})
        if mode == "film-dialogue-clip" and abs(speed - 1.0) > 1e-6:
            errors.append({"code": "DIALOGUE_SPEED", "clause_id": cid, "speed": speed})
        elif not 0.5 <= speed <= 2.0:
            errors.append({"code": "INVALID_SPEED", "clause_id": cid, "speed": speed})

        tl_dur = tl_end - tl_start
        src_play_dur = (s_out - s_in) / max(speed, 1e-6)
        tol = max(1.0 / max(fps, 1.0) + 0.02, 0.05)
        if abs(src_play_dur - tl_dur) > tol:
            errors.append(
                {
                    "code": "DURATION_MISMATCH",
                    "clause_id": cid,
                    "timeline_dur_s": round(tl_dur, 3),
                    "source_play_dur_s": round(src_play_dur, 3),
                }
            )

        if mode == "film-dialogue-clip":
            if not (profile.allow_film_dialogue or cl.get("allow_film_dialogue")):
                errors.append(
                    {
                        "code": "FILM_AUDIO_DISALLOWED",
                        "clause_id": cid,
                        "format": profile.format,
                        "message": "Raw film dialogue is disallowed by active format/copyright profile",
                    }
                )
            elif not cl.get("allow_long_hold") and max(s_out - s_in, tl_dur) > profile.max_dialogue_clip_s:
                errors.append(
                    {
                        "code": "DIALOGUE_CLIP_TOO_LONG",
                        "clause_id": cid,
                        "duration_s": round(max(s_out - s_in, tl_dur), 3),
                        "limit_s": profile.max_dialogue_clip_s,
                    }
                )
        if (
            profile.hard_max_clip_s is not None
            and not cl.get("allow_long_hold")
            and max(s_out - s_in, tl_dur) > profile.hard_max_clip_s
        ):
            errors.append(
                {
                    "code": "CLIP_TOO_LONG",
                    "clause_id": cid,
                    "duration_s": round(max(s_out - s_in, tl_dur), 3),
                    "limit_s": profile.hard_max_clip_s,
                }
            )

        if cut_list and not cl.get("allow_internal_cut"):
            internal = [c for c in cut_list if s_in + cut_edge_s < c < s_out - cut_edge_s]
            if internal:
                errors.append({"code": "CUT_STRADDLE", "clause_id": cid, "cuts": internal})

        if luma_samples and not cl.get("allow_dark"):
            vals = [v for t, v in luma_samples if s_in <= t < s_out]
            if vals:
                dark_frac = sum(v < dark_luma for v in vals) / len(vals)
                mean_luma = sum(vals) / len(vals)
                if dark_frac >= 0.5 or mean_luma < dark_luma:
                    errors.append(
                        {
                            "code": "TOO_DARK",
                            "clause_id": cid,
                            "mean_luma": round(mean_luma, 1),
                            "dark_share": round(dark_frac, 2),
                        }
                    )

        if spoiler_lim is not None and not cl.get("allow_spoiler"):
            ref = str(cl.get("shot_ref") or "").strip()
            broll_row = broll_by_id.get(ref)
            if broll_row is not None:
                b_spoiler = float(broll_row.get("spoiler_after_s") or 0.0)
                if b_spoiler > spoiler_lim:
                    errors.append(
                        {
                            "code": "SPOILER_LEAK",
                            "clause_id": cid,
                            "shot_ref": ref,
                            "spoiler_after_s": b_spoiler,
                            "spoiler_ceiling_s": spoiler_lim,
                        }
                    )
            elif s_in > spoiler_lim:
                errors.append(
                    {
                        "code": "SPOILER_LEAK",
                        "clause_id": cid,
                        "src_in": s_in,
                        "spoiler_ceiling_s": spoiler_lim,
                    }
                )

        effective_framing = str(cl.get("framing") or profile.framing).strip().lower()
        if effective_framing not in ALLOWED_FRAMINGS:
            errors.append({"code": "INVALID_FRAMING", "clause_id": cid, "framing": effective_framing})
        elif sw > 0 and sh > 0 and cw > 0 and ch > 0:
            cx, cy, c_w, c_h = normalize_clause_crop(
                cl,
                source_width=sw,
                source_height=sh,
                canvas_width=cw,
                canvas_height=ch,
                framing=effective_framing,
            )
            if cx < 0 or cy < 0 or c_w <= 0 or c_h <= 0 or cx + c_w > sw or cy + c_h > sh:
                errors.append(
                    {
                        "code": "CROP_OUT_OF_BOUNDS",
                        "clause_id": cid,
                        "crop": [cx, cy, c_w, c_h],
                        "source": [sw, sh],
                    }
                )
            elif effective_framing == "crop":
                crop_ratio = c_w / c_h
                dst_ratio = cw / ch
                if abs(crop_ratio - dst_ratio) / dst_ratio > 0.03:
                    errors.append(
                        {
                            "code": "CROP_ASPECT_MISMATCH",
                            "clause_id": cid,
                            "crop_ratio": round(crop_ratio, 4),
                            "canvas_ratio": round(dst_ratio, 4),
                        }
                    )

        spans.append(
            {
                "id": cid,
                "source": str(cl.get("source") or "s1"),
                "in": s_in,
                "out": s_out,
                "duration": tl_dur,
                "timeline_start": tl_start,
            }
        )

    for d in _check_duplicate_clips(spans):
        errors.append({"code": "DUP", **d})

    long_clips, contiguous_runs, _ = _check_copyright_cuts(
        spans, max_clip_s=profile.warn_clip_s, min_gap_s=profile.min_source_gap_s
    )
    if profile.max_contiguous_run_s is not None:
        for run in contiguous_runs:
            if max(run["run_src_s"], run["run_timeline_s"]) > profile.max_contiguous_run_s:
                errors.append(
                    {
                        "code": "CONTIGUOUS_RUN_TOO_LONG",
                        **run,
                        "limit_s": profile.max_contiguous_run_s,
                        "min_gap_s": profile.min_source_gap_s,
                    }
                )
    for hc in long_clips:
        dur_val = max(hc["src_duration_s"], hc["timeline_duration_s"])
        if profile.hard_max_clip_s is None or dur_val <= profile.hard_max_clip_s:
            warnings.append({"code": "HOLD", **hc, "warn_limit_s": profile.warn_clip_s})

    for rw in _check_rewinds(spans, cut_list or None):
        item = {"code": "REWIND", **rw}
        if strict_rewinds:
            errors.append(item)
        else:
            warnings.append(item)

    ok = not rewrite_blockers and not errors
    return {
        "pass": ok,
        "rewrite_blockers": rewrite_blockers,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "clause_count": len(clauses),
            "validated_spans": len(spans),
            "rewrite_blocker_count": len(rewrite_blockers),
            "error_count": len(errors),
            "warning_count": len(warnings),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap validate-plan",
        description="Run zero-quota deterministic gates on shot_plan.json.",
    )
    ap.add_argument("plan", type=Path, help="Path to shot_plan.json")
    ap.add_argument("--cuts", type=Path, default=None, help="Optional cuts.csv or cuts.json")
    ap.add_argument("--luma", type=Path, default=None, help="Optional luma.tsv")
    ap.add_argument("--broll", type=Path, default=None, help="Optional broll_bank.tsv")
    ap.add_argument(
        "--format",
        choices=ALLOWED_FORMATS,
        default=None,
        help="Override target format profile (shorts or long-form)",
    )
    ap.add_argument("--strict-rewinds", action="store_true", help="Treat REWIND warnings as errors")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args(list(argv) if argv is not None else None)

    plan = load_shot_plan(args.plan)
    cuts = _load_cuts(args.cuts) if args.cuts else None
    luma_samples = _load_luma_tsv(args.luma) if args.luma else None
    broll_rows = load_broll_bank(args.broll) if args.broll else None

    report = validate_shot_plan(
        plan,
        cuts=cuts,
        luma_samples=luma_samples,
        broll_rows=broll_rows,
        fmt=args.format,
        strict_rewinds=args.strict_rewinds,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for b in report["rewrite_blockers"]:
            print(f"  REWRITE {b['clause_id']} ({b['line_id']}): {b['why']}")
        for e in report["errors"]:
            print(f"  ERROR   {e.get('code')} {e.get('clause_id', '')}: {e}")
        for w in report["warnings"]:
            print(f"  WARN    {w.get('code')} {w.get('a_id', '')}->{w.get('b_id', '')}: {w}")
        verdict = "PASS" if report["pass"] else "FAIL"
        st = report["stats"]
        print(
            f"{verdict}: {st['validated_spans']}/{st['clause_count']} clauses, "
            f"{st['rewrite_blocker_count']} rewrite(s), {st['error_count']} error(s), {st['warning_count']} warning(s)"
        )

    if report["rewrite_blockers"]:
        return 2
    return 0 if report["pass"] else 1
