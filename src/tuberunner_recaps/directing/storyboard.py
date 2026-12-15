"""Cropped IN | MID | OUT storyboard JPEG generator for one-shot vision verification."""

from __future__ import annotations

import argparse
import json
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageDraw, ImageFont

from tuberunner_recaps.core.frames import _extract_single_frame, _probe_font
from tuberunner_recaps.core.media import save_json
from tuberunner_recaps.core.profiles import resolve_format_profile
from tuberunner_recaps.directing.shot_plan import load_shot_plan, normalize_clause_crop

__all__ = ["render_storyboard"]


def _load_pil_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    font_path = _probe_font()
    if font_path:
        try:
            return ImageFont.truetype(font_path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def render_storyboard(
    plan: dict[str, Any],
    out_dir: Path,
    *,
    video_override: Path | None = None,
    rows_per_page: int = 8,
    thumb_height: int = 180,
) -> dict[str, Any]:
    """Render cropped IN | MID | OUT storyboard JPEGs paired with spoken narration clauses."""
    video = Path(video_override) if video_override else Path(str(plan.get("source_video") or ""))
    if not video.is_file():
        raise FileNotFoundError(f"Source video not found for storyboard: {video}")

    profile = resolve_format_profile(plan)
    canvas = plan.get("canvas") or {}
    default_cw, default_ch = (
        profile.default_canvas if plan.get("format") else (1080, 1920)
    )
    cw = int(canvas.get("width") or default_cw)
    ch = int(canvas.get("height") or default_ch)
    sw = int(plan.get("source_width") or 0)
    sh = int(plan.get("source_height") or 0)

    active_clauses = [
        cl
        for cl in (plan.get("clauses") or ())
        if not cl.get("rewrite_needed") and cl.get("src_in") is not None and cl.get("src_out") is not None
    ]

    out_dir.mkdir(parents=True, exist_ok=True)
    font_title = _load_pil_font(15)
    font_body = _load_pil_font(14)
    font_badge = _load_pil_font(12)

    thumb_w = max(80, round(thumb_height * (cw / ch)))
    gap = 8
    pad = 12
    text_col_w = 540
    row_h = max(thumb_height + 16, 130)
    page_w = pad + 3 * thumb_w + 2 * gap + 16 + text_col_w + pad

    pages_meta: list[dict[str, Any]] = []

    for page_idx, start_i in enumerate(range(0, len(active_clauses), max(1, rows_per_page)), 1):
        batch = active_clauses[start_i : start_i + max(1, rows_per_page)]
        page_h = pad * 2 + len(batch) * row_h + max(0, len(batch) - 1) * gap
        page_img = Image.new("RGB", (page_w, page_h), color=(18, 20, 24))
        draw = ImageDraw.Draw(page_img)

        jobs: list[tuple[int, int, str, float, tuple[int, int, int, int] | None, str]] = []
        for r_idx, cl in enumerate(batch):
            s_in = float(cl["src_in"])
            s_out = float(cl["src_out"])
            margin = min(0.08, max(0.01, (s_out - s_in) * 0.15))
            times = (
                ("IN", min(s_out, s_in + margin)),
                ("MID", 0.5 * (s_in + s_out)),
                ("OUT", max(s_in, s_out - margin)),
            )
            effective_framing = str(cl.get("framing") or profile.framing).strip().lower()
            crop_box: tuple[int, int, int, int] | None = None
            if sw > 0 and sh > 0:
                crop_box = normalize_clause_crop(
                    cl,
                    source_width=sw,
                    source_height=sh,
                    canvas_width=cw,
                    canvas_height=ch,
                    framing=effective_framing,
                )
            for t_idx, (badge, t_val) in enumerate(times):
                jobs.append((r_idx, t_idx, badge, t_val, crop_box, effective_framing))

        with tempfile.TemporaryDirectory(prefix="storyboard_") as tmp:
            tmp_dir = Path(tmp)

            def _extract_job(job: tuple[int, int, str, float, tuple[int, int, int, int] | None, str]) -> None:
                r_idx, t_idx, _badge, t_val, crop_box, eff_framing = job
                out_f = tmp_dir / f"r{r_idx:03d}_t{t_idx}.jpg"
                if eff_framing == "contain":
                    _extract_single_frame(
                        video,
                        t_val,
                        out_f,
                        width=thumb_w,
                        crop=crop_box,
                    )
                else:
                    _extract_single_frame(
                        video,
                        t_val,
                        out_f,
                        width=thumb_w,
                        height=thumb_height,
                        crop=crop_box,
                    )

            with ThreadPoolExecutor(4) as pool:
                list(pool.map(_extract_job, jobs))

            for r_idx, cl in enumerate(batch):
                y0 = pad + r_idx * (row_h + gap)
                draw.rectangle((pad - 2, y0 - 2, page_w - pad + 2, y0 + row_h - 4), fill=(28, 31, 38), outline=(52, 58, 70))

                for t_idx in range(3):
                    job = next(j for j in jobs if j[0] == r_idx and j[1] == t_idx)
                    badge, t_val, eff_framing = job[2], job[3], job[5]
                    frame_path = tmp_dir / f"r{r_idx:03d}_t{t_idx}.jpg"
                    tx = pad + 4 + t_idx * (thumb_w + gap)
                    ty = y0 + 6
                    if frame_path.is_file():
                        with Image.open(frame_path) as im:
                            rgb = im.convert("RGB")
                            if cl.get("desaturate"):
                                rgb = rgb.convert("L").convert("RGB")
                            if eff_framing == "contain":
                                scale = min(thumb_w / max(1, rgb.width), thumb_height / max(1, rgb.height))
                                nw = max(1, round(rgb.width * scale))
                                nh = max(1, round(rgb.height * scale))
                                resized = rgb.resize((nw, nh))
                                tile = Image.new("RGB", (thumb_w, thumb_height), (0, 0, 0))
                                tile.paste(resized, ((thumb_w - nw) // 2, (thumb_height - nh) // 2))
                            else:
                                tile = rgb.resize((thumb_w, thumb_height))
                        page_img.paste(tile, (tx, ty))
                    badge_txt = f"{badge} {t_val:.1f}s"
                    draw.rectangle((tx + 2, ty + 2, tx + 88, ty + 20), fill=(0, 0, 0))
                    draw.text((tx + 5, ty + 4), badge_txt, fill=(255, 224, 102), font=font_badge)

                text_x = pad + 4 + 3 * thumb_w + 2 * gap + 14
                text_y = y0 + 8
                cid = str(cl.get("clause_id") or "")
                tl_s = float(cl.get("timeline_start") or 0.0)
                tl_e = float(cl.get("timeline_end") or 0.0)
                mode = str(cl.get("mode") or "")
                ref = str(cl.get("shot_ref") or "")
                crop_x = cl.get("crop_x", 0)
                bw_tag = " | B&W" if cl.get("desaturate") else ""
                header_line = f"{cid} | {tl_s:.2f}-{tl_e:.2f}s | {mode} | {ref} | crop x={crop_x}{bw_tag}"
                draw.text((text_x, text_y), header_line, fill=(130, 200, 255), font=font_title)
                text_y += 24

                spoken = f"Spoken: \"{str(cl.get('text') or '').strip()}\""
                for line in textwrap.wrap(spoken, width=64)[:4]:
                    draw.text((text_x, text_y), line, fill=(242, 244, 248), font=font_body)
                    text_y += 19

                text_y += 4
                expect = f"Expect: {str(cl.get('on_screen') or '').strip()}"
                for line in textwrap.wrap(expect, width=64)[:4]:
                    draw.text((text_x, text_y), line, fill=(185, 215, 190), font=font_body)
                    text_y += 19

        page_path = out_dir / f"storyboard_{page_idx:02d}.jpg"
        page_img.save(page_path, format="JPEG", quality=80, optimize=True)
        pages_meta.append(
            {
                "page": page_idx,
                "path": str(page_path),
                "size_bytes": page_path.stat().st_size,
                "clause_ids": [str(cl.get("clause_id") or "") for cl in batch],
            }
        )

    manifest = {
        "clause_count": len(active_clauses),
        "page_count": len(pages_meta),
        "pages": pages_meta,
    }
    manifest_path = save_json(out_dir / "storyboard_manifest.json", manifest)
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap storyboard",
        description="Render cropped IN | MID | OUT storyboard JPEGs from shot_plan.json.",
    )
    ap.add_argument("plan", type=Path, help="Path to shot_plan.json")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory for storyboard_NN.jpg")
    ap.add_argument("--video", type=Path, default=None, help="Override source video path")
    ap.add_argument("--rows-per-page", type=int, default=8, help="Clauses per storyboard page (default 8)")
    ap.add_argument("--thumb-height", type=int, default=180, help="Thumbnail height in pixels (default 180)")
    ap.add_argument("--json", action="store_true", help="Emit JSON manifest")
    args = ap.parse_args(list(argv) if argv is not None else None)

    plan = load_shot_plan(args.plan)
    manifest = render_storyboard(
        plan,
        args.out_dir,
        video_override=args.video,
        rows_per_page=args.rows_per_page,
        thumb_height=args.thumb_height,
    )
    if args.json:
        print(json.dumps(manifest, indent=2))
        return 0
    print(f"Rendered {manifest['page_count']} storyboard page(s) for {manifest['clause_count']} clause(s):")
    for p in manifest["pages"]:
        print(f"  {p['path']}  ({p['size_bytes'] // 1024} KB)")
    return 0
