"""Unit and integration tests for shot_plan validation, storyboard, compiler, and drift QC."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tuberunner_recaps.checks import chatcut_check, clip_checks
from tuberunner_recaps.directing import compile_shot_plan, render_storyboard, validate_shot_plan


def _sample_plan(source_video: str = "film.mp4") -> dict:
    return {
        "schema_version": 1,
        "project": "demo-short",
        "source_video": source_video,
        "source_width": 1920,
        "source_height": 800,
        "canvas": {"width": 1080, "height": 1920, "fps": 30},
        "hook_end_s": 3.0,
        "spoiler_ceiling_s": 2500.0,
        "clauses": [
            {
                "clause_id": "C001",
                "line_id": "S1_01",
                "text": "He stepped into the glowing ring.",
                "mode": "hook-flashforward",
                "timeline_start": 0.0,
                "timeline_end": 1.5,
                "shot_ref": "S0010",
                "src_in": 1200.0,
                "src_out": 1201.5,
                "crop_x": 735,
                "crop_y": 0,
                "crop_w": 450,
                "crop_h": 800,
                "on_screen": "Hero in center of glowing ring",
                "why": "Immediate visual hook",
            },
            {
                "clause_id": "C002",
                "line_id": "S1_02",
                "text": "The city had banned all magic.",
                "mode": "lore-montage",
                "timeline_start": 1.5,
                "timeline_end": 3.0,
                "shot_ref": "B001",
                "src_in": 40.0,
                "src_out": 41.5,
                "crop_x": 400,
                "crop_y": 0,
                "crop_w": 450,
                "crop_h": 800,
                "on_screen": "Wide city skyline",
                "why": "Establishes world rule",
            },
            {
                "clause_id": "C003",
                "line_id": "S2_01",
                "text": "Don't move a muscle.",
                "mode": "film-dialogue-clip",
                "timeline_start": 3.0,
                "timeline_end": 4.5,
                "shot_ref": "CLIP1",
                "src_in": 500.0,
                "src_out": 501.5,
                "crop_x": 735,
                "crop_y": 0,
                "crop_w": 450,
                "crop_h": 800,
                "on_screen": "Guard speaks close-up",
                "why": "Spoken film beat",
            },
        ],
    }


def test_validate_shot_plan_clean_and_error_gates() -> None:
    clean = _sample_plan()
    broll = [{"broll_id": "B001", "spoiler_after_s": "100.0"}]
    res_ok = validate_shot_plan(
        clean,
        cuts=[10.0, 1199.5, 1202.0],
        luma_samples=[(40.5, 110.0), (1200.5, 130.0)],
        broll_rows=broll,
    )
    assert res_ok["pass"] is True
    assert res_ok["errors"] == []

    # Trigger CUT_STRADDLE, TOO_DARK, DUP, SPOILER_LEAK, CROP_OUT_OF_BOUNDS, REWRITE_BLOCKER
    bad = _sample_plan()
    bad["clauses"][0]["src_in"] = 1200.0
    bad["clauses"][0]["src_out"] = 1201.5
    bad["clauses"][1]["src_in"] = 1200.5  # DUP with C001
    bad["clauses"][1]["src_out"] = 1202.0
    bad["clauses"][2]["crop_x"] = 1700  # 1700 + 450 > 1920
    bad["clauses"].append(
        {
            "clause_id": "C004",
            "line_id": "S3_01",
            "text": "Missing line",
            "mode": "literal-action",
            "rewrite_needed": True,
            "why": "No footage exists",
        }
    )
    res_bad = validate_shot_plan(
        bad,
        cuts=[1200.8],  # straddles C001 and C002
        luma_samples=[(1200.4, 8.0), (1201.0, 9.0)],  # dark
        broll_rows=[{"broll_id": "B001", "spoiler_after_s": "3000.0"}],  # > 2500 ceiling
    )
    assert res_bad["pass"] is False
    codes = {e["code"] for e in res_bad["errors"]}
    assert "CUT_STRADDLE" in codes
    assert "TOO_DARK" in codes
    assert "DUP" in codes
    assert "SPOILER_LEAK" in codes
    assert "CROP_OUT_OF_BOUNDS" in codes
    assert len(res_bad["rewrite_blockers"]) == 1


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_render_storyboard_creates_cropped_pages(tmp_path: Path) -> None:
    video = tmp_path / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=24:duration=4",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(video),
        ],
        check=True,
    )
    plan = {
        "schema_version": 1,
        "project": "sb-test",
        "source_video": str(video),
        "source_width": 640,
        "source_height": 360,
        "canvas": {"width": 1080, "height": 1920, "fps": 30},
        "clauses": [
            {
                "clause_id": "C001",
                "line_id": "S1_01",
                "text": "First visual clause spoken here.",
                "mode": "literal-action",
                "timeline_start": 0.0,
                "timeline_end": 1.5,
                "shot_ref": "S0001",
                "src_in": 0.2,
                "src_out": 1.7,
                "crop_x": 219,
                "crop_y": 0,
                "crop_w": 202,
                "crop_h": 360,
                "on_screen": "Test pattern centered",
            },
            {
                "clause_id": "C002",
                "line_id": "S1_02",
                "text": "Second visual clause spoken here.",
                "mode": "commentary-reaction",
                "timeline_start": 1.5,
                "timeline_end": 3.0,
                "shot_ref": "S0002",
                "src_in": 2.0,
                "src_out": 3.5,
                "crop_x": 219,
                "crop_y": 0,
                "crop_w": 202,
                "crop_h": 360,
                "on_screen": "Test pattern later",
            },
        ],
    }
    sb_dir = tmp_path / "storyboards"
    manifest = render_storyboard(plan, sb_dir, rows_per_page=1, thumb_height=160)
    assert manifest["page_count"] == 2
    assert manifest["clause_count"] == 2
    assert Path(manifest["manifest_path"]).is_file()
    for page in manifest["pages"]:
        assert Path(page["path"]).is_file()
        assert page["size_bytes"] > 1000


def test_compile_shot_plan_and_drift_qc(tmp_path: Path) -> None:
    plan = _sample_plan()
    plan_path = tmp_path / "shot_plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")

    out_dir = tmp_path / "compiled"
    hook_rep = compile_shot_plan(plan, out_dir, scope="hook", video_asset_id="VID_MAIN", video_track="V1")
    assert hook_rep["clip_count"] == 2
    rem_rep = compile_shot_plan(plan, out_dir, scope="remaining", video_asset_id="VID_MAIN", video_track="V1")
    assert rem_rep["clip_count"] == 1
    full_rep = compile_shot_plan(plan, out_dir, scope="full", video_asset_id="VID_MAIN", video_track="V1")
    assert full_rep["clip_count"] == 3
    assert Path(full_rep["timeline_path"]).is_file()

    batch = json.loads(Path(full_rep["chatcut_batch_path"]).read_text(encoding="utf-8"))
    adds = batch["batches"][0]["adds"]
    assert adds[0]["startFrame"] == 0
    assert adds[0]["durationFrames"] == 45
    assert adds[0]["sourceIn"] == 1_200_000_000.0
    assert adds[0]["media"] == "video"
    # 1920x800 cropped to 450x800 (x=735) scaled to 1080x1920 -> scale=2.4, width=4608.0, left=-1764.0
    assert adds[0]["width"] == 4608.0
    assert adds[0]["height"] == 1920.0
    assert adds[0]["left"] == -1764.0
    assert adds[2]["media"] == "audio-video"

    # check-clips passes on compiled timeline.json
    assert clip_checks.main([full_rep["timeline_path"], "--plan", str(plan_path), "--json"]) == 0

    # Build a ChatCut project from compiled batch, then introduce 0.5s VO sync drift on item 2
    proj = tmp_path / "cc.chatcutproject"
    (proj / "assets" / "video").mkdir(parents=True)
    (proj / "timelines").mkdir(parents=True)
    src_file = tmp_path / "film.mp4"
    src_file.write_bytes(b"")
    (proj / "assets" / "video" / "VID_MAIN.json").write_text(
        json.dumps({"id": "VID_MAIN", "path": str(src_file)}), encoding="utf-8"
    )
    video_items = [
        {
            "id": f"item{i}",
            "assetId": a["assetId"],
            "trackId": a["trackId"],
            "startFrame": a["startFrame"],
            "durationFrames": a["durationFrames"],
            "sourceIn": a["sourceIn"],
        }
        for i, a in enumerate(adds, 1)
    ]
    (proj / "timelines" / "tl1.json").write_text(
        json.dumps({"id": "tl1", "fps": 30, "videoItems": video_items}), encoding="utf-8"
    )
    assert chatcut_check.main([str(proj), "--plan", str(plan_path), "--json"]) == 0

    # Shift item2 by 15 frames (0.5s drift) -> chatcut-check must fail
    video_items[1]["startFrame"] += 15
    (proj / "timelines" / "tl1.json").write_text(
        json.dumps({"id": "tl1", "fps": 30, "videoItems": video_items}), encoding="utf-8"
    )
    assert chatcut_check.main([str(proj), "--plan", str(plan_path), "--json"]) == 1


@pytest.mark.parametrize("subcmd", ["validate-plan", "storyboard", "compile-plan"])
def test_directing_pipeline_cli_help(subcmd: str) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "tuberunner_recaps.cli", subcmd, "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
