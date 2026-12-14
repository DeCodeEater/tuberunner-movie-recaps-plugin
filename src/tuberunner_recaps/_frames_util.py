"""Backwards-compatible shim for tuberunner_recaps.core.frames."""

from tuberunner_recaps.core.frames import (
    SCORE_FLOOR,
    _escape_drawtext,
    _extract_single_frame,
    _probe_font,
    detect_cuts,
    parse_scdet,
)

__all__ = [
    "SCORE_FLOOR",
    "_escape_drawtext",
    "_extract_single_frame",
    "_probe_font",
    "detect_cuts",
    "parse_scdet",
]
