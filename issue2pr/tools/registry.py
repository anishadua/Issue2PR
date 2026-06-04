from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..config import Budget, DEFAULT_BUDGET
from . import fileio, govalidate, repo, search


@dataclass
class ToolContext:
    repo_path: Path
    budget: Budget = field(default_factory=lambda: DEFAULT_BUDGET)
    read_only: bool = False  # locate/plan stages run without mutating the tree
    files_read: set = field(default_factory=set)
    files_edited: set = field(default_factory=set)
    tool_calls: int = 0


Handler = Callable[..., str]


class Registry:
    def __init__(self, ctx: ToolContext):
        self.ctx = ctx
        self._handlers: dict[str, Handler] = {
            "repo_map": repo.repo_map,
            "search_code": search.search_code,
            "find_files": search.find_files,
            "read_file": fileio.read_file,
            "list_dir": fileio.list_dir,
            "edit_file": fileio.edit_file,
            "write_file": fileio.write_file,
            "apply_patch": fileio.apply_patch,
            "run_build": govalidate.run_build,
            "run_tests": govalidate.run_tests,
            "run_vet": govalidate.run_vet,
            "gofmt_check": govalidate.gofmt_check,
        }

    def names(self) -> list[str]:
        return list(self._handlers)

    def dispatch(self, name: str, args: dict) -> str:
        self.ctx.tool_calls += 1
        handler = self._handlers.get(name)
        if handler is None:
            return f"ERROR: unknown tool '{name}'"
        mutating = name in ("edit_file", "write_file", "apply_patch")
        if mutating and self.ctx.read_only:
            return ("Editing is disabled in this analysis step. Do not edit yet — call finish "
                    "with your plan, and you will apply the change in the next step.")
        args = dict(args or {})
        # Drop stray argument names some models invent, so one bad kwarg doesn't
        # waste a whole tool call. Explicit aliases (e.g. line_start) are handled in the tools.
        valid = {p for p in inspect.signature(handler).parameters if p != "ctx"}
        dropped = [k for k in args if k not in valid]
        args = {k: v for k, v in args.items() if k in valid}
        try:
            result = handler(self.ctx, **args)
        except Exception as e:  # surface tool failures to the model rather than crashing
            return f"ERROR: tool '{name}' failed: {e}"
        if dropped:
            result += f"\n[note: ignored unknown args {dropped}]"
        return result
