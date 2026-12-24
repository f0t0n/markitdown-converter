# Implementation Plan: a short install command (v0.3.0)

Source spec: SPEC-v0.3.0.md

Approved by the owner 2026-12-24. Three tasks, one commit each, after `code-reviewer` and `security-auditor`. Nothing in the tool, the installer or the `Makefile` changes. Details and acceptance criteria are in `tasks/todo.md`.

## Tasks

- [x] Task 33: `install.sh` and its tests, and its place among the protected paths. README is unchanged, so it is safe to push alone
- [x] Task 34: README shows the short command; the `gh` line, its tests and its parts of the fakes go
- [x] Task 35: fold the spec, prove the command for real, release v0.3.0

### Checkpoint M: Complete
- [x] Success Criteria 1–7 are met, the owner approves (2026-12-24), and the plan and todo move to `tasks/done/v0.3.0/`

## Risks

- The new command works only once `install.sh` is on GitHub: Tasks 33 and 34 are pushed together, or in that order.
- `install.sh` from `main` installs v0.2.0 until v0.3.0 is out. The real test before the release covers exactly that pairing.
- The new tests start many small processes. Together they stay under about 2 seconds of test time per worker, because the hook is already near its limit (B11).
