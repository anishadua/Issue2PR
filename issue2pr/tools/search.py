from __future__ import annotations

import re
import shutil
from pathlib import Path

from .shell import run

_SKIP_DIRS = {".git", "vendor", "node_modules"}


def _has_ripgrep() -> bool:
    return shutil.which("rg") is not None


def search_code(ctx, query: str, glob: str | None = None, path: str | None = None,
                max_results: int = 60) -> str:
    if _has_ripgrep():
        # -e guards against queries that start with '-' (e.g. "--") being read as flags.
        cmd = ["rg", "--line-number", "--no-heading", "--color", "never", "-e", query]
        if glob:
            cmd += ["--glob", glob]
        if path:
            cmd.append(path)
        res = run(cmd, cwd=ctx.repo_path, timeout=60)
        lines = res.stdout.splitlines()
        if not lines:
            return f"No matches for {query!r}."
        return "\n".join(lines[:max_results]) + (
            f"\n... ({len(lines) - max_results} more)" if len(lines) > max_results else ""
        )
    root = (ctx.repo_path / path) if path else ctx.repo_path
    return _search_python(root if root.is_dir() else ctx.repo_path, query, glob, max_results)


def _search_python(root: Path, query: str, glob: str | None, max_results: int) -> str:
    try:
        pat = re.compile(query)
    except re.error:
        pat = re.compile(re.escape(query))
    hits: list[str] = []
    for path in root.rglob(glob or "*"):
        if not path.is_file():
            continue
        if any(part in _SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        try:
            for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if pat.search(line):
                    rel = str(path.relative_to(root)).replace("\\", "/")
                    hits.append(f"{rel}:{i}:{line.strip()[:200]}")
                    if len(hits) >= max_results:
                        return "\n".join(hits) + "\n... (truncated)"
        except Exception:
            continue
    return "\n".join(hits) if hits else f"No matches for {query!r}."


def find_files(ctx, pattern: str, max_results: int = 60) -> str:
    root: Path = ctx.repo_path
    hits = []
    for path in root.rglob(pattern):
        if path.is_file() and ".git" not in path.parts:
            hits.append(str(path.relative_to(root)).replace("\\", "/"))
            if len(hits) >= max_results:
                hits.append("... (truncated)")
                break
    return "\n".join(hits) if hits else f"No files match {pattern!r}."
