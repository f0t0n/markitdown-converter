# Implementation Plan: the checks ignore git's replace refs (backlog B7)

Source spec: SPEC-replace-refs.md (approved by the owner 2026-12-14)

## Overview

Export `GIT_NO_REPLACE_OBJECTS := 1` once at the top of the `Makefile`, so that no target's git call follows a `refs/replace/` ref. In particular, `make secrets` scans the objects the commit will hold. `binaries` drops its own copy of the export. Two red tests come first: a `make secrets` test for case A (the HEAD blob replaced) and one for case C (the staged blob replaced, then the working copy edited). Then fold the spec into `SPEC.md`, including its Out of Scope items, and close B7. This changes how the repo is developed: there is no release and no `CHANGELOG.md` line.

The spec, this plan, `tasks/todo.md` and the new backlog row B8 land first, in their own docs commit on top of `aba94d8`. `aba94d8` is the base for Success Criterion 6.

## Architecture Decisions

All of these come from the spec. These are the ones that shape the order:

- **One top-level export** (spec, New Behavior 1–2). The hook runs `make` under `env -i`, so the `Makefile` is the only place the variable can come from. One line covers every recipe and every process a recipe starts.
- **Tests with preconditions** (spec, New Behavior 4). Before scanning, each test asserts that the replace ref really hides the token under plain git. A git or gitleaks that stopped following replace refs would then fail the test's setup, not leave the test green with or without the export.
- **The `Makefile` is the owner's** (CONSTRAINTS.md, Floor; the pattern in `SPEC-binary-fixtures.md`). Task 21 prepares the change and its failing tests in the working tree. After `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone. Then the agent commits the tests and the `CONSTRAINTS.md` row through the hook, which by then runs with the export.
- **The check before the docs.** Task 22's `SPEC.md` text says the checks ignore replace refs, so it lands only once that is true.

## Dependency graph

```mermaid
flowchart LR
    T21["21 · One export: the checks ignore replace refs (owner commit)"] --> T22["22 · Fold the spec into SPEC.md, close B7"] --> CH["Checkpoint H"]
```

## Task List

Details, acceptance criteria and verification are in `tasks/todo.md`.

### Phase 1: The check
- [x] Task 21: one export, and the checks ignore replace refs (owner commit)

### Phase 2: The docs
- [ ] Task 22: Fold the spec into `SPEC.md` and close backlog B7

### Checkpoint H: Complete
- [ ] All Success Criteria 1–8 of SPEC-replace-refs.md are met, the owner approves, and the plan and todo move to `tasks/done/replace-refs/`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| GNU Make 3.81 on the macOS host treats `export VAR := value` differently | High: the host's checks run without the export, or every host commit is blocked | 3.81 documents this form. A host run of `make secrets` and `make binaries` on a clean index (Task 21) confirms it, and the replace-ref tests are run on the host too |
| A test passes for the wrong reason (gitleaks fails on setup, not on the leak) | High: an export regression goes unseen | Each test asserts its precondition and gitleaks' finding line, not the exit code alone. Success Criterion 2's mutations are run |
| The export changes a target that relied on replace refs | Low: nobody uses replace refs here | `software-architect` checked every target in review. `make check` and the existing suite pass |
| Removing `binaries`' own export weakens it | Med: a binary passes behind a replace ref | `test_binaries_reads_the_staged_blob_not_a_replacement` stays and must pass. Mutation: dropping the top-level export fails it |

## Open Questions

None.
