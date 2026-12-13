# Implementation Plan: convert-to-markdown V1 (v0.1.0)

Source spec: SPEC.md

## Overview

Build the `convert-to-markdown` command (markitdown 0.1.10 in a sandboxed Docker container, stdlib Python behind a POSIX sh entry), its dev and regular image lifecycle, the release-archive installation (from a clone or a `gh` one-liner), `make release`, and the tests that prove the Makefile checks (backlog B1). Ship it as v0.1.0.

## Architecture Decisions

All are the spec's (Decisions 1–12); the ones that shape the order:

- **Tooling first.** CONSTRAINTS.md leaves Lint, Format, Types, Tests and Coverage "set in the first spec", and every later task commits through the hook. Task 1 wires them.
- **The checks' own files are the owner's** (CONSTRAINTS.md, Floor): `Makefile`, `pyproject.toml` tool settings, `uv.lock`, `.githooks/`, `.gitattributes`. A task that needs one prepares the change in the working tree; after `reviewer` and `auditor`, the owner commits it **as its own commit** (the agent hands over the exact `git add … && git commit -m …` command), then the agent commits the rest of the task. Tasks marked **(owner commit)** below have this step.
- **Pure logic before Docker.** `lib/paths.py` (the path rules) has no dependencies; `lib/docker.py` holds every subprocess call; `lib/cli.py` maps errors to `ExitCode` in one place.
- **One fake per external tool** (`tests/fake_docker`, `tests/fake_gh`) and one isolation fixture (Testing Strategy, Isolation) shared by every test that runs git, make, the installer or a fake: no test reaches the real Docker, `gh`, `HOME` or the commit's index.
- **Distribution lands before the v0.1.0 tag** (SPEC, Install): the first release must already ship `install`, `uninstall` and `.gitattributes`.

## Dependency graph

Each arrow points from a task to one that needs it, as in each task's **Dependencies** line in `tasks/todo.md`.

```mermaid
flowchart LR
    subgraph P1["Phase 1: Foundation"]
        T1["1 · Dev toolchain and code checks"]
        T2["2 · Test isolation + B1 check tests"]
    end
    subgraph P2["Phase 2: The command"]
        T3["3 · Output path rules"]
        T4["4 · Convert through Docker"]
        T5["5 · Entry script + Python lookup"]
        T6["6 · Image lifecycle"]
        T7["7 · Full --help"]
        T8["8 · End-to-end on the host"]
    end
    subgraph P3["Phase 3: Distribution"]
        T9["9 · What a release ships"]
        T10["10 · Installer"]
        T11["11 · Uninstaller"]
        T12["12 · make install / update / uninstall"]
        T13["13 · README one-liner + install docs"]
    end
    subgraph P4["Phase 4: Release"]
        T14["14 · make release"]
        T15["15 · Docs sweep + claims check"]
        SHIP(["ship v0.1.0"])
    end

    T1 --> T2
    T1 --> T3
    T1 --> T9
    T3 --> T4
    T4 --> T5
    T4 --> T6
    T5 --> T6
    T4 --> T7
    T6 --> T7
    T6 --> T8
    T7 --> T8
    T6 --> T10
    T9 --> T10
    T10 --> T11
    T11 --> T12
    T12 --> T13
    T2 --> T14
    T13 --> T14
    T14 --> T15
    T15 --> SHIP
```

After Task 1, Tasks 2, 3 and 9 are independent of each other. Task 10 needs both the image lifecycle (6) and the release archive (9). The plan still runs one task at a time (one task per `/agent-skills:build`), in task-number order.

## Task List

Details, acceptance criteria and verification per task: `tasks/todo.md`.

### Phase 1: Foundation
- [x] Task 1: Dev toolchain and the code checks in `make check` (owner commit)
- [x] Task 2: Test isolation fixture and the Makefile/hook check tests (B1)

