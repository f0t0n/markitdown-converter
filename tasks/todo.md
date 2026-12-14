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

**Acceptance criteria:**
- [ ] All five new tests fail against today's `Makefile` and pass with the new one. The fifth fails today only on the guard's line, and also against the new scan line without the guard's `-` refusal. Output is recorded here (Success Criterion 1)
- [ ] Every mutation in Success Criterion 2 fails its named tests (each run, then restored)
- [ ] `git grep -n 'GIT_CONFIG_GLOBAL\|GIT_CONFIG_NOSYSTEM' -- Makefile | grep -v ':#'` prints exactly two lines (Success Criterion 4)
- [ ] Only the `secrets` guard and scan lines, and the comment above `secrets:`, change in the `Makefile`; only the `make secrets` section of `test_checks.py` changes (Success Criterion 6)
- [ ] `code-reviewer` and `security-auditor` report no Critical or Required finding before the owner commit (Success Criterion 7)

**Verification:**
- [ ] `make test`; `make check`
- [ ] Host check, before the owner commit:
  - The owner runs a `tmp/` script. It runs the `secrets` and `binaries` tests, plus `make secrets` and `make binaries` on a clean index, from the working tree.
  - Its output goes to `tmp/output.txt`, and it prints no environment variables, tokens or credentials. It only reads: it never stashes, resets or checks out.
- [ ] The owner commits `Makefile` alone with the handed-over command, `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …`. The agent waits until `git log -1 -- Makefile` shows it, then commits the rest through the hook.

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
- [ ] `SPEC.md`, `CONSTRAINTS.md` and `tasks/backlog.md` read as in New Behavior 4 (Success Criterion 5)
- [ ] `git grep -n 'B8' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing (Success Criterion 5)
- [ ] `SPEC-diff-config.md` `Status:` reads `implemented`

**Verification:**
- [ ] `make check`; the grep above
- [ ] `code-reviewer` and `security-auditor` report no Critical or Required finding (Success Criterion 7)
- [ ] `claims-checker` checks the `SPEC.md` and `CONSTRAINTS.md` changes against `Makefile` and `tests/test_checks.py`

**Dependencies:** 23

**Files likely touched:** `SPEC.md`, `SPEC-diff-config.md`, `tasks/backlog.md`

**Estimated scope:** S

### Checkpoint I: Complete
- [ ] `make check` passes through the hook in the VM within 30 s (Success Criterion 3)
- [ ] All Success Criteria 1–8 of SPEC-diff-config.md are met
- [ ] Review with the owner. The commit that records the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/diff-config/`
- [ ] After that commit, `git diff --stat 88d9cf9..HEAD -- . ':!logs'` lists only the files in Success Criterion 6
