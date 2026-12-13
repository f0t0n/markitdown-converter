# Todo: convert-to-markdown V1 (v0.1.0)

Source spec: SPEC.md

One task per `/agent-skills:build`: a failing test first, then the code, then `reviewer` + `auditor` on the diff, then one commit. Every user-noticeable change adds its `CHANGELOG.md` line under `[Unreleased]` in the same commit. **(owner commit)**: the task changes a check file (`Makefile`, `pyproject.toml` tool settings, `uv.lock`, `.githooks/`, `.gitattributes`); after review the agent hands the owner the exact command to commit that file alone, then commits the rest.

## Phase 1: Foundation

### Task 1: Dev toolchain and the code checks in `make check` (owner commit)

**Description:** Fill CONSTRAINTS.md's "set in the first spec" rows. `pyproject.toml` (no runtime deps; dev group: ruff, pyright, pytest, pytest-cov, diff-cover) with ruff lint+format, the complexity limits (`max-complexity = 8`, `max-branches = 8`, `max-statements = 30`, `max-args = 5`, `max-returns = 4`), pyright strict, pytest and coverage settings; `uv.lock`. Makefile: `setup` (`uv sync --locked`), `lint`, `types`, `test` (coverage XML), `cover` (diff-cover ≥ 90% against the commit's base), `shell` (shellcheck on tracked sh files), all in `check`; `make help`'s regex widened to `[a-z0-9-]` (for `e2e`). One smoke test so the suite isn't empty (replaced by real tests from Task 3).

**Acceptance criteria:**
- [x] `make check` runs lint, format, types, tests and coverage in the VM, and passes on the clean tree
- [x] Each new row fails on a deliberate violation and when its tool is missing (CONSTRAINTS.md, Proving each check works), shown by hand in this task (automated in Task 2)
- [x] CONSTRAINTS.md's Lint, Format, Complexity, Types, Tests, Coverage rows name their commands

**Verification:**
- [x] `make check` passes; `time git commit` of the task ≤ 30 s
- [x] Manual: a long function, an unformatted line, a type error and a failing test each make `make check` fail

**Dependencies:** None

**Files likely touched:** `pyproject.toml`, `uv.lock`, `Makefile`, `CONSTRAINTS.md`, `tests/test_smoke.py`

**Estimated scope:** M

### Task 2: Test isolation fixture and the Makefile/hook check tests (B1)

**Description:** `tests/conftest.py` with the spec's Isolation fixture (`HOME`, `GH_CONFIG_DIR`, tokens unset, `DOCKER_HOST` dead, `GIT_*` scrubbed with an empty global config, fakes asserted first on `PATH`) and a temp-repo helper. `tests/test_checks.py`: `make binaries`, `make secrets`, `make release-check` and the pre-commit hook each block a deliberate violation, pass a clean control, and fail when their tool is missing. B1 leaves `tasks/backlog.md` in this commit.

