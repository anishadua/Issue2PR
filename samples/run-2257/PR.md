# fix: completions modify os.Args

## Summary
Copied trimmedArgs into a fresh slice in getCompletions() so the later append(finalArgs, "--") can no longer mutate the caller's backing array (os.Args). Completion tests pass.

## Root Cause
`getCompletions()` in `completions.go` sets `trimmedArgs := args[:len(args)-1]`, which is a sub-slice that shares the caller's backing array (ultimately `os.Args[1:]` or the slice passed to `SetArgs`). Later the code calls `append(finalArgs, "--")` to add a sentinel; if the backing array has spare capacity, that append writes `"--"` into the shared array, corrupting the caller's data. It is most visible with `TraverseChildren: true`, where a `ValidArgsFunction` inspecting `os.Args` sees `"--"` in place of a real argument.

## Changes
- `completions.go`

## Testing
All checks pass (`go build`, `go vet`, `go test ./...`, `gofmt`).

Fixes #2257