"""Backwards-compatible shim for tuberunner_recaps.core.media."""

from tuberunner_recaps.core.media import (
    frame_count,
    has_tool,
    hwaccel_input_args,
    load_json,
    parse_fps,
    probe_media,
    run_cmd,
    run_ffmpeg_decode,
    save_json,
    timeline_video_spans,
    transcode_review_proxy,
)

__all__ = [
    "frame_count",
    "has_tool",
    "hwaccel_input_args",
    "load_json",
    "parse_fps",
    "probe_media",
    "run_cmd",
    "run_ffmpeg_decode",
    "save_json",
    "timeline_video_spans",
    "transcode_review_proxy",
]
