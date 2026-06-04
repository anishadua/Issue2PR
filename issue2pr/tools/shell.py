from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ShellResult:
    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def combined(self, limit: int = 8000) -> str:
        out = (self.stdout or "") + (("\n" + self.stderr) if self.stderr else "")
        out = out.strip()
        if len(out) > limit:
            out = out[:limit] + f"\n... [truncated, {len(out) - limit} more chars]"
        return out


def run(cmd: list[str], cwd: Path | str, timeout: int = 300) -> ShellResult:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return ShellResult(cmd, proc.returncode, proc.stdout, proc.stderr)
    except subprocess.TimeoutExpired as e:
        return ShellResult(
            cmd, -1, e.stdout or "", (e.stderr or "") + f"\n[timed out after {timeout}s]",
            timed_out=True,
        )
    except FileNotFoundError as e:
        return ShellResult(cmd, 127, "", str(e))
