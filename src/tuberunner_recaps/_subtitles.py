"""Backwards-compatible shim for tuberunner_recaps.core.subtitles."""

from tuberunner_recaps.core.subtitles import parse_srt, seconds_to_srt_time, write_srt

__all__ = ["parse_srt", "seconds_to_srt_time", "write_srt"]
