"""Backwards-compatible shim for tuberunner_recaps.splitter.split_movie."""

from tuberunner_recaps.splitter.split_movie import *  # noqa: F401, F403
from tuberunner_recaps.splitter.split_movie import main

if __name__ == "__main__":
    raise SystemExit(main())
