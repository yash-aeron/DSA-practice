from __future__ import annotations

import os
import re

from ..http import HttpError, request_json
from ..models import Solve, epoch_to_iso, normalize_difficulty

GRAPHQL_URL = "https://leetcode.com/graphql"

RECENT_QUERY = """
query recentAcSubmissions($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
  }
}
"""

QUESTION_QUERY = """
query questionData($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    questionFrontendId
    title
    difficulty
    topicTags { name }
  }
}
"""

DETAILS_QUERY = """
query submissionDetails($submissionId: Int!) {
  submissionDetails(submissionId: $submissionId) {
    code
    lang { name verboseName }
    timestamp
    question {
      questionFrontendId
      title
      titleSlug
      difficulty
      topicTags { name }
    }
  }
}
"""


def _headers() -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Referer": "https://leetcode.com/",
        "Origin": "https://leetcode.com",
    }
    session = os.environ.get("LEETCODE_SESSION", "").strip()
    if session:
        cookie = session if "=" in session else f"LEETCODE_SESSION={session}"
        headers["Cookie"] = cookie
        match = re.search(r"csrftoken=([^;]+)", cookie)
        if match:
            headers["x-csrf-token"] = match.group(1)
    return headers


def _graphql(query: str, variables: dict) -> dict:
    payload = request_json(
        GRAPHQL_URL,
        data={"query": query, "variables": variables},
        headers=_headers(),
    )
    if isinstance(payload, dict) and payload.get("errors"):
        raise HttpError(f"LeetCode GraphQL error: {payload['errors']}")
    return payload.get("data") or {}


def make_slug(frontend_id: str | None, title_slug: str) -> str:
    if frontend_id and str(frontend_id).isdigit():
        return f"{str(frontend_id).zfill(4)}-{title_slug}"
    return title_slug


def parse_recent(data: dict) -> list[dict]:
    return list(data.get("recentAcSubmissionList") or [])


def parse_question(data: dict) -> dict | None:
    return data.get("question")


def parse_details(data: dict) -> dict | None:
    return data.get("submissionDetails")


def fetch_question(title_slug: str) -> dict | None:
    try:
        return parse_question(_graphql(QUESTION_QUERY, {"titleSlug": title_slug}))
    except Exception:
        return None


def fetch_details(submission_id: str) -> dict | None:
    try:
        return parse_details(_graphql(DETAILS_QUERY, {"submissionId": int(submission_id)}))
    except Exception:
        return None


def solve_from_meta(
    *,
    title_slug: str,
    title: str | None,
    question: dict | None,
    submission_id: str | None,
    solved_at: str | None,
    language: str | None = None,
    code: str | None = None,
    source: str = "cron",
) -> Solve:
    question = question or {}
    frontend_id = question.get("questionFrontendId")
    problem_id = str(frontend_id) if frontend_id else title_slug
    tags = [tag.get("name") for tag in (question.get("topicTags") or []) if tag.get("name")]
    difficulty = normalize_difficulty(question.get("difficulty"))
    return Solve(
        platform="leetcode",
        problem_id=problem_id,
        title=question.get("title") or title or title_slug.replace("-", " ").title(),
        slug=make_slug(frontend_id, title_slug),
        url=f"https://leetcode.com/problems/{title_slug}/",
        difficulty=difficulty,
        tags=tags,
        language=language,
        code=code,
        submission_id=submission_id,
        solved_at=solved_at,
        source=source,
    )


def fetch(config: dict) -> list[Solve]:
    settings = config.get("platforms", {}).get("leetcode", {})
    username = (settings.get("username") or "").strip()
    if not username:
        return []
    limit = int(settings.get("recent_limit") or 20)
    data = _graphql(RECENT_QUERY, {"username": username, "limit": limit})
    recent = sorted(parse_recent(data), key=lambda item: int(item.get("timestamp") or 0))

    has_session = bool(os.environ.get("LEETCODE_SESSION", "").strip())
    solves: list[Solve] = []
    for item in recent:
        title_slug = item.get("titleSlug") or ""
        if not title_slug:
            continue
        submission_id = str(item.get("id") or "")
        solved_at = epoch_to_iso(item["timestamp"]) if item.get("timestamp") else None
        details = fetch_details(submission_id) if (has_session and submission_id) else None
        if details:
            question = details.get("question")
            lang = details.get("lang") or {}
            language = lang.get("verboseName") or lang.get("name")
            code = details.get("code")
        else:
            question = fetch_question(title_slug)
            language = None
            code = None
        solves.append(
            solve_from_meta(
                title_slug=title_slug,
                title=item.get("title"),
                question=question,
                submission_id=submission_id or None,
                solved_at=solved_at,
                language=language,
                code=code,
                source="cron",
            )
        )
    return solves
