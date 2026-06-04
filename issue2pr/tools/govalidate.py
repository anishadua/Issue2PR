from __future__ import annotations

from .shell import run


def _go(ctx, cmd: list[str], timeout: int | None = None) -> str:
    res = run(cmd, cwd=ctx.repo_path, timeout=timeout or ctx.budget.tool_timeout_sec)
    status = "PASS" if res.ok else f"FAIL (exit {res.returncode})"
    return f"$ {' '.join(cmd)}\n{status}\n{res.combined()}"


def run_build(ctx) -> str:
    return _go(ctx, ["go", "build", "./..."])


def run_tests(ctx, pkg: str | None = None, run_filter: str | None = None) -> str:
    cmd = ["go", "test"]
    if run_filter:
        cmd += ["-run", run_filter]
    cmd.append(pkg or "./...")
    return _go(ctx, cmd)


def run_vet(ctx, pkg: str | None = None) -> str:
    return _go(ctx, ["go", "vet", pkg or "./..."])


def gofmt_check(ctx) -> str:
    res = run(["gofmt", "-l", "."], cwd=ctx.repo_path, timeout=120)
    flagged = res.stdout.strip()
    if not flagged:
        return "gofmt: clean"
    return f"gofmt: the following files are not formatted:\n{flagged}"
