from __future__ import annotations


def _fn(name, description, properties, required=()):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(required),
            },
        },
    }


TOOLS = [
    _fn("repo_map", "Show the file tree and top-level Go symbols. Call this first to orient.",
        {"path": {"type": "string", "description": "Optional subdirectory to map."}}),
    _fn("search_code", "Search repository contents with a regex (ripgrep).",
        {"query": {"type": "string"},
         "glob": {"type": "string", "description": "Optional file glob, e.g. '*.go'."},
         "path": {"type": "string", "description": "Optional file or directory to scope the search."}},
        required=["query"]),
    _fn("find_files", "Find files by glob pattern, e.g. '**/completions*.go'.",
        {"pattern": {"type": "string"}}, required=["pattern"]),
    _fn("read_file", "Read a file (optionally a line range).",
        {"path": {"type": "string"},
         "start": {"type": "integer"}, "end": {"type": "integer"}},
        required=["path"]),
    _fn("list_dir", "List a directory.",
        {"path": {"type": "string"}}),
    _fn("edit_file",
        "Replace an exact unique snippet `old` with `new` in a file. Preferred edit tool. "
        "`old` must appear exactly once; include enough surrounding context to be unique.",
        {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
        required=["path", "old", "new"]),
    _fn("write_file", "Overwrite a file with full content (use for new files).",
        {"path": {"type": "string"}, "content": {"type": "string"}},
        required=["path", "content"]),
    _fn("apply_patch",
        "Apply a patch: either a git unified diff, or the `*** Begin Patch / *** Update File:` "
        "envelope. For a single edit, prefer edit_file.",
        {"patch": {"type": "string"}}, required=["patch"]),
    _fn("run_build", "Run `go build ./...`.", {}),
    _fn("run_tests", "Run `go test`. Narrow with pkg and/or run_filter for speed.",
        {"pkg": {"type": "string"}, "run_filter": {"type": "string"}}),
    _fn("run_vet", "Run `go vet`.", {"pkg": {"type": "string"}}),
    _fn("gofmt_check", "Check formatting with `gofmt -l .`.", {}),
    _fn("finish", "Signal the current stage is complete. Provide a short summary.",
        {"summary": {"type": "string"}}, required=["summary"]),
]


def openai_tools() -> list[dict]:
    return TOOLS


def anthropic_tools() -> list[dict]:
    out = []
    for t in TOOLS:
        fn = t["function"]
        out.append({
            "name": fn["name"],
            "description": fn["description"],
            "input_schema": fn["parameters"],
        })
    return out
