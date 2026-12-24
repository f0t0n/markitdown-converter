# Implementation Plan: one test worker per CPU (backlog B11)

Source spec: SPEC-test-workers.md

Approved by the owner 2026-12-24. Two tasks, in order. Acceptance criteria are in `tasks/todo.md`.

- [x] Task 38: `make test` runs one worker per CPU, at most 15 s on a quiet VM and at least 25% faster on a busy one (owner commit)
- [x] Task 39: fold the spec into `SPEC.md` and close B11

### Checkpoint O: Complete
- [x] Success Criteria 1–4 are met, the owner approves (2026-12-24), and the plan and todo move to `tasks/done/test-workers/`

**Order:** the timings come before the owner commit, so if the spec's criterion 1 fails the change isn't committed. Task 39 waits for CI and the Mac, so B11 closes only once the change is proved there.

**Main risk:** tests that share state could fail only on more workers, on the Mac or in CI. Both run the full suite before Task 39. CI's runner may have only 4 CPUs, so the Mac is the stronger proof.
