from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .languages import extension_for
from .models import Solve, utc_now_iso

META_FILE = "meta.json"
NOTES_FILE = "notes.md"

NOTES_TEMPLATE = """# {title}

## Approach
{approach}

## Complexity
- Time:
- Space:

## Mistakes / Edge cases
"""


def notes_template(title: str, approach: str = "") -> str:
    body = approach.strip()
    if body:
        body = "\n" + body + "\n"
    return NOTES_TEMPLATE.format(title=title, approach=body)


class Repo:
    """Reads and writes problem entries under <root>/problems/<platform>/<slug>/."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.problems_dir = self.root / "problems"

    # ---- paths ---------------------------------------------------------
    def entry_rel(self, platform: str, slug: str) -> str:
        return f"problems/{platform}/{slug}"

    def entry_dir(self, platform: str, slug: str) -> Path:
        return self.root / "problems" / platform / slug

    def _find_code_file(self, entry_dir: Path) -> Path | None:
        if not entry_dir.is_dir():
            return None
        for candidate in sorted(entry_dir.glob("solution.*")):
            if candidate.is_file():
                return candidate
        return None

    # ---- writing -------------------------------------------------------
    def write_solve(self, solve: Solve) -> dict:
        """Create or enrich an entry. Returns {path, created, updated, has_code}."""
        platform = solve.platform
        slug = solve.slug
        entry_dir = self.entry_dir(platform, slug)
        meta_path = entry_dir / META_FILE
        created = not meta_path.exists()
        entry_dir.mkdir(parents=True, exist_ok=True)

        existing: dict[str, Any] = {}
        if not created:
            try:
                existing = json.loads(meta_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                existing = {}

        code_file = self._find_code_file(entry_dir)
        # Only write code when the entry has none yet (never clobber your code).
        wrote_code = False
        if solve.code and not code_file:
            ext = extension_for(solve.language)
            code_file = entry_dir / f"solution.{ext}"
            code_file.write_text(solve.code.rstrip() + "\n", encoding="utf-8")
            wrote_code = True

        if created:
            meta = self._meta_from_solve(solve)
        else:
            meta = self._merge_meta(existing, solve)

        if wrote_code:
            meta["language"] = solve.language
            meta["has_code"] = True
        elif solve.language and not meta.get("language"):
            meta["language"] = solve.language
        meta["has_code"] = bool(self._find_code_file(entry_dir))

        rel_path = self.entry_rel(platform, slug)
        updated = created or wrote_code or meta != existing
        if updated or not meta_path.exists():
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        notes_path = entry_dir / NOTES_FILE
        if not notes_path.exists():
            notes_path.write_text(notes_template(meta.get("title") or slug, solve.notes or ""), encoding="utf-8")
            updated = True
        elif solve.notes:
            content = notes_path.read_text(encoding="utf-8")
            if solve.notes not in content:
                stamp = (solve.solved_at or utc_now_iso())[:10]
                addition = f"\n## Additional notes ({stamp})\n\n{solve.notes}\n"
                notes_path.write_text(content.rstrip() + "\n" + addition, encoding="utf-8")
                updated = True

        return {
            "path": rel_path,
            "created": created,
            "updated": updated,
            "has_code": meta["has_code"],
        }

    def _meta_from_solve(self, solve: Solve) -> dict:
        return {
            "platform": solve.platform,
            "problem_id": solve.problem_id,
            "title": solve.title,
            "slug": solve.slug,
            "url": solve.url,
            "difficulty": solve.difficulty,
            "tags": list(solve.tags),
            "rating": solve.rating,
            "language": solve.language,
            "solved_at": solve.solved_at or utc_now_iso(),
            "submission_id": solve.submission_id,
            "has_code": False,
            "source": solve.source,
        }

    def _merge_meta(self, existing: dict, solve: Solve) -> dict:
        meta = dict(existing)
        for key in ("platform", "problem_id", "title", "slug", "url"):
            if not meta.get(key) and getattr(solve, key):
                meta[key] = getattr(solve, key)
        if not meta.get("difficulty") and solve.difficulty:
            meta["difficulty"] = solve.difficulty
        if (not meta.get("tags")) and solve.tags:
            meta["tags"] = list(solve.tags)
        if meta.get("rating") is None and solve.rating is not None:
            meta["rating"] = solve.rating
        if not meta.get("solved_at") and solve.solved_at:
            meta["solved_at"] = solve.solved_at
        if not meta.get("submission_id") and solve.submission_id:
            meta["submission_id"] = solve.submission_id
        if not meta.get("source"):
            meta["source"] = solve.source
        # Keep stable field order for readable diffs.
        order = [
            "platform", "problem_id", "title", "slug", "url", "difficulty", "tags",
            "rating", "language", "solved_at", "submission_id", "has_code", "source",
        ]
        ordered = {key: meta[key] for key in order if key in meta}
        for key, value in meta.items():
            if key not in ordered:
                ordered[key] = value
        return ordered

    # ---- reading -------------------------------------------------------
    def all_entries(self) -> list[dict]:
        entries: list[dict] = []
        if not self.problems_dir.is_dir():
            return entries
        for meta_path in self.problems_dir.glob("*/*/" + META_FILE):
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            entry_dir = meta_path.parent
            meta["_dir"] = entry_dir.relative_to(self.root).as_posix()
            meta["_has_code"] = self._find_code_file(entry_dir) is not None
            meta["_has_notes"] = (entry_dir / NOTES_FILE).exists() and self._notes_are_filled(entry_dir / NOTES_FILE)
            entries.append(meta)
        entries.sort(key=lambda e: (e.get("platform") or "", e.get("slug") or ""))
        return entries

    @staticmethod
    def _notes_are_filled(notes_path: Path) -> bool:
        """True when any template section has user content (not just headings/bullets)."""
        try:
            content = notes_path.read_text(encoding="utf-8")
        except OSError:
            return False
        sections = {"## Approach", "## Complexity", "## Mistakes / Edge cases"}
        in_section = False
        for line in content.splitlines():
            if line.startswith("## "):
                in_section = line.strip() in sections
                continue
            if not in_section:
                continue
            stripped = line.strip()
            if not stripped or stripped in {"- Time:", "- Space:"}:
                continue
            return True
        return False


def today_iso() -> str:
    return date.today().isoformat()
