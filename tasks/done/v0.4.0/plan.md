# Implementation Plan: an uninstaller you can find (v0.4.0, backlog B12)

Source spec: SPEC-v0.4.0.md

Approved by the owner 2026-12-24. Two tasks, one commit each, after `code-reviewer` and `security-auditor`. Acceptance criteria are in `tasks/todo.md`.

- [x] Task 36: `--help`, the installer and README show the uninstall path, and `--uninstall` answers with it, removing nothing
- [x] Task 37: fold the spec and release v0.4.0

### Checkpoint N: Complete
- [x] Success Criteria 1–4 are met, the owner approves (2026-12-24), and the plan and todo move to `tasks/done/v0.4.0/`

**Main risk:** `--uninstall` must never remove anything. A test runs it with an installation in place and checks that everything is still there.
