from __future__ import annotations

import re

# Ordered rules: more specific checks must come before broader ones
# (javascript before java, c++ before c, clojure before c, etc.).
_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("js", ("javascript", "node.js", "nodejs")),
    ("ts", ("typescript",)),
    ("py", ("python", "pypy")),
    ("cpp", ("c++", "cpp", "g++")),
    ("cs", ("c#", "csharp", "c sharp")),
    ("kt", ("kotlin",)),
    ("rs", ("rust",)),
    ("go", ("golang", "go")),
    ("swift", ("swift",)),
    ("rb", ("ruby",)),
    ("scala", ("scala",)),
    ("dart", ("dart",)),
    ("php", ("php",)),
    ("java", ("java",)),
    ("hs", ("haskell",)),
    ("ex", ("elixir",)),
    ("erl", ("erlang",)),
    ("rkt", ("racket",)),
    ("clj", ("clojure",)),
    ("fs", ("f#", "fsharp")),
    ("lua", ("lua",)),
    ("pl", ("perl",)),
    ("c", ("c", "gcc")),
]


def extension_for(language: str | None) -> str:
    """Return a file extension (without the dot) for a platform language name."""
    if not language:
        return "txt"
    lower = str(language).strip().lower()
    for ext, keywords in _RULES:
        for keyword in keywords:
            # Allow version suffixes ("g++17", "c11") but not extra letters
            # ("go" must not match "django", "c" must not match "clojure").
            pattern = rf"(?<![a-z0-9+#]){re.escape(keyword)}(?![a-z+#])"
            if re.search(pattern, lower):
                return ext
    return "txt"
