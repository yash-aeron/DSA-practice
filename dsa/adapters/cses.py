from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from html.parser import HTMLParser

from ..http import request_text
from ..models import Solve
from .base import slugify

BASE_URL = "https://cses.fi"
PROBLEMSET_URL = f"{BASE_URL}/problemset/"

_TASK_HREF_RE = re.compile(r"/problemset/task/(\d+)/?")
_RESULT_HREF_RE = re.compile(r"/problemset/result/(\d+)/?")
_LOGIN_LINK_RE = re.compile(r'<a[^>]+href=["\']/login/?["\']', re.I)
_SUMMARY_KEYS = {"task", "language", "result", "status"}


def make_slug(task_id: str, title: str | None) -> str:
    slug = slugify(title) if title else ""
    return f"{task_id}-{slug}" if slug else str(task_id)


def _cookie_headers() -> dict[str, str]:
    session = os.environ.get("CSES_SESSION", "").strip()
    if not session:
        return {}
    cookie = session if "=" in session else f"PHPSESSID={session}"
    return {"Cookie": cookie, "Referer": f"{BASE_URL}/"}


def is_logged_out(html: str) -> bool:
    return bool(_LOGIN_LINK_RE.search(html))


def _classes(attrs: dict[str, str | None]) -> set[str]:
    return set((attrs.get("class") or "").split())


