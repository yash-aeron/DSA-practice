from __future__ import annotations

import time

from ..http import request_json
from ..models import Solve, epoch_to_iso, level_from_rating
from .base import slugify

API_URL = "https://codeforces.com/api/user.status"


def parse_submissions(data: dict) -> list[dict]:
    return list(data.get("result") or [])


def first_ac_per_problem(submissions: list[dict]) -> list[dict]:
    """Keep the earliest accepted submission for each (contestId, index)."""
    earliest: dict[tuple, dict] = {}
    for sub in submissions:
        if sub.get("verdict") != "OK":
            continue
        problem = sub.get("problem") or {}
        contest_id = problem.get("contestId", sub.get("contestId"))
        index = problem.get("index")
        if contest_id is None or not index:
            continue
        key = (contest_id, index)
        current = earliest.get(key)
        if current is None or int(sub.get("creationTimeSeconds") or 0) < int(current.get("creationTimeSeconds") or 0):
            earliest[key] = sub
    return sorted(earliest.values(), key=lambda s: int(s.get("creationTimeSeconds") or 0))


def solve_from_submission(sub: dict) -> Solve:
    problem = sub.get("problem") or {}
    contest_id = problem.get("contestId", sub.get("contestId"))
    index = str(problem.get("index") or "")
    rating = problem.get("rating")
    name = problem.get("name") or f"{contest_id}{index}"
    problem_id = f"{contest_id}{index}"
    return Solve(
        platform="codeforces",
        problem_id=problem_id,
        title=name,
        slug=f"{problem_id.lower()}-{slugify(name)}",
        url=f"https://codeforces.com/contest/{contest_id}/problem/{index}",
        difficulty=level_from_rating(rating),
        tags=list(problem.get("tags") or []),
        rating=int(rating) if rating is not None else None,
        language=sub.get("programmingLanguage"),
        submission_id=str(sub.get("id")) if sub.get("id") is not None else None,
        solved_at=epoch_to_iso(sub["creationTimeSeconds"]) if sub.get("creationTimeSeconds") else None,
        source="cron",
    )


def fetch(config: dict) -> list[Solve]:
    settings = config.get("platforms", {}).get("codeforces", {})
    username = (settings.get("username") or "").strip()
    if not username:
        return []
    data = request_json(f"{API_URL}?handle={username}&from=1&count=10000")
    if data.get("status") != "OK":
        raise RuntimeError(f"Codeforces API error: {data.get('comment') or data}")
    return [solve_from_submission(sub) for sub in first_ac_per_problem(parse_submissions(data))]
