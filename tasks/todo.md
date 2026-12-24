# Todo: one test worker per CPU (backlog B11)

Source spec: SPEC-test-workers.md

Each task: `code-reviewer` and `security-auditor` on the diff, then one commit. No new test (SPEC-test-workers.md, Testing): the full suite and the timings are the proof.

### Task 38: One worker per CPU

**Acceptance criteria:**
- [ ] Before the change, `make check` is timed in the hook's form, three quiet runs and three with 8 busy loops, and recorded here
- [ ] The `Makefile`'s `test` recipe runs `pytest -n auto`, and its help text and `CONSTRAINTS.md`'s Tests row say one worker per CPU; nothing else in either file changes
- [ ] After it, the same six runs: three quiet runs each ≤ 15 s, three busy runs each ≤ 30 s, all passing
- [ ] The number of tests collected and `lib/`'s total coverage are the same before and after (from `coverage.xml`)
- [ ] **(owner step)** The owner commits the two files alone, after `make secrets`, as CONSTRAINTS.md, Floor, says, and pushes; CI's `check` job is green, and `make check` passes on the Mac

**Verification:** the timed runs, one after another; a comparison of test count and coverage. If a run is over its limit, stop and show the timings.

**Dependencies:** none

**Files:** `Makefile`, `CONSTRAINTS.md` (the owner's commit, staged by name); this file's timings and ticks go in Task 39's commit

**Size:** M

### Task 39: Fold the spec and close B11

**Acceptance criteria:**
- [ ] `SPEC.md`, Tech Stack, says `make test` runs one worker per CPU, and Out of Scope has the installer tests' setup with its trigger; the delta is `implemented`; backlog row B11 is gone
- [ ] No text outside `tasks/` and the delta spec still says 4 workers

**Verification:** `git grep -nE -e '4 workers|-n 4' -- . ':!tasks' ':!SPEC-test-workers.md'` prints nothing; `make check` through the hook.

**Dependencies:** 38, its owner step included

**Files:** `SPEC.md`, `SPEC-test-workers.md`, `tasks/backlog.md`, `tasks/todo.md`

**Size:** XS

### Checkpoint O: Complete
- [ ] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 39's commit)
- [ ] Success Criteria 1–4 of SPEC-test-workers.md are met
- [ ] Approved by the owner. The commit that records the approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/test-workers/`
