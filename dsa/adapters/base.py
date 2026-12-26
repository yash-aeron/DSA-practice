from __future__ import annotations

import re
from datetime import datetime, timezone


def since_to_epoch(since: str | None) -> int | None:
    """Convert a YYYY-MM-DD cutoff date string to a UTC midnight epoch timestamp."""
    if not since:
        return None
    try:
        dt = datetime.strptime(str(since).strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except ValueError:
        return None


def slugify(text: str) -> str:
    text = str(text).strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return re.sub(r"-{2,}", "-", text).strip("-")


def slug_from_url(url: str) -> str:
    """Best-effort slug from a problem URL."""
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    parts = [p for p in path.split("/") if p]
    # Skip generic trailing segments like "problem", "description", "1".
    while parts and parts[-1].lower() in {"problem", "problems", "description", "submissions", "submit", "1", "practice"}:
        parts.pop()
    return slugify(parts[-1]) if parts else "problem"
