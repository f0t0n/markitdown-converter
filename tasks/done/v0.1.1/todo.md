# Todo: v0.1.1, use and replace only the tool's own image (backlog B5)

Source spec: SPEC-v0.1.1.md

Each `/agent-skills:build` does one task: a failing test first, then the code, then `code-reviewer` and `security-auditor` on the diff, then one commit. Every change a user would notice gets its `CHANGELOG.md` line under `## [Unreleased]` → `### Fixed`, in the same commit as the change. The spec, this todo and `tasks/plan.md` are committed first, as their own docs commit, after `code-reviewer` and `security-auditor`. No task changes a check's own file, so there are no owner commits.

## Phase 1: The fix

### Task 18: `ensure_image` refuses an image without the tool's label

**Description:** In `lib/docker.py`, add one function that inspects a ref with `--format '{{.Id}} {{json .Config}}'` and returns whether the image is missing, ours (with its ID) or foreign (spec, New Behavior 1). The label's key and value are parsed from `LABEL`. `ensure_image` then refuses a foreign tag with `ImageFailedError` and the message from New Behavior 2, before any `docker version`, build or run. A missing image works as today: `docker version`, then the build, then exit 4 if the daemon is down. `tests/fake_docker.py` answers the new format from each image's `labeled` flag, and `FAKE_DOCKER_INSPECT=missing` applies to it. `ExitCode.IMAGE_FAILED` in `lib/cli.py` names the new case and its remedy. `CHANGELOG.md` gets a `### Fixed` line.

**Acceptance criteria:**
- [x] With a foreign image at the tag, a conversion and `--prepare` exit 5 with the message on stderr and nothing on stdout. No `build` and no `run` call is recorded, and no `.md` or temp file is left (Success Criterion 1).
- [x] The parser's unit tests pass for each case in Success Criterion 6. `FAKE_DOCKER_INSPECT=missing` still makes the tool build, and a test fails if it doesn't (Success Criterion 3). With the tool's own image, the recorded calls are today's, apart from the inspect's `--format` (Success Criterion 4).
- [x] The installer with a foreign `markitdown-converter:0.1.10` exits 1, removes `DEST.new`, and leaves the old installation, its link and its image as they were. Its stderr holds the `docker image rm` line (Success Criterion 5). `--help`'s exit-code text names the case, and `test_help_exit_codes_match_exit_code` covers it (Success Criterion 7).

**Verification:**
- [x] Each new test is shown failing against today's code, and the output is recorded here.
  - Recorded 2026-12-14 against `3240319`: 19 failed, 8 passed. Failing: `test_a_foreign_image_at_the_tag_is_exit_5_and_never_run_or_replaced` (conversion, `--prepare`), `test_the_tools_own_image_is_inspected_for_its_id_and_config`, all 14 `test_carries_label_only_for_the_labels_exact_key_and_value` cases, `test_exit_5_names_a_foreign_image_and_its_remedy` and `test_install.py::test_a_foreign_image_at_the_tag_fails_keeping_the_old_installation`. `test_the_fakes_missing_inspect_still_makes_prepare_build` passes today, as a guard: it fails if the fake's `missing` stops applying to the ownership inspect.
- [x] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding. Each mutation `code-reviewer` suggests is run, and the file is restored.
  - 2026-12-14: both approve, no findings above Optional. Four mutations of `lib/docker.py` (a present label of any value counts; the label check skipped; `ensure_image` back on a plain `{{.Id}}` inspect; the `Labels` type guard removed) each fail 2–5 tests; file restored by hash.

**Dependencies:** None

**Files likely touched:** `lib/docker.py`, `lib/cli.py`, `tests/fake_docker.py`, `tests/test_cli.py`, `tests/test_install.py`, `CHANGELOG.md`

**Estimated scope:** M

### Task 19: `--rebuild` refuses an image without the tool's label; backlog B5 closed

**Description:** `rebuild_image` calls Task 18's function after `_require_daemon`, in place of its `{{.Id}}` read. A foreign tag raises the same `ImageFailedError` before `docker build`. A missing tag or one of ours works as today: build, then remove the old ID only if it changed and has no tags left (New Behavior 3). Row B5 leaves `tasks/backlog.md`. The `CHANGELOG.md` line from Task 18 widens to cover `--rebuild`.

**Acceptance criteria:**
- [x] With a foreign image at the tag, `--rebuild` alone and with `INPUT` exits 5 with the message. No `build` and no `image rm` call is recorded, and the foreign image still holds its tag (Success Criterion 2).
- [x] The existing `--rebuild` tests pass unchanged: the old ID is removed when it changed, kept when unchanged, and has no `rm` while another tag holds it (Success Criterion 4).
- [x] `tasks/backlog.md` has no B5 row, and B7 is unchanged.

**Verification:**
- [x] The new tests are shown failing against Task 18's code, and the output is recorded here.
  - Recorded 2026-12-14 against `950dab0`: `test_rebuild_refuses_a_foreign_image_at_the_tag_before_building` fails for `--rebuild` alone and with `INPUT` (2 failed); with the change, all pass and `make check` passes.
