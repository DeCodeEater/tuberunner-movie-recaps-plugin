"""Unified command-line interface for TubeRunner Movie Recaps."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from tuberunner_recaps import __version__


def _cmd_split_movie_raw(rest: list[str]) -> int:
    from tuberunner_recaps.splitter.split_movie import main as split_movie_main

    return int(split_movie_main(rest))


def _cmd_subtitles_raw(rest: list[str]) -> int:
    from tuberunner_recaps.ingest.opensubtitles import main as subs_main

    return int(subs_main(rest))


def _cmd_shots_raw(rest: list[str]) -> int:
    from tuberunner_recaps.ingest.shots import main as shots_main

    return int(shots_main(rest))


def _cmd_watch_raw(rest: list[str]) -> int:
    from tuberunner_recaps.ingest.watch_join import main as watch_join_main

    args = rest[1:] if rest and rest[0] == "join" else rest
    return int(watch_join_main(args))


def _cmd_chatcut_check_raw(rest: list[str]) -> int:
    from tuberunner_recaps.checks.chatcut_check import main as chatcut_check_main

    return int(chatcut_check_main(rest))


def _cmd_check_clips_raw(rest: list[str]) -> int:
    from tuberunner_recaps.checks.clip_checks import main as check_clips_main

    return int(check_clips_main(rest))


def _cmd_analyze_titles_raw(rest: list[str]) -> int:
    from tuberunner_recaps.research.recap_titles import main as recap_titles_main

    return int(recap_titles_main(rest))


def _cmd_index_scene_raw(rest: list[str]) -> int:
    from tuberunner_recaps.directing.catalog import main_index_scene

    return int(main_index_scene(rest))


def _cmd_query_shots_raw(rest: list[str]) -> int:
    from tuberunner_recaps.directing.catalog import main_query_shots

    return int(main_query_shots(rest))


def _cmd_validate_plan_raw(rest: list[str]) -> int:
    from tuberunner_recaps.directing.shot_plan import main as validate_plan_main

    return int(validate_plan_main(rest))


def _cmd_storyboard_raw(rest: list[str]) -> int:
    from tuberunner_recaps.directing.storyboard import main as storyboard_main

    return int(storyboard_main(rest))


def _cmd_compile_plan_raw(rest: list[str]) -> int:
    from tuberunner_recaps.directing.compiler import main as compile_plan_main

    return int(compile_plan_main(rest))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recap",
        description="TubeRunner Movie Recaps CLI",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_split = sub.add_parser(
        "split-movie",
        add_help=False,
        help="Split a movie into N dialogue-free parts with time-shifted .srt subtitles",
    )
    p_split.add_argument("rest", nargs=argparse.REMAINDER)
    p_split.set_defaults(func=lambda a: _cmd_split_movie_raw(list(a.rest)))

    p_subs = sub.add_parser(
        "subtitles",
        add_help=False,
        help="Search and download film subtitles from OpenSubtitles",
    )
    p_subs.add_argument("rest", nargs=argparse.REMAINDER)
    p_subs.set_defaults(func=lambda a: _cmd_subtitles_raw(list(a.rest)))

    p_shots = sub.add_parser(
        "shots",
        add_help=False,
        help="List every shot in a film range and generate labelled contact sheets",
    )
    p_shots.add_argument("rest", nargs=argparse.REMAINDER)
    p_shots.set_defaults(func=lambda a: _cmd_shots_raw(list(a.rest)))

    p_watch = sub.add_parser(
        "watch",
        add_help=False,
        help="Join footage-watcher part files into WATCH.md and cuts.csv",
    )
    p_watch.add_argument("rest", nargs=argparse.REMAINDER)
    p_watch.set_defaults(func=lambda a: _cmd_watch_raw(list(a.rest)))

    p_cc = sub.add_parser(
        "chatcut-check",
        add_help=False,
        help="Check a ChatCut timeline for reused film clips (DUP), holds, and rewinds",
    )
    p_cc.add_argument("rest", nargs=argparse.REMAINDER)
    p_cc.set_defaults(func=lambda a: _cmd_chatcut_check_raw(list(a.rest)))

    p_clips = sub.add_parser(
        "check-clips",
        add_help=False,
        help="Check a timeline.json for reused source clips (DUP), holds, and rewinds",
    )
    p_clips.add_argument("rest", nargs=argparse.REMAINDER)
    p_clips.set_defaults(func=lambda a: _cmd_check_clips_raw(list(a.rest)))

    p_titles = sub.add_parser(
        "analyze-titles",
        add_help=False,
        help="Classify Movie Recaps title openers and structural archetypes",
    )
    p_titles.add_argument("rest", nargs=argparse.REMAINDER)
    p_titles.set_defaults(func=lambda a: _cmd_analyze_titles_raw(list(a.rest)))

    p_idx = sub.add_parser(
        "index-scene",
        add_help=False,
        help="Index every shot in script-targeted scene ranges into shots_catalog.tsv",
    )
    p_idx.add_argument("rest", nargs=argparse.REMAINDER)
    p_idx.set_defaults(func=lambda a: _cmd_index_scene_raw(list(a.rest)))

    p_qry = sub.add_parser(
        "query-shots",
        add_help=False,
        help="Query Tier-2 shots_catalog.tsv and/or Tier-1 broll_bank.tsv",
    )
    p_qry.add_argument("rest", nargs=argparse.REMAINDER)
    p_qry.set_defaults(func=lambda a: _cmd_query_shots_raw(list(a.rest)))

    p_val = sub.add_parser(
        "validate-plan",
        add_help=False,
        help="Run zero-quota deterministic gates on shot_plan.json",
    )
    p_val.add_argument("rest", nargs=argparse.REMAINDER)
    p_val.set_defaults(func=lambda a: _cmd_validate_plan_raw(list(a.rest)))

    p_sb = sub.add_parser(
        "storyboard",
        add_help=False,
        help="Render cropped IN | MID | OUT storyboard JPEGs from shot_plan.json",
    )
    p_sb.add_argument("rest", nargs=argparse.REMAINDER)
    p_sb.set_defaults(func=lambda a: _cmd_storyboard_raw(list(a.rest)))

    p_comp = sub.add_parser(
        "compile-plan",
        add_help=False,
        help="Compile shot_plan.json into ChatCut edit_item batches and timeline.json",
    )
    p_comp.add_argument("rest", nargs=argparse.REMAINDER)
    p_comp.set_defaults(func=lambda a: _cmd_compile_plan_raw(list(a.rest)))

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(argv) if argv is not None else sys.argv[1:]
    dispatch = {
        "split-movie": _cmd_split_movie_raw,
        "subtitles": _cmd_subtitles_raw,
        "shots": _cmd_shots_raw,
        "watch": _cmd_watch_raw,
        "chatcut-check": _cmd_chatcut_check_raw,
        "check-clips": _cmd_check_clips_raw,
        "analyze-titles": _cmd_analyze_titles_raw,
        "index-scene": _cmd_index_scene_raw,
        "query-shots": _cmd_query_shots_raw,
        "validate-plan": _cmd_validate_plan_raw,
        "storyboard": _cmd_storyboard_raw,
        "compile-plan": _cmd_compile_plan_raw,
    }
    if raw and raw[0] in dispatch:
        return dispatch[raw[0]](raw[1:])

    parser = build_parser()
    args = parser.parse_args(raw)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
