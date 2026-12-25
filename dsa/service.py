from __future__ import annotations

import os
from typing import Any

from .adapters import CRON_ADAPTERS, solve_from_payload
from .gitops import commit_and_push
from .models import Solve
from .readme import write_readme
from .store import Repo


def _maybe_commit(repo: Repo, config: dict, message: str, do_git: bool) -> dict | None:
    if not do_git:
        return None
    git_settings = config.get("git", {})
    if not git_settings.get("auto_commit", True):
        return None
    return commit_and_push(repo.root, message, push=bool(git_settings.get("auto_push", True)))


def write_solves(repo: Repo, solves: list[Solve], *, dry_run: bool = False) -> dict:
    """Write solves, regenerate README. Returns counters + per-entry details."""
    created: list[str] = []
    updated: list[str] = []
    unchanged: list[str] = []
    details: list[dict] = []
    for solve in solves:
        if dry_run:
            dir_ = repo.entry_rel(solve.platform, solve.slug)
            details.append({"path": dir_, "created": not repo.entry_dir(solve.platform, solve.slug).exists(), "updated": True, "has_code": bool(solve.code), "dry_run": True})
            continue
        result = repo.write_solve(solve)
        details.append(result)
        if result["created"]:
            created.append(result["path"])
        elif result["updated"]:
            updated.append(result["path"])
        else:
            unchanged.append(result["path"])

    readme_changed = False
    if not dry_run and (created or updated):
        readme_changed = write_readme(repo)
    return {
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "readme_changed": readme_changed,
        "details": details,
    }


def _on_or_after_since(solve: Solve, since: str) -> bool:
    if not since or not solve.solved_at:
        return True
    return str(solve.solved_at)[:10] >= since[:10]


def sync_platforms(
    repo: Repo,
    config: dict,
    *,
    platforms: list[str] | None = None,
    dry_run: bool = False,
    do_git: bool = True,
) -> dict:
    selected = platforms or list(CRON_ADAPTERS.keys())
    since = (config.get("sync", {}).get("since") or "").strip()
    results: dict[str, Any] = {"platforms": {}, "created": [], "updated": [], "unchanged": [], "errors": {}}
    all_solves: list[Solve] = []

    for platform in selected:
        adapter = CRON_ADAPTERS.get(platform)
        if adapter is None:
            results["errors"][platform] = "unknown platform (cron sync supports: " + ", ".join(CRON_ADAPTERS) + ")"
            continue
        settings = config.get("platforms", {}).get(platform, {})
        if platform == "cses":
            if settings.get("enabled") is False:
                results["platforms"][platform] = {"skipped": "disabled in config.toml"}
                continue
            if not os.environ.get("CSES_SESSION", "").strip():
                results["platforms"][platform] = {"skipped": "no CSES_SESSION configured"}
                continue
            known = {
                str(e.get("problem_id") or "")
                for e in repo.all_entries()
                if e.get("platform") == "cses" and e.get("_has_code")
            }
            try:
                solves = adapter(config, skip_code_ids=known)
            except Exception as exc:  # keep other platforms working when one is down
                results["errors"][platform] = str(exc)
                continue
        else:
            if not (settings.get("username") or "").strip():
                results["platforms"][platform] = {"skipped": "no username configured"}
                continue
            try:
                solves = adapter(config)
            except Exception as exc:  # keep other platforms working when one is down
                results["errors"][platform] = str(exc)
                continue
        if since:
            solves = [s for s in solves if _on_or_after_since(s, since)]
        results["platforms"][platform] = {"fetched": len(solves)}
        all_solves.extend(solves)

    written = write_solves(repo, all_solves, dry_run=dry_run)
    results["created"] = written["created"]
    results["updated"] = written["updated"]
    results["unchanged"] = written["unchanged"]
    results["readme_changed"] = written["readme_changed"]
    results["details"] = written["details"]

    if not dry_run and (written["created"] or written["updated"]):
        count = len(written["created"])
        message = f"sync: log {count} new solve{'s' if count != 1 else ''}" if count else "sync: enrich problem metadata"
        results["git"] = _maybe_commit(repo, config, message, do_git)
    return results


def log_payload(
    repo: Repo,
    config: dict,
    payload: dict,
    *,
    dry_run: bool = False,
    do_git: bool = True,
) -> dict:
    solve = solve_from_payload(payload)
    written = write_solves(repo, [solve], dry_run=dry_run)
    result: dict[str, Any] = {
        "ok": True,
        "path": repo.entry_rel(solve.platform, solve.slug),
        "title": solve.title,
        "platform": solve.platform,
        "created": bool(written["details"][0]["created"]) if written["details"] else False,
        "updated": bool(written["details"][0]["updated"]) if written["details"] else False,
        "has_code": bool(written["details"][0].get("has_code")) if written["details"] else False,
        "dry_run": dry_run,
    }
    if not dry_run and (written["created"] or written["updated"]):
        message = f"log: {solve.platform} - {solve.title}"
        result["git"] = _maybe_commit(repo, config, message, do_git)
    return result
