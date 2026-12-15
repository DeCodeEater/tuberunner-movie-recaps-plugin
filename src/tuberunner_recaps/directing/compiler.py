"""Deterministic shot_plan.json compiler for ChatCut edit_item batches and timeline.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

from tuberunner_recaps.core.media import save_json
from tuberunner_recaps.core.profiles import resolve_format_profile
from tuberunner_recaps.directing.shot_plan import load_shot_plan, normalize_clause_crop

__all__ = ["compile_shot_plan"]


def _select_clauses(plan: dict[str, Any], scope: str) -> list[dict[str, Any]]:
    if scope not in ("hook", "remaining", "full"):
        raise ValueError(f"Unsupported scope {scope!r}; expected hook, remaining, or full")
    profile = resolve_format_profile(plan)
    hook_end = float(plan.get("hook_end_s") if plan.get("hook_end_s") is not None else profile.hook_end_s)
    clauses = list(plan.get("clauses") or ())
    if scope == "hook":
        return [cl for cl in clauses if float(cl.get("timeline_start", 0.0)) < hook_end - 1e-6]
    if scope == "remaining":
        return [cl for cl in clauses if float(cl.get("timeline_start", 0.0)) >= hook_end - 1e-6]
    return clauses


def compile_shot_plan(
    plan: dict[str, Any],
    out_dir: Path,
    *,
    scope: str = "full",
    video_asset_id: str = "ASSET_VIDEO_1",
    video_track: str = "V1",
    batch_size: int = 150,
) -> dict[str, Any]:
    """Compile shot_plan.json into ChatCut edit_item batch JSON and Schema v3 timeline.json."""
    selected = _select_clauses(plan, scope)
    if not selected:
        raise ValueError(f"No clauses matched scope {scope!r}")

    blockers = [str(cl.get("clause_id") or "?") for cl in selected if cl.get("rewrite_needed")]
    if blockers:
        raise ValueError(f"Cannot compile {scope!r}: rewrite_needed on clauses {', '.join(blockers)}")

    profile = resolve_format_profile(plan)
    canvas = plan.get("canvas") or {}
    default_cw, default_ch = (
        profile.default_canvas if plan.get("format") else (1080, 1920)
    )
    cw = int(canvas.get("width") or default_cw)
    ch = int(canvas.get("height") or default_ch)
    fps = float(canvas.get("fps") or 30.0)
    sw = int(plan.get("source_width") or cw)
    sh = int(plan.get("source_height") or ch)

    adds: list[dict[str, Any]] = []
    clause_map: list[dict[str, Any]] = []
    tl_video: list[dict[str, Any]] = []

    for idx, cl in enumerate(selected, 1):
        cid = str(cl.get("clause_id") or f"C{idx:03d}")
        tl_start = float(cl["timeline_start"])
        tl_end = float(cl["timeline_end"])
        s_in = float(cl["src_in"])
        s_out = float(cl["src_out"])
        speed = float(cl.get("speed") if cl.get("speed") is not None else 1.0)
        mode = str(cl.get("mode") or "literal-action")
        effective_framing = str(cl.get("framing") or profile.framing).strip().lower()

        start_frame = round(tl_start * fps)
        end_frame = round(tl_end * fps)
        duration_frames = max(1, end_frame - start_frame)
        source_in_us = round(s_in * 1_000_000, 2)
        media_kind = "audio-video" if mode == "film-dialogue-clip" else "video"

        cx, cy, c_w, c_h = normalize_clause_crop(
            cl,
            source_width=sw,
            source_height=sh,
            canvas_width=cw,
            canvas_height=ch,
            framing=effective_framing,
        )
        if effective_framing == "contain":
            scale = min(cw / c_w, ch / c_h)
            disp_w = c_w * scale
            disp_h = c_h * scale
            pad_left = (cw - disp_w) / 2.0
            pad_top = (ch - disp_h) / 2.0
            item_w = round(sw * scale, 2)
            item_h = round(sh * scale, 2)
            item_left = round(pad_left - cx * scale, 2)
            item_top = round(pad_top - cy * scale, 2)
        else:
            scale_x = cw / c_w
            scale_y = ch / c_h
            item_w = round(sw * scale_x, 2)
            item_h = round(sh * scale_y, 2)
            item_left = round(-cx * scale_x, 2)
            item_top = round(-cy * scale_y, 2)

        entry: dict[str, Any] = {
            "type": "video",
            "assetId": video_asset_id,
            "trackId": video_track,
            "media": media_kind,
            "startFrame": start_frame,
            "durationFrames": duration_frames,
            "sourceIn": source_in_us,
            "fit": "none",
            "keepAspectRatio": False,
            "width": item_w,
            "height": item_h,
            "left": item_left,
            "top": item_top,
        }
        if abs(speed - 1.0) > 1e-6:
            entry["playbackRate"] = round(speed, 4)

        adds.append(entry)
        cmap_entry: dict[str, Any] = {
            "clip_index": idx,
            "clause_id": cid,
            "mode": mode,
            "shot_ref": str(cl.get("shot_ref") or ""),
            "startFrame": start_frame,
            "durationFrames": duration_frames,
            "sourceIn": source_in_us,
        }
        tl_entry: dict[str, Any] = {
            "id": f"v{idx}",
            "clause_id": cid,
            "mode": mode,
            "source": str(cl.get("source") or "s1"),
            "in": round(s_in, 4),
            "out": round(s_out, 4),
            "speed": round(speed, 4),
        }
        if not (effective_framing == "contain" and (cx, cy, c_w, c_h) == (0, 0, sw, sh)):
            tl_entry["crop"] = {"x": cx, "y": cy, "w": c_w, "h": c_h}
        if cl.get("transition"):
            cmap_entry["transition"] = str(cl["transition"])
            tl_entry["transition"] = str(cl["transition"])
        if cl.get("desaturate"):
            cmap_entry["desaturate"] = True
            tl_entry["desaturate"] = True
        clause_map.append(cmap_entry)
        tl_video.append(tl_entry)

    out_dir.mkdir(parents=True, exist_ok=True)
    batches = [{"adds": adds[i : i + max(1, batch_size)]} for i in range(0, len(adds), max(1, batch_size))]
    chatcut_payload = {
        "scope": scope,
        "format": profile.format,
        "framing": profile.framing,
        "fps": fps,
        "clip_count": len(adds),
        "batches": batches,
        "clause_map": clause_map,
    }
    chatcut_path = save_json(out_dir / f"chatcut_batch_{scope}.json", chatcut_payload)

    sources = dict(plan.get("sources") or {})
    if "s1" not in sources and plan.get("source_video"):
        sources["s1"] = str(plan["source_video"])
    timeline_payload = {
        "schema_version": 3,
        "canvas": {"width": cw, "height": ch, "fps": fps},
        "sources": sources,
        "video": tl_video,
    }
    timeline_scope_path = save_json(out_dir / f"timeline_{scope}.json", timeline_payload)
    timeline_full_path = None
    if scope == "full":
        timeline_full_path = save_json(out_dir / "timeline.json", timeline_payload)

    return {
        "scope": scope,
        "clip_count": len(adds),
        "batch_count": len(batches),
        "chatcut_batch_path": str(chatcut_path),
        "timeline_scope_path": str(timeline_scope_path),
        "timeline_path": str(timeline_full_path) if timeline_full_path else None,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap compile-plan",
        description="Compile shot_plan.json into ChatCut edit_item batches and timeline.json.",
    )
    ap.add_argument("plan", type=Path, help="Path to shot_plan.json")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory")
    ap.add_argument("--scope", choices=("hook", "remaining", "full"), default="full", help="Slice to compile")
    ap.add_argument("--video-asset-id", default="ASSET_VIDEO_1", help="ChatCut video assetId")
    ap.add_argument("--video-track", default="V1", help="ChatCut target video trackId")
    ap.add_argument("--batch-size", type=int, default=150, help="Max items per ChatCut edit_item call")
    ap.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = ap.parse_args(list(argv) if argv is not None else None)

    plan = load_shot_plan(args.plan)
    report = compile_shot_plan(
        plan,
        args.out_dir,
        scope=args.scope,
        video_asset_id=args.video_asset_id,
        video_track=args.video_track,
        batch_size=args.batch_size,
    )
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(
        f"Compiled {report['clip_count']} clip(s) ({report['scope']}, {report['batch_count']} batch(es)) -> "
        f"{report['chatcut_batch_path']}"
    )
    return 0
