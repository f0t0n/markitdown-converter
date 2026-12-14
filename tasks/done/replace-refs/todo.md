# Todo: the checks ignore git's replace refs (backlog B7)

Source spec: SPEC-replace-refs.md

Each task in a `/agent-skills:build` run follows the same steps:

1. Write a failing test first, then the code.
2. Run `code-reviewer` and `security-auditor` on the diff.
3. Make one commit.

There is no `CHANGELOG.md` line, because the spec ships no release. The spec, this todo, `tasks/plan.md` and backlog row B8 were committed first, as their own docs commit, after `code-reviewer` and `security-auditor`.

**(owner commit)** marks a task that changes a check's own file (`Makefile`). After review, the agent hands the owner the exact command to commit that file alone, then commits the rest.

## Phase 1: The check

### Task 21: One export, and the checks ignore replace refs (owner commit)

**Description:** Add `export GIT_NO_REPLACE_OBJECTS := 1` at the top of the `Makefile`, with a one-line reason (spec, New Behavior 1). Then:

- Drop `binaries`' own `export GIT_NO_REPLACE_OBJECTS=1;`. Its comment names the top-level export instead of "exported once" (2).
- Leave `secrets` as it is (3).
- Write the two tests in the `make secrets` section of `tests/test_checks.py` first, and show each one red against today's `Makefile` (4):
  - case A: the HEAD blob is replaced by the staged blob;
  - case C: the staged blob is replaced, then the working copy is edited.

  Each test asserts its precondition under `TempRepo.env`, then that `make secrets` exits non-zero with gitleaks' finding line and the token redacted.
- Add the replace-ref clause to the `CONSTRAINTS.md` "Secrets" row (5).

Measured while planning on 2026-12-14, against today's `Makefile`, using a draft of both tests that was then discarded:
- Case A's precondition holds: `git diff --cached --quiet` exits 0 under the replace ref, because git compares the contents, not only the object ids.
- Case C's precondition holds as well.
- Then `make secrets` exits 0 ("no leaks found").
- With a leak, gitleaks writes `leaks found: 1` to stderr, wrapped in colour codes.

