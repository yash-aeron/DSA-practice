from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from ..models import Solve, level_from_rating, normalize_difficulty, utc_now_iso
from . import atcoder, codeforces, cses, leetcode
from .base import slug_from_url, slugify

ALIASES = {
    "lc": "leetcode",
    "leetcode": "leetcode",
    "cf": "codeforces",
    "codeforces": "codeforces",
    "ac": "atcoder",
    "atcoder": "atcoder",
    "cses": "cses",
    "cses.fi": "cses",
    "gfg": "geeksforgeeks",
    "geeksforgeeks": "geeksforgeeks",
    "hackerrank": "hackerrank",
    "hr": "hackerrank",
}


def normalize_platform(value: str | None) -> str:
    raw = (value or "").strip().lower()
    if raw in ALIASES:
        return ALIASES[raw]
    return slugify(raw) or "other"


def _as_tags(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [part.strip() for part in value.split(",") if part.strip()]
    return []


def _path_parts(url: str) -> list[str]:
    return [p for p in urlparse(url).path.split("/") if p]


def _since_marker(parts: list[str], marker: str) -> str | None:
    try:
        index = parts.index(marker)
    except ValueError:
        return None
    return parts[index + 1] if index + 1 < len(parts) else None


def _extract_slug(platform: str, url: str) -> str:
    parts = _path_parts(url)
    if platform == "leetcode":
        return _since_marker(parts, "problems") or slug_from_url(url)
    if platform == "geeksforgeeks":
        return _since_marker(parts, "problems") or slug_from_url(url)
    if platform == "hackerrank":
        return _since_marker(parts, "challenges") or slug_from_url(url)
    if platform == "atcoder":
        return (_since_marker(parts, "tasks") or slug_from_url(url)).replace("_", "-").lower()
    if platform == "cses":
        return _since_marker(parts, "task") or _since_marker(parts, "submit") or slug_from_url(url)
    return slug_from_url(url)


def _from_leetcode(payload: dict, url: str) -> Solve:
    parts = _path_parts(url)
    title_slug = _since_marker(parts, "problems") or _extract_slug("leetcode", url)
    question = None
    if not payload.get("difficulty") or not payload.get("title"):
        question = leetcode.fetch_question(title_slug)
    solve = leetcode.solve_from_meta(
        title_slug=title_slug,
        title=payload.get("title"),
        question=question,
        submission_id=str(payload["submission_id"]) if payload.get("submission_id") else None,
        solved_at=payload.get("solved_at"),
        language=payload.get("language"),
        code=payload.get("code"),
        source="userscript",
    )
    if payload.get("difficulty") and not solve.difficulty:
        solve.difficulty = normalize_difficulty(payload.get("difficulty"))
    if payload.get("tags") and not solve.tags:
        solve.tags = _as_tags(payload.get("tags"))
    if payload.get("title") and not question:
        solve.title = str(payload["title"])
    if payload.get("problem_id") and not question:
        solve.problem_id = str(payload["problem_id"])
        solve.slug = leetcode.make_slug(str(payload["problem_id"]), title_slug)
    return solve


def _from_codeforces(payload: dict, url: str) -> Solve:
    match = re.search(r"/(?:contest|gym)/(\d+)/problem/([A-Za-z0-9]+)", url) or re.search(
        r"/problemset/problem/(\d+)/([A-Za-z0-9]+)", url
    )
    contest_id = match.group(1) if match else str(payload.get("contest_id") or "")
    index = match.group(2) if match else str(payload.get("problem_index") or "")
    problem_id = f"{contest_id}{index}" if contest_id and index else str(payload.get("problem_id") or _extract_slug("codeforces", url))
    title = str(payload.get("title") or f"Codeforces {problem_id}")
    rating = payload.get("rating")
    try:
        rating = int(rating) if rating is not None else None
    except (TypeError, ValueError):
        rating = None
    difficulty = normalize_difficulty(payload.get("difficulty")) if payload.get("difficulty") else level_from_rating(rating)
    canonical = f"https://codeforces.com/contest/{contest_id}/problem/{index}" if contest_id and index else url
    return Solve(
        platform="codeforces",
        problem_id=problem_id,
        title=title,
        slug=f"{problem_id.lower()}-{slugify(title)}",
        url=canonical,
        difficulty=difficulty,
        tags=_as_tags(payload.get("tags")),
        rating=rating,
        language=payload.get("language"),
        code=payload.get("code"),
        submission_id=str(payload["submission_id"]) if payload.get("submission_id") else None,
        solved_at=payload.get("solved_at"),
        source="userscript",
    )


def _from_atcoder(payload: dict, url: str) -> Solve:
    parts = _path_parts(url)
    task_id = _since_marker(parts, "tasks") or str(payload.get("problem_id") or "")
    contest_id = _since_marker(parts, "contests") or ""
    info: dict = {}
    if task_id and not payload.get("title"):
        info = atcoder.fetch_problem_info(task_id)
    title = str(payload.get("title") or info.get("title") or task_id.replace("_", " ").upper())
    rating = payload.get("rating") if payload.get("rating") is not None else info.get("rating")
    try:
        rating = int(rating) if rating is not None else None
    except (TypeError, ValueError):
        rating = None
    difficulty = (
        normalize_difficulty(payload.get("difficulty"))
        if payload.get("difficulty")
        else (info.get("difficulty") or level_from_rating(rating))
    )
    return Solve(
        platform="atcoder",
        problem_id=task_id or _extract_slug("atcoder", url),
        title=title,
        slug=(task_id or _extract_slug("atcoder", url)).replace("_", "-").lower(),
        url=url,
        difficulty=difficulty,
        tags=_as_tags(payload.get("tags")),
        rating=rating,
        language=payload.get("language"),
        code=payload.get("code"),
        submission_id=str(payload["submission_id"]) if payload.get("submission_id") else None,
        solved_at=payload.get("solved_at"),
        source="userscript",
    )


def _from_cses(payload: dict, url: str) -> Solve:
    match = re.search(r"/problemset/(?:task|submit)/(\d+)", url)
    task_id = match.group(1) if match else str(payload.get("problem_id") or "")
    tags = _as_tags(payload.get("tags"))
    info: dict = {}
    if task_id and (not payload.get("title") or not tags):
        info = cses.fetch_catalog().get(task_id) or {}
    title = str(payload.get("title") or info.get("title") or (f"CSES {task_id}" if task_id else _extract_slug("cses", url)))
    if not tags and info.get("category"):
        tags = [info["category"]]
    canonical = f"{cses.BASE_URL}/problemset/task/{task_id}" if task_id else url
    slug = cses.make_slug(task_id, title) if task_id else _extract_slug("cses", url)
    return Solve(
        platform="cses",
        problem_id=task_id or slug,
        title=title,
        slug=slug,
        url=canonical,
        difficulty=normalize_difficulty(payload.get("difficulty")),
        tags=tags,
        language=payload.get("language"),
        code=payload.get("code"),
        submission_id=str(payload["submission_id"]) if payload.get("submission_id") else None,
        solved_at=payload.get("solved_at"),
        source="userscript",
    )


def solve_from_payload(payload: dict) -> Solve:
    """Build a normalized Solve from a userscript/CLI payload."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    url = str(payload.get("url") or "").strip()
    if not url.startswith("http"):
        raise ValueError("payload.url is required and must be an http(s) URL")
    platform = normalize_platform(payload.get("platform") or urlparse(url).netloc)

    if platform == "leetcode":
        solve = _from_leetcode(payload, url)
    elif platform == "codeforces":
        solve = _from_codeforces(payload, url)
    elif platform == "atcoder":
        solve = _from_atcoder(payload, url)
    elif platform == "cses":
        solve = _from_cses(payload, url)
    else:
        slug = _extract_slug(platform, url)
        problem_id = str(payload.get("problem_id") or slug)
        slug = f"{slugify(problem_id)}-{slug}" if payload.get("problem_id") and not slug.startswith(slugify(problem_id)) else slug
        title = str(payload.get("title") or slug.replace("-", " ").title())
        solve = Solve(
            platform=platform,
            problem_id=problem_id,
            title=title,
            slug=slug,
            url=url,
            difficulty=normalize_difficulty(payload.get("difficulty")),
            tags=_as_tags(payload.get("tags")),
            rating=int(payload["rating"]) if payload.get("rating") not in (None, "") else None,
            language=payload.get("language"),
            code=payload.get("code"),
            submission_id=str(payload["submission_id"]) if payload.get("submission_id") else None,
            solved_at=payload.get("solved_at"),
            source="userscript",
        )

    if not solve.solved_at:
        solve.solved_at = utc_now_iso()
    if payload.get("notes"):
        solve.notes = str(payload["notes"]).strip()
    # Allow the caller to override the origin label (e.g. "cli").
    if payload.get("source"):
        solve.source = str(payload["source"])
    return solve
