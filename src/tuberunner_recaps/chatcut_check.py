"""Backwards-compatible shim for tuberunner_recaps.checks.chatcut_check."""

from tuberunner_recaps.checks.chatcut_check import *  # noqa: F401, F403
from tuberunner_recaps.checks.chatcut_check import main

if __name__ == "__main__":
    raise SystemExit(main())
