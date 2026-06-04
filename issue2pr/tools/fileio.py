from __future__ import annotations

import tempfile
from pathlib import Path

from .shell import run


def _resolve(ctx, path: str) -> Path:
    p = (ctx.repo_path / path).resolve()
    if not str(p).startswith(str(ctx.repo_path.resolve())):
        raise ValueError(f"path escapes repo: {path}")
    return p


MAX_READ_LINES = 200


def read_file(ctx, path: str, start: int | None = None, end: int | None = None,
              line_start: int | None = None, line_end: int | None = None) -> str:
    start = start if start is not None else line_start
    end = end if end is not None else line_end
    p = _resolve(ctx, path)
    if not p.is_file():
        return f"ERROR: not a file: {path}"
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    s = max((start or 1) - 1, 0)
    e = end if end is not None else len(lines)
    note = ""
    if e - s > MAX_READ_LINES:
        e = s + MAX_READ_LINES
        note = (f"\n... [showing {MAX_READ_LINES} lines; file has {len(lines)}. "
                f"Pass start/end to read another range.]")
    ctx.files_read.add(path)
    body = "\n".join(f"{i + 1}\t{ln}" for i, ln in enumerate(lines[s:e], start=s))
    header = f"{path} (lines {s + 1}-{min(e, len(lines))} of {len(lines)})\n"
    return header + body + note


def list_dir(ctx, path: str = ".") -> str:
    p = _resolve(ctx, path)
    if not p.is_dir():
        return f"ERROR: not a directory: {path}"
    entries = []
    for child in sorted(p.iterdir()):
        if child.name == ".git":
            continue
        entries.append(child.name + ("/" if child.is_dir() else ""))
    return "\n".join(entries) or "(empty)"


def _indent(s: str) -> str:
    return s[: len(s) - len(s.lstrip())]


def _whitespace_tolerant(text: str, old: str, new: str):
    """Fall back when an exact match fails because the model up/under-indented the snippet
    (a common artifact of line-number prefixes). Match on stripped lines, then re-indent
    `new` to the file's actual indentation."""
    file_lines = text.split("\n")
    old_lines = old.split("\n")
    n = len(old_lines)
    target = [l.strip() for l in old_lines]
    hits = [i for i in range(len(file_lines) - n + 1)
            if [l.strip() for l in file_lines[i:i + n]] == target]
    if len(hits) != 1:
        return None
    i = hits[0]
    base = _indent(file_lines[i])
    new_lines = new.split("\n")
    new_base = _indent(new_lines[0]) if new_lines else ""
    rebased = []
    for nl in new_lines:
        ind = _indent(nl)
        rel = ind[len(new_base):] if ind.startswith(new_base) else ind
        rebased.append((base + rel + nl.lstrip()) if nl.strip() else "")
    file_lines[i:i + n] = rebased
    return "\n".join(file_lines)


def edit_file(ctx, path: str, old: str, new: str) -> str:
    p = _resolve(ctx, path)
    if not p.is_file():
        return f"ERROR: not a file: {path}"
    if path not in ctx.files_edited and len(ctx.files_edited) >= ctx.budget.max_files_edited:
        return f"ERROR: edit budget reached ({ctx.budget.max_files_edited} files)."
    text = p.read_text(encoding="utf-8", errors="ignore")
    count = text.count(old)
    if count == 1:
        updated = text.replace(old, new)
    elif count > 1:
        return (f"ERROR: `old` text matches {count} times in {path}; make it unique "
                "(include more surrounding context).")
    else:
        updated = _whitespace_tolerant(text, old, new)
        if updated is None:
            return f"ERROR: `old` text not found in {path}. Read the file and copy an exact snippet."
    p.write_text(updated, encoding="utf-8", newline="")
    ctx.files_edited.add(path)
    return f"OK: edited {path}"


def write_file(ctx, path: str, content: str) -> str:
    p = _resolve(ctx, path)
    if path not in ctx.files_edited and len(ctx.files_edited) >= ctx.budget.max_files_edited:
        return f"ERROR: edit budget reached ({ctx.budget.max_files_edited} files)."
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8", newline="")
    ctx.files_edited.add(path)
    return f"OK: wrote {path} ({len(content)} bytes)"


def apply_patch(ctx, patch: str) -> str:
    # Many models (esp. OpenAI/Codex family) emit the "*** Begin Patch" envelope
    # rather than a git unified diff; support both.
    if "*** Begin Patch" in patch or "*** Update File:" in patch or "*** Add File:" in patch:
        return _apply_envelope(ctx, patch)
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False, encoding="utf-8", newline="") as f:
        f.write(patch if patch.endswith("\n") else patch + "\n")
        patch_path = f.name
    res = run(["git", "apply", "--whitespace=nowarn", patch_path], cwd=ctx.repo_path)
    if not res.ok:
        return f"ERROR: git apply failed:\n{res.combined()}"
    return "OK: patch applied"


def _apply_envelope(ctx, patch: str) -> str:
    files: dict[str, list[str]] = {}
    adds: dict[str, list[str]] = {}
    cur = None
    bucket = None
    for line in patch.splitlines():
        if line.startswith("*** Update File:"):
            cur = line.split(":", 1)[1].strip()
            files.setdefault(cur, [])
            bucket = files[cur]
        elif line.startswith("*** Add File:"):
            cur = line.split(":", 1)[1].strip()
            adds.setdefault(cur, [])
            bucket = adds[cur]
        elif line.startswith("*** ") or line.startswith("@@"):
            continue
        elif bucket is not None:
            bucket.append(line)

    applied = []
    for path, content in adds.items():
        write_file(ctx, path, "\n".join(l[1:] if l[:1] == "+" else l for l in content))
        applied.append(path)
    for path, hunk in files.items():
        old = "\n".join(l[1:] for l in hunk if l[:1] in (" ", "-")).strip("\n")
        new = "\n".join(l[1:] for l in hunk if l[:1] in (" ", "+")).strip("\n")
        if not old:
            return f"ERROR: empty patch hunk for {path}"
        res = edit_file(ctx, path, old, new)
        if res.startswith("ERROR"):
            return f"ERROR applying hunk to {path}: {res}"
        applied.append(path)
    return f"OK: patch applied to {', '.join(applied)}" if applied else "ERROR: no file blocks in patch"
