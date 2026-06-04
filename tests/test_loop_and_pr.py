from issue2pr.agent.loop import run_loop
from issue2pr.agent.prompts import SYSTEM
from issue2pr.llm.mock_client import MockClient
from issue2pr.output.pr import build_pr
from issue2pr.tools.registry import Registry


def test_loop_drives_edit_then_finish(tmp_repo):
    steps = [
        {"tool_calls": [{"name": "edit_file", "arguments": {
            "path": "greet.go", "old": '"hi " + name', "new": '"hello " + name'}}]},
        {"tool_calls": [{"name": "finish", "arguments": {"summary": "changed greeting"}}]},
    ]
    client = MockClient(steps=steps)
    reg = Registry(tmp_repo)
    res = run_loop(client, reg, SYSTEM.format(repo="greet"), "fix the greeting")

    assert res.finished
    assert res.summary == "changed greeting"
    assert "hello " in (tmp_repo.repo_path / "greet.go").read_text()


def test_loop_respects_read_only(tmp_repo):
    tmp_repo.read_only = True
    steps = [{"tool_calls": [{"name": "edit_file", "arguments": {
        "path": "greet.go", "old": '"hi " + name', "new": "x"}}]},
        {"tool_calls": [{"name": "finish", "arguments": {"summary": "done"}}]}]
    run_loop(MockClient(steps=steps), Registry(tmp_repo), "sys", "go")
    assert '"hi " + name' in (tmp_repo.repo_path / "greet.go").read_text()


def test_build_pr_sections():
    issue = {"number": 42, "title": "Panic on empty arg", "labels": ["bug"]}
    plan = ("## Root Cause\nNil slice access.\n"
            "## Files Affected\n- args.go\n"
            "## Implementation Plan\nGuard the slice.\n"
            "## Validation Strategy\ngo test ./...")
    title, body = build_pr(issue, plan, ["args.go"], True, "Added a nil guard.")

    assert title.startswith("fix:")
    assert "## Root Cause" in body
    assert "Nil slice access." in body
    assert "`args.go`" in body
    assert "Fixes #42" in body
    assert "checks pass" in body
