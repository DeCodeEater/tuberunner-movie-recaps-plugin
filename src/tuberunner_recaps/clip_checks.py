"""Backwards-compatible shim for tuberunner_recaps.checks.clip_checks."""

from tuberunner_recaps.checks.clip_checks import (
    MAX_CLIP_S,
    _check_copyright_cuts,
    _check_duplicate_clips,
    _check_rewinds,
    _load_cuts,
    check_timeline_clips,
    main,
)

__all__ = [
    "MAX_CLIP_S",
    "_check_copyright_cuts",
    "_check_duplicate_clips",
    "_check_rewinds",
    "_load_cuts",
    "check_timeline_clips",
    "main",
]

if __name__ == "__main__":
    raise SystemExit(main())
