## Root Cause
`getCompletions()` in `completions.go` sets `trimmedArgs := args[:len(args)-1]`, which is a sub-slice that shares the caller's backing array (ultimately `os.Args[1:]` or the slice passed to `SetArgs`). Later the code calls `append(finalArgs, "--")` to add a sentinel; if the backing array has spare capacity, that append writes `"--"` into the shared array, corrupting the caller's data. It is most visible with `TraverseChildren: true`, where a `ValidArgsFunction` inspecting `os.Args` sees `"--"` in place of a real argument.

## Files Affected
- `completions.go` — `getCompletions()`

## Implementation Plan
Copy `trimmedArgs` into a freshly allocated slice at the top of `getCompletions()` so any subsequent `append` operates on its own backing array and can never mutate the caller's `os.Args`.

## Validation Strategy
Run `go build ./...`, `go vet ./...`, and `go test ./...`; completion tests must still pass and the change must be gofmt-clean.