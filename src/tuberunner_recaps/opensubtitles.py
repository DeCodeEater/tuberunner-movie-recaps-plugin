"""Backwards-compatible shim for tuberunner_recaps.ingest.opensubtitles."""

from tuberunner_recaps.ingest.opensubtitles import *  # noqa: F401, F403
from tuberunner_recaps.ingest.opensubtitles import main

if __name__ == "__main__":
    raise SystemExit(main())
