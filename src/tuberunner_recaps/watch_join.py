"""Backwards-compatible shim for tuberunner_recaps.ingest.watch_join."""

from tuberunner_recaps.ingest.watch_join import *  # noqa: F401, F403
from tuberunner_recaps.ingest.watch_join import main

if __name__ == "__main__":
    raise SystemExit(main())
