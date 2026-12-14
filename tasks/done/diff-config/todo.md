# Todo: `make secrets` ignores global and system git config (backlog B8)

Source spec: SPEC-diff-config.md

Each task in a `/agent-skills:build` run follows the same steps:

1. Write a failing test first, then the code.
2. Run `code-reviewer` and `security-auditor` on the diff.
3. Make one commit.

There is no `CHANGELOG.md` line, because the spec ships no release. This todo and `tasks/plan.md` are committed first, as their own docs commit, after `code-reviewer` and `security-auditor`.

**(owner commit)** marks a task that changes a check's own file (`Makefile`). After review, the agent hands the owner the exact command to commit that file alone, then commits the rest.

## Phase 1: The check

### Task 23: The guard and the scan run without global or system config (owner commit)

**Description:**
- In `secrets`, after the refusals (unchanged), add the guard: `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git diff --cached --numstat`. It has two refusals (spec, New Behavior 1):
  - on a git failure, it prints `secrets: git cannot read the staged changes without global config, so gitleaks would scan nothing`;
  - when a row starts with `-`, it prints those paths and `secrets: without global config git shows these as binary, so gitleaks can't read them`.
- Prefix the scan line with `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1`.
- Put the reason in the comment block above `secrets:`.
- Write the five tests in the `make secrets` section of `tests/test_checks.py` first, and show each one red against today's `Makefile` (New Behavior 3): global textconv, global color, system config, unreadable index, and attribute files disagree.
- Add the clause to the `CONSTRAINTS.md` "Secrets" row, and match its "Checked by" command (New Behavior 4).

Built 2026-12-14 (VM, git 2.53.0, gitleaks 8.30.1, GNU Make 4.4.1):
- Red against `3faa72c`'s `Makefile`: `pytest tests/test_checks.py -k secrets` → 5 failed, 7 passed.
  - The textconv, color and system-config tests passed their preconditions and failed on `assert result.returncode != 0` (`make secrets` exited 0).
  - The unreadable-index test passed its precondition (gitleaks exits 0 on the garbage index), and `make secrets` exited 0.
  - The attribute-files test passed its preconditions (`1 0 config.txt` with global config, the scan blind without it, `make binaries` passing). `make secrets` failed, finding the token, and the test failed only on the guard's line.
- Green: `-k "secrets or binaries"` → 31 passed; `make check` → 328 passed, 10.8 s.
- Mutations (each run, then restored):
  - dropping `GIT_CONFIG_GLOBAL=/dev/null` from the scan line → the textconv and color tests fail;
  - dropping `GIT_CONFIG_NOSYSTEM=1` from it → the system-config test fails;
  - dropping the guard → the unreadable-index and attribute-files tests fail;
  - dropping the guard's `-` refusal, or the two variables from the guard alone → the attribute-files test fails (the second also covers Success Criterion 1's run against the new scan line without the refusal);
  - `code-reviewer`'s extras: either refusal's `exit 1` → `exit 0` fails its own test.
- `git grep -n 'GIT_CONFIG_GLOBAL\|GIT_CONFIG_NOSYSTEM' -- Makefile | grep -v ':#'` → two lines, `Makefile:156` (the guard) and `Makefile:162` (the scan).
- Host check (`tmp/b8-host-check.sh`, 2026-12-14T16:14Z, GNU Make 3.81, git 2.54.0 (Apple Git-157), gitleaks 8.30.1):
  - `git diff --cached --numstat` without global or system config → exit 0, so Assumption 5 holds on the host;
  - the grep → the same two lines;
  - `-k "secrets or binaries"` → 31 passed;
  - `make secrets` and `make binaries` on a clean index → exit 0.

Review: `code-reviewer` and `security-auditor` approved with no Critical or Required finding. Three notes were dropped as below the bar:
- the guard ignores awk's exit status (`binaries` runs first and fails closed on a missing awk);
- the existing `.gitleaks*` refusal passes when `git ls-files` fails (a global config that breaks git also blocks the commit);
- a host `XDG_CONFIG_HOME` reaches tests 1–4 when pytest is run outside the hook, which drops it.

