from __future__ import annotations

import re


def _section(markdown: str, heading: str) -> str:
    if not markdown:
        return ""
    pat = re.compile(rf"##\s*{re.escape(heading)}\s*\n(.*?)(?=\n##\s|\Z)", re.DOTALL | re.IGNORECASE)
    m = pat.search(markdown)
    return m.group(1).strip() if m else ""


def _title(issue: dict) -> str:
    raw = issue["title"].strip()
    labels = {l.lower() for l in issue.get("labels", [])}
    has_prefix = re.match(r"^(fix|feat|docs|refactor|test|chore)(\(|:)", raw, re.IGNORECASE)
    if has_prefix:
        return raw
    kind = "fix" if {"bug", "kind/bug"} & labels or not labels else "feat"
    return f"{kind}: {raw[0].lower() + raw[1:]}"


def build_pr(issue: dict, plan_md: str, changed_files: list[str],
             validation_passed: bool, fix_summary: str) -> tuple[str, str]:
    number = issue["number"]
    title = _title(issue)

    root_cause = _section(plan_md, "Root Cause")
    summary = (fix_summary or _section(plan_md, "Implementation Plan") or issue["title"]).strip()

    files_block = "\n".join(f"- `{f}`" for f in changed_files) or "_no files changed_"
    test_line = (
        "All checks pass (`go build`, `go vet`, `go test ./...`, `gofmt`)."
        if validation_passed
        else "Validation did not fully pass — see `validation.txt` in the run artifacts."
    )

    body_parts = [
        "## Summary",
        summary,
    ]
    if root_cause:
        body_parts += ["\n## Root Cause", root_cause]
    body_parts += [
        "\n## Changes",
        files_block,
        "\n## Testing",
        test_line,
        f"\nFixes #{number}",
    ]
    return title, "\n".join(body_parts).strip()
