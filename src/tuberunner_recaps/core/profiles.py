"""Format-specific editing, framing, and copyright-safety profiles."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

__all__ = [
    "ALLOWED_FORMATS",
    "ALLOWED_FRAMINGS",
    "DEFAULT_PROFILES",
    "FormatProfile",
    "infer_format_from_canvas",
    "resolve_format_profile",
]

ALLOWED_FORMATS: tuple[str, ...] = ("shorts", "long-form")
ALLOWED_FRAMINGS: tuple[str, ...] = ("crop", "contain")


@dataclass(frozen=True, slots=True)
class FormatProfile:
    """Resolved framing, hook-window, and copyright-cut policy for a recap format."""

    format: str
    playbook: str
    default_canvas: tuple[int, int]
    framing: str
    hook_end_s: float
    warn_clip_s: float
    hard_max_clip_s: float | None
    min_source_gap_s: float
    max_contiguous_run_s: float | None
    allow_film_dialogue: bool
    max_dialogue_clip_s: float


DEFAULT_PROFILES: dict[str, FormatProfile] = {
    "shorts": FormatProfile(
        format="shorts",
        playbook="movie-recaps-shorts",
        default_canvas=(1080, 1080),
        framing="crop",
        hook_end_s=15.0,
        warn_clip_s=3.5,
        hard_max_clip_s=6.5,
        min_source_gap_s=1.0,
        max_contiguous_run_s=6.5,
        allow_film_dialogue=True,
        max_dialogue_clip_s=5.0,
    ),
    "long-form": FormatProfile(
        format="long-form",
        playbook="movie-recaps-long-form",
        default_canvas=(1920, 1080),
        framing="contain",
        hook_end_s=30.0,
        warn_clip_s=2.0,
        hard_max_clip_s=4.5,
        min_source_gap_s=3.0,
        max_contiguous_run_s=4.5,
        allow_film_dialogue=False,
        max_dialogue_clip_s=3.5,
    ),
}


def infer_format_from_canvas(canvas: dict[str, Any] | None) -> str:
    """Infer 'long-form' for landscape canvases and 'shorts' otherwise."""
    if not canvas:
        return "shorts"
    w = int(canvas.get("width") or 0)
    h = int(canvas.get("height") or 0)
    if w > h > 0:
        return "long-form"
    return "shorts"


def resolve_format_profile(
    plan: dict[str, Any] | None = None,
    *,
    fmt: str | None = None,
) -> FormatProfile:
    """Resolve the FormatProfile from explicit format, shot_plan.json, or canvas aspect."""
    raw_fmt = fmt or (plan.get("format") if plan else None)
    resolved_fmt = (
        str(raw_fmt).strip().lower()
        if raw_fmt
        else infer_format_from_canvas(plan.get("canvas") if plan else None)
    )
    if resolved_fmt not in DEFAULT_PROFILES:
        raise ValueError(
            f"Unsupported format {resolved_fmt!r}; expected one of {ALLOWED_FORMATS}"
        )

    profile = DEFAULT_PROFILES[resolved_fmt]
    if not plan:
        return profile

    overrides: dict[str, Any] = {}
    policy = plan.get("policy") if isinstance(plan.get("policy"), dict) else {}

    framing = policy.get("framing", plan.get("framing"))
    if framing is not None:
        framing_str = str(framing).strip().lower()
        if framing_str not in ALLOWED_FRAMINGS:
            raise ValueError(
                f"Unsupported framing {framing_str!r}; expected one of {ALLOWED_FRAMINGS}"
            )
        overrides["framing"] = framing_str

    hook_end = policy.get("hook_end_s", plan.get("hook_end_s"))
    if hook_end is not None:
        overrides["hook_end_s"] = float(hook_end)

    for key in (
        "warn_clip_s",
        "hard_max_clip_s",
        "min_source_gap_s",
        "max_contiguous_run_s",
        "max_dialogue_clip_s",
    ):
        if key in policy:
            val = policy[key]
            overrides[key] = None if val is None else float(val)

    if "allow_film_dialogue" in policy:
        overrides["allow_film_dialogue"] = bool(policy["allow_film_dialogue"])

    return replace(profile, **overrides) if overrides else profile
