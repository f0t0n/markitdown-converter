# Todo: v0.1.1, use and replace only the tool's own image (backlog B5)

Source spec: SPEC-v0.1.1.md

Each `/agent-skills:build` does one task: a failing test first, then the code, then `code-reviewer` and `security-auditor` on the diff, then one commit. Every change a user would notice gets its `CHANGELOG.md` line under `## [Unreleased]` → `### Fixed`, in the same commit as the change. The spec, this todo and `tasks/plan.md` are committed first, as their own docs commit, after `code-reviewer` and `security-auditor`. No task changes a check's own file, so there are no owner commits.

## Phase 1: The fix

### Task 18: `ensure_image` refuses an image without the tool's label

**Description:** In `lib/docker.py`, add one function that inspects a ref with `--format '{{.Id}} {{json .Config}}'` and returns whether the image is missing, ours (with its ID) or foreign (spec, New Behavior 1). The label's key and value are parsed from `LABEL`. `ensure_image` then refuses a foreign tag with `ImageFailedError` and the message from New Behavior 2, before any `docker version`, build or run. A missing image works as today: `docker version`, then the build, then exit 4 if the daemon is down. `tests/fake_docker.py` answers the new format from each image's `labeled` flag, and `FAKE_DOCKER_INSPECT=missing` applies to it. `ExitCode.IMAGE_FAILED` in `lib/cli.py` names the new case and its remedy. `CHANGELOG.md` gets a `### Fixed` line.

**Acceptance criteria:**
- [ ] With a foreign image at the tag, a conversion and `--prepare` exit 5 with the message on stderr and nothing on stdout. No `build` and no `run` call is recorded, and no `.md` or temp file is left (Success Criterion 1).
- [ ] The parser's unit tests pass for each case in Success Criterion 6. `FAKE_DOCKER_INSPECT=missing` still makes the tool build, and a test fails if it doesn't (Success Criterion 3). With the tool's own image, the recorded calls are today's, apart from the inspect's `--format` (Success Criterion 4).
- [ ] The installer with a foreign `markitdown-converter:0.1.10` exits 1, removes `DEST.new`, and leaves the old installation, its link and its image as they were. Its stderr holds the `docker image rm` line (Success Criterion 5). `--help`'s exit-code text names the case, and `test_help_exit_codes_match_exit_code` covers it (Success Criterion 7).

**Verification:**
- [ ] Each new test is shown failing against today's code, and the output is recorded here.
- [ ] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding. Each mutation `code-reviewer` suggests is run, and the file is restored.

**Dependencies:** None

**Files likely touched:** `lib/docker.py`, `lib/cli.py`, `tests/fake_docker.py`, `tests/test_cli.py`, `tests/test_install.py`, `CHANGELOG.md`

**Estimated scope:** M

### Task 19: `--rebuild` refuses an image without the tool's label; backlog B5 closed

**Description:** `rebuild_image` calls Task 18's function after `_require_daemon`, in place of its `{{.Id}}` read. A foreign tag raises the same `ImageFailedError` before `docker build`. A missing tag or one of ours works as today: build, then remove the old ID only if it changed and has no tags left (New Behavior 3). Row B5 leaves `tasks/backlog.md`. The `CHANGELOG.md` line from Task 18 widens to cover `--rebuild`.

**Acceptance criteria:**
- [ ] With a foreign image at the tag, `--rebuild` alone and with `INPUT` exits 5 with the message. No `build` and no `image rm` call is recorded, and the foreign image still holds its tag (Success Criterion 2).
- [ ] The existing `--rebuild` tests pass unchanged: the old ID is removed when it changed, kept when unchanged, and has no `rm` while another tag holds it (Success Criterion 4).
- [ ] `tasks/backlog.md` has no B5 row, and B7 is unchanged.

**Verification:**
- [ ] The new tests are shown failing against Task 18's code, and the output is recorded here.
- [ ] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding, with their mutations run.

**Dependencies:** 18

**Files likely touched:** `lib/docker.py`, `tests/test_cli.py`, `tasks/backlog.md`, `CHANGELOG.md`

**Estimated scope:** S

### Checkpoint F: The fix on real Docker
- [ ] `make check` passes at Task 19's commit.
- [ ] The owner runs a `tmp/` script on the macOS host. It writes `tmp/output.txt` and prints no environment variables, tokens or credentials. It records the dev tag's current image ID (if any) in `tmp/output.txt` first, and tags from a `name:tag` ref that stays in place, so the cleanup deletes neither the real dev image nor the small one. The run covers four steps: `docker tag` a small local image as `markitdown-converter-dev:0.1.10`; `--prepare` and `--rebuild` then exit 5 with the message, and the image is still there; after `docker image rm` of the tag, `--prepare` builds and exits 0; a conversion then runs on the built image. It also runs `make test` on the host (Success Criterion 8).
- [ ] Review with the owner before the docs.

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
- [ ] `SPEC.md` describes the behaviour Tasks 18–19 built, and nothing still says the tool uses any image at its tag.
- [ ] `make release-check V=0.1.1` would pass once this lands on a clean `main`: the `CHANGELOG.md` section is dated and not empty.
- [ ] `SPEC-v0.1.1.md`'s `Status:` reads `implemented`.

**Verification:**
- [ ] `make check` passes, and `code-reviewer` and `security-auditor` report no Critical or Required finding.
- [ ] `claims-checker` checks the `SPEC.md` and `CHANGELOG.md` changes against `lib/docker.py`, `lib/cli.py` and the tests.

**Dependencies:** 19, Checkpoint F

**Files likely touched:** `SPEC.md`, `SPEC-v0.1.1.md`, `CHANGELOG.md`

**Estimated scope:** S

### Checkpoint G: Complete
- [ ] `make check` passes through the hook in the VM within 30 s (`time git commit` on Task 20's commit).
- [ ] Success Criteria 1–9 of SPEC-v0.1.1.md are met. Criterion 9 is checked with `git diff --stat` from the docs commit's parent to `HEAD`.
- [ ] Review with the owner. The commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.1.1/`.
- [ ] Then `/agent-skills:ship`: `make release-check V=0.1.1` and `make tag V=0.1.1`. The owner runs `make release V=0.1.1` on the host.