**Acceptance criteria:**
- [x] A test sets an absolute `GIT_INDEX_FILE` and proves the temp-repo helper ignores it
- [x] Each of `binaries`, `secrets`, `release-check`, the hook: violation blocked, clean control passes, missing tool fails (Success Criterion 12)
- [x] Mutating `binaries` or `check` (reviewer's mutations) makes a test fail

**Verification:**
- [x] `make test`; `make check`; hook ≤ 30 s

**Dependencies:** 1

**Files likely touched:** `tests/conftest.py`, `tests/test_checks.py`, `tasks/backlog.md`

**Estimated scope:** M

### Checkpoint A: Foundation
- [x] `make check` passes; every check row proven; hook ≤ 30 s
- [x] Owner runs a `tmp/` script (written here) that checks, against an existing release using `export-ignore` (the owner's ai-library): `gh release download --archive=tar.gz -O -` streams a tarball to stdout, and the tarball omits `export-ignore` paths. Result read from `tmp/output.txt`; if either fails, the spec's fallback is planned into Task 13. Both passed (ai-library v0.12.0): no fallback
- [x] Review with the owner

## Phase 2: The command

### Task 3: Output path rules (`lib/paths.py`)

**Description:** `resolve_output(input, output, force)` implementing SPEC rules 1–9 in order, pure, raising a usage or exists error the CLI maps to 2 or 3.

**Acceptance criteria:**
- [x] Every rule 1–9 and their order has a test on `tmp_path` (Success Criterion 2)
- [x] `a.pdf` → `a.md`, `a.tar.gz` → `a.tar.md`, `README` → `README.md`; `-o -` skips rules 8–9

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 1

**Files likely touched:** `lib/paths.py`, `tests/test_paths.py`

**Estimated scope:** S

### Task 4: Convert a file through Docker

**Description:** The core vertical slice: `cli.main(argv)` converts `INPUT` with `-o`, `-f`, `--keep-data-uris`. `lib/docker.py`: `MARKITDOWN_VERSION`, `REPOSITORY`, `DEV_REPOSITORY`, `repository(root)`, `image(root)`, the label, `ensure_image()` (inspect, version, notice, build), `convert()` with the exact sandbox argv and `-x <suffix>`, exit mapping (125 → 4, 126/127 → 5, other → 1). `lib/cli.py`: `ExitCode`, error → code in one place, the atomic temp-file write, the error relay (final `markitdown._exceptions.` line, or the temp file's text when stderr is empty), stdout contract. `tests/fake_docker` with image state and argv log.

**Acceptance criteria:**
- [x] Every `ExitCode` is produced by its documented cause (Success Criterion 3); stdout holds exactly the path, the Markdown with `-o -`, or nothing (6)
- [x] The recorded `docker run` argv holds every sandbox flag, `--label` on build, never `-t` or `-v` (7); without `INSTALLED` the ref is `markitdown-converter-dev:0.1.10`, with it the plain name
- [x] After a failed, refused or interrupted run no `.md` or temp file is left and an existing output is unchanged (4); a failure relays one message, never the traceback (5)
- [x] With `-f`, an output that is a symlink to another file is replaced by `os.replace` on the path as given: the link goes, its destination is byte-for-byte unchanged (Task 3 audit)

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 3

**Files likely touched:** `lib/docker.py`, `lib/cli.py`, `tests/fake_docker`, `tests/test_cli.py`, `CHANGELOG.md`

**Estimated scope:** M

### Task 5: Entry script and Python lookup

**Description:** `bin/convert-to-markdown` (resolves its symlinks, `exec lib/run-python lib/cli.py "$@"`) and `lib/run-python` (`python3` ≥ 3.11, else the Python 3.11+ uv finds outside any virtual environment, installing one if needed, never `uv run`: auditor finding, SPEC.md Architecture; else exit 2 naming both). Makefile: `shell` covers both.

**Acceptance criteria:**
- [x] Works through a symlink from another folder; exits 2 with the message when neither Python 3.11+ nor uv is on `PATH` (Success Criterion 10)
- [x] shellcheck clean on both (`make shell` already finds every tracked `#!/bin/sh` script, so the Makefile needed no edit and no owner commit; backlog B3 closed by `test_entry.py`'s standard-library import test)

**Verification:**
- [x] `make test`; `make check`; manual: `bin/convert-to-markdown --help` in the VM

**Dependencies:** 4

**Files likely touched:** `bin/convert-to-markdown`, `lib/run-python`, `tests/test_entry.py`, `Makefile`

**Estimated scope:** S

### Task 6: Image lifecycle (owner commit)

**Description:** `--prepare` (build only if missing; not with `INPUT` or `--rebuild`), `--rebuild` (`--pull --no-cache`, label; then `rm <old-id>` only if it changed and has no tags left; a refused `rm` warns, exit unchanged). `remove_images(repository, keep)` (exact repo + label filter, never `-f`, returns refs kept). `lib/images.py prune|remove` on `repository(root)`. Makefile: `build` and `rebuild` (command, then `images.py prune`), `clean` (`images.py remove`).

**Acceptance criteria:**
- [x] `--prepare` builds only when missing and exits 0 when ready; with `INPUT` or `--rebuild` exits 2 (Success Criterion 8)
- [x] `--rebuild` never removes an ID another tag holds; leaves no untagged leftover otherwise; `make build`/`rebuild` leave one dev image, `make clean` none, regular and `other:1` images untouched
- [x] `make build` / `make rebuild` exit with the command's success or failure (14)

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 4, 5

**Files likely touched:** `lib/docker.py`, `lib/cli.py`, `lib/images.py`, `tests/test_cli.py`, `Makefile`

**Estimated scope:** M

### Task 7: Full `--help`

**Description:** The Help section in order: usage, description, Formats from `FORMATS` with the suffix line, options, path rules, examples, streams, exit codes from `ExitCode`, the image (both names, cost, version, sandbox, no audio). `make help`'s first line names `bin/convert-to-markdown` (owner commit if the Makefile changes).

**Acceptance criteria:**
- [x] `--help` holds every Help section; its exit table matches `ExitCode` and its Formats match `FORMATS` (Success Criterion 9)
- [x] `--help` is byte-identical across runs and has no TTY-dependent output

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 4, 6

**Files likely touched:** `lib/cli.py`, `lib/docker.py` (`FORMATS`), `tests/test_cli.py`, `Makefile`

**Estimated scope:** S

### Task 8: End-to-end on the host (owner commit)

**Description:** `tests/e2e/` script and `make e2e`: record regular image IDs, remove every dev image, first run builds and converts the ASCII PDF, second run doesn't build, `-o -` matches, every fixture converts (generated as in `tmp/prove-docker.sh`), `.bin` and `.wav` give exit 1 with one error line, regular image IDs unchanged. Text fixtures in `tests/fixtures/`.

**Acceptance criteria:**
- [x] `make e2e` refuses to run where Docker isn't reachable, with a clear message (VM)
- [x] Owner's host run passes (Success Criteria 1, 11): `e2e: passed`, 2026-12-13, with no regular image on the host (`regular images unchanged (0)`)

**Verification:**
- [x] `make check` in the VM (the e2e also runs whole against the fake docker in `test_checks.py`)
- [x] Owner runs `make e2e` on the host, output read from `tmp/output.txt`

**Dependencies:** 6, 7

**Files likely touched:** `tests/e2e/run.sh` (or `.py`), `tests/fixtures/*`, `Makefile`

**Estimated scope:** M

### Checkpoint B: The command works
- [x] All tests pass; hook ≤ 30 s; owner's `make e2e` passes on the host: 184 tests, hook 14.8 s (2026-12-13)
- [x] Success Criteria 1–11 and 14 hold
- [x] Review with the owner

## Phase 3: Distribution

### Task 9: What a release ships (owner commit)

**Description:** `.gitattributes` marking everything but `bin/`, `lib/`, `install`, `uninstall`, `README.md`, `LICENSE`, `CHANGELOG.md` as `export-ignore`. `tests/test_archive.py`: the exact top-level set of `git archive $(git write-tree)`, no `INSTALLED`, the repo root resolves to the dev repository. `install` and `uninstall` arrive in Tasks 10–11, so here the test asserts the archive holds nothing outside the release set and every dev path is excluded; Task 11 tightens it to the exact set.

**Acceptance criteria:**
- [x] The archive holds nothing outside the release set (`tests`, `Makefile`, `SPEC.md`, `tasks`, `routewise`, `.claude`, … all excluded)
- [x] The owner commits `.gitattributes` alone with the handed-over command

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 1

**Files likely touched:** `.gitattributes`, `tests/test_archive.py`

**Estimated scope:** S

### Task 10: The installer

**Description:** `install` (sh → `lib/run-python lib/install.py install "$@"`) and `lib/install.py install`: steps 1–10 of the spec (own root is `DEST.new` without `.git`, link and `DEST` ownership, `INSTALLED`, `--prepare`, SIGINT-safe swap, link, in-process prune, PATH line), every removal `lstat`-checked, exit codes 0/1/2/130.

**Acceptance criteria:**
- [x] Every refusal leaves everything but `DEST.new` unchanged as specified; a failed build keeps the old `DEST` and its image
- [x] A first install builds the regular image once, swaps, links; a re-install over an older version prunes only older regular images; an image in use is kept with exit 0
- [x] Never touches a path outside the spec's allowlist; a symlink at `DEST.old`/`DEST.new` is refused, not followed

**Verification:**
- [x] `make test` (in-process `install.main`); `make check`

**Dependencies:** 6, 9

**Files likely touched:** `install`, `lib/install.py`, `tests/test_install.py`, `CHANGELOG.md`

**Estimated scope:** M

### Task 11: The uninstaller

**Description:** `uninstall` (sh → `lib/install.py uninstall`): own root is `DEST` with `INSTALLED`; foreign link refused with nothing touched; our link removed; regular images removed in-process (no docker = nothing to remove; stopped daemon or in use = exit 1, `DEST` kept); then `DEST`, `DEST.new`, `DEST.old` removed; build-cache note. `test_archive.py` now asserts the full shipped set.

**Acceptance criteria:**
- [x] Removes link, `DEST` and every regular image; dev images untouched
- [x] A stopped daemon exits 1 with `DEST` kept and a re-run finishes; no `docker` exits 0
- [x] The archive holds exactly the release set (Success Criterion 17)

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 10

**Files likely touched:** `uninstall`, `lib/install.py`, `tests/test_install.py`, `tests/test_archive.py`

**Estimated scope:** S

### Task 12: `make install`, `make update`, `make uninstall` (owner commit)

**Description:** Makefile targets: `install` (newest semver tag on `origin/main`, shared sort variable with `release-check`, `mkdir` `DEST.new` with the `rm -r` hint, `git archive | tar`, arrival check, run `DEST.new/install`), `update` (`git fetch --tags origin`, then `install`), `uninstall` (run `DEST/uninstall` or say `not installed`). Subprocess tests against a temp repo with v0.1.0/v0.2.0 and a bare `origin`.

**Acceptance criteria:**
- [x] Installs the newest pushed tag; an unpushed tag is ignored; no pushed tag refuses
- [x] Update v0.1.0 → v0.2.0 builds once and prunes; same version builds nothing and still prunes; no call holds `--pull` or `--no-cache`
- [x] Uninstall with nothing installed exits 0 (Success Criteria 15, 16)

**Verification:**
- [x] `make test`; `make check`; hook ≤ 30 s (these tests are the slowest): `make check` 8.4 s in the VM, 264 tests

**Dependencies:** 11

**Files likely touched:** `Makefile`, `tests/test_install.py`, `CHANGELOG.md`

**Estimated scope:** M

### Task 13: The README one-liner and the install docs

**Description:** README: Install (the one-liner; from a clone `make install`), Update (re-run either), Uninstall (`make uninstall`, or the installation's `uninstall`), Development (`bin/convert-to-markdown`, dev images, `make clean`). `tests/fake_gh` and a test that runs the one-liner extracted verbatim from README with `sh -c`. The one-liner pipes `-O -` into `tar` (proven at Checkpoint A).

**Acceptance criteria:**
- [x] The one-liner installs; a second run with a newer tag updates (one build, old image pruned); a failing `gh` leaves an empty `DEST.new` and the next run prints the `rm -r` hint
- [x] No token-like value in `fake_gh`'s argv log
- [x] README's text matches the Makefile and the scripts (`claims-checker` run in Task 13: 30 claims, one wording fixed)

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 12

**Files likely touched:** `README.md`, `tests/fake_gh`, `tests/test_install.py`, `CHANGELOG.md`

**Estimated scope:** M

### Checkpoint C: Distribution works
- [x] All tests pass; hook ≤ 30 s; Success Criteria 15–17 hold: 268 tests, hook 8.1 s (2026-12-13)
- [x] Review with the owner (the real host install is proven at Checkpoint D, once a tag is pushed)

## Phase 4: Release

### Task 14: `make release` (owner commit)

**Description:** The four-step idempotent `make release V=X.Y.Z` (gh check, tag via `$(MAKE) tag` or tag-at-HEAD check, `git push --atomic`, `gh release view` / create with notes read first). `make tag` prints "publish on the host: make release V=X.Y.Z". Tests in `test_checks.py` with a bare `origin` and `fake_gh`. AGENTS.md Ship, CONSTRAINTS.md Release and SHIP rows, README Releases.

**Acceptance criteria:**
- [x] Refuses with `gh` missing or logged out, off `main`, or a tag not at HEAD; creates, pushes, publishes in order; a re-run after a failing `gh` publishes exactly once; empty notes refused (Success Criterion 13)

**Verification:**
- [x] `make test`; `make check`

**Dependencies:** 2, 13

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `AGENTS.md`, `CONSTRAINTS.md`, `README.md`

**Estimated scope:** M

### Task 15: Docs sweep and claims check

**Description:** AGENTS.md line 5 (a release is a tag whose export is the installation; `install`/`update`/`uninstall`/`release` are the owner's host commands), README status ("not built yet" removed), CHANGELOG `[Unreleased]` complete. `claims-checker` on SPEC, CHANGELOG and what changed in README since Task 13 (which checked the rest); fix what it finds.

**Acceptance criteria:**
- [x] `claims-checker` reports no false claim
- [x] No doc says the tool isn't built, or names a removed design

**Verification:**
- [x] `make check`; claims-checker report

**Dependencies:** 14

**Files likely touched:** `AGENTS.md`, `README.md`, `CHANGELOG.md`

**Estimated scope:** S

### Checkpoint D: Complete (ship v0.1.0)
- [x] `/agent-skills:ship`: the suite on the host and `make e2e`; then the release commit folds the spec (SPEC.md Status: implemented) and dates CHANGELOG `[0.1.0]` with a fresh `[Unreleased]`; then `make tag V=0.1.0` in the VM; owner runs `make release V=0.1.0` on the host: no Critical or Required findings; 281 tests and `make e2e` passed on the host at 7e526cf (release commit); v0.1.0 published (2026-12-13)
- [x] Owner runs the real one-liner, then `convert-to-markdown fixture.pdf` from another folder, sees `markitdown-converter:0.1.10` (Success Criterion 18), then `make uninstall`: done for the one-liner and for `make install`, each building the image; Success Criterion 16 held after each install and uninstall (2026-12-13)
- [x] All Success Criteria 1–18 met
- [x] The commit recording the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.1.0/`
