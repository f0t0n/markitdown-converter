# Todo: binary test fixtures (B2) and the `.gitattributes` gap

Source spec: SPEC-binary-fixtures.md

One task per `/agent-skills:build`: a failing test first, then the code, then `code-reviewer` + `security-auditor` on the diff, then one commit. No `CHANGELOG.md` line (the spec ships no release). The spec, this todo and `tasks/plan.md` were committed first, as their own docs commit, after `code-reviewer` and `security-auditor`. **(owner commit)**: the task changes a check file (`Makefile`); after review the agent hands the owner the exact command to commit that file alone, then commits the rest.

## Phase 1: The check

### Task 16: `make binaries` reads the staged bytes (owner commit)

**Description:** Add the NUL test to `make binaries` beside the `numstat` test (spec, New Behavior 1–5): files from `git diff --cached --raw -z --no-abbrev`, blobs read by new object id, deletions and gitlinks skipped, NUL-safe paths, fail closed, its own stderr message, POSIX sh for BSD and GNU. Tests 6–15 in `tests/test_checks.py` first, each red one shown failing against today's `Makefile`; the new tools join `TOOLS`. The `CONSTRAINTS.md` "Binary diffs" row reads as in New Behavior 16.

**Acceptance criteria:**
- [x] Tests 6–11 fail against today's `Makefile` (output recorded here), and 6–15 pass with the new one (Success Criterion 1)
  - Recorded 2026-12-13, today's `binaries` tests against `d829a76`'s `Makefile`: 12 failed, 7 passed. Failing: 6 and 7 (`…_that_gitattributes_shows_as_text[diff]`, `[text]`), 8 (`…_whose_path_holds_a_space`), 9 (`…_the_new_side_of_a_renamed_binary`), 10 (`…_a_nul_byte_past_the_first_8000_bytes`), 11 (`…_not_the_working_copy`); also 12 for `tr`, `wc`, `xargs`, and fix round 2's missing-blob, unreadable-blob and replace-ref tests. With `c442543`'s `Makefile`, all pass.
- [x] Every mutation in Success Criterion 2 fails its named test (run, then restored)
  - Run 2026-12-13 on `c442543`'s `Makefile`, hash restored after each: dropping the NUL test fails 6–11; dropping the `numstat` test fails 13; skipping renames (`-M --diff-filter=ACMT`) fails 9; reading the first 8,000 bytes fails 10; reading the working tree fails 11; letting a missing tool pass fails 12 (`tr`, `wc`, `xargs`). A failed read passing is killed by the missing-blob and unreadable-blob tests (fix round 2).
- [x] `make binaries` on a clean index passes in the VM and on the macOS host; only the `binaries` target and the `binaries` section plus `TOOLS` of `test_checks.py` change (Success Criteria 3, 6)
- [x] `code-reviewer` and `security-auditor` report no Critical or Required finding before the owner commit (Success Criterion 7)

**Verification:**
- [x] `make test`; `make check`
- [x] Host: the owner runs a `tmp/` script that runs the `binaries` tests and `make binaries` from the working tree (output in `tmp/output.txt`; it prints no environment variables, tokens or credentials), before the owner commit
  - Run at `ad69042`, after both commits rather than before: `tmp/task16-host-check.sh` on the macOS host (bash 3.2, BSD `tr`), the `binaries` and hook tests, `make binaries` and `make check` all exit 0. It confirmed the `LC_ALL=C` fix the VM could not.
- [x] The owner commits `Makefile` alone with the handed-over command, `git add Makefile && make secrets && git commit --no-verify -m …`; the agent waits until `git log -1 -- Makefile` shows it, then commits the rest through the hook

**Dependencies:** None

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`

**Estimated scope:** M

## Phase 2: The docs

### Task 17: Fold the spec into `SPEC.md` and close backlog B2

**Description:** `SPEC.md` Testing Strategy: the "Fixtures stay text" bullet becomes the three-tier rule, with the metadata rule, the `.gitattributes` line and the delete-or-rename line (New Behavior 17); the "Checks, `test_checks.py`" bullet adds the `.gitattributes` override in both directions (18). Out of Scope: the B2 line becomes the allowlist and binary-scanning items with their triggers (19). `tasks/backlog.md`: row B2 removed, no B6 row (20). This file's spec `Status:` becomes `implemented`.

**Acceptance criteria:**
- [x] `SPEC.md` reads as in New Behavior 17–19 (Success Criterion 4)
- [x] `git grep -n 'B2' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing; no B6 row; B5 unchanged (Success Criterion 5)
- [x] `SPEC-binary-fixtures.md` `Status:` reads `implemented`

**Verification:**
- [x] `make check`; the grep above; `code-reviewer` and `security-auditor` with no Critical or Required finding (Success Criterion 7)
- [x] `claims-checker` on the `SPEC.md` changes against `Makefile`, `tests/test_checks.py` and `tests/e2e/run.py`

**Dependencies:** 16

**Files likely touched:** `SPEC.md`, `SPEC-binary-fixtures.md`, `tasks/backlog.md`

**Estimated scope:** S

### Checkpoint E: Complete
- [x] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 17's commit) (Success Criterion 3)
  - `2f527b3`: 11.7 s.
- [x] All Success Criteria 1–8 of SPEC-binary-fixtures.md met
  - Checked 2026-12-14 at `d53e5a4`: `make check` passes (297 tests); the Success Criterion 5 grep finds nothing, no B6 row, B5 unchanged; `.githooks/pre-commit`, `pyproject.toml`, `uv.lock` and `.gitattributes` unchanged since `6f109dc`; in `Makefile` only `binaries` and its comment changed; in `tests/test_checks.py` only `TOOLS` (`tr`, `wc`), the `binaries` section and its `import random`. 1, 2 and 7 rest on the records under Tasks 16 and 17.
- [x] Review with the owner; the commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/binary-fixtures/`
  - Approved by the owner 2026-12-14, with Success Criterion 6 recorded per commit (below).
- [x] After that commit: `git diff --stat 6f109dc..HEAD` (the commit before this spec) lists only the files in Success Criterion 6
  - Recorded per commit, as the owner approved: the range also holds `b424534` (ai-library v0.14.0) and `d829a76` (review gate moved to `code-reviewer` and `security-auditor`), which are not this spec's and touch other files. This spec's own commits, `542cd1b`, `c442543`, `ad69042`, `2f527b3`, `d53e5a4` and the approval commit, touch only the files Success Criterion 6 lists (`git show --stat` on each).
