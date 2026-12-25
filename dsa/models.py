from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def epoch_to_iso(epoch: int | float) -> str:
    return (
        datetime.fromtimestamp(int(epoch), tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


@dataclass
class Solve:
    """A single solved problem, normalized across platforms."""

    platform: str
    problem_id: str
    title: str
    slug: str
    url: str
    difficulty: str | None = None  # Easy / Medium / Hard
    tags: list[str] = field(default_factory=list)
    rating: int | None = None
    language: str | None = None
    code: str | None = None
    submission_id: str | None = None
    solved_at: str | None = None
    source: str = "cron"  # cron | userscript | cli
    notes: str | None = None  # transient: never stored in meta.json


def level_from_rating(rating: int | float | None) -> str | None:
    """Approximate an Easy/Medium/Hard label from a numeric rating."""
    if rating is None:
        return None
    if rating <= 1200:
        return "Easy"
    if rating <= 1800:
        return "Medium"
    return "Hard"


def normalize_difficulty(value: str | None) -> str | None:
    if not value:
        return None
    text = str(value).strip().lower()
    if text.startswith("easy") or text in ("school", "basic"):
        return "Easy"
    if text.startswith("medium"):
        return "Medium"
    if text.startswith("hard"):
        return "Hard"
    return str(value).strip()
