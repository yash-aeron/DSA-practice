from __future__ import annotations

import copy
import tomllib
from pathlib import Path

DEFAULTS: dict = {
    "platforms": {
        "leetcode": {"username": "", "recent_limit": 20},
        "codeforces": {"username": ""},
        "atcoder": {"username": "", "since_days": 3650},
        "cses": {"username": "", "enabled": True, "detail_limit": 25},
    },
    "serve": {"port": 8765},
    "git": {"auto_commit": True, "auto_push": True},
    "sync": {"since": "", "since_days": 3650},
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(root: Path) -> dict:
    path = Path(root) / "config.toml"
    data: dict = {}
    if path.exists():
        with path.open("rb") as fh:
            data = tomllib.load(fh)
    return _deep_merge(DEFAULTS, data)
