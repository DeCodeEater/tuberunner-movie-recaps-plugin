"""Movie Recaps title opener and structural archetype classifier."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

__all__ = ["analyze_recap_title", "classify_titles", "main"]

_CONNECTOR_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("but", re.compile(r"\bbut\b", re.IGNORECASE)),
    ("only_to", re.compile(r"\bonly to\b", re.IGNORECASE)),
    (
        "unaware_or_not_knowing",
        re.compile(r"\b(?:unaware|not knowing|unknowingly|without knowing)\b", re.IGNORECASE),
    ),
    ("so", re.compile(r"\bso\b", re.IGNORECASE)),
    ("after", re.compile(r"\bafter\b", re.IGNORECASE)),
    ("when", re.compile(r"\bwhen\b", re.IGNORECASE)),
    ("until", re.compile(r"\buntil\b", re.IGNORECASE)),
    ("where", re.compile(r"\bwhere\b", re.IGNORECASE)),
    ("while", re.compile(r"\bwhile\b", re.IGNORECASE)),
    (
        "to_save_or_in_order_to",
        re.compile(r"\b(?:in order to|to save|to survive|to escape|to stop)\b", re.IGNORECASE),
    ),
    ("causing", re.compile(r"\bcausing\b", re.IGNORECASE)),
    ("must_or_forced_to", re.compile(r"\b(?:must|forced to|has to|have to)\b", re.IGNORECASE)),
)

_TIME_WORLD_OPENER_RE = re.compile(
    r"^(?:in\s+(?:the\s+)?(?:future|\d{4}|this\s+world|a\s+world)|"
    r"\d+\s+years?\s+(?:after|later)|"
    r"every\s+time\b|"
    r"(?:a\s+)?(?:world|prison|town|island|city|planet|school|hotel|village)\s+where\b)",
    re.IGNORECASE,
)

_ANONYMOUS_PROTAGONIST_RE = re.compile(
    r"^(?:(?:a|an|the|two|three|four|five|young|old|poor|rich|blind|deaf|alone)\s+)?"
    r"(?:man|woman|girl|boy|teen|teens|kid|kids|child|children|couple|sisters|brothers|"
    r"family|mother|mom|father|dad|husband|wife|he|she|they)\b",
    re.IGNORECASE,
)

_THREAT_PHENOMENON_RE = re.compile(
    r"^(?:(?:a|an|the)\s+)?"
    r"(?:deadly|mysterious|prehistoric|giant|ancient|cursed|evil|alien|aliens|zombie|"
    r"zombies|vampire|vampires|monster|monsters|virus|parasite|creature|creatures|"
    r"rain|fog|earthquake|nuclear|super\s+soldiers)\b",
    re.IGNORECASE,
)

_ROLE_GROUP_RE = re.compile(
    r"^(?:(?:a|an|the|us|retired|underpaid|corrupt|evil|twisted|genius|famous|trapped|"
    r"desperate|wealthy|rich|toxic|rogue|secret|bunch\s+of)\s+)*"
    r"(?:soldier|soldiers|pilot|pilots|astronaut|astronauts|scientist|scientists|"
    r"doctor|doctors|hitman|assassin|criminal|criminals|thief|prisoner|prisoners|"
    r"inmate|inmates|worker|workers|police|cop|cops|government|cia|nasa|king|queen|"
    r"vikings|hunter|hunters|miner|miners|maid|driver|bus\s+driver|influencer|"
    r"influencers|tourist|tourists|survivor|survivors|human|humans|people|millions|"
    r"billionaire|billionaires|dictator|president|teacher|student|students|"
    r"guard|guards|crew|team|army|cult|clan)\b",
    re.IGNORECASE,
)

_WORLD_RULE_BODY_RE = re.compile(
    r"\b(?:in\s+future|in\s+\d{4}|in\s+this\s+world|world\s+where|prison\s+where|"
    r"every\s+time|years?\s+after)\b",
    re.IGNORECASE,
)

_IRONY_BODY_RE = re.compile(
    r"\b(?:unaware|not knowing|unknowingly|without knowing|thinking\s+it'?s|"
    r"secretly|hiding\s+as|is\s+actually|faking)\b",
    re.IGNORECASE,
)


def _classify_opener(normalized: str) -> str:
    """Classify the opening subject/frame of a Movie Recaps-style title."""
    if _TIME_WORLD_OPENER_RE.match(normalized):
        return "time_or_world_setting"
    if _ANONYMOUS_PROTAGONIST_RE.match(normalized):
        return "anonymous_protagonist"
    if _THREAT_PHENOMENON_RE.match(normalized):
        return "threat_or_phenomenon"
    if _ROLE_GROUP_RE.match(normalized):
        return "role_or_group"
    return "other"


def _classify_archetype(normalized: str, opener_type: str, connectors: list[str]) -> str:
    """Assign the primary structural archetype of a Movie Recaps-style title."""
    conn_set = set(connectors)
    if opener_type == "time_or_world_setting" or _WORLD_RULE_BODY_RE.search(normalized):
        return "world_rule_dystopia"
    if "unaware_or_not_knowing" in conn_set or _IRONY_BODY_RE.search(normalized):
        return "dramatic_irony_trap"
    if "but" in conn_set or "only_to" in conn_set:
        return "premise_twist_but_only_to"
    if conn_set & {"so", "causing", "after", "when", "until"}:
        return "escalating_consequence"
    return "high_concept_hook"


def analyze_recap_title(title: str) -> dict[str, Any]:
    """Classify a single title using Movie Recaps opener, connector, and archetype rules."""
    cleaned = re.sub(r"\s+", " ", (title or "").strip())
    connectors = [name for name, pat in _CONNECTOR_PATTERNS if pat.search(cleaned)]
    opener_type = _classify_opener(cleaned)
    archetype = _classify_archetype(cleaned, opener_type, connectors)
    return {
        "title": cleaned,
        "opener_type": opener_type,
        "archetype": archetype,
        "connectors": connectors,
    }


def _load_titles(path: Path) -> list[str]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            records = data.get("titles") or data.get("videos") or data.get("records") or []
        elif isinstance(data, list):
            records = data
        else:
            records = []
        out: list[str] = []
        for item in records:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict) and item.get("title"):
                out.append(str(item["title"]))
        return out
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def classify_titles(titles: Sequence[str]) -> dict[str, Any]:
    """Classify a batch of titles and return counts plus per-title records."""
    records = [analyze_recap_title(t) for t in titles if t and t.strip()]
    return {
        "count": len(records),
        "archetypes": dict(Counter(r["archetype"] for r in records).most_common()),
        "openers": dict(Counter(r["opener_type"] for r in records).most_common()),
        "connectors": dict(Counter(c for r in records for c in r["connectors"]).most_common()),
        "records": records,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="recap analyze-titles",
        description="Classify Movie Recaps title openers, connectors, and structural archetypes.",
    )
    ap.add_argument("input", type=Path, help="Path to a titles manifest.json or newline-delimited .txt file")
    ap.add_argument("--json", action="store_true", help="Print full JSON output")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if not args.input.is_file():
        print(f"error: file not found: {args.input}", file=sys.stderr)
        return 1

    titles = _load_titles(args.input)
    summary = classify_titles(titles)
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    print(f"Analyzed {summary['count']} Movie Recaps title(s)")
    print("Archetypes:")
    for k, v in summary["archetypes"].items():
        print(f"  {k}: {v}")
    print("Openers:")
    for k, v in summary["openers"].items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
