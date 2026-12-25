from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .store import Repo

START_MARKER = "<!-- DSA:START -->"
END_MARKER = "<!-- DSA:END -->"

PLATFORM_NAMES = {
    "leetcode": "LeetCode",
    "codeforces": "Codeforces",
    "atcoder": "AtCoder",
    "cses": "CSES",
    "geeksforgeeks": "GeeksforGeeks",
    "hackerrank": "HackerRank",
}
DIFFICULTY_ORDER = ["Easy", "Medium", "Hard"]

README_HEADER = """# DSA Solutions

My solved data-structure & algorithm problems, auto-logged from the platforms I practice on.
Each entry under `problems/` holds the problem metadata, my accepted solution (when captured),
and my notes.

"""

README_FOOTER = """
## How this repo works

- **Scheduled sync** (GitHub Actions, every 6 hours) polls LeetCode, Codeforces, AtCoder and CSES
  profiles for new accepted submissions and logs them with metadata. Add your usernames to
  `config.toml` to enable LeetCode, Codeforces and AtCoder. Codeforces and AtCoder don't expose
  source code via API, so sync logs those entries with `code: pending`; the userscript fills in the
  code when you solve in the browser. For LeetCode code during sync, optionally add a repo secret
  named `LEETCODE_SESSION` containing your leetcode.com session cookie. CSES has no public solved
  list API, so add a repo secret named `CSES_SESSION` containing your `PHPSESSID` cookie from
  cses.fi to enable scheduled CSES sync (including source code).
- **Browser userscript** (`userscript/dsa-logger.user.js`) captures accepted solutions straight
  from the editor or result page on LeetCode, Codeforces, AtCoder, CSES, GeeksforGeeks and
  HackerRank, then POSTs them to the local `dsa serve` daemon, which writes the entry and
  commits/pushes. If the daemon isn't running, payloads are queued in the browser and flushed the
  next time it is reachable. GeeksforGeeks and HackerRank have no public API, so the userscript is
  the only way they get logged.
- Entries live in `problems/<platform>/<problem>/` with `meta.json`, `solution.<ext>` (if captured)
  and `notes.md`. Sync only fills in missing metadata and **never overwrites your code or notes**.

### Userscript setup

1. Install [Tampermonkey](https://www.tampermonkey.net/) in your browser.
2. Tampermonkey dashboard -> Create a new script -> replace the template with the contents of
   `userscript/dsa-logger.user.js` and save.
3. In this repo run `python -m dsa serve` and leave it running while you solve.
4. Solve a problem as usual. When the platform shows Accepted (or Solved), the solve is written
   and pushed to the repo. The toast's **Add note** button lets you attach an approach note on the
   spot (or edit `notes.md` directly later).

### Local usage

```bash
python -m dsa sync                   # poll configured platforms once
python -m dsa serve                  # local endpoint for the userscript (127.0.0.1:8765)
python -m dsa log --file solve.json  # log a single solve from a JSON payload
python -m dsa status                 # show counts
python -m dsa readme                 # rebuild this README from logged entries
```

Configuration lives in `config.toml`.
"""


def platform_display(platform: str) -> str:
    return PLATFORM_NAMES.get(platform, platform.replace("-", " ").title())


def _escape(text: object) -> str:
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ").strip()


def _ordered_platforms(entries: list[dict]) -> list[str]:
    present = {e.get("platform") or "other" for e in entries}
    preferred = [p for p in PLATFORM_NAMES if p in present]
    rest = sorted(present - set(preferred))
    return preferred + rest


def _counts_table(entries: list[dict]) -> list[str]:
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"Easy": 0, "Medium": 0, "Hard": 0, "Other": 0})
    for entry in entries:
        platform = entry.get("platform") or "other"
        difficulty = entry.get("difficulty")
        bucket = difficulty if difficulty in DIFFICULTY_ORDER else "Other"
        counts[platform][bucket] += 1
    lines = [
        "## Progress",
        "",
        "| Platform | Easy | Medium | Hard | Other | Total |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    totals = {"Easy": 0, "Medium": 0, "Hard": 0, "Other": 0}
    for platform in _ordered_platforms(entries):
        row = counts[platform]
        total = sum(row.values())
        for key in totals:
            totals[key] += row[key]
        lines.append(
            f"| {platform_display(platform)} | {row['Easy']} | {row['Medium']} | {row['Hard']} | {row['Other']} | **{total}** |"
        )
    grand_total = sum(totals.values())
    lines.append(
        f"| **Total** | **{totals['Easy']}** | **{totals['Medium']}** | **{totals['Hard']}** | **{totals['Other']}** | **{grand_total}** |"
    )
    return lines


def _recent_table(entries: list[dict], repo: Repo, limit: int = 15) -> list[str]:
    lines = [
        "## Recent solves",
        "",
        "| Date | Problem | Platform | Difficulty | Code | Notes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    dated = sorted(entries, key=lambda e: (e.get("solved_at") or "", e.get("slug") or ""), reverse=True)
    for entry in dated[:limit]:
        platform = entry.get("platform") or "other"
        title = _escape(entry.get("title") or entry.get("slug"))
        url = entry.get("url") or "#"
        date = (entry.get("solved_at") or "")[:10] or "—"
        difficulty = entry.get("difficulty") or "—"
        if entry.get("rating") is not None:
            difficulty = f"{difficulty} ({entry['rating']})"
        directory = entry.get("_dir") or ""
        entry_dir = repo.root / directory
        code_files = sorted(entry_dir.glob("solution.*")) if entry_dir.is_dir() else []
        code_cell = f"[{code_files[0].name}]({directory}/{code_files[0].name})" if code_files else "pending"
        notes_cell = f"[notes]({directory}/notes.md)" if directory else "—"
        lines.append(
            f"| {date} | [{title}]({url}) | {platform_display(platform)} | {difficulty} | {code_cell} | {notes_cell} |"
        )
    if len(dated) == 0:
        lines.append("| — | No solves logged yet | — | — | — | — |")
    return lines


def build_block(repo: Repo, entries: list[dict] | None = None) -> str:
    if entries is None:
        entries = repo.all_entries()
    lines = []
    lines.extend(_counts_table(entries))
    lines.append("")
    lines.extend(_recent_table(entries, repo))
    return "\n".join(lines)


def render_readme(repo: Repo, entries: list[dict] | None = None) -> str:
    block = build_block(repo, entries)
    readme_path = repo.root / "README.md"
    if readme_path.exists():
        text = readme_path.read_text(encoding="utf-8")
        if START_MARKER in text and END_MARKER in text:
            start = text.index(START_MARKER) + len(START_MARKER)
            end = text.index(END_MARKER)
            return text[:start] + "\n" + block + "\n" + text[end:]
    return README_HEADER + START_MARKER + "\n" + block + "\n" + END_MARKER + "\n" + README_FOOTER


def write_readme(repo: Repo, entries: list[dict] | None = None) -> bool:
    """Regenerate README.md. Returns True when the file changed."""
    readme_path = repo.root / "README.md"
    new_text = render_readme(repo, entries)
    old_text = readme_path.read_text(encoding="utf-8") if readme_path.exists() else None
    if old_text == new_text:
        return False
    readme_path.write_text(new_text, encoding="utf-8")
    return True
