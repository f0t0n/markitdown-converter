# Implementation Plan: v0.1.1, use and replace only the tool's own image (backlog B5)

Source spec: SPEC-v0.1.1.md (approved by the owner 2026-12-14)

## Overview

Make the label `io.github.f0t0n.markitdown-converter=1` decide which images the tool uses and replaces, not only which ones it removes. One inspect, `docker image inspect --format '{{.Id}} {{json .Config}}' <ref>`, answers whether the image is missing, ours or foreign. `ensure_image` refuses a foreign tag with exit 5 (conversions, `--prepare`, so also the installer and `make build`). `rebuild_image` refuses it before building. Then fold the spec into `SPEC.md`, date the `CHANGELOG.md` section as `[0.1.1]`, and ship v0.1.1, a PATCH. The spec, this plan and `tasks/todo.md` land first as their own docs commit.

## Architecture Decisions

All of these come from the spec. The ones that shape the order:

- **One ownership function in `lib/docker.py`** (spec, New Behavior 1): `ensure_image` and `rebuild_image` both use it, and it parses the label's key and value out of `LABEL`. It replaces `ensure_image`'s plain `_quiet(inspect)` and `rebuild_image`'s `{{.Id}}` read. Because there is one call, the ID that `--rebuild` later removes is the one whose label was checked.
- **`ensure_image` first, then `rebuild_image`.** Task 18 adds the function and the conversion and `--prepare` path, which is everything that reaches the installer. Task 19 reuses it in `--rebuild`. Each is a vertical slice that can be shipped and reverted on its own.
- **The fake `docker` moves with the code.** Its `INSPECT_FORMATS` gains the new format, and `FAKE_DOCKER_INSPECT=missing` applies to it (spec, Success Criterion 3), so `test_install.py:441,457` and `test_checks.py:970` keep simulating a missing image without being edited.
- **No owner commit.** The `Makefile`, the hook, the tool configs and `uv.lock` don't change.
- **A host check before the fold.** The real `{{json .Config}}` output is proved on the macOS host (spec, Success Criterion 8) at Checkpoint F, before `SPEC.md` states the behaviour as shipped.

## Dependency graph

```mermaid
flowchart LR
    T18["18 · ensure_image refuses a foreign tag"] --> T19["19 · --rebuild refuses a foreign tag, B5 closed"] --> CF["Checkpoint F · host check"] --> T20["20 · Fold into SPEC.md, CHANGELOG 0.1.1"] --> CG["Checkpoint G · complete"]
```

## Task List

The details, acceptance criteria and verification for each task are in `tasks/todo.md`.

### Phase 1: The fix
- [ ] Task 18: `ensure_image` refuses an image without the tool's label
- [ ] Task 19: `--rebuild` refuses an image without the tool's label; backlog B5 closed

### Checkpoint F: The fix on real Docker
- [ ] `make check` passes; the owner's host run of the `tmp/` script passes (Success Criterion 8)

### Phase 2: The docs
- [ ] Task 20: Fold the spec into `SPEC.md`; `CHANGELOG.md` `[0.1.1]`

### Checkpoint G: Complete
- [ ] Success Criteria 1–9 of SPEC-v0.1.1.md are met, and the owner approves. Then the plan and todo move to `tasks/done/v0.1.1/`, and `/agent-skills:ship` follows.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Real Docker's `{{json .Config}}` differs from the fake's (a key's case, `Labels` absent rather than `null`) | High: every conversion exits 5 on the tool's own image | The parser treats only `Labels[key] == value` as ours. The host check at Checkpoint F runs it against real Docker on the tool's own image and on a foreign tag before the fold. |
| `FAKE_DOCKER_INSPECT=missing` stops taking effect without any error | Med: install and hook tests stop testing a missing image | Success Criterion 3. Task 18 has a test that fails if the setting is ignored. |
| The refusal message prints a path or ref with control characters | Low: the ref is built from constants | The message goes through the CLI's existing escaping. |
| `rebuild_image` grows past the complexity limits | Low | It shares the ownership function. `ruff` C901 and PLR limits run in `make check`. |

## Open Questions

None.
