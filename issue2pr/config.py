from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass


@dataclass(frozen=True)
class RepoSpec:
    key: str
    clone_url: str
    default_branch: str
    test_commands: dict = field(default_factory=dict)
    optional_demo_base_sha: str | None = None
    notes: str = ""


REPOS: dict[str, RepoSpec] = {
    "cobra": RepoSpec(
        key="cobra",
        clone_url="https://github.com/spf13/cobra.git",
        default_branch="main",
        test_commands={
            "build": ["go", "build", "./..."],
            "test_all": ["go", "test", "./..."],
            "vet": ["go", "vet", "./..."],
            "fmt_check": ["gofmt", "-l", "."],
        },
        notes="spf13/cobra",
    ),
    "gin": RepoSpec(
        key="gin",
        clone_url="https://github.com/gin-gonic/gin.git",
        default_branch="master",
        test_commands={
            "build": ["go", "build", "./..."],
            "test_all": ["go", "test", "./..."],
            "vet": ["go", "vet", "./..."],
            "fmt_check": ["gofmt", "-l", "."],
        },
    ),
    "validator": RepoSpec(
        key="validator",
        clone_url="https://github.com/go-playground/validator.git",
        default_branch="master",
        test_commands={
            "build": ["go", "build", "./..."],
            "test_all": ["go", "test", "./..."],
            "vet": ["go", "vet", "./..."],
            "fmt_check": ["gofmt", "-l", "."],
        },
    ),
}

DEFAULT_REPO = "cobra"


def get_repo(key: str) -> RepoSpec:
    if key not in REPOS:
        raise KeyError(f"Unknown repo '{key}'. Known: {', '.join(sorted(REPOS))}")
    return REPOS[key]


PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent
WORKSPACE = Path(os.environ.get("ISSUE2PR_WORKSPACE", PACKAGE_ROOT / "workspace"))
CLONES_DIR = WORKSPACE / "clones"
RUNS_DIR = WORKSPACE / "runs"
FIXTURES_DIR = PROJECT_ROOT / "fixtures"


def ensure_dirs() -> None:
    for d in (WORKSPACE, CLONES_DIR, RUNS_DIR):
        d.mkdir(parents=True, exist_ok=True)


@dataclass
class Budget:
    max_iterations: int = 12
    max_files_edited: int = 8
    max_tokens: int = 400_000
    tool_timeout_sec: int = 300


DEFAULT_BUDGET = Budget()
