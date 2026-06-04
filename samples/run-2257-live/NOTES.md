# Live run — cobra issue #2257 (genuine autonomous agent)

This is a **real live run** — the agent drove the whole loop itself (no replay), using a free model:

- **Provider/model:** OpenRouter, `openai/gpt-oss-120b:free`
- **Command:**
  ```bash
  python -m issue2pr run --issue 2257 --repo cobra \
    --base-sha f2878bab8c96afd6e36968af96343b35dbb82a82
  ```
  (with `LLM_PROVIDER=openrouter` and `OPENROUTER_API_KEY` set in `.env`)
- **Result:** `validation_passed: true` — real `go build` / `go vet` / `go test ./...` / `gofmt` all pass
  (see `validation.txt`, `run_stats.json`).

## What the agent did

It located the completion code, then fixed the `os.Args` mutation at the **append site** in
`getCompletions()` — copying `finalArgs` into a temporary slice before appending the `"--"`
sentinel:

```go
tmpArgs := make([]string, len(finalArgs), len(finalArgs)+1)
copy(tmpArgs, finalArgs)
tmpArgs = append(tmpArgs, "--")
_ = finalCmd.ParseFlags(tmpArgs)
```

## How it compares to the accepted PR

The accepted PR ([#2356](https://github.com/spf13/cobra/pull/2356)) fixes the *same bug* a level
up — it copies `trimmedArgs` near the top of `getCompletions()`. The agent's fix targets the exact
line where the offending `append(finalArgs, "--")` happens. **Both eliminate the shared-backing-array
mutation of `os.Args`**, and both keep the full test suite green — the agent found an independent,
valid solution rather than reproducing the PR verbatim.

See [`../run-2257/`](../run-2257/) for the deterministic `--mock` reproduction, whose diff matches
the accepted PR's location exactly.
