"""Backwards-compatible shim for tuberunner_recaps.ingest.shots."""

from tuberunner_recaps.ingest.shots import *  # noqa: F401, F403
from tuberunner_recaps.ingest.shots import main

if __name__ == "__main__":
    raise SystemExit(main())
