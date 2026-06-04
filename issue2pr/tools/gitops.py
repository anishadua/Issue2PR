from __future__ import annotations

from pathlib import Path

from .shell import run


def _stage_intent(repo_path: Path) -> None:
    # `git add -N` records new files as intent-to-add so they appear in `git diff`
    # without staging their content; otherwise brand-new files are invisible.
    run(["git", "add", "-N", "."], cwd=repo_path, timeout=60)


def diff(repo_path: Path) -> str:
    _stage_intent(repo_path)
    return run(["git", "diff"], cwd=repo_path, timeout=60).stdout


def status(repo_path: Path) -> str:
    return run(["git", "status", "--short"], cwd=repo_path, timeout=60).stdout


def changed_files(repo_path: Path) -> list[str]:
    _stage_intent(repo_path)
    out = run(["git", "diff", "--name-only"], cwd=repo_path, timeout=60).stdout
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def commit_all(repo_path: Path, message: str) -> str:
    run(["git", "add", "-A"], cwd=repo_path)
    res = run(["git", "commit", "-m", message], cwd=repo_path)
    return res.combined()