- [x] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding, with their mutations run.
  - 2026-12-14: both approve, no findings above Optional. Three mutations of `lib/docker.py` (a plain `{{.Id}}` read; the check after the build; the `old is None` guard dropped) each fail 1–4 tests; file restored by hash. `security-auditor` reported `Missing skills: agent-skills:security-and-hardening`.

**Dependencies:** 18

**Files likely touched:** `lib/docker.py`, `tests/test_cli.py`, `tasks/backlog.md`, `CHANGELOG.md`

**Estimated scope:** S

### Checkpoint F: The fix on real Docker
- [x] `make check` passes at Task 19's commit.
- [x] The owner runs a `tmp/` script on the macOS host. It writes `tmp/output.txt` and prints no environment variables, tokens or credentials. It records the dev tag's current image ID (if any) in `tmp/output.txt` first, and tags from a `name:tag` ref that stays in place, so the cleanup deletes neither the real dev image nor the small one. The run covers four steps: `docker tag` a small local image as `markitdown-converter-dev:0.1.10`; `--prepare` and `--rebuild` then exit 5 with the message, and the image is still there; after `docker image rm` of the tag, `--prepare` builds and exits 0; a conversion then runs on the built image. It also runs `make test` on the host (Success Criterion 8).
  - Run 2026-12-14 at `d33afb7` (Docker 29.10.1, macOS host): the unlabelled probe at `markitdown-converter-dev:0.1.10` made `--prepare` and `--rebuild` exit 5 with the message, and the probe kept its ID; after `docker image rm` of the tag, `--prepare` exited 0 on the labelled image (the build cache gave back `c9abbdc…`, the ID from before) and a CSV converted; `make test` passed 319 tests; cleanup left only `markitdown-converter-dev:0.1.10`. Real Docker omits `Labels` from `{{json .Config}}` for an image without labels, where the fake prints `"Labels":null`; both read as foreign (the `{}` case of `test_carries_label_only_for_the_labels_exact_key_and_value`).
- [x] Review with the owner before the docs.
  - Approved 2026-12-14. The owner chose to fix the fake `docker` first, in its own commit: it now leaves `Labels` out of an unlabelled image's config, as real Docker does.

## Phase 2: The docs

### Task 20: Fold the spec into `SPEC.md`; `CHANGELOG.md` `[0.1.1]`

**Description:** `SPEC.md` gets the following changes:
- The image: the ownership inspect, the foreign-tag refusal in each conversion and `--prepare`, and in `--rebuild` before the build.
- Exit codes: row 5 gets the new case and remedy.
- Boundaries, Never: "use, replace or remove an image without the tool's label", and no override flag.
- Testing Strategy, CLI: the foreign-tag cases.
- Out of Scope: the spec's three deferred items.
- The title and Status move to v0.1.1.

In `CHANGELOG.md`, `[Unreleased]` becomes `## [0.1.1] - <date>` with a fresh empty `## [Unreleased]` above it. `SPEC-v0.1.1.md`'s `Status:` becomes `implemented`.

**Acceptance criteria:**
- [x] `SPEC.md` describes the behaviour Tasks 18–19 built, and nothing still says the tool uses any image at its tag.
- [x] `make release-check V=0.1.1` would pass once this lands on a clean `main`: the `CHANGELOG.md` section is dated and not empty.
- [x] `SPEC-v0.1.1.md`'s `Status:` reads `implemented`.

**Verification:**
- [x] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding.
- [x] `claims-checker` checks the `SPEC.md` and `CHANGELOG.md` changes against `lib/docker.py`, `lib/cli.py` and the tests.
  - 2026-12-14: all three approve. `claims-checker` found the changelog line claimed exit 5 for the installer (it exits 1) and for `make build` (make reports 2); fixed. Optional points adopted: Criterion 19 names where the host record lives, the changelog no longer implies `uninstall` removes a foreign image, and the retag-race note covers `remove_images`.

**Dependencies:** 19, Checkpoint F

**Files likely touched:** `SPEC.md`, `SPEC-v0.1.1.md`, `CHANGELOG.md`

**Estimated scope:** S

### Checkpoint G: Complete
- [x] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 20's commit).
  - `ae72f72`: 7.7 s.
- [x] Success Criteria 1–9 of SPEC-v0.1.1.md are met. Criterion 9 is checked with `git diff --stat` from the docs commit's parent to `HEAD`.
  - Checked 2026-12-14 at `ae72f72`: `git diff --stat 6bac19c..HEAD` lists 11 files, all in Criterion 9's list (no `Makefile`, `conftest.py` or `test_checks.py` change was needed); `make release-check V=0.1.1` exits 0. Criteria 1–7 rest on the Task 18 and 19 records, 8 on Checkpoint F.
- [x] Review with the owner. The commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.1.1/`.
  - Approved by the owner 2026-12-14.
- [ ] Then `/agent-skills:ship`: `make release-check V=0.1.1` and `make tag V=0.1.1`. The owner runs `make release V=0.1.1` on the host.
