"""Unit and integration tests for Tier-1 B-roll bank and Tier-2 scene shot catalog."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tuberunner_recaps.directing.catalog import default_crop_x, index_scenes, parse_ranges, query_shots
from tuberunner_recaps.ingest import watch_join
from tuberunner_recaps.ingest.broll_bank import load_broll_bank


def test_parse_ranges_and_default_crop_x() -> None:
    assert parse_ranges("100-120, 10-20, 15-30") == [(10.0, 30.0), (100.0, 120.0)]
    # 1920x800 -> 1080x1920 (9:16): crop_w = round(800 * 1080 / 1920) = 450, crop_x = (1920 - 450) // 2 = 735
    assert default_crop_x(1920, 800, 1080, 1920) == 735
    # 1920x800 -> 1080x1080 (1:1): crop_w = 800, crop_x = (1920 - 800) // 2 = 560
    assert default_crop_x(1920, 800, 1080, 1080) == 560
    assert default_crop_x(1080, 1920, 1080, 1920) == 0


def test_watch_join_merges_broll_bank_and_warns_on_dark_broll(tmp_path: Path) -> None:
    proj = tmp_path / "demo-proj"
    watch = proj / "media" / "watch"
    watch.mkdir(parents=True)

    (proj / "WATCH.md").write_text(
        "# Watch Notes: Demo\n\n## Cast sheet\n\n| name | role | appearance |\n|---|---|---|\n| Hero | Lead | Jacket |\n",
        encoding="utf-8",
    )
    (watch / "parts.json").write_text(
        json.dumps([{"part": 1, "start": 0.0, "end": 30.0}]),
        encoding="utf-8",
    )
    (watch / "luma.tsv").write_text(
        "time\tluma\n5.00\t120.0\n15.00\t10.0\n",
        encoding="utf-8",
    )
    (watch / "part_01.md").write_text(
        "# Part 01\n\n- checked: yes\n\n## Beats\n\n"
        "| start | end | what | who | dialogue | shots | meaning | tag |\n"
        "|---|---|---|---|---|---|---|---|\n"
        "| 0.0 | 30.0 | Hero walks through city | Hero | None | WS | Setup | [observed] |\n\n"
        "## B-roll bank\n\n"
        "| start | end | category | who | visual | scale | crop_x | spoiler_after_s | note |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| 4.0 | 6.5 | world | Hero | Neon city skyline | EWS | 480 | 0 | Establishing |\n"
        "| 14.0 | 16.0 | atmosphere | None | Dark alley shadow | WS | | 10.0 | Too dark |\n",
        encoding="utf-8",
    )

    rc = watch_join.main([str(proj)])
    assert rc == 1  # dark broll entry triggers problem in review.md

    broll_tsv = watch / "broll_bank.tsv"
    assert broll_tsv.is_file()
    rows = load_broll_bank(broll_tsv)
    assert len(rows) == 2
    assert rows[0]["broll_id"] == "B001"
    assert rows[0]["category"] == "world"
    assert rows[1]["broll_id"] == "B002"
    assert "broll_bank.tsv" in (proj / "WATCH.md").read_text(encoding="utf-8")

    # Query broll with spoiler ceiling 5.0 excludes B002 (spoiler_after_s=10.0)
    safe = query_shots(broll_tsv=broll_tsv, max_spoiler_s=5.0)
    assert [r["ref"] for r in safe] == ["B001"]


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe required")
def test_index_scene_and_refresh_preserves_annotations(tmp_path: Path) -> None:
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
    cuts_csv = tmp_path / "cuts.csv"
    cuts_csv.write_text("1.500\n2.800\n", encoding="utf-8")
    luma_tsv = tmp_path / "luma.tsv"
    luma_tsv.write_text("time\tluma\n0.50\t90.0\n2.00\t12.0\n3.20\t110.0\n", encoding="utf-8")

    out_dir = tmp_path / "directing"
    rep = index_scenes(
        video,
        [(0.0, 4.0)],
        out_dir,
        cuts_path=cuts_csv,
        luma_path=luma_tsv,
        canvas=(1080, 1920),
    )
    assert rep["shot_count"] == 3
    assert rep["usable_count"] == 2
    assert len(rep["sheets"]) == 1
    assert Path(rep["sheets"][0]).is_file()

    cat_path = out_dir / "shots_catalog.tsv"
    rows = list(csv.DictReader(cat_path.open(encoding="utf-8"), delimiter="\t"))
    assert rows[1]["dark"] == "yes"
    assert rows[1]["usable"] == "no"

    # Annotate shot S0001 and re-run refresh
    rows[0]["who"] = "Hero"
    rows[0]["action"] = "Hero draws sword"
    rows[0]["scale"] = "MCU"
    with cat_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t")
        w.writeheader()
        w.writerows(rows)

    index_scenes(
        video,
        [(0.0, 4.0)],
        out_dir,
        cuts_path=cuts_csv,
        luma_path=luma_tsv,
        canvas=(1080, 1920),
        refresh=True,
        write_contact_sheets=False,
    )
    hits = query_shots(catalog_tsv=cat_path, who="hero", scale="MCU")
    assert len(hits) == 1
    assert hits[0]["action"] == "Hero draws sword"


@pytest.mark.parametrize("subcmd", ["index-scene", "query-shots"])
def test_directing_index_cli_help(subcmd: str) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "tuberunner_recaps.cli", subcmd, "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
