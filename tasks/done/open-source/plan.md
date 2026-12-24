# Implementation Plan: anyone can install, use and contribute once the repository is public (backlog B9)

Source spec: SPEC-open-source.md (approved by the owner 2026-12-16)

## Overview

The repository turns public, and v0.2.0 ships with it. The work comes in three parts:
- **The checks first:** two commit-scanning targets (`make secrets-range`, `make secrets-history`) behind one shared `.gitleaks*` refusal, generic `make e2e`/`make release` messages, and a CI workflow that runs the hook's checks plus the commit scan and `make e2e`.
- **Then the docs:** a `curl` install line with no login, a README Requirements section, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`'s outside-PR rule and the `LICENSE` holder.
- **Then going public:** a full-history scan on the host before the switch, a live check of the `curl` line after it, and the release.

This plan and `tasks/todo.md` land first, in their own docs commit on top of `a42b086` (the spec commit). `a42b086` is the base for Success Criterion 10.

## Architecture Decisions

All of these come from the spec. These are the ones that shape the order:

- **The checks before the docs.** Phase 1 is the riskiest part: the commit scan guards the one step that can't be undone, going public. The docs describe CI and `make secrets-*`, so they land once those are true.
- **One owner `Makefile` commit** (spec, Commits). Task 25 holds the shared refusal, both targets and the messages, so the `Makefile` changes once. Its tests and `tests/e2e/run.py` are the agent's commit after it.
- **`CONSTRAINTS.md`'s Secrets row moves with the targets** (Task 25), and gains "CI" with the workflow (Task 26).
- **The workflow is the owner's second check-file commit** (Task 26). The tool hashes and action SHAs come from a `tmp/` host script the owner reads and runs. The VM never fetches.
- **`fake_curl` reads `fake_gh`'s state** (spec, Tests). One `publish` serves both install lines, so their tests can't drift apart.
- **Owner actions are steps, not tasks.** The repository settings, the push, the switch to public and `make release` belong to the owner. The todo names the point where each is handed over, and the agent waits for its output in `tmp/output.txt`.
- **The release comes last.** v0.2.0 is tagged only after the switch, so Success Criterion 12's `curl` install of v0.2.0 can run right after it.

## Dependency graph

```mermaid
flowchart LR
    T25["25 · secrets-range, secrets-history, messages (owner Makefile commit)"] --> T26["26 · CI workflow (owner commit) + CONSTRAINTS rows"] --> CJ["Checkpoint J"]
    CJ --> T27["27 · curl install line"]
    CJ --> T28["28 · CONTRIBUTING, SECURITY, AGENTS"]
    CJ --> T29["29 · README Requirements + Development"]
    CJ --> T30["30 · LICENSE holder"]
    T27 --> CK["Checkpoint K"]
    T27 --> T29
    T28 --> T29
    T29 --> CK
    T30 --> CK
    CK --> T31["31 · Pre-public host scan; owner goes public"] --> T32["32 · Post-public check, fold, release v0.2.0"] --> CL["Checkpoint L"]
```

Tasks 27–30 touch different files (README is shared by 27 and 29: 27 edits Install, 29 the opening paragraph, a new section and Development). Task 29 comes after 28 so README never links to a missing `CONTRIBUTING.md`. They run one at a time, each committed through the hook.

## Task List

Details, acceptance criteria and verification are in `tasks/todo.md`.

### Phase 1: The checks
- [x] Task 25: `REFUSE_GITLEAKS_FILES`, `make secrets-range`, `make secrets-history` and the generic messages (owner commit)
- [x] Task 26: the CI workflow (owner commit) and the `CONSTRAINTS.md` Secrets and CI rows

### Checkpoint J: The checks
- [x] CI is green on its first run and red on a draft PR with a lint error (Success Criterion 6; evidence in the todo: the green PR's macOS job got no runner, macOS proven on the push, owner-accepted; approved 2026-12-18)

### Phase 2: Install and docs
- [x] Task 27: the `curl` install line, with `fake_curl` and five tests
- [x] Task 28: `CONTRIBUTING.md`, `SECURITY.md` and `AGENTS.md`'s outside-PR rule
- [x] Task 29: README Requirements and Development
- [x] Task 30: `LICENSE` names Eugene Naydenov

### Checkpoint K: Ready to go public
- [x] Success Criteria 1–5 and 8–10 are met, and the owner approves (2026-12-24)

### Phase 3: Go public, then ship
- [x] Task 31: the pre-public host scan, then the owner makes the repository public
- [x] Task 32: the post-public check, then fold the spec and release v0.2.0

### Checkpoint L: Complete
- [x] All Success Criteria 1–12 are met (Criterion 9, the hook's 30 s, not always: accepted by the owner, backlog B11), the owner approves (2026-12-24), and the plan and todo move to `tasks/done/open-source/`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| A secret reaches a ref GitHub keeps for good (a PR ref, or a commit dropped by a force-push) | High: it can't be removed once public | No test PR carries a token-shaped string (Success Criterion 6). Task 31 scans every fetched ref, the PR refs and the activity API's dropped SHAs. Any finding stops the switch |
| gitleaks ignores `--diff-merges=first-parent` in `--log-opts` | High: content added while resolving a merge goes unscanned | Task 25 measures it first (Assumption 4), and the token-in-merge tests prove it for both targets |
| A recipe uses a GNU Make 4 or GNU-only tool feature | Med: the macOS CI job and the host break | The `secrets-*` tests run on the host under GNU Make 3.81 before the owner commit. `make check` on the owner's Mac before each release then keeps it that way (CI has no macOS job since 2026-12-24) |
| A tool hash or action SHA in the workflow is wrong | Med: CI is red on its first run | The hashes come from the owner's host script, not from memory. Checkpoint J's first run is their test |
| `e2e` turns red from upstream drift (Decision 5) | Low: a red run unrelated to the PR | Noted in `CONTRIBUTING.md`'s CI paragraph. A drift fix is its own change |
| A README claim is wrong (a platform, the images sentence, GitHub's fork-PR approval default) | Med: a stranger's first contact is false | Each is measured or cited. `claims-checker` checks Tasks 28 and 29, and an unmeasured claim is dropped |

## Open Questions

None. The owner settled both on 2026-12-18, approving the plan for `/agent-skills:build auto`:
- **Task 25's size:** one task with one owner `Makefile` commit, as the spec requires, built in two slices inside the task.
- **The `CONSTRAINTS.md` Coverage row** keeps "CI" under Runs at. The new CI row says that diff coverage runs only in the hook (in CI `make cover` compares a clean checkout with HEAD and checks no lines). That adds and goes through the hook.
