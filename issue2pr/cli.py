from __future__ import annotations

import argparse
import sys

from .config import DEFAULT_REPO, FIXTURES_DIR
from .github.issues import _issue_number


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="issue2pr", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Solve a GitHub issue and emit a PR bundle.")
    run.add_argument("--issue", required=True, help="Issue number or URL.")
    run.add_argument("--repo", default=DEFAULT_REPO, help="Target repo key (default: cobra).")
    run.add_argument("--base-sha", default=None, help="Optional base commit to check out.")
    run.add_argument("--dry-run", action="store_true", help="Locate + plan only; no edits.")
    run.add_argument("--offline", action="store_true", help="Use a cached issue fixture.")
    run.add_argument("--mock", action="store_true", help="Replay a recorded run, no API key.")
    run.add_argument("--mock-recording", default=None, help="Path to a replay JSON file.")
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command != "run":
        return 1

    from .agent.pipeline import run_issue

    recording = args.mock_recording
    if args.mock and not recording:
        guess = FIXTURES_DIR / f"{args.repo}-issue-{_issue_number(args.issue)}.replay.json"
        recording = str(guess) if guess.exists() else None

    result = run_issue(
        issue_ref=args.issue,
        repo_key=args.repo,
        base_sha=args.base_sha,
        dry_run=args.dry_run,
        offline=args.offline,
        mock=args.mock,
        mock_recording=recording,
    )

    print(f"\nRun complete. Artifacts: {result.run_dir}")
    print(f"  validation_passed: {result.validation_passed}")
    print(f"  changed files: {', '.join(result.changed_files) or 'none'}")
    print(f"  open {result.run_dir / 'PR.md'} for the PR summary")
    return 0


if __name__ == "__main__":
    sys.exit(main())
