from __future__ import annotations

import time
from typing import Any

from ..http import request_json
from ..models import Solve, epoch_to_iso, level_from_rating
from .base import since_to_epoch

SUBMISSIONS_URL = "https://kenkoooo.com/atcoder/atcoder-api/v3/user/submissions"
PROBLEMS_URL = "https://kenkoooo.com/atcoder/resources/problems.json"
MODELS_URL = "https://kenkoooo.com/atcoder/resources/problem-models.json"


def parse_submissions(submissions: list[dict], *, since_epoch: int | None = None) -> list[dict]:
    """Earliest AC per problem (on or after since_epoch), sorted by time."""
    earliest: dict[str, dict] = {}
    for sub in submissions:
        if sub.get("result") != "AC":
            continue
        ts = int(sub.get("epoch_second") or 0)
        if since_epoch is not None and ts < since_epoch:
            continue
        problem_id = sub.get("problem_id")
        if not problem_id:
            continue
        current = earliest.get(problem_id)
        if current is None or ts < int(current.get("epoch_second") or 0):
            earliest[problem_id] = sub
    return sorted(earliest.values(), key=lambda s: int(s.get("epoch_second") or 0))


def solve_from_submission(sub: dict, problems: dict[str, dict], models: dict[str, dict]) -> Solve:
    problem_id = sub["problem_id"]
    meta = problems.get(problem_id) or {}
    contest_id = sub.get("contest_id") or meta.get("contest_id") or ""
    title = meta.get("name") or meta.get("title") or problem_id
    model = models.get(problem_id) or {}
    raw_difficulty = model.get("difficulty")
    rating = round(raw_difficulty) if isinstance(raw_difficulty, (int, float)) else None
    return Solve(
        platform="atcoder",
        problem_id=problem_id,
        title=title,
        slug=problem_id.replace("_", "-").lower(),
        url=f"https://atcoder.jp/contests/{contest_id}/tasks/{problem_id}",
        difficulty=level_from_rating(rating),
        tags=[],
        rating=rating,
        language=sub.get("language"),
        submission_id=str(sub.get("id")) if sub.get("id") is not None else None,
        solved_at=epoch_to_iso(sub["epoch_second"]) if sub.get("epoch_second") else None,
        source="cron",
    )


def _fetch_submissions(username: str, since_days: int) -> list[dict]:
    start = int(time.time()) - int(since_days) * 86400
    collected: list[dict] = []
    for _ in range(40):  # safety cap: 40 * 500 = 20k submissions
        data = request_json(f"{SUBMISSIONS_URL}?user={username}&from_second={start}")
        if not isinstance(data, list) or not data:
            break
        collected.extend(data)
        if len(data) < 500:
            break
        last = int(data[-1].get("epoch_second") or 0)
        next_start = last + 1
        if next_start <= start:
            break
        start = next_start
    return collected


def fetch_index() -> tuple[dict[str, dict], dict[str, dict]]:
    """Return (problems by id, difficulty models by problem id)."""
    problems_raw: Any = request_json(PROBLEMS_URL)
    models_raw: Any = request_json(MODELS_URL)
    problems = {p["id"]: p for p in problems_raw if isinstance(p, dict) and p.get("id")}
    models = models_raw if isinstance(models_raw, dict) else {}
    return problems, models


def fetch(config: dict) -> list[Solve]:
    settings = config.get("platforms", {}).get("atcoder", {})
    username = (settings.get("username") or "").strip()
    if not username:
        return []
    since_days = int(settings.get("since_days") or config.get("sync", {}).get("since_days") or 3650)
    submissions = _fetch_submissions(username, since_days)
    if not submissions:
        return []
    since_epoch = since_to_epoch(config.get("sync", {}).get("since"))
    problems, models = fetch_index()
    return [solve_from_submission(sub, problems, models) for sub in parse_submissions(submissions, since_epoch=since_epoch)]


def fetch_problem_info(problem_id: str) -> dict:
    """Best-effort metadata lookup used by the userscript payload enrichment."""
    try:
        problems, models = fetch_index()
    except Exception:
        return {}
    meta = problems.get(problem_id) or {}
    model = models.get(problem_id) or {}
    raw_difficulty = model.get("difficulty")
    rating = round(raw_difficulty) if isinstance(raw_difficulty, (int, float)) else None
    return {
        "title": meta.get("name") or meta.get("title"),
        "contest_id": meta.get("contest_id"),
        "rating": rating,
        "difficulty": level_from_rating(rating),
    }
