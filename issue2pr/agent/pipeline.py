from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..config import DEFAULT_BUDGET, RUNS_DIR, ensure_dirs, get_repo
from ..github.issues import load_issue
from ..llm.factory import build_client
from ..output.pr import build_pr
from ..tools import gitops, repo
from ..tools.registry import Registry, ToolContext
from ..tools.shell import run as shell_run
from . import prompts
from .loop import run_loop


@dataclass
class RunResult:
    run_dir: Path
    validation_passed: bool
    changed_files: list[str]


def _validate(repo_path: Path, spec, changed: list[str]) -> tuple[bool, str]:
    parts = []
    ok = True
    for label in ("build", "vet", "test_all"):
        cmd = spec.test_commands.get(label)
        if not cmd:
            continue
        res = shell_run(cmd, cwd=repo_path, timeout=DEFAULT_BUDGET.tool_timeout_sec)
        ok = ok and res.ok
        parts.append(f"$ {' '.join(cmd)}\n[{'PASS' if res.ok else 'FAIL'}]\n{res.combined(4000)}\n")
    # Only gofmt the files we touched; the upstream base isn't necessarily clean
    # under the local toolchain version.
    go_changed = [f for f in changed if f.endswith(".go")]
    if go_changed:
        res = shell_run(["gofmt", "-l"] + go_changed, cwd=repo_path, timeout=120)
        flagged = res.stdout.strip()
        parts.append(f"$ gofmt -l <changed>\n{'clean' if not flagged else flagged}\n")
        ok = ok and not flagged
    return ok, "\n".join(parts)


def run_issue(issue_ref: str, repo_key: str, base_sha: str | None = None,
              dry_run: bool = False, offline: bool = False, mock: bool = False,
              mock_recording: str | None = None) -> RunResult:
    ensure_dirs()
    spec = get_repo(repo_key)
    started = time.time()

    issue = load_issue(issue_ref, repo_key, offline=offline)
    number = issue["number"]

    repo_path = repo.prepare_clone(spec.clone_url, spec.key, base_sha, spec.default_branch)
    repo.make_work_branch(repo_path, f"issue2pr/{number}")

    client = build_client(force_mock=mock, mock_recording=mock_recording)
    ctx = ToolContext(repo_path=repo_path, budget=DEFAULT_BUDGET)
    registry = Registry(ctx)
    system = prompts.SYSTEM.format(repo=f"{repo_key} ({spec.clone_url})")

    transcripts: list[dict] = []
    iters = in_tok = out_tok = 0

    def stage(name, user, read_only):
        nonlocal iters, in_tok, out_tok
        ctx.read_only = read_only
        res = run_loop(client, registry, system, user)
        iters += res.iterations
        in_tok += res.input_tokens
        out_tok += res.output_tokens
        transcripts.append({"stage": name, "events": res.transcript})
        return res

    repo_map = repo.repo_map(ctx, with_symbols=False)

    analyze = stage("analyze", prompts.analyze_prompt(issue, repo_map), read_only=True)
    plan_md = analyze.summary

    fix_summary = ""
    if not dry_run:
        fix = stage("fix", prompts.fix_prompt(issue, plan_md), read_only=False)
        fix_summary = fix.summary

    changed = gitops.changed_files(repo_path)
    diff_text = gitops.diff(repo_path)

    validation_passed, validation_txt = (False, "skipped (dry-run)")
    if not dry_run:
        validation_passed, validation_txt = _validate(repo_path, spec, changed)

    if not dry_run and changed:
        gitops.commit_all(repo_path, f"Fix #{number}: {issue['title']}")

    title, body = build_pr(issue, plan_md, changed, validation_passed, fix_summary)

    run_dir = RUNS_DIR / f"{repo_key}-{number}-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "issue.json").write_text(json.dumps(issue, indent=2), encoding="utf-8")
    (run_dir / "plan.md").write_text(plan_md or "(no plan produced)", encoding="utf-8")
    (run_dir / "changes.diff").write_text(diff_text, encoding="utf-8")
    (run_dir / "validation.txt").write_text(validation_txt, encoding="utf-8")
    (run_dir / "PR.md").write_text(f"# {title}\n\n{body}", encoding="utf-8")
    with (run_dir / "transcript.jsonl").open("w", encoding="utf-8") as f:
        for t in transcripts:
            f.write(json.dumps(t) + "\n")

    stats = {
        "issue": number,
        "repo": repo_key,
        "duration_sec": round(time.time() - started, 1),
        "tool_calls": ctx.tool_calls,
        "files_read": len(ctx.files_read),
        "files_edited": len(ctx.files_edited),
        "changed_files": changed,
        "iterations": iters,
        "llm_provider": client.provider,
        "model": client.model,
        "tokens_in": in_tok,
        "tokens_out": out_tok,
        "validation_passed": validation_passed,
        "dry_run": dry_run,
    }
    (run_dir / "run_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    return RunResult(run_dir=run_dir, validation_passed=validation_passed, changed_files=changed)
