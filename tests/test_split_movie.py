"""Unit and integration tests for tuberunner_recaps.split_movie."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tuberunner_recaps.cli import main as cli_main
from tuberunner_recaps._common import probe_media
from tuberunner_recaps._subtitles import parse_srt, write_srt
from tuberunner_recaps.split_movie import (
    DialogueGap,
    find_dialogue_gaps,
    plan_cuts,
    resolve_subtitles,
    slice_subtitles,
    split_movie,
)


def test_find_dialogue_gaps_merges_overlaps_and_finds_pauses() -> None:
    cues = [
        {"start": 2.0, "end": 5.0, "text": "Line 1"},
        {"start": 4.0, "end": 7.5, "text": "Overlapping line 2"},
        {"start": 10.0, "end": 12.0, "text": "Line 3"},
    ]
    gaps = find_dialogue_gaps(cues, duration=15.0)
    assert gaps == [
        DialogueGap(0.0, 2.0),
        DialogueGap(7.5, 10.0),
        DialogueGap(12.0, 15.0),
    ]


def test_plan_cuts_prefers_keyframe_inside_dialogue_free_gap() -> None:
    # 100s movie, 2 parts -> target at 50.0s.
    # Dialogue covers [0..45] and [47..48.5] and [54..100], leaving gaps [45..47] and [48.5..54].
    cues = [
        {"start": 0.0, "end": 45.0, "text": "Part A"},
        {"start": 47.0, "end": 48.5, "text": "Short beat"},
        {"start": 54.0, "end": 100.0, "text": "Part B"},
    ]
    # Keyframes at 44.0 (in dialogue), 49.0 (in gap), 52.0 (in gap, farther from 50), 55.0 (in dialogue).
    cuts = plan_cuts(
        100.0,
        cues,
        parts=2,
        window=15.0,
        min_gap=1.0,
        reencode=False,
        keyframe_probe_fn=lambda _s, _e: [44.0, 49.0, 52.0, 55.0],
    )
    assert len(cuts) == 1
    assert cuts[0].cut_time == 49.0
    assert cuts[0].method == "keyframe_in_gap"
    assert cuts[0].gap_start == 48.5
    assert cuts[0].gap_end == 54.0


def test_plan_cuts_falls_back_to_midpoint_when_reencode_or_no_keyframe() -> None:
    cues = [
        {"start": 0.0, "end": 48.0, "text": "Before"},
        {"start": 52.0, "end": 100.0, "text": "After"},
    ]
    cuts_no_kf = plan_cuts(
        100.0,
        cues,
        parts=2,
        window=15.0,
        reencode=False,
        keyframe_probe_fn=lambda _s, _e: [40.0, 60.0],
    )
    assert cuts_no_kf[0].cut_time == 50.0
    assert cuts_no_kf[0].method == "gap_midpoint_no_kf"

    cuts_reencode = plan_cuts(
        100.0,
        cues,
        parts=2,
        window=15.0,
        reencode=True,
    )
    assert cuts_reencode[0].cut_time == 50.0
    assert cuts_reencode[0].method == "gap_midpoint"


def test_plan_cuts_with_silence_refinement() -> None:
    cues = [
        {"start": 0.0, "end": 46.0, "text": "Before"},
        {"start": 54.0, "end": 100.0, "text": "After"},
    ]
    cuts = plan_cuts(
        100.0,
        cues,
        parts=2,
        window=15.0,
        reencode=True,
        refine_silence=True,
        silence_probe_fn=lambda _s, _e: [(47.0, 47.5), (51.0, 53.0)],
    )
    assert len(cuts) == 1
    assert cuts[0].cut_time == 52.0
    assert cuts[0].method == "silence_in_gap"


def test_slice_subtitles_shifts_timestamps_and_clamps_edges() -> None:
    cues = [
        {"start": 5.0, "end": 8.0, "text": "Earlier"},
        {"start": 9.0, "end": 12.0, "text": "Straddles start"},
        {"start": 13.0, "end": 15.0, "text": "Inside"},
        {"start": 19.0, "end": 22.0, "text": "Straddles end"},
        {"start": 25.0, "end": 27.0, "text": "Later"},
    ]
    sliced = slice_subtitles(cues, part_start=10.0, part_end=20.0)
    assert sliced == [
        {"start": 0.0, "end": 2.0, "text": "Straddles start"},
        {"start": 3.0, "end": 5.0, "text": "Inside"},
        {"start": 9.0, "end": 10.0, "text": "Straddles end"},
    ]


def test_resolve_subtitles_order_explicit_and_sidecar(tmp_path: Path) -> None:
    video = tmp_path / "movie.mp4"
    video.write_bytes(b"fake-video")

    sidecar = tmp_path / "movie.srt"
    write_srt([{"start": 1.0, "end": 2.0, "text": "Sidecar line"}], sidecar)

    explicit = tmp_path / "custom.srt"
    write_srt([{"start": 1.0, "end": 2.0, "text": "Explicit line"}], explicit)

    path_exp, kind_exp = resolve_subtitles(video, srt_path=explicit, no_opensubtitles=True)
    assert path_exp == explicit
    assert kind_exp == "explicit"

    path_side, kind_side = resolve_subtitles(video, no_opensubtitles=True)
    assert path_side == sidecar
    assert kind_side == "sidecar"


def test_resolve_subtitles_missing_raises_without_api_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    video = tmp_path / "no_subs.mp4"
    video.write_bytes(b"fake-video")
    monkeypatch.delenv("OPENSUBTITLES_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="OPENSUBTITLES_API_KEY is not set"):
        resolve_subtitles(video, subtitle_streams=[])


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe required")
def test_dry_run_and_end_to_end_synthetic_ffmpeg_split(tmp_path: Path) -> None:
    video = tmp_path / "sample_movie.mp4"
    srt = tmp_path / "sample_movie.srt"
    out_dir = tmp_path / "out_parts"

    # Generate a 20-second synthetic MP4 with keyframes every 1s.
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=20",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=20",
            "-c:v", "libx264", "-preset", "ultrafast", "-g", "24", "-keyint_min", "24",
            "-c:a", "aac", "-b:a", "64k",
            str(video),
        ],
        check=True,
    )

    # Dialogue with clear pauses around 5s, 10s, and 15s for 4 parts.
    write_srt(
        [
            {"start": 1.0, "end": 3.5, "text": "Opening line"},
            {"start": 6.5, "end": 8.5, "text": "Second act"},
            {"start": 11.5, "end": 13.5, "text": "Third act"},
            {"start": 16.5, "end": 19.0, "text": "Closing line"},
        ],
        srt,
    )

    # Dry run should not create output files.
    dry_manifest = split_movie(video, parts=4, out_dir=out_dir, dry_run=True, window=4.0, min_gap=1.0)
    assert dry_manifest["dry_run"] is True
    assert len(dry_manifest["parts"]) == 4
    assert not out_dir.exists()

    # Real CLI run via tuberunner split-movie.
    rc = cli_main(["split-movie", str(video), "--parts", "4", "--out", str(out_dir), "--window", "4", "--min-gap", "1.0"])
    assert rc == 0

    manifest_path = out_dir / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["parts"]) == 4
    assert manifest["subtitle_source"] == "sidecar"

    for idx, part in enumerate(manifest["parts"], start=1):
        p_vid = Path(part["video_path"])
        p_srt = Path(part["srt_path"])
        assert p_vid.is_file()
        assert p_srt.is_file()
        assert p_vid.name == f"part_{idx:02d}.mp4"
        assert p_srt.name == f"part_{idx:02d}.srt"

        probed = probe_media(p_vid)
        assert probed["has_video"] is True
        assert probed["duration_s"] > 1.0

        part_cues = parse_srt(p_srt)
        assert len(part_cues) == part["subtitle_count"] == 1
        assert part_cues[0]["start"] >= 0.0
        assert part_cues[0]["end"] <= part["duration"] + 0.5
