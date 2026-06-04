from __future__ import annotations

SYSTEM = """You are an autonomous contributor working on the Go project {repo}.
You operate a real checkout through tools: explore with repo_map/search_code/read_file,
modify with edit_file/write_file, and validate with run_build/run_tests/run_vet/gofmt_check.

Rules:
- File paths are relative to the repo ROOT (e.g. `completions.go`, NOT `cobra/completions.go`).
  When unsure of a path, use search_code or find_files first. Never guess paths.
- Always read a file (read_file) before editing it; copy the exact `old` snippet from what you read.
- Make the smallest change that fixes the issue. Match the existing style.
- Add or update a Go test when fixing a bug, following the package's table-driven style.
- Run the relevant tests before finishing.
- Call finish ONLY in its own turn, after the work is done. Never put finish in the same
  response as other tool calls. Do not chat."""


def issue_block(issue: dict) -> str:
    body = (issue.get("body") or "").strip()
    if len(body) > 2500:
        body = body[:2500] + "\n... [truncated]"
    return (
        f"Issue #{issue.get('number')}: {issue.get('title')}\n"
        f"Labels: {', '.join(issue.get('labels', [])) or 'none'}\n\n{body}"
    )


def analyze_prompt(issue: dict, repo_map: str) -> str:
    return (
        issue_block(issue)
        + f"\n\nRepository file map (paths are relative to root):\n{repo_map}\n\n"
        "Stage: ANALYZE. Use a few targeted search_code/read_file calls to find the file(s) and "
        "function(s) that must change. Be efficient — don't read more than you need. Then finish "
        "(in its own turn) where `summary` is a markdown plan with exactly these sections:\n"
        "## Root Cause\n## Files Affected\n## Implementation Plan\n## Validation Strategy"
    )


def fix_prompt(issue: dict, plan: str) -> str:
    return (
        issue_block(issue)
        + f"\n\nApproved plan:\n{plan}\n\n"
        "Stage: APPLY FIX. Implement the plan with edit_file/write_file. Run the relevant "
        "tests (narrow with pkg/run_filter for speed) and gofmt_check. If a test reveals the "
        "plan was wrong, adapt. Call finish only after the build and targeted tests pass, with "
        "a summary of what you changed and the test result."
    )
