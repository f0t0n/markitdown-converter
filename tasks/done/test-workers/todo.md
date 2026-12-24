# Todo: one test worker per CPU (backlog B11)

Source spec: SPEC-test-workers.md

Each task: `code-reviewer` and `security-auditor` on the diff, then one commit. No new test (SPEC-test-workers.md, Testing): the full suite and the timings are the proof.

### Task 38: One worker per CPU

**Acceptance criteria:**
- [x] Before the change, `make check` is timed in the hook's form, three quiet runs and three with 8 busy loops
- [x] The `Makefile`'s `test` recipe runs `pytest -n auto`, and its help text and `CONSTRAINTS.md`'s Tests row say one worker per CPU; nothing else in either file changes
- [x] After it, three quiet runs each take ≤ 15 s; over three busy pairs (4 workers, then the change, back to back) the change takes at least 25% less time in total; all pass, and the timings are recorded here
- [x] The number of tests collected and `lib/`'s total coverage are the same before and after (from `coverage.xml`)
- [x] **(owner step)** The owner commits the two files alone, after `make secrets`, as CONSTRAINTS.md, Floor, says, and pushes; CI's `check` job is green, and `make check` passes on the Mac

**Verification:** the timed runs, one after another; a comparison of test count and coverage. If the spec's criterion 1 fails, stop and show the timings.

**Dependencies:** none

**Files:** `Makefile`, `CONSTRAINTS.md` (the owner's commit, staged by name); the relaxed target, this file's timings and ticks go in a separate agent commit before it, with the two files' edits stashed meanwhile (the hook refuses unstaged edits)

**Size:** M

**Measured 2026-12-24** (`make check` in the hook's form, one run at a time; 389 tests and 506 of 509 lines, 130 of 134 branches covered in every run):
- Quiet: 12.6, 13.3 and 14.5 s before; 11.8, 12.0 and 11.5 s after.
- Busy pairs, 4 workers then one per CPU: 87.0 and 56.3 s, 75.9 and 50.1 s, 50.4 and 29.8 s. In total 213.4 and 136.2 s: 36% less.
- Busy, before the change, unpaired: 45.0, 80.2 and 55.7 s. The first target, 30 s on a busy VM, was dropped by the owner after these and the first pair.

**Committed by the owner 2026-12-24** (`18d767a`, the two files alone), and pushed:
- Mac: the commit went through the hook, which runs `make check`. `coverage.xml`, written between the commit and the push, counts 515 lines against the VM's 509, so it came from the Mac.
- CI on `18d767a`: `check` and `e2e` green (run 51616563235).

### Task 39: Fold the spec and close B11

**Acceptance criteria:**
- [x] `SPEC.md`, Tech Stack, says `make test` runs one worker per CPU, and Out of Scope has the installer tests' setup with its trigger; the delta is `implemented`; backlog row B11 is gone
- [x] No text outside `tasks/` and the delta spec still says 4 workers

**Verification:** `git grep -nE -e '4 workers|-n 4' -- . ':!tasks' ':!SPEC-test-workers.md'` prints nothing; `make check` through the hook.

**Dependencies:** 38, its owner step included

**Files:** `SPEC.md`, `SPEC-test-workers.md`, `tasks/backlog.md`, `tasks/todo.md`

**Size:** XS

### Checkpoint O: Complete
- [x] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 39's commit): 9.0 s, 389 tests
- [x] Success Criteria 1–4 of SPEC-test-workers.md are met
- [x] Approved by the owner, 2026-12-24. The commit that records the approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/test-workers/`