def _parse_cses_time(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except ValueError:
            continue
    return None


class _ProblemsetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tasks: list[dict] = []
        self._in_h2 = False
        self._h2_parts: list[str] = []
        self._category = ""
        self._current: dict | None = None
        self._in_task_link = False
        self._title_parts: list[str] = []

    def _flush_task(self) -> None:
        if self._current and self._current.get("task_id"):
            self._current["title"] = "".join(self._title_parts).strip() or self._current["task_id"]
            self.tasks.append(self._current)
        self._current = None
        self._in_task_link = False
        self._title_parts = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "h2":
            self._flush_task()
            self._in_h2 = True
            self._h2_parts = []
        elif tag == "ul":
            self._flush_task()
        elif tag == "li":
            self._flush_task()
            if "task" in _classes(attr_map):
                self._current = {
                    "task_id": "",
                    "title": "",
                    "category": self._category,
                    "solved": False,
                }
        elif tag == "a" and self._current is not None and not self._current["task_id"]:
            href = attr_map.get("href") or ""
            match = _TASK_HREF_RE.search(href)
            if match:
                self._current["task_id"] = match.group(1)
                self._in_task_link = True
                self._title_parts = []
        elif tag == "span" and self._current is not None:
            classes = _classes(attr_map)
            if "task-score" in classes and "full" in classes:
                self._current["solved"] = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2" and self._in_h2:
            self._in_h2 = False
            self._category = "".join(self._h2_parts).strip()
        elif tag == "a" and self._in_task_link:
            self._in_task_link = False
        elif tag in ("li", "ul"):
            self._flush_task()

    def handle_data(self, data: str) -> None:
        if self._in_h2:
            self._h2_parts.append(data)
        elif self._in_task_link:
            self._title_parts.append(data)

    def close(self) -> None:
        self._flush_task()
        super().close()


def parse_problemset(html: str) -> list[dict]:
    """Parse CSES problemset HTML into [{task_id, title, category, solved}]."""
    parser = _ProblemsetParser()
    parser.feed(html)
    parser.close()
    return parser.tasks


class _TaskSubmissionsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.accepted_ids: list[str] = []
        self.all_ids: list[str] = []
        self._current_id: str | None = None
        self._current_full = False

    def _flush(self) -> None:
        if self._current_id:
            if self._current_id not in self.all_ids:
                self.all_ids.append(self._current_id)
            if self._current_full and self._current_id not in self.accepted_ids:
                self.accepted_ids.append(self._current_id)
        self._current_id = None
        self._current_full = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag in ("li", "ul", "div"):
            self._flush()
        elif tag == "a":
            href = attr_map.get("href") or ""
            match = _RESULT_HREF_RE.search(href)
            if match:
                if self._current_id and self._current_id != match.group(1):
                    self._flush()
                self._current_id = match.group(1)
        elif tag == "span" and self._current_id is not None:
            if "full" in _classes(attr_map):
                self._current_full = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("li", "ul", "div"):
            self._flush()

    def close(self) -> None:
        self._flush()
        super().close()


def parse_task_accepted_submissions(html: str) -> list[str]:
    """Extract submission IDs from a CSES task page, preferring accepted ('full') entries."""
    parser = _TaskSubmissionsParser()
    parser.feed(html)
    parser.close()
    return parser.accepted_ids if parser.accepted_ids else parser.all_ids[:5]


class _ResultPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[tuple[bool, list[list[dict]]]] = []
        self._in_table = False
        self._table_is_summary = False
        self._table_rows: list[list[dict]] = []
        self._current_row: list[dict] | None = None
        self._current_cell: dict | None = None
        self._fallback_task_id: str | None = None
        self._fallback_title_parts: list[str] | None = None
        self.fallback_task_title: str | None = None

        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._saw_code_heading = False

        self._in_pre = False
        self._pre_preferred = False
        self._pre_raw: list[str] = []
        self._pre_lines: list[list[str]] = []
        self._linenums_container_depth: int | None = None
        self._div_depth = 0
        self._ol_depth = 0
        self._line_tag: str | None = None
        self._line_depth = 0
        self._current_line: list[str] | None = None
        self._preferred_code: str | None = None
        self._fallback_code: str | None = None

    def _finish_cell(self) -> None:
        if self._current_cell is not None and self._current_row is not None:
            self._current_row.append(self._current_cell)
        self._current_cell = None

    def _finish_row(self) -> None:
        self._finish_cell()
        if self._current_row:
            self._table_rows.append(self._current_row)
        self._current_row = None

    def _finish_table(self) -> None:
        self._finish_row()
        if self._in_table:
            self.tables.append((self._table_is_summary, self._table_rows))
        self._in_table = False
        self._table_is_summary = False
        self._table_rows = []

    def _finish_pre(self) -> None:
        if not self._in_pre:
            return
        if self._current_line is not None:
            self._pre_lines.append(self._current_line)
            self._current_line = None
        text = "\n".join("".join(line) for line in self._pre_lines) if self._pre_lines else "".join(self._pre_raw)
        code = text.strip("\r\n")
        if code:
            if self._pre_preferred and self._preferred_code is None:
                self._preferred_code = code
            elif not self._pre_preferred and self._saw_code_heading and self._fallback_code is None:
                self._fallback_code = code
        self._in_pre = False
        self._pre_preferred = False
        self._pre_raw = []
        self._pre_lines = []
        self._linenums_container_depth = None
        self._div_depth = 0
        self._ol_depth = 0
        self._line_tag = None
        self._line_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = _classes(attr_map)

        if self._in_pre:
            if tag == "div":
                self._div_depth += 1
                if self._linenums_container_depth is None and "linenums" in classes:
                    self._linenums_container_depth = self._div_depth
                elif (
                    self._linenums_container_depth is not None
                    and self._line_tag is None
                    and self._div_depth == self._linenums_container_depth + 1
                ):
                    self._line_tag = "div"
                    self._line_depth = self._div_depth
                    self._current_line = []
            elif tag == "ol":
                self._ol_depth += 1
            elif tag == "li" and self._ol_depth > 0 and self._line_tag is None:
                self._line_tag = "li"
                self._line_depth = self._ol_depth
                self._current_line = []
            return

        if tag in ("h1", "h2", "h3"):
            self._heading_tag = tag
            self._heading_parts = []
        elif tag == "table":
            self._finish_table()
            self._in_table = True
            self._table_is_summary = "summary-table" in classes
            self._table_rows = []
        elif tag == "tr" and self._in_table:
            self._finish_row()
            self._current_row = []
        elif tag in ("th", "td") and self._current_row is not None:
            self._finish_cell()
            self._current_cell = {"parts": [], "task_id": None, "task_title_parts": None}
        elif tag == "a":
            href = attr_map.get("href") or ""
            match = _TASK_HREF_RE.search(href)
            if match:
                if self._current_cell is not None and self._current_cell["task_id"] is None:
                    self._current_cell["task_id"] = match.group(1)
                    self._current_cell["task_title_parts"] = []
                if self._fallback_task_id is None:
                    self._fallback_task_id = match.group(1)
                    self._fallback_title_parts = []
        elif tag == "pre":
            preferred = bool({"linenums", "prettyprint"} & classes)
            if preferred or self._saw_code_heading:
                self._in_pre = True
                self._pre_preferred = preferred
                self._pre_raw = []
                self._pre_lines = []
                self._linenums_container_depth = None
                self._div_depth = 0
                self._ol_depth = 0
                self._line_tag = None
                self._line_depth = 0

    def handle_endtag(self, tag: str) -> None:
        if self._in_pre:
            if tag == "pre":
                self._finish_pre()
            elif tag == "div":
                if self._line_tag == "div" and self._div_depth == self._line_depth:
                    self._pre_lines.append(self._current_line or [])
                    self._current_line = None
                    self._line_tag = None
                    self._line_depth = 0
                if self._linenums_container_depth is not None and self._div_depth == self._linenums_container_depth:
                    self._linenums_container_depth = None
                if self._div_depth > 0:
                    self._div_depth -= 1
            elif tag == "li" and self._line_tag == "li" and self._ol_depth == self._line_depth:
                self._pre_lines.append(self._current_line or [])
                self._current_line = None
                self._line_tag = None
                self._line_depth = 0
            elif tag == "ol" and self._ol_depth > 0:
                self._ol_depth -= 1
            return

        if tag == self._heading_tag:
            heading = "".join(self._heading_parts).strip().lower()
            if heading == "code":
                self._saw_code_heading = True
            self._heading_tag = None
        elif tag == "a":
            if self._fallback_title_parts is not None and self.fallback_task_title is None:
                title = "".join(self._fallback_title_parts).strip()
                if title:
                    self.fallback_task_title = title
                self._fallback_title_parts = None
        elif tag in ("th", "td"):
            self._finish_cell()
        elif tag == "tr" and self._in_table:
            self._finish_row()
        elif tag == "table" and self._in_table:
            self._finish_table()

    def handle_data(self, data: str) -> None:
        if self._in_pre:
            if self._current_line is not None:
                self._current_line.append(data)
            else:
                self._pre_raw.append(data)
            return
        if self._heading_tag is not None:
            self._heading_parts.append(data)
        if self._current_cell is not None:
            self._current_cell["parts"].append(data)
            if self._current_cell["task_title_parts"] is not None:
                self._current_cell["task_title_parts"].append(data)
        if self._fallback_title_parts is not None:
            self._fallback_title_parts.append(data)

    def close(self) -> None:
        self._finish_pre()
        self._finish_table()
        super().close()

    @property
    def code(self) -> str | None:
        return self._preferred_code or self._fallback_code

    @property
    def fallback_task_id(self) -> str | None:
        return self._fallback_task_id


def parse_result_page(html: str) -> dict:
    """Parse a CSES submission result page into structured metadata and code."""
    parser = _ResultPageParser()
    parser.feed(html)
    parser.close()

    summary: dict[str, dict] = {}
    chosen_tables = [rows for is_summary, rows in parser.tables if is_summary]
    if not chosen_tables:
        chosen_tables = [rows for _, rows in parser.tables]

    for rows in chosen_tables:
        candidate: dict[str, dict] = {}
        for row in rows:
            if len(row) < 2:
                continue
            key = "".join(row[0]["parts"]).strip().rstrip(":").strip().lower()
            value = "".join(row[1]["parts"]).strip()
            if key:
                candidate[key] = {
                    "text": value,
                    "task_id": row[1]["task_id"],
                    "task_title": "".join(row[1]["task_title_parts"]).strip() if row[1]["task_title_parts"] else None,
                }
        if set(candidate) & _SUMMARY_KEYS:
            summary = candidate
            break

    task_entry = summary.get("task") or {}
    raw_time = (summary.get("submission time") or summary.get("time") or {}).get("text")
    return {
        "status": (summary.get("status") or {}).get("text") or None,
        "result": (summary.get("result") or {}).get("text") or None,
        "language": (summary.get("language") or {}).get("text") or None,
        "task_id": task_entry.get("task_id") or parser.fallback_task_id,
        "title": task_entry.get("task_title") or task_entry.get("text") or parser.fallback_task_title,
        "solved_at": _parse_cses_time(raw_time),
        "code": parser.code,
    }


def fetch_catalog() -> dict[str, dict]:
    """Best-effort fetch of the public CSES problemset index keyed by task_id."""
    try:
        html = request_text(PROBLEMSET_URL)
    except Exception:
        return {}
    return {item["task_id"]: item for item in parse_problemset(html)}


def solve_from_meta(
    *,
    task_id: str,
    title: str | None,
    category: str | None = None,
    language: str | None = None,
    code: str | None = None,
    submission_id: str | None = None,
    solved_at: str | None = None,
    source: str = "cron",
) -> Solve:
    tid = str(task_id)
    display_title = title or f"CSES {tid}"
    return Solve(
        platform="cses",
        problem_id=tid,
        title=display_title,
        slug=make_slug(tid, title),
        url=f"{BASE_URL}/problemset/task/{tid}",
        difficulty=None,
        tags=[category] if category else [],
        language=language,
        code=code,
        submission_id=submission_id,
        solved_at=solved_at,
        source=source,
    )


def fetch(config: dict, *, skip_code_ids: set[str] | None = None) -> list[Solve]:
    headers = _cookie_headers()
    if not headers:
        return []
    html = request_text(PROBLEMSET_URL, headers=headers)
    if is_logged_out(html):
        raise RuntimeError("CSES_SESSION is invalid or expired; copy a fresh PHPSESSID cookie from cses.fi")

    solved_items = [item for item in parse_problemset(html) if item["solved"]]
    detail_limit = int(config.get("platforms", {}).get("cses", {}).get("detail_limit") or 25)
    skip_ids = skip_code_ids or set()
    fetched_details = 0
    solves: list[Solve] = []

    for item in solved_items:
        task_id = item["task_id"]
        title = item["title"]
        category = item["category"] or None
        if task_id in skip_ids or fetched_details >= detail_limit:
            solves.append(solve_from_meta(task_id=task_id, title=title, category=category, source="cron"))
            continue

        language = None
        code = None
        submission_id = None
        solved_at = None
        try:
            task_html = request_text(f"{BASE_URL}/problemset/task/{task_id}/", headers=headers)
            candidates = parse_task_accepted_submissions(task_html)
            for candidate_id in candidates:
                result_html = request_text(f"{BASE_URL}/problemset/result/{candidate_id}/", headers=headers)
                parsed = parse_result_page(result_html)
                if (parsed.get("result") or "").upper() == "ACCEPTED" and parsed.get("code"):
                    language = parsed.get("language")
                    code = parsed.get("code")
                    submission_id = candidate_id
                    solved_at = parsed.get("solved_at")
                    break
            fetched_details += 1
        except Exception:
            # Keep metadata synced even if one task/result request fails.
            pass

        solves.append(
            solve_from_meta(
                task_id=task_id,
                title=title,
                category=category,
                language=language,
                code=code,
                submission_id=submission_id,
                solved_at=solved_at,
                source="cron",
            )
        )
    return solves
