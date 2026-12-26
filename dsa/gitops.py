from __future__ import annotations

import shutil
import subprocess


def _run_git(root, args: list[str], check: bool = False) -> subprocess.CompletedProcess | None:
    git = shutil.which("git")
    if not git:
        return None
    return subprocess.run(
        [git, *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=check,
    )


def commit_and_push(root, message: str, *, push: bool = True) -> dict:
    """Stage everything, commit if there are changes, and optionally push.

    Never raises for expected git problems (no repo, no remote, nothing to commit);
    returns a status dict instead so callers can log it.
    """
    if not (root / ".git").exists():
        return {"committed": False, "pushed": False, "reason": "not a git repository"}

    added = _run_git(root, ["add", "-A"])
    if added is None:
        return {"committed": False, "pushed": False, "reason": "git not installed"}
    if added.returncode != 0:
        return {"committed": False, "pushed": False, "reason": added.stderr.strip()}

    staged = _run_git(root, ["diff", "--cached", "--quiet"])
    if staged is not None and staged.returncode == 0:
        return {"committed": False, "pushed": False, "reason": "nothing to commit"}

    # Make sure a commit identity exists even on fresh machines / CI.
    name = _run_git(root, ["config", "user.name"])
    if name is None or not name.stdout.strip():
        _run_git(root, ["config", "user.name", "dsa-bot"])
    email = _run_git(root, ["config", "user.email"])
    if email is None or not email.stdout.strip():
        _run_git(root, ["config", "user.email", "dsa-bot@users.noreply.github.com"])

    commit = _run_git(root, ["commit", "-m", message])
    if commit is None or commit.returncode != 0:
        reason = (commit.stderr or commit.stdout).strip() if commit is not None else "git commit failed"
        return {"committed": False, "pushed": False, "reason": reason}

    result = {"committed": True, "pushed": False, "reason": ""}
    if push:
        remotes = _run_git(root, ["remote"])
        if remotes is not None and remotes.stdout.strip():
            pushed = _run_git(root, ["push"])
            if pushed is not None and pushed.returncode != 0:
                rebased = _run_git(root, ["pull", "--rebase", "--autostash"])
                if rebased is not None and rebased.returncode == 0:
                    pushed = _run_git(root, ["push"])
                else:
                    _run_git(root, ["rebase", "--abort"])
            result["pushed"] = bool(pushed is not None and pushed.returncode == 0)
            if not result["pushed"] and pushed is not None:
                result["reason"] = pushed.stderr.strip()
        else:
            result["reason"] = "no git remote configured"
    return result
