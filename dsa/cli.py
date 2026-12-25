from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .gitops import commit_and_push
from .readme import write_readme
from .server import serve
from .service import log_payload, sync_platforms
from .store import Repo


def _print_git(result: dict | None) -> None:
    if result is None:
        return
    if result.get("committed"):
        state = "committed and pushed" if result.get("pushed") else "committed (not pushed)"
        print(f"git: {state}")
        if result.get("reason"):
            print(f"git: {result['reason']}")
    elif result.get("reason") and result["reason"] != "nothing to commit":
        print(f"git: skipped ({result['reason']})")


def _cmd_sync(args: argparse.Namespace) -> int:
    root = Path.cwd()
    repo = Repo(root)
    config = load_config(root)
    platforms: list[str] | None = None
    if args.platform:
        platforms = [p.strip().lower() for chunk in args.platform for p in chunk.split(",") if p.strip()]

    result = sync_platforms(repo, config, platforms=platforms, dry_run=args.dry_run, do_git=not args.no_git)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    for platform, info in result["platforms"].items():
        if "skipped" in info:
            print(f"{platform}: skipped ({info['skipped']})")
        else:
            print(f"{platform}: fetched {info['fetched']} solve(s)")
    for platform, error in result["errors"].items():
        print(f"{platform}: ERROR {error}")

    prefix = "would create" if args.dry_run else "created"
    for detail in result["details"]:
        if detail.get("created"):
            print(f"  + {detail['path']} ({prefix})")

    if not args.dry_run:
        print(
            f"Done: {len(result['created'])} new, {len(result['updated'])} updated, "
            f"{len(result['unchanged'])} unchanged."
        )
        if result.get("readme_changed"):
            print("README.md updated.")
        _print_git(result.get("git"))
    return 0 if not result["errors"] else 1


def _cmd_log(args: argparse.Namespace) -> int:
    root = Path.cwd()
    repo = Repo(root)
    config = load_config(root)

    if args.file:
        raw = Path(args.file).read_text(encoding="utf-8-sig")
    elif args.payload:
        raw = args.payload
    else:
        raw = sys.stdin.read().lstrip("\ufeff")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON payload: {exc}", file=sys.stderr)
        return 2
    if args.source:
        payload.setdefault("source", args.source)

    try:
        result = log_payload(repo, config, payload, dry_run=args.dry_run, do_git=not args.no_git)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    state = "created" if result["created"] else ("updated" if result["updated"] else "already up to date")
    print(f"{result['platform']}: {result['title']} -> {result['path']} ({state})")
    print(f"code: {'captured' if result['has_code'] else 'pending'}")
    if args.dry_run:
        print("(dry run - nothing written)")
    _print_git(result.get("git"))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    root = Path.cwd()
    repo = Repo(root)
    config = load_config(root)
    serve(repo, config, port=args.port, do_git=not args.no_git)
    return 0


def _cmd_readme(args: argparse.Namespace) -> int:
    root = Path.cwd()
    repo = Repo(root)
    changed = write_readme(repo)
    print("README.md updated." if changed else "README.md already up to date.")
    if changed and not args.no_git:
        config = load_config(root)
        git_settings = config.get("git", {})
        if git_settings.get("auto_commit", True):
            _print_git(commit_and_push(root, "docs: refresh README", push=bool(git_settings.get("auto_push", True))))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    root = Path.cwd()
    repo = Repo(root)
    entries = repo.all_entries()
    if not entries:
        print("No solves logged yet.")
        return 0
    by_platform: dict[str, dict[str, int]] = {}
    for entry in entries:
        platform = entry.get("platform") or "other"
        bucket = by_platform.setdefault(platform, {"total": 0, "with_code": 0, "with_notes": 0})
        bucket["total"] += 1
        bucket["with_code"] += int(bool(entry.get("_has_code")))
        bucket["with_notes"] += int(bool(entry.get("_has_notes")))
    total = 0
    for platform in sorted(by_platform):
        c = by_platform[platform]
        total += c["total"]
        print(f"{platform}: {c['total']} solved, {c['with_code']} with code, {c['with_notes']} with notes")
    print(f"total: {total}")
    recent = sorted(entries, key=lambda e: e.get("solved_at") or "", reverse=True)[:5]
    print("\nrecent:")
    for entry in recent:
        print(f"  {(entry.get('solved_at') or '')[:10]}  {entry.get('platform')}: {entry.get('title')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dsa", description="Auto-log solved DSA problems into this repo.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="Poll configured platform profiles for new solved problems")
    p_sync.add_argument("--platform", action="append", help="Platform(s) to sync, comma separated (default: all configured)")
    p_sync.add_argument("--dry-run", action="store_true", help="Show what would be logged without writing")
    p_sync.add_argument("--no-git", action="store_true", help="Do not commit or push")
    p_sync.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    p_sync.set_defaults(func=_cmd_sync)

    p_log = sub.add_parser("log", help="Log a single solve from a JSON payload")
    p_log.add_argument("--file", help="Path to a JSON payload file")
    p_log.add_argument("--payload", help="JSON payload as a string")
    p_log.add_argument("--source", help="Origin label stored in meta.json (default from payload)")
    p_log.add_argument("--dry-run", action="store_true", help="Show what would be logged without writing")
    p_log.add_argument("--no-git", action="store_true", help="Do not commit or push")
    p_log.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    p_log.set_defaults(func=_cmd_log)

    p_serve = sub.add_parser("serve", help="Run the local HTTP endpoint used by the browser userscript")
    p_serve.add_argument("--port", type=int, default=None, help="Port (default: config serve.port or 8765)")
    p_serve.add_argument("--no-git", action="store_true", help="Do not commit or push")
    p_serve.set_defaults(func=_cmd_serve)

    p_readme = sub.add_parser("readme", help="Regenerate README.md from logged entries")
    p_readme.add_argument("--no-git", action="store_true", help="Do not commit or push")
    p_readme.set_defaults(func=_cmd_readme)

    p_status = sub.add_parser("status", help="Show logging status")
    p_status.set_defaults(func=_cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        parser.print_help()
        return 0
    args = parser.parse_args(argv)
    return int(args.func(args))