### Checkpoint A: Foundation
- [x] `make check` passes and fails on a deliberate lint, format, type, test and coverage violation; hook ≤ 30 s
- [x] Owner runs the `tmp/` host check for `gh release download --archive=tar.gz -O -` streaming and GitHub tarballs honouring `export-ignore` (the spec's two unproven premises; fail fast)
- [x] Review with the owner

### Phase 2: The command
- [x] Task 3: Output path rules (`lib/paths.py`)
- [x] Task 4: Convert a file through Docker (`lib/docker.py`, `lib/cli.py`, `tests/fake_docker`)
- [x] Task 5: Entry script and Python lookup (`bin/convert-to-markdown`, `lib/run-python`) (no owner commit: `make shell` already covers both)
- [x] Task 6: Image lifecycle: `--prepare`, `--rebuild`, `lib/images.py`, `make build`/`rebuild`/`clean` (owner commit)
- [x] Task 7: Full `--help`
- [x] Task 8: End-to-end on the host (`tests/e2e/`, `make e2e`) (owner commit)

### Checkpoint B: The command works
- [x] All tests pass in the VM; owner runs `make e2e` on the host and it passes
- [x] Success Criteria 1–11, 14 hold
- [x] Review with the owner

### Phase 3: Distribution
- [x] Task 9: What a release ships (`.gitattributes`, `test_archive.py`) (owner commit)
- [x] Task 10: The installer (`install`, `lib/install.py install`)
- [x] Task 11: The uninstaller (`uninstall`, `lib/install.py uninstall`)
- [x] Task 12: `make install`, `make update`, `make uninstall` (owner commit)
- [x] Task 13: The README one-liner and README's Install, Update, Uninstall, Development

### Checkpoint C: Distribution works
- [x] All tests pass; Success Criteria 15–17 hold; the one-liner test passes against `fake_gh`
- [x] The real host install waits for a pushed tag: it is proven at Checkpoint D (deferred to D)
- [x] Review with the owner

### Phase 4: Release
- [x] Task 14: `make release` (owner commit)
- [x] Task 15: AGENTS.md, CONSTRAINTS.md and changelog sweep; `claims-checker`

### Checkpoint D: Complete (ship v0.1.0)
- [x] `/agent-skills:ship`: host test run, `make e2e`, `make tag V=0.1.0`; owner runs `make release V=0.1.0`: no Critical or Required findings; 281 tests and `make e2e` passed on the host at 7e526cf; v0.1.0 published (2026-12-13)
- [x] Owner runs the real one-liner, then `convert-to-markdown fixture.pdf` from another folder (Success Criterion 18), then `make uninstall`: the one-liner and `make install` each built `markitdown-converter:0.1.10` and converted from another folder; each uninstall left no regular image, dev image untouched (2026-12-13). The first run reused an unlabelled image from `tmp/prove-docker.sh` (backlog B5)
- [x] Every Success Criterion 1–18 met; the spec fold and dated `[0.1.0]` changelog land before `make tag`; the commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.1.0/`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| `gh release download -O -` doesn't stream, or GitHub's tarball ignores `export-ignore` | High: the no-clone install breaks or ships dev files | Host check at Checkpoint A against an existing release that uses `export-ignore` (the owner's ai-library); cleared: both held on the host (ai-library v0.12.0) |
| Hook exceeds 30 s once Makefile and install tests build temp git repos | Med | Measure at every checkpoint (`time git commit`); share one temp repo per module with a session fixture; move the slowest to `/agent-skills:test` per CONSTRAINTS.md, never drop them |
| Tests leak into the real index, `HOME`, Docker or `gh` (auditor finding) | High: corrupt commits, deleted images | Task 2's isolation fixture comes before any test that runs git or a fake; a test proves an absolute `GIT_INDEX_FILE` is ignored |
| `uv lock` / `uv sync` need PyPI from the VM | Med: Task 1 blocks | Task 1 tries it first; if PyPI is unreachable, the owner allows it in the network policy (the venv is per platform, so the host can't install for the VM) |
| Many owner commits slow the loop | Low | Each owner change is small and arrives with its exact command; batch where a task touches the Makefile twice |
| The real build differs from the fake | Med | `make e2e` at Checkpoint B on the host, before any distribution work depends on it |

## Open Questions

None blocking. Owner to-dos surfaced by review: optional `permissions.deny`/`ask` rules for `make release`, `install`, `update`, `uninstall` in the owner's Claude Code settings (auditor, Optional 1).
