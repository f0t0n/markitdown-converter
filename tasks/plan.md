# Implementation Plan: `make secrets` ignores global and system git config (backlog B8)

Source spec: SPEC-diff-config.md (approved by the owner 2026-12-14)

## Overview

`make secrets` gets a guard, `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git diff --cached --numstat`. It refuses a git failure or a binary row. The gitleaks scan line then runs under the same two variables. After that, no textconv driver or color setting from global or system config can hide a staged secret. Five red tests come first. Then fold the spec into `SPEC.md` and close B8. This changes how the repo is developed: there is no release and no `CHANGELOG.md` line.

This plan and `tasks/todo.md` land first, in their own docs commit on top of `88d9cf9` (the spec commit). `88d9cf9` is the base for Success Criterion 6.

## Architecture Decisions

All of these come from the spec. These are the ones that shape the order:

- **Two lines, no top-level export** (spec, New Behavior 1–2). `release` needs the owner's global config, and no other check reads diff text.
- **The guard runs under the scan's config** (New Behavior 1). It catches a git failure, where gitleaks exits 0, and attribute files that disagree, where the scan sees "Binary files differ".
- **Tests with preconditions** (New Behavior 3). Each test first asserts that the setting really hides the token, or makes gitleaks pass, under today's command. The three tests that need a non-default environment build it from `temp_repo.env(...)` in `test_checks.py`, and `conftest.py` stays unchanged.
- **The `Makefile` is the owner's** (CONSTRAINTS.md, Floor). Task 23 prepares it with its failing tests. After `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone. Then the agent commits the tests and `CONSTRAINTS.md` through the hook.
- **The check before the docs.** Task 24's `SPEC.md` text lands only once the check is true.

## Dependency graph

```mermaid
flowchart LR
    T23["23 · Guard + isolated scan (owner commit)"] --> T24["24 · Fold the spec into SPEC.md, close B8"] --> CI["Checkpoint I"]
```

## Task List

Details, acceptance criteria and verification are in `tasks/todo.md`.

### Phase 1: The check
- [x] Task 23: the guard and the scan run without global or system config (owner commit)

### Phase 2: The docs
- [ ] Task 24: Fold the spec into `SPEC.md` and close backlog B8

### Checkpoint I: Complete
- [ ] All Success Criteria 1–8 of SPEC-diff-config.md are met, the owner approves, and the plan and todo move to `tasks/done/diff-config/`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| The host's git needs global config to read this clone (`safe.directory`) | High: every host commit is blocked | Assumption 5. The guard fails closed with its own line, and a host run of `make secrets` on a clean index before the owner commit confirms it |
| A test passes for the wrong reason | High: a regression goes unseen | Each test asserts its precondition and its finding or guard line, not the exit code alone. Success Criterion 2's five mutations are run |
| `XDG_CONFIG_HOME` or another host variable leaks into the attribute-files test | Med: a flaky or false-green test | The environment is built from `temp_repo.env(...)`, never from `os.environ`, and `XDG_CONFIG_HOME` is dropped explicitly |
| The guard slows the hook | Low | One `git diff --numstat`; `make check` stays under 30 s (Success Criterion 3) |

## Open Questions

None.