**Acceptance criteria:**
- [x] All five new tests fail against today's `Makefile` and pass with the new one. The fifth fails today only on the guard's line, and also against the new scan line without the guard's `-` refusal. Output is recorded here (Success Criterion 1)
- [x] Every mutation in Success Criterion 2 fails its named tests (each run, then restored)
- [x] `git grep -n 'GIT_CONFIG_GLOBAL\|GIT_CONFIG_NOSYSTEM' -- Makefile | grep -v ':#'` prints exactly two lines (Success Criterion 4)
- [x] Only the `secrets` guard and scan lines, and the comment above `secrets:`, change in the `Makefile`; only the `make secrets` section of `test_checks.py` changes (Success Criterion 6)
- [x] `code-reviewer` and `security-auditor` report no Critical or Required finding before the owner commit (Success Criterion 7)

**Verification:**
- [x] `make test`; `make check`
- [x] Host check, before the owner commit:
  - The owner runs a `tmp/` script. It runs the `secrets` and `binaries` tests, plus `make secrets` and `make binaries` on a clean index, from the working tree.
  - Its output goes to `tmp/output.txt`, and it prints no environment variables, tokens or credentials. It only reads: it never stashes, resets or checks out.
- [x] The owner commits `Makefile` alone with the handed-over command, `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …`. The agent waits until `git log -1 -- Makefile` shows it, then commits the rest through the hook.

**Dependencies:** None

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`

**Estimated scope:** M

## Phase 2: The docs

### Task 24: Fold the spec into `SPEC.md` and close backlog B8

**Description:**
- `SPEC.md`, Testing Strategy, the "Checks, `test_checks.py`" bullet: `make secrets` is proved against a textconv driver and `color.ui=always` in global and system config, an unreadable index, and attribute files that disagree.
- `SPEC.md`, Out of Scope: loses the B8 line, gains this spec's three Out of Scope items with their triggers, and records that `SPEC-binary-fixtures.md`'s textconv residual is closed for global and system config.
- `tasks/backlog.md`: row B8 is removed.
- `SPEC-diff-config.md`'s `Status:` becomes `implemented`.

**Acceptance criteria:**
- [x] `SPEC.md`, `CONSTRAINTS.md` and `tasks/backlog.md` read as in New Behavior 4 (Success Criterion 5)
- [x] `git grep -n 'B8' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing (Success Criterion 5)
- [x] `SPEC-diff-config.md` `Status:` reads `implemented`

**Verification:**
- [x] `make check`; the grep above
- [x] `code-reviewer` and `security-auditor` report no Critical or Required finding (Success Criterion 7)
- [x] `claims-checker` checks the `SPEC.md` and `CONSTRAINTS.md` changes against `Makefile` and `tests/test_checks.py`

Review: `code-reviewer` and `security-auditor` approved; `claims-checker` found 2 problems in 24 claims. Fixes taken:
- the Testing Strategy sentence on preconditions no longer says "today's command", and names what each case asserts (`code-reviewer`, `claims-checker`);
- the accepted residual names `include.path`, `includeIf` and `config.worktree` as the spec does, and says "`make secrets`' guard and scan" (its `.gitleaks*` refusal's `git ls-files` still reads global config) (`security-auditor`).

Dropped: `claims-checker`'s "`Status: implemented` before the move to `tasks/done/diff-config/`". As with B7, the move is Checkpoint I's approval commit, and Success Criterion 8 is checked there.

**Dependencies:** 23

**Files likely touched:** `SPEC.md`, `SPEC-diff-config.md`, `tasks/backlog.md`

**Estimated scope:** S

### Checkpoint I: Complete
- [x] `make check` passes through the hook in the VM within 30 s (Success Criterion 3)
- [x] All Success Criteria 1–8 of SPEC-diff-config.md are met
- [x] Review with the owner. The commit that records the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/diff-config/`
- [x] After that commit, `git diff --stat 88d9cf9..HEAD -- . ':!logs'` lists only the files in Success Criterion 6

Evidence (2026-12-14):
- The hook ran `make check` in 7.9 s (`3faa72c`), 14.9 s (`5be7683`) and 8.2 s (`8c64871`).
- `git diff --stat 88d9cf9..8c64871 -- . ':!logs'` lists `CONSTRAINTS.md`, `Makefile`, `SPEC-diff-config.md`, `SPEC.md`, `tasks/backlog.md`, `tasks/plan.md`, `tasks/todo.md` and `tests/test_checks.py`. This commit moves the plan and todo to `tasks/done/diff-config/`.
- The hook, `pyproject.toml`, `uv.lock`, `.gitattributes` and `tests/conftest.py` are unchanged, and the range holds no unrelated owner commit.
- The owner's `Makefile` commit is `644ac28`.
- The owner approved Checkpoint I on 2026-12-14.
