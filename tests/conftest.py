import subprocess

import pytest

from issue2pr.config import Budget
from issue2pr.tools.registry import ToolContext

SAMPLE_GO = """package greet

func Hello(name string) string {
	return "hi " + name
}

func Bye(name string) string {
	return "bye " + name
}
"""


@pytest.fixture
def tmp_repo(tmp_path):
    (tmp_path / "greet.go").write_text(SAMPLE_GO, encoding="utf-8")
    (tmp_path / "go.mod").write_text("module greet\n\ngo 1.21\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return ToolContext(repo_path=tmp_path, budget=Budget())
