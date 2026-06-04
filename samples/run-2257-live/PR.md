# fix: completions modify os.Args

## Summary
Implemented fix to prevent unintended modification of `os.Args` during completions:

- Added creation of a copy of `finalArgs` before appending `"--"` for flag parsing.
- Ensured temporary slice usage avoids side effects on original arguments.

All tests now pass successfully.

## Changes
- `completions.go`

## Testing
All checks pass (`go build`, `go vet`, `go test ./...`, `gofmt`).

Fixes #2257