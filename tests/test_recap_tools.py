"""Unit and CLI tests for tuberunner_recaps tools."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tuberunner_recaps import chatcut_check, clip_checks, recap_titles, watch_join
from tuberunner_recaps.core import media as core_media


def test_duplicate_hold_and_rewind_checks(tmp_path: Path) -> None:
    clips = [
        {"id": "c1", "source": "film.mp4", "in": 10.0, "out": 12.0, "duration": 2.0, "timeline_start": 0.0},
        {"id": "c2", "source": "film.mp4", "in": 11.0, "out": 13.0, "duration": 2.0, "timeline_start": 2.0},
    ]
    dups = clip_checks._check_duplicate_clips(clips)
    assert dups, "Expected overlapping source intervals to be flagged as DUP"

    long_clips, _, _ = clip_checks._check_copyright_cuts(clips)
    assert len(long_clips) == 2

    rewind_clips = [
        {"id": "c1", "source": "film.mp4", "in": 20.0, "out": 22.0, "duration": 2.0, "timeline_start": 0.0},
        {"id": "c2", "source": "film.mp4", "in": 18.0, "out": 19.8, "duration": 1.8, "timeline_start": 2.0},
    ]
    rewinds = clip_checks._check_rewinds(rewind_clips)
    assert rewinds, "Expected later-then-earlier source intervals to be flagged as REWIND"

    tl_path = tmp_path / "timeline.json"
    tl_path.write_text(
        json.dumps(
            {
                "schema_version": 3,
                "canvas": {"width": 1080, "height": 1920, "fps": 30},
                "sources": {"s1": "film.mp4"},
                "video": [
                    {"id": "v1", "source": "s1", "in": 10.0, "out": 11.5},
                    {"id": "v2", "source": "s1", "in": 15.0, "out": 16.5},
                ],
            }
        ),
        encoding="utf-8",
    )
    assert clip_checks.main([str(tl_path), "--json"]) == 0


def test_chatcut_check_clean_and_dup_project(tmp_path: Path) -> None:
    proj = tmp_path / "demo.chatcutproject"
    (proj / "assets" / "video").mkdir(parents=True)
    (proj / "timelines").mkdir(parents=True)

    asset_file = tmp_path / "source_movie.mp4"
    asset_file.write_bytes(b"")
    (proj / "assets" / "video" / "v1.json").write_text(
        json.dumps({"id": "v1", "path": str(asset_file)}),
        encoding="utf-8",
    )

    clean_tl = {
        "id": "tl1",
        "fps": 30,
        "videoItems": [
            {"id": "item1", "assetId": "v1", "trackId": "V1", "startFrame": 0, "durationFrames": 60, "sourceIn": 1_000_000},
            {"id": "item2", "assetId": "v1", "trackId": "V1", "startFrame": 60, "durationFrames": 60, "sourceIn": 5_000_000},
        ],
    }
    (proj / "timelines" / "tl1.json").write_text(json.dumps(clean_tl), encoding="utf-8")
    assert chatcut_check.main([str(proj), "--json"]) == 0

    dup_tl = {
        "id": "tl1",
        "fps": 30,
        "videoItems": [
            {"id": "item1", "assetId": "v1", "trackId": "V1", "startFrame": 0, "durationFrames": 60, "sourceIn": 1_000_000},
            {"id": "item2", "assetId": "v1", "trackId": "V1", "startFrame": 60, "durationFrames": 60, "sourceIn": 1_500_000},
        ],
    }
    (proj / "timelines" / "tl1.json").write_text(json.dumps(dup_tl), encoding="utf-8")
    assert chatcut_check.main([str(proj), "--json"]) == 1


def test_watch_join_cells() -> None:
    row = "| 0.0 | 5.5 | Hero enters | Hero | \"Hello\" | 1.2s wide | Establishes scene | [observed] |"
    parsed = watch_join.cells(row)
    assert parsed[0] == "0.0"
    assert parsed[2] == "Hero enters"
    assert parsed[-1] == "[observed]"


def test_recap_titles_classification() -> None:
    r1 = recap_titles.analyze_recap_title("In 2099, Every Citizen Must Pass a Test")
    assert r1["opener_type"] == "time_or_world_setting"
    assert r1["archetype"] == "world_rule_dystopia"

    r2 = recap_titles.analyze_recap_title("A Man Buys a House Unaware of What Lives Inside")
    assert r2["opener_type"] == "anonymous_protagonist"
    assert r2["archetype"] == "dramatic_irony_trap"

    r3 = recap_titles.analyze_recap_title("Astronauts Land on Mars Only To Find a Body")
    assert r3["opener_type"] == "role_or_group"
    assert r3["archetype"] == "premise_twist_but_only_to"


@pytest.mark.parametrize(
    "args",
    [
        ["--help"],
        ["split-movie", "--help"],
        ["subtitles", "--help"],
        ["shots", "--help"],
        ["watch", "--help"],
        ["chatcut-check", "--help"],
        ["check-clips", "--help"],
        ["analyze-titles", "--help"],
    ],
)
def test_recap_cli_help(args: list[str]) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "tuberunner_recaps.cli", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr


def test_hwaccel_input_args_and_decode_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TUBERUNNER_NO_HWACCEL", raising=False)
    args = core_media.hwaccel_input_args()
    assert args in (["-hwaccel", "d3d11va"], ["-hwaccel", "auto"])

    monkeypatch.setenv("TUBERUNNER_NO_HWACCEL", "1")
    assert core_media.hwaccel_input_args() == []
    monkeypatch.delenv("TUBERUNNER_NO_HWACCEL", raising=False)

    calls: list[list[str]] = []

    def fake_run(cmd, **_kwargs):
        calls.append(list(cmd))
        rc = 1 if "-hwaccel" in cmd else 0
        return subprocess.CompletedProcess(cmd, rc, stdout="", stderr="hwaccel failed" if rc else "")

    monkeypatch.setattr(core_media.subprocess, "run", fake_run)
    res = core_media.run_ffmpeg_decode(["-version"], check=True)
    assert res.returncode == 0
    assert len(calls) == 2
    assert "-hwaccel" in calls[0]
    assert "-hwaccel" not in calls[1]


def test_longform_copyright_policy_checks_fail_clip_and_chatcut(tmp_path: Path) -> None:
    tl_path = tmp_path / "lf_bad.json"
    tl_path.write_text(
        json.dumps(
            {
                "schema_version": 3,
                "canvas": {"width": 1920, "height": 1080, "fps": 30},
                "sources": {"s1": "film.mp4"},
                "video": [
                    {"id": "v1", "source": "s1", "in": 10.0, "out": 12.5},
                    {"id": "v2", "source": "s1", "in": 14.0, "out": 16.5},
                ],
            }
        ),
        encoding="utf-8",
    )
    # Without --format, legacy check passes; with --format long-form, 1.5s gap < 3.0s and 5.0s run > 4.5s -> fails
    assert clip_checks.main([str(tl_path), "--json"]) == 0
    assert clip_checks.main([str(tl_path), "--format", "long-form", "--json"]) == 1

    proj = tmp_path / "lf.chatcutproject"
    (proj / "assets" / "video").mkdir(parents=True)
    (proj / "timelines").mkdir(parents=True)
    asset_file = tmp_path / "movie.mp4"
    asset_file.write_bytes(b"")
    (proj / "assets" / "video" / "v1.json").write_text(
        json.dumps({"id": "v1", "path": str(asset_file)}),
        encoding="utf-8",
    )
    tl_cc = {
        "id": "tl1",
        "fps": 30,
        "videoItems": [
            {"id": "item1", "assetId": "v1", "trackId": "V1", "startFrame": 0, "durationFrames": 60, "sourceIn": 1_000_000},
        ],
        "audioItems": [
            {"id": "aud1", "assetId": "v1", "trackId": "A1", "startFrame": 0, "durationFrames": 60, "sourceIn": 1_000_000},
        ],
    }
    (proj / "timelines" / "tl1.json").write_text(json.dumps(tl_cc), encoding="utf-8")
    assert chatcut_check.main([str(proj), "--format", "shorts", "--json"]) == 0
    assert chatcut_check.main([str(proj), "--format", "long-form", "--json"]) == 1
