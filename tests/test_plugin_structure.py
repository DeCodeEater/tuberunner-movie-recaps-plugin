"""Plugin manifest, Antigravity limits, and hygiene tests for tuberunner-movie-recaps."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
ALLOWED_PLUGIN_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}
EXPECTED_SKILLS = {
    "movie-splitter",
    "movie-recap-ingest",
    "movie-recap-directing",
    "movie-recaps-shorts",
    "movie-recaps-long-form",
}
EXPECTED_AGENTS = ["footage-watcher.md", "shot-director.md"]
EXPECTED_ADRS = [
    "README.md",
    "adr-001-two-tier-shot-index.md",
    "adr-002-word-synced-clauses-and-editorial-modes.md",
    "adr-003-deterministic-gates-and-cropped-storyboard.md",
    "adr-004-single-source-shot-plan-compiler.md",
    "adr-005-plugin-organization-and-igpu-offload.md",
    "adr-006-dual-format-playbooks-and-copyright-profiles.md",
]
FORBIDDEN_PATTERNS = (
    "Ra:",
    "John Carter",
    "CHANNEL.md",
    "core-copyright",
    "Edge of Tomorrow",
    "user decision",
)


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, flags=re.DOTALL)
    assert match is not None, "Missing YAML frontmatter"
    meta = yaml.safe_load(match.group(1))
    assert isinstance(meta, dict), "Frontmatter must be a mapping"
    return meta, match.group(2)


def test_plugin_manifest_valid() -> None:
    manifest_path = REPO_ROOT / "plugin.json"
    assert manifest_path.is_file()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert set(data.keys()).issubset(ALLOWED_PLUGIN_KEYS)
    assert data["name"] == "tuberunner-movie-recaps"
    assert data["version"] == "0.3.1"
    assert isinstance(data["description"], str) and data["description"].strip()
    assert (REPO_ROOT / data["logo"]).is_file()

    prompts = data["suggestedPrompts"]
    assert isinstance(prompts, list) and len(prompts) == 3
    assert all(isinstance(p, str) and p.strip() for p in prompts)


def test_rules_skills_agents_respect_antigravity_limits() -> None:
    agents_md = REPO_ROOT / "rules" / "AGENTS.md"
    assert agents_md.is_file()
    assert len(agents_md.read_bytes()) < 24_000
    assert not agents_md.read_text(encoding="utf-8").lstrip().startswith("---")

    skill_files = list((REPO_ROOT / "skills").glob("*/SKILL.md"))
    assert {p.parent.name for p in skill_files} == EXPECTED_SKILLS
    for skill_md in skill_files:
        meta, body = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        assert len(meta["name"]) <= 64
        assert len(meta["description"]) <= 1_024
        assert len(body.splitlines()) < 500
        assert len(body.encode("utf-8")) < 24_000

    agent_files = sorted((REPO_ROOT / "agents").glob("*.md"), key=lambda p: p.name)
    assert [p.name for p in agent_files] == EXPECTED_AGENTS
    for agent_md in agent_files:
        meta, body = _parse_frontmatter(agent_md.read_text(encoding="utf-8"))
        assert len(meta["name"]) <= 64
        assert len(meta["description"]) <= 1_024
        assert len(body.encode("utf-8")) < 24_000
        for ref_skill in meta.get("skills") or ():
            assert ref_skill in EXPECTED_SKILLS, f"Unknown skill {ref_skill!r} in {agent_md.name}"


def test_playbook_template_and_architecture_docs_present() -> None:
    for slug, expected_fmt in (
        ("movie-recaps-shorts", "shorts"),
        ("movie-recaps-long-form", "long-form"),
    ):
        pb = REPO_ROOT / "skills" / slug
        assert (pb / "playbook.yaml").is_file()
        pb_meta = yaml.safe_load((pb / "playbook.yaml").read_text(encoding="utf-8"))
        assert pb_meta["slug"] == slug
        assert pb_meta["format"] == expected_fmt
        for area in ("titles", "thumbnails", "description-tags", "scripts", "visual-editing", "audio-bgm"):
            assert (pb / "references" / f"{area}.md").is_file()

    arch_dir = REPO_ROOT / "docs" / "architecture"
    for doc_name in EXPECTED_ADRS:
        assert (arch_dir / doc_name).is_file()


def test_no_emoji_characters_in_plugin_files() -> None:
    emoji_re = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]+")
    for folder in ("agents", "rules", "skills", "src", "docs"):
        for path in (REPO_ROOT / folder).rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            assert not emoji_re.search(text), f"Found emoji/dingbat in {path}"


def test_no_personal_channel_leftovers() -> None:
    for folder in ("agents", "rules", "skills", "src", "docs"):
        for path in (REPO_ROOT / folder).rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for forbidden in FORBIDDEN_PATTERNS:
                assert forbidden not in text, f"Found {forbidden!r} in {path}"
