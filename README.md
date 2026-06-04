# Issue2PR

An agentic AI contributor for open-source **Go** projects. Give it a GitHub issue from an
approved repo (default: [`spf13/cobra`](https://github.com/spf13/cobra)) and it inspects the
repository, locates the relevant code, writes a plan, applies a fix, validates it with the real
Go toolchain (`go build` / `go vet` / `go test` / `gofmt`), and produces a PR title and body.

It is a **hybrid** system: a deterministic outer pipeline wrapping an agentic inner tool-loop.
The LLM doesn't one-shot a patch — it drives a real checkout through tools (search, read, edit,
test) and self-corrects from the results.

```
fetch issue ─▶ prepare repo ─▶ [ANALYZE: locate + plan] ─▶ [APPLY FIX] ─▶ validate ─▶ PR summary ─▶ artifacts
                                  └─────────── agentic tool-loop (LLM) ───────────┘
```

## How it works

| Stage | What happens |
|-------|--------------|
| **Fetch issue** | Pull title/body/labels from the GitHub REST API (or a cached fixture with `--offline`). |
| **Prepare repo** | Clone/cache the repo, check out `--base-sha` (or the default branch), create a work branch. |
| **Analyze** | A read-only agent loop: gets a repo map, locates the files with `search_code` / `read_file`, and emits a structured `plan.md` (Root Cause / Files Affected / Implementation Plan / Validation Strategy). |
| **Apply fix** | A second agent loop edits with `edit_file` / `apply_patch` and runs targeted `go test` to self-correct. |
| **Validate** | Deterministic `go build ./...`, `go vet ./...`, `go test ./...`, and `gofmt` on changed files. |
| **PR summary** | A `PR.md` (title + body, `Fixes #N`) synthesised from the issue, plan, diff, and validation. |
| **Artifacts** | Everything written to `issue2pr/workspace/runs/<id>/` (see below). |

The agent's tools live in [`issue2pr/tools/`](issue2pr/tools/); the loop and pipeline in
[`issue2pr/agent/`](issue2pr/agent/); the pluggable LLM layer in [`issue2pr/llm/`](issue2pr/llm/).

## LLM backends (pluggable)

One OpenAI-compatible client drives any of these — pick via `LLM_PROVIDER`:

| Provider | Cost | Notes |
|----------|------|-------|
| **openrouter** (recommended) | **Free** | Aggregates many free models (default `openai/gpt-oss-120b:free`); the live sample was produced with it. |
| **groq** | **Free** | Llama 3.3 70B. Free tier ~12k tokens/min and ~100k/day (≈ one run/day). |
| **gemini** | **Free** | Gemini via Google's OpenAI-compatible endpoint. |
| openai | Paid | Set `OPENAI_API_KEY`; most reliable. |
| anthropic | Paid | Native Claude tool-use with prompt caching. |
| ollama | Free/local | Any local OpenAI-compatible endpoint via `LLM_BASE_URL`. |
| **mock** | Free, no key | Replays a recorded run for a $0, offline review. |

> On free tiers the client trims context and backs off on rate limits automatically, so live runs
> work but are slower than a paid key. Switch models with `LLM_MODEL` (e.g.
> `LLM_MODEL=z-ai/glm-4.5-air:free`).

## Setup

Requirements: **Python 3.10+**, the **Go toolchain** (`go`, `gofmt`), and **git**. (`ripgrep`
optional — speeds up code search; a pure-Python fallback is used otherwise.)

```bash
pip install -r requirements.txt
cp .env.example .env          # then set ONE key, e.g. OPENROUTER_API_KEY (free: https://openrouter.ai/keys)
```

`.env` is gitignored — your key is never committed.

## Run

```bash
# Live agent run (needs a key in .env). --base-sha pins the commit for comparison to a real PR.
python -m issue2pr run --issue 2257 --repo cobra --base-sha f2878bab8c96afd6e36968af96343b35dbb82a82

# Plan only, no edits:
python -m issue2pr run --issue 2257 --dry-run

# No key at all — replay the recorded sample run (real clone + real `go test`):
python -m issue2pr run --issue 2257 --base-sha f2878bab8c96afd6e36968af96343b35dbb82a82 --offline --mock
```

Pass `--issue` as a number or a full URL (`https://github.com/spf13/cobra/issues/2257`).

## Output

Each run writes `issue2pr/workspace/runs/<repo>-<issue>-<timestamp>/`:

| File | Contents |
|------|----------|
| `plan.md` | The agent's root-cause analysis and plan. |
| `changes.diff` | The unified diff it produced. |
| `validation.txt` | Raw `go build` / `vet` / `test` / `gofmt` output. |
| `PR.md` | Generated PR title + body. |
| `transcript.jsonl` | Every LLM turn and tool call, per stage. |
| `run_stats.json` | Duration, tool calls, files read/edited, tokens, provider/model, `validation_passed`. |

Two committed examples are in [`samples/`](samples/) so the system can be reviewed without running it:
- [`samples/run-2257-live/`](samples/run-2257-live/) — a **genuine live run** (OpenRouter
  `gpt-oss-120b:free`) that autonomously fixed the bug; tests pass. It found a valid fix at a
  different site than the accepted PR.
- [`samples/run-2257/`](samples/run-2257/) — a deterministic `--mock` reproduction whose diff
  matches the accepted PR location exactly.

## Tests

```bash
python -m pytest -q
```

Covers the tools (anchored edits, search, repo map, path-escape guard), the agent loop
(mock-driven edit→finish, read-only enforcement), and PR generation.

## Design notes / limitations

- **Why hybrid, not a single agent loop?** The deterministic shell (clone, validation, PR
  synthesis, artifacts) is reliable and reproducible; the LLM is used only where judgement is
  needed (locate / plan / edit). This keeps runs comparable and debuggable.
- **Why anchored `edit_file` over patches?** Free/open models reliably produce exact-snippet
  replacements but frequently emit malformed unified diffs. `apply_patch` is available as an
  optional tool for stronger models; the final result is always rendered as a diff regardless.
- **Repo-agnostic.** Targets are described by a generic `RepoSpec` in
  [`issue2pr/config.py`](issue2pr/config.py); cobra is the default, gin and validator are also
  registered. No issue-specific logic is hardcoded.
- **Scope.** Built for small, focused issues. It does not open real PRs (a local branch, diff,
  and summary are produced); pushing is intentionally out of scope.
