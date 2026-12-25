from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 dsa-sync/0.1"
)


class HttpError(RuntimeError):
    pass


def _request(
    url: str,
    *,
    data: dict | None = None,
    headers: dict[str, str] | None = None,
    accept: str = "application/json",
    timeout: int = 30,
    retries: int = 2,
    decode_json: bool = False,
) -> Any:
    body = None
    merged_headers = {"User-Agent": USER_AGENT, "Accept": accept}
    if headers:
        merged_headers.update(headers)
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        merged_headers.setdefault("Content-Type", "application/json")

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=merged_headers, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = resp.read().decode("utf-8", errors="replace")
            return json.loads(payload) if decode_json else payload
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise HttpError(f"Request to {url} failed: {last_error}") from last_error


def request_json(
    url: str,
    *,
    data: dict | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    retries: int = 2,
) -> Any:
    """POST (when data is given) or GET a URL and decode the JSON response."""
    return _request(url, data=data, headers=headers, accept="application/json", timeout=timeout, retries=retries, decode_json=True)


def request_text(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    retries: int = 2,
) -> str:
    """GET a URL and return the decoded response body as text."""
    return _request(
        url,
        headers=headers,
        accept="text/html,application/xhtml+xml,*/*",
        timeout=timeout,
        retries=retries,
        decode_json=False,
    )
