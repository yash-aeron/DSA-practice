from __future__ import annotations

from . import atcoder, codeforces, cses, leetcode
from .generic import normalize_platform, solve_from_payload

CRON_ADAPTERS = {
    "leetcode": leetcode.fetch,
    "codeforces": codeforces.fetch,
    "atcoder": atcoder.fetch,
    "cses": cses.fetch,
}

__all__ = ["CRON_ADAPTERS", "normalize_platform", "solve_from_payload"]