Built 2026-12-14 (VM, git 2.53.0, gitleaks 8.30.1):
- Red against `5342251`'s `Makefile`: `pytest tests/test_checks.py -k secrets` → 2 failed, 5 passed. Both new tests passed their precondition and failed on `assert result.returncode != 0`; gitleaks printed `no leaks found`.
- Green with the export: `-k "secrets or binaries"` → 26 passed; `make check` → 323 passed, 8.5 s.
- Mutations (each run, then restored): dropping the top-level export → both new tests and `test_binaries_reads_the_staged_blob_not_a_replacement` fail; today's per-recipe export alone → both new tests fail, the `binaries` test passes; the line without `export` (set in make, not exported; `code-reviewer`'s suggestion) → all three fail.
- `git grep -n GIT_NO_REPLACE_OBJECTS -- Makefile | grep -v ':#'` → `Makefile:14:export GIT_NO_REPLACE_OBJECTS := 1`.
- Host check (`tmp/b7-host-check.sh`, 2026-12-14T14:18Z, GNU Make 3.81, git 2.54.0 (Apple Git-157), gitleaks 8.30.1): `-k "secrets or binaries"` → 26 passed, case A with `core.useReplaceRefs=true` included (Assumption 3 holds on the host's git); `make secrets` and `make binaries` on a clean index → exit 0; the grep → the one export line.

**Acceptance criteria:**
- [x] Both new tests fail against today's `Makefile` (output recorded here) and pass with the new one (Success Criterion 1)
- [x] Every mutation in Success Criterion 2 fails its named tests (each run, then restored):
  - dropping the top-level export fails both new tests and `test_binaries_reads_the_staged_blob_not_a_replacement`;
  - today's per-recipe export alone fails both new tests.
- [x] `git grep -n GIT_NO_REPLACE_OBJECTS -- Makefile | grep -v ':#'` prints one line, the top-level export (Success Criterion 4)
- [x] Only the top of the `Makefile` and `binaries`' first line and comment change, and only the `make secrets` section of `test_checks.py` (Success Criterion 6)
- [x] `code-reviewer` and `security-auditor` report no Critical or Required finding before the owner commit (Success Criterion 7)

**Verification:**
- [x] `make test`; `make check`
- [x] Host check, before the owner commit:
  - The owner runs a `tmp/` script that runs the `secrets` and `binaries` tests, plus `make secrets` and `make binaries` on a clean index, from the working tree (GNU Make 3.81, BSD userland).
  - Its output goes to `tmp/output.txt`, and it prints no environment variables, tokens or credentials.
- [x] The owner commits `Makefile` alone with the handed-over command, `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …` (the middle test stops it if anything else is staged, even behind a replace ref; `-f Makefile` keeps a planted `GNUmakefile` out; `binaries` refuses a NUL-bearing blob a clean filter could stage; `security-auditor`, Task 21). The agent waits until `git log -1 -- Makefile` shows it, then commits the rest through the hook.

Review: `code-reviewer` approved (two nits; the `binaries` comment reworded, its third mutation run). `security-auditor` returned one Required finding, the owner's command could be fooled by a replace ref on HEAD's tree or a planted `GNUmakefile`; fixed in that command (here and in the spec), re-checked and approved, and its Optional fix (`binaries` in the command) taken. Dropped, outside B7 and below the bar: a writer of `.git/config` can run code through any git command on the host. The owner committed the `Makefile` alone as `177513b`.

**Dependencies:** None

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`

**Estimated scope:** M

## Phase 2: The docs

### Task 22: Fold the spec into `SPEC.md` and close backlog B7

**Description:**
- `SPEC.md` Testing Strategy, the "Checks, `test_checks.py`" bullet: `make secrets` and `make binaries` are proved against a `refs/replace/` ref.
- `SPEC.md` Out of Scope gains the spec's three Out of Scope items with their triggers. The textconv item points to backlog B8. No backlog id goes in `SPEC.md`'s `Status:` line.
- `tasks/backlog.md`: row B7 is removed.
- `SPEC-replace-refs.md`'s `Status:` becomes `implemented`.

**Acceptance criteria:**
- [x] `SPEC.md` and `CONSTRAINTS.md` read as in New Behavior 5 (Success Criterion 5)
- [x] `git grep -n 'B7' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing, and row B8 is unchanged (Success Criterion 5)
- [x] `SPEC-replace-refs.md` `Status:` reads `implemented`

**Verification:**
- [x] `make check`; the grep above
- [x] `code-reviewer` and `security-auditor` report no Critical or Required finding (Success Criterion 7)
- [x] `claims-checker` checks the `SPEC.md` and `CONSTRAINTS.md` changes against `Makefile` and `tests/test_checks.py`

Review: `code-reviewer`, `security-auditor` approved; `claims-checker` 8 of 9 claims supported. All three flagged one sentence ("Each case first asserts…" also read as covering the `binaries` test); it now says "Each `make secrets` case". Dropped: `claims-checker`'s Optional "(not measured)" on grafts; git documents that grafts change only a commit's parents.

**Dependencies:** 21

**Files likely touched:** `SPEC.md`, `SPEC-replace-refs.md`, `tasks/backlog.md`

**Estimated scope:** S

### Checkpoint H: Complete
- [x] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 22's commit) (Success Criterion 3)
- [x] All Success Criteria 1–8 of SPEC-replace-refs.md are met
- [x] Review with the owner. The commit that records the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/replace-refs/`
- [x] After that commit, `git diff --stat aba94d8..HEAD -- . ':!logs'` lists only the files in Success Criterion 6

Evidence (2026-12-14): the hook ran `make check` in 7.8 s (`e8b6f78`) and 11.6 s (`53ec4f5`). `git diff --stat aba94d8..53ec4f5 -- . ':!logs'` lists `CONSTRAINTS.md`, `Makefile`, `SPEC-replace-refs.md`, `SPEC.md`, `tasks/backlog.md`, `tasks/plan.md`, `tasks/todo.md`, `tests/test_checks.py`; this commit moves the plan and todo to `tasks/done/replace-refs/`. The hook, `pyproject.toml`, `uv.lock` and `.gitattributes` are unchanged. No unrelated owner commit in the range. The owner approved Checkpoint H on 2026-12-14.
