# Sample run — cobra issue #2257 ("Completions modify os.Args")

Reproduce this bundle:

```bash
python -m issue2pr run --issue 2257 --repo cobra \
  --base-sha f2878bab8c96afd6e36968af96343b35dbb82a82 --offline --mock
```

- `--base-sha` pins cobra to the commit *before* the real fix, so the generated diff is
  directly comparable to the accepted PR.
- `--mock` replays a recorded agent trajectory ([`fixtures/cobra-issue-2257.replay.json`](../../fixtures/cobra-issue-2257.replay.json))
  so the bundle is deterministic and needs no API key. The clone, edit, `go build/vet/test`,
  and `gofmt` are all **real** — `validation_passed: true` here means cobra's suite actually passed.

## How it compares to the accepted PR

The real fix is [spf13/cobra#2356](https://github.com/spf13/cobra/pull/2356) (commit `746ef07`,
"Fixes #2257"). Our `changes.diff` is **semantically identical** to it: both copy `trimmedArgs`
into a freshly allocated slice at the top of `getCompletions()` so a later `append(..., "--")`
can't mutate the caller's backing array (`os.Args`).

| | Real PR (#2356) | This run |
|---|---|---|
| File changed | `completions.go` | `completions.go` |
| Fix | `make` + `copy` of `trimmedArgs` | `make` + `copy` of `trimmedArgs` |
| Location | `getCompletions()` | `getCompletions()` |

> A live run (`--mock` removed, with an LLM key) produces the same class of change; it is omitted
> from the committed bundle only because free-tier API quotas interrupt a full multi-call run.
