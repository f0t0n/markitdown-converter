# Todo: binary test fixtures (B2) and the `.gitattributes` gap

Source spec: SPEC-binary-fixtures.md

One task per `/agent-skills:build`: a failing test first, then the code, then `code-reviewer` + `security-auditor` on the diff, then one commit. No `CHANGELOG.md` line (the spec ships no release). The spec, this todo and `tasks/plan.md` were committed first, as their own docs commit, after `code-reviewer` and `security-auditor`. **(owner commit)**: the task changes a check file (`Makefile`); after review the agent hands the owner the exact command to commit that file alone, then commits the rest.

## Phase 1: The check

### Task 16: `make binaries` reads the staged bytes (owner commit)

**Description:** Add the NUL test to `make binaries` beside the `numstat` test (spec, New Behavior 1–5): files from `git diff --cached --raw -z --no-abbrev`, blobs read by new object id, deletions and gitlinks skipped, NUL-safe paths, fail closed, its own stderr message, POSIX sh for BSD and GNU. Tests 6–15 in `tests/test_checks.py` first, each red one shown failing against today's `Makefile`; the new tools join `TOOLS`. The `CONSTRAINTS.md` "Binary diffs" row reads as in New Behavior 16.

**Acceptance criteria:**
- [ ] Tests 6–11 fail against today's `Makefile` (output recorded here), and 6–15 pass with the new one (Success Criterion 1)
- [ ] Every mutation in Success Criterion 2 fails its named test (run, then restored)
- [ ] `make binaries` on a clean index passes in the VM and on the macOS host; only the `binaries` target and the `binaries` section plus `TOOLS` of `test_checks.py` change (Success Criteria 3, 6)
- [ ] `code-reviewer` and `security-auditor` report no Critical or Required finding before the owner commit (Success Criterion 7)

**Verification:**
- [ ] `make test`; `make check`
- [ ] Host: the owner runs a `tmp/` script that runs the `binaries` tests and `make binaries` from the working tree (output in `tmp/output.txt`; it prints no environment variables, tokens or credentials), before the owner commit
- [ ] The owner commits `Makefile` alone with the handed-over command, `git add Makefile && make secrets && git commit --no-verify -m …`; the agent waits until `git log -1 -- Makefile` shows it, then commits the rest through the hook

**Dependencies:** None

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`

**Estimated scope:** M

## Phase 2: The docs

### Task 17: Fold the spec into `SPEC.md` and close backlog B2

**Description:** `SPEC.md` Testing Strategy: the "Fixtures stay text" bullet becomes the three-tier rule, with the metadata rule, the `.gitattributes` line and the delete-or-rename line (New Behavior 17); the "Checks, `test_checks.py`" bullet adds the `.gitattributes` override in both directions (18). Out of Scope: the B2 line becomes the allowlist and binary-scanning items with their triggers (19). `tasks/backlog.md`: row B2 removed, no B6 row (20). This file's spec `Status:` becomes `implemented`.

**Acceptance criteria:**
- [ ] `SPEC.md` reads as in New Behavior 17–19 (Success Criterion 4)
- [ ] `git grep -n 'B2' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing; no B6 row; B5 unchanged (Success Criterion 5)
- [ ] `SPEC-binary-fixtures.md` `Status:` reads `implemented`

**Verification:**
- [ ] `make check`; the grep above; `code-reviewer` and `security-auditor` with no Critical or Required finding (Success Criterion 7)
- [ ] `claims-checker` on the `SPEC.md` changes against `Makefile`, `tests/test_checks.py` and `tests/e2e/run.py`

**Dependencies:** 16

**Files likely touched:** `SPEC.md`, `SPEC-binary-fixtures.md`, `tasks/backlog.md`

**Estimated scope:** S

### Checkpoint E: Complete
- [ ] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 17's commit) (Success Criterion 3)
- [ ] All Success Criteria 1–8 of SPEC-binary-fixtures.md met
- [ ] Review with the owner; the commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/binary-fixtures/`
- [ ] After that commit: `git diff --stat 6f109dc..HEAD` (the commit before this spec) lists only the files in Success Criterion 6
