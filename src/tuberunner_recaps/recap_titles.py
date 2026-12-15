"""Backwards-compatible shim for tuberunner_recaps.research.recap_titles."""

from tuberunner_recaps.research.recap_titles import analyze_recap_title, classify_titles, main

__all__ = ["analyze_recap_title", "classify_titles", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
