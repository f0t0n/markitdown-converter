# Implementation Plan: binary test fixtures (B2) and the `.gitattributes` gap in `make binaries`

Source spec: SPEC-binary-fixtures.md (approved by the owner 2026-12-13)

## Overview

Make `make binaries` refuse a staged file whose blob holds a NUL byte, alongside today's `numstat` test, so a `.gitattributes` line can no longer get a binary past the gate. Prove both halves in `tests/test_checks.py`. Then fold the spec into `SPEC.md`: the three-tier fixture rule (text, generated, owner-committed), the deferred allowlist and binary-scanning items, and backlog B2 closed. A change to how this repo is developed: no release, no `CHANGELOG.md` line. The spec, this plan and `tasks/todo.md` land first as their own docs commit on top of `6f109dc`, the base for Success Criterion 6.

## Architecture Decisions

All are the spec's; the ones that shape the order:

- **Two tests, either refuses** (spec, New Behavior 1). The `numstat` test stays: it is what catches a text file hidden from gitleaks by `-diff`. The NUL test reads blobs by object id from `git diff --cached --raw -z --no-abbrev`, so no attributes source changes its answer.
- **Fail closed** (spec, New Behavior 3): POSIX sh has no `pipefail`, so the recipe checks each step's status itself; a missing tool or unreadable blob is a failure, never a pass.
- **The `Makefile` is the owner's** (CONSTRAINTS.md, Floor; the v0.1.0 pattern). Task 16 prepares the change and its failing tests in the working tree; after `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone with the command the agent hands over; then the agent commits the tests and the `CONSTRAINTS.md` row through the hook, which then runs the new check on that commit.
- **The check before the docs.** Task 17's `SPEC.md` text says the gate reads the staged bytes; it lands only once that is true.
- **BSD and GNU both.** The VM runs GNU tools, the macOS host BSD ones. The host runs the `binaries` tests from the working tree before the owner commit, so a GNU-only flag fails before it is committed.

## Dependency graph

```mermaid
flowchart LR
    T16["16 · make binaries reads the staged bytes (owner commit)"] --> T17["17 · Fold the spec into SPEC.md, close B2"] --> CE["Checkpoint E"]
```

## Task List

Details, acceptance criteria and verification are in `tasks/todo.md`.

### Phase 1: The check
- [x] Task 16: `make binaries` reads the staged bytes (owner commit)

### Phase 2: The docs
- [x] Task 17: Fold the spec into `SPEC.md` and close backlog B2

### Checkpoint E: Complete
- [ ] All Success Criteria 1–8 of SPEC-binary-fixtures.md met; owner approves; plan and todo move to `tasks/done/binary-fixtures/`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| The recipe uses a GNU-only flag (`xargs -0` behaviour, `od`/`tr` options) and fails on the macOS host after the owner commit | High: every host commit blocked | Host run of the `binaries` tests from the working tree before the owner commit (Task 16) |
| The scan fails open on a pipeline step, and the tests don't notice | High: the gate silently passes everything | Test 12 removes each new tool in turn; Success Criterion 2 mutation "a failed read passes" |
| Raw-diff parsing mishandles a NUL-separated record (renames carry two paths) | Med: a path skipped or misread | Tests 8, 9 and 14 (space in a path, rename refused, rename control); review reads the parsing against `git diff --raw` docs |
| The scan pushes the hook past 30 s | Low: one `cat-file` per staged file | `time git commit` at Checkpoint E (CONSTRAINTS.md, Hook duration) |
| A later spec commits a binary by owner commit and the metadata rule is skipped | Med: personal data in history | The rule lives in `SPEC.md` Testing Strategy, where a fixture's author looks (Task 17) |

## Open Questions

None.
