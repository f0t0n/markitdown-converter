# Todo: anyone can install, use and contribute once the repository is public (backlog B9)

Source spec: SPEC-open-source.md

Each task in a `/agent-skills:build` run follows the same steps:

1. Write a failing test first, then the code. The prose-only tasks have no test (spec, Tests): `claims-checker` checks them instead.
2. Run `code-reviewer` and `security-auditor` on the diff.
3. Make one commit.

A change a user would notice gets its `CHANGELOG.md` line under `[Unreleased]` in the same commit (spec, New Behavior 12). This todo and `tasks/plan.md` are committed first, as their own docs commit, after `code-reviewer` and `security-auditor`.

**(owner commit)** marks a task that changes a check's own file (`Makefile`, `.github/workflows/check.yml`). After review, the agent hands the owner the exact command to commit that file alone, waits until `git log -1 -- <file>` shows it, then commits the rest through the hook.

**(owner step)** marks an action only the owner takes on the host or on GitHub: a `tmp/` script, a push, a repository setting, the switch to public, `make release`. The agent writes the script, and the owner reads it before running it. Each script writes `tmp/output.txt`, prints no environment variables, tokens or credentials, and never stashes, resets or checks out.

## Phase 1: The checks

### Task 25: `REFUSE_GITLEAKS_FILES`, `make secrets-range`, `make secrets-history` and the generic messages (owner commit)

**Description:**
- **Measure first:** in a temp repo, check that gitleaks 8.30.1 passes `--log-opts="--diff-merges=first-parent …"` through to git and finds a token added only in a merge's resolution (Assumption 4). Record the result here. If it doesn't, stop and take it to the owner.
- **Build it in two slices**, each red then green, before the one owner commit: first the shared refusal and `secrets-range`, then `secrets-history` and the messages. If a review-gate report on the full diff is cut off, review each slice on its own.
- **Write the tests, red first**, in `tests/test_checks.py`, in a temp repo as the `secrets` tests do (spec, Tests):
  - nine for `secrets-range`;
  - six for `secrets-history`;
  - the two message assertions (`release:` at line ~753, `make e2e`'s `macOS host` at line ~1131).

  Each scan-finding test also asserts that the token is not in the output. Each test whose failure mode is "gitleaks passes" first asserts that gitleaks alone exits 0 there.
- **`Makefile` changes** (spec, New Behavior 8–9):
  - `REFUSE_GITLEAKS_FILES` beside `CHECK_V`, with `$@` in its message. `secrets`' first recipe line becomes it, with the same text;
  - `secrets-history`: the refusal, the `--all --diff-merges=first-parent` numstat guard with its binary notice, then gitleaks;
  - `secrets-range BASE= HEAD=`: the refusal, `rev-parse --verify --end-of-options "<rev>^{commit}"` on each argument, the numstat refusal, then gitleaks on the resolved SHAs;
  - both get `secrets`' isolation and flags, and go in `.PHONY`;
  - `e2e`'s help and the `release` refusal take the spec's wording, and the comments above `e2e:` and `release:` drop "macOS host";
  - `doctor`'s messages follow if any says "host" (today none does: `grep -n host` in its recipe confirms it at build time).
- **`CONSTRAINTS.md`, the Secrets row:** it names both targets and their commands, as the `Makefile`'s header requires each recipe to match its row (as Task 23 did). "CI" under Runs at waits for Task 26.
- **`tests/e2e/run.py`:** the refusal reads `Docker is not reachable: make e2e needs Docker running`, and the docstring drops "macOS host" where it means "with Docker".

Built 2026-12-18 (VM, git 2.53.0, gitleaks 8.30.1, GNU Make 4.4.1):
- **Assumption 4, measured first** in a temp repo whose merge resolves a conflict by adding a token. `git log -1 -p` of the merge shows no diff. `gitleaks git --log-opts="--all"` → `no leaks found`; with `--all --diff-merges=first-parent` → `leaks found: 1`. So gitleaks passes the option through, and the option is needed.
- **Red, slice 1** (the shared refusal and `secrets-range`): 11 of the 12 new tests failed with `No rule to make target 'secrets-range'`. "Fails without gitleaks" passed trivially, as it does for every target before its recipe exists.
- **Green, slice 1:** `-k secrets` → 24 passed, the 12 existing `secrets` tests included, `test_secrets_blocks_a_gitleaksignore` unchanged.
- **Red, slice 2** (`secrets-history` and the messages): all 6 history tests failed (`Nothing to be done for 'secrets-history'`; it was already in `.PHONY`). So did both `release` cases (old message) and both `e2e` cases (old `run.py` message). Each precondition (gitleaks alone exits 0 on an unreadable history, an unknown base or a missing blob; gitleaks alone misses the `-diff` and binary rows) held.
- **Green, slice 2:** `-k "secrets or release_refuses_without or e2e_refuses"` → 34 passed.
- **`make check`**, in the hook's form (`env -i PATH HOME make -f Makefile check`) → 346 passed (328 before), 8.9 s.
- **Mutations**, each run, then restored (`Makefile` diff unchanged after the run), 10 of 10 caught:
  - `secrets-range` without the `rev-parse --verify` on `BASE` → the unknown-base test fails;
  - without the numstat refusal → both binary/`-diff` cases fail; without the git-failure refusal → the missing-blob test fails;
  - its numstat without `--diff-merges=first-parent` → the binary-in-merge test fails; its scan without it → its token-in-merge test fails;
  - `secrets-history` without the guard → the unreadable-history test fails; its scan without `--diff-merges=first-parent` → its token-in-merge test fails; without `--all` → the second-branch test fails;
  - either target without `$(REFUSE_GITLEAKS_FILES)` → its `.gitleaks.toml` test fails.
- **`code-reviewer`'s Required finding:** no test bound the new targets' isolation. It is fixed with tests parametrized over both targets: a `gitleaks:allow` marker, a global textconv driver hiding the token, and `GITLEAKS_CONFIG` pointing at an allow-all config, each asserting its precondition. Two more tests cover an unknown `HEAD`, and a binary added only in a merge resolution, which the history notice lists. Eight more mutations, each run, then restored, 8 of 8 caught:
  - dropping `--ignore-gitleaks-allow`, the git config isolation or `env -u GITLEAKS_CONFIG…` from either target's gitleaks line;
  - dropping the `rev-parse --verify` on `HEAD`;
  - dropping `--diff-merges=first-parent` from the history guard.

  The whole set was re-run: 18 of 18 caught. `make check` → 354 passed, 10.2 s.
- **`security-auditor`** approved, with four Optional findings:
  - **Taken: a shallow clone.** Git shows the oldest commit of a shallow clone as having no parent, so the scans read too little. In a depth-1 clone, both scans reported `no leaks found` for a token committed one commit back (red, measured). Both targets now refuse with `<target>: this clone is shallow…`, a stricter check than the spec asks for, inside the new targets only. Two tests were added, and the mutation that drops each refusal is caught: 20 of 20 in all. `make check` → 356 passed, 11.2 s.
  - **Dropped: the shared refusal passes when `git ls-files` fails.** That is pre-existing, and fixing it changes `secrets`' behaviour, which Success Criterion 10 freezes. A git that broken also blocks the commit.
  - **Dropped: global attribute files** (not covered by `GIT_CONFIG_GLOBAL`). They can only make `secrets-range` refuse, or `secrets-history` list a file. Task 31 has the owner confirm each listed path.
  - **Dropped: `--all` skips a ref pointing straight at a blob or tree.** Only the owner can create one.
- **Host check 1** (`tmp/b9-task25-host-check.sh`, 2026-12-18T15:02Z, GNU Make 3.81, git 2.54.0 (Apple Git-157), gitleaks 8.30.1, Darwin arm64): `-k "secrets or release or e2e"` → 68 passed. `make secrets-history` on this clone → 69 commits on every ref, `no leaks found`, no binary listed. It ran before the shallow refusal, so it is re-run.
- **Host check 2** (the same script, 2026-12-18T15:06Z, the same tools), on the final working tree: `-k "secrets or release or e2e"` → 70 passed, the two shallow-clone tests included. `make secrets-history` → 69 commits, `no leaks found`, no binary listed.
- `git grep -n 'macOS host' -- Makefile tests/e2e/run.py` → only `Makefile:18`, a comment on the owner's host and VM sharing the clone. `doctor`'s recipe holds no "host", so it is unchanged.
- **Also measured for Task 31:** gitleaks 8.30.1 does not read commit messages. A token in two commit messages only, one of them on a commit with a clean file change, → `no leaks found`. Step 5's review of messages by eye is needed.

Review: `code-reviewer` (one Required finding, fixed above) and `security-auditor` (approve). The owner's `Makefile` commit is `2af9cb2`.

**Acceptance criteria:**
- [x] Every new test and the `release` message assertion fail against `a42b086`'s `Makefile` and pass with the new one. The `e2e` assertion fails against `a42b086`'s `tests/e2e/run.py` and passes with the new one. `e2e`'s help text has no test: the Success Criterion 8 grep covers it. The output is recorded here (Success Criterion 1)
- [x] Every `Makefile` mutation in Success Criterion 2 fails its named test (each run, then restored), and so does any mutation `code-reviewer` adds
- [x] `test_secrets_blocks_a_gitleaksignore` and every other existing test pass unchanged. No other recipe's logic changes (Success Criterion 10)
- [x] `git grep -n 'macOS host' -- Makefile tests/e2e/run.py` finds no user-facing message (Success Criterion 8)

**Verification:**
- [x] `make test`; `make check`, timed: within 30 s through the hook's form (Success Criterion 9), measured before the owner commit, so a slow test is fixed while the `Makefile` is still uncommitted
- [x] **(owner step)** Host check before the owner commit: a `tmp/` script runs `pytest -k "secrets or release or e2e"` from the working tree under GNU Make 3.81, then `make secrets-history` on this clone. It only reads
- [x] `security-auditor` reviews both targets (Success Criterion 11)
- [x] The owner commits `Makefile` alone with the handed-over command (as in Task 23: `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …`). Then the agent commits `tests/test_checks.py`, `tests/e2e/run.py` and `CONSTRAINTS.md` through the hook

**Dependencies:** None

**Files likely touched:** `Makefile`, `tests/test_checks.py`, `tests/e2e/run.py`, `CONSTRAINTS.md`

**Estimated scope:** L (two files of substance; it stays one task because the spec makes the `Makefile` one owner commit)

### Task 26: The CI workflow (owner commit) and the `CONSTRAINTS.md` Secrets and CI rows

**Description:**
- **(owner step)** The agent writes a `tmp/` script and the owner runs it on the host. For gitleaks 8.30.1 (linux x64, darwin arm64) and the chosen shellcheck version (linux x86_64, darwin aarch64), it downloads the tarballs and prints their SHA-256 values. It also prints the commit SHAs of the `actions/checkout` and `astral-sh/setup-uv` release tags the workflow pins. The agent reads `tmp/output.txt`.
- **`.github/workflows/check.yml`** (spec, New Behavior 7):
  - triggers: `pull_request` and `push` to `main`;
  - top-level `permissions: contents: read`, no secrets, no `pull_request_target`;
  - actions pinned to full SHAs, each with its version in a comment;
  - checkout with `persist-credentials: false` and `fetch-depth: 0`;
  - **`check`:** a matrix of `ubuntu-24.04` and `macos-15`, `timeout-minutes: 20`. It installs the tools and verifies them against the hashes written into the file, then runs `make setup` and `make check`, then `make secrets-range` (PR, the SHAs through `env:`) or `make secrets-history` (push);
  - **`e2e`:** `ubuntu-24.04`, `timeout-minutes: 30`, `make setup` then `make e2e`;
  - every `make` call has the form `env -i PATH="$PATH" HOME="$HOME" make -f Makefile --no-print-directory <target>`. `env -i` drops the step's `env:` values, so `secrets-range` gets them in `env -i`'s own list (`env -i PATH="$PATH" HOME="$HOME" BASE="$BASE" HEAD="$HEAD" make …`), not as `make` arguments, which make would expand (`security-auditor`, Task 25).
- **`CONSTRAINTS.md`:**
  - the Secrets row gains "CI" under Runs at for both targets;
  - a new CI row in "Where each check runs" reads as in New Behavior 7, with the jobs' timeouts as its Budget;
  - the Coverage row stays as it is (the owner's decision of 2026-12-18). The new CI row says diff coverage runs only in the hook: in CI `make cover` compares a clean checkout with HEAD and checks no lines.

  This adds checks and removes none.

Built 2026-12-18:
- **Pins** from the owner's `tmp/b9-task26-pins.sh` (2026-12-18T15:38Z, host):
  - SHA-256 of the gitleaks 8.30.1 tarballs (linux x64, darwin arm64), which match gitleaks' own checksums file, and of the shellcheck 0.11.0 tarballs (linux x86_64, darwin aarch64);
  - `actions/checkout` v7.0.1 = `3d3c42e5aac5ba805825da76410c181273ba90b1` and `astral-sh/setup-uv` v10.4.2 = `36300bab3f61b84e19f32b6bd26b7897f3c7e951` (lightweight tags, so commit SHAs);
  - uv 0.13.4, the VM's version.

  Each action's `action.yml` was read at the pinned commit: checkout has `fetch-depth` and `persist-credentials`, setup-uv has `version` and `enable-cache`, and both run on node24.
- **Checked by text** (PyYAML isn't in the venv): every `uses:` is a 40-hex SHA, no `run:` line holds `${{ }}`, and every `make` call has the hook's form. The install step is shellcheck-clean (`--norc -s sh`).
- **`code-reviewer`:** approve. Its one Optional finding was taken: the CI row says why the Coverage row lists CI.
- **`security-auditor`'s Required finding:** the scan ran after `make check`, which runs the PR's own tests. A fork PR changing only a test could replace `$RUNNER_TEMP/tools/gitleaks` and get a green scan over a token. Fix: the scan steps run right after the tool install, before `make setup` and `make check`, while no code of the PR has run. This reorders the spec's step 4, and the owner's commit of the workflow approves it.
- **Dropped from `security-auditor`:**
  - setup-uv's default `github-token`: the token is read-only and short-lived;
  - no written hash for the uv binary: the spec asks hashes only for gitleaks and shellcheck;
  - `[skip ci]`: it goes to Task 28.

The owner's workflow commit is `225014d`, made through the hook (356 passed).

**Acceptance criteria:**
- [x] `security-auditor` confirms everything Success Criterion 6's third bullet lists: `contents: read`, no `pull_request_target`, no secrets, SHA-pinned actions, written tool hashes, the hook's `make` form, `persist-credentials: false`, the fixed runner labels, the base and head SHAs only through `env:`, and no `${{ }}` of PR-controlled data in a `run:` line
- [x] Only `actions/checkout` and `astral-sh/setup-uv` are used (Boundaries, Ask first)
- [x] `CONSTRAINTS.md`'s rows match the workflow and the `Makefile` targets word for word where they quote a command

**Verification:**
- [x] `make check`; `make shell` (the workflow has no sh files of its own, and the step scripts are reviewed by eye)
- [x] The owner commits `.github/workflows/check.yml` alone, through the hook (no check blocks a commit holding only the workflow, confirmed with `make check` on the staged file first, so no `--no-verify`), with the handed-over command. The agent writes `CONSTRAINTS.md` only after that commit, then commits it through the hook

**Dependencies:** 25

**Files likely touched:** `.github/workflows/check.yml`, `CONSTRAINTS.md`

**Estimated scope:** M

### Checkpoint J: The checks
- [x] **(owner step)** The owner pushes `main`. On that push, `check` (ubuntu, macOS) and `e2e` pass (Success Criterion 6)
- [x] **(owner step)** The owner pushes a throwaway branch with a harmless change and opens a draft PR. `check` (ubuntu, macOS), `make secrets-range` with the PR's SHAs, and `e2e` pass (Success Criterion 6, the first PR). The owner closes it (macOS: see the evidence; owner-accepted)
- [x] **(owner step)** The owner pushes a second throwaway branch with a lint error. Its draft PR turns `check` red, then the owner closes it
- [x] Neither branch carries a token-shaped string: GitHub keeps every PR ref for good. The lint-error commit skips the hook (`--no-verify`), so before each push the owner runs `make -f Makefile secrets-range BASE=<main SHA> HEAD=<branch SHA>` and it passes (`ci-red`: not scanned before its push, a missed step; CI's `secrets-range` scanned it after the push, clean; see the evidence)
- [x] `make check` passes through the hook in the VM within 30 s (Success Criterion 9)
- [x] Review with the owner before Phase 2 (approved 2026-12-18)

  Evidence, 2026-12-18 (captured with read-only `gh run view`):
  - Push to `main`, run 50331687170 (`1ebe177`): success. Both `check` jobs: the gitleaks and shellcheck hashes `OK`, `make secrets-history` `73 commits scanned`, `no leaks found`, then `make check` `356 passed` (ubuntu 47.8 s, macOS 38.0 s). `e2e`: the image built once, every fixture converted or failed as it should, `e2e: passed`. The job log's token block shows `Contents: read` (first capture of the same run).
  - Green draft PR #1 (`ci-green`, `cfddd2f`, run 50335796572): `check (ubuntu-24.04)` and `e2e` success. `check (macos-15)` never ran a step: the owner's screenshots of the job page show two runners assigned in turn (1000000282, 1000000290), neither coming online, and the job re-queuing each time, so the owner cancelled it. The owner accepted this: macOS `check` is proven by the push run on the same workflow, which runs `secrets-history` there, not `secrets-range`; the PR path on macOS (`secrets-range` with `BASE`/`HEAD`) was never exercised, a small gap since the Makefile target is the one ubuntu ran. `gh` keeps no step log for a cancelled run; the green PR's `secrets-range` passed, since its ubuntu `check` job succeeded and the workflow runs that step first on every PR. The red PR below shows the step's output.
  - Red draft PR #2 (`ci-red`, `986da39`, run 50336100586): `check (ubuntu-24.04)` ran `make secrets-range` with `BASE`/`HEAD` from the PR (`1 commits scanned`, `no leaks found`) before `make setup`, then `make check` failed at `lint` (`Makefile:217: lint`). `e2e` passed. Its macOS job was cancelled after 15 minutes without a result, once ubuntu had failed.
  - Before pushing: `ci-green`'s commit went through the hook in the VM (356 passed), then `secrets-range` over it: `1 commits scanned`, `no leaks found`. `ci-red`'s single commit (`import os`, committed with `--no-verify`) was not scanned before its push; it was scanned only by CI's own `secrets-range` above, clean. Both PRs closed and both branches deleted; only `main` remains.
  - `make check` through the hook in the VM: 356 passed, 10.6 s wall (`time env -i PATH HOME make -f Makefile check` in this session).
  - Found on the way: the hook fails on the owner's Mac (3 `make release` tests: `git-receive-pack: command not found`), while the same tests pass there with the full environment and pass in the VM and CI. Not explained yet: logged as backlog B10; the PRs did not depend on it.

## Phase 2: Install and docs

### Task 27: The `curl` install line

**Description:**
- **Measure first:** with curl from the VM, what `releases/latest` of a public repository with no Release redirects to. The fake's no-release answer follows what GitHub does, not the guess; Task 32 checks it again after the switch.
- **`tests/fake_curl.py` and a `fake_curl` fixture in `tests/conftest.py`.** The fixture takes `fake_gh` as a parameter, so the shared state shows where it's used. The fake reads `fake_gh`'s `latest` and `releases/`, keeps its `argv.jsonl` in its own folder (not `fake_gh`'s), and matches each argv exactly (spec, Tests). `fake_gh.py`'s docstring names `fake_curl` as a second reader of its state. `FakeGh.publish` in `tests/conftest.py` builds the tarball's top folder as `markitdown-converter-{tag}/`, keeping the tag's `v`, which GitHub drops (spec, What was shown): its `--prefix` drops the `v`, so the fake serves what GitHub serves, and the `gh` tests stay green (the line strips one top folder). README's Install sentence is left to Task 29:
  - the `releases/latest` call prints `<r>/releases/tag/<latest>`, or `<r>/releases` when no release is published;
  - the archive call writes the tarball to stdout. It fails with exit 22 for an unknown tag or under `FAKE_CURL_DOWNLOAD=fail`;
  - any other argv fails loudly.
- **Five tests in `tests/test_install.py`, red first.** Each extracts the one README line holding `archive/refs/tags` and runs it with `sh -c`. They cover: install, update, a failed download then the `rm -r` hint, no release, and `v1.2.3-rc1`.
- **README, Install:** the `curl` line, word for word as in New Behavior 1, goes first. The `gh` line stays below it as the alternative.
- **`CHANGELOG.md` `[Unreleased]`, `### Added`:** "Install and update with one `curl` line, with no GitHub login (README, Install)".

**Acceptance criteria:**
- [x] The five tests fail before the README line exists and pass after it. Each checks the installed state or the refusal line, and the exact calls (Success Criterion 1)
- [x] Replacing `grep -Eqx` with the glob `v[0-9]*.[0-9]*.[0-9]*` fails the `v1.2.3-rc1` test (Success Criterion 2)
- [x] README keeps exactly one `gh release download` line, and the `gh` tests pass unchanged (Success Criterion 10)

**Verification:**
- [x] `make test`; `make check`
- [x] `security-auditor` reviews the line: protocols, including redirects in the curl that macOS and Ubuntu ship; the tag check before any write; tar extraction (Success Criterion 11)

**Dependencies:** Checkpoint J

**Files likely touched:** `tests/fake_curl.py`, `tests/fake_gh.py` (docstring), `tests/conftest.py`, `tests/test_install.py`, `README.md`, `CHANGELOG.md`

**Estimated scope:** M

**Evidence (2026-12-24, VM):**
- **No Release, measured first:** `releases/latest` of `octocat/Hello-World` and `octocat/Spoon-Knife` (public, no Release) ends at `200 …/releases` after one redirect, so the fake answers `<r>/releases`.
- **Redirect to http, measured** with curl 8.18.0 against a local server: without `--proto` curl follows it; with `--proto '=https'` it exits 1, `Protocol "http" disabled (in redirect)`. Older shipped versions (Ubuntu's, macOS's) were judged by `security-auditor` from curl's manual and source, not run.
- **Red:** the five tests failed because README held no `archive/refs/tags` line. **Green:** all five, with the three `gh` tests' bodies unchanged. `make check`: 361 passed, 16 s.
- **Mutations, each caught:** the glob for `grep -Eqx` (the `v1.2.3-rc1` test), `grep -Eq` without `-x`, `-L` dropped, `--proto` dropped from the archive call, the refusal's `false` as `true`, `mkdir -p "$d"`. Dropping `[ -f "$d/install" ]` survives: the line fails either way when `install` is missing, as on the `gh` line.
- **Reviews:** `code-reviewer` and `security-auditor` approve, no Critical, Required or Optional finding.

### Task 28: `CONTRIBUTING.md`, `SECURITY.md` and `AGENTS.md`'s outside-PR rule

**Description:**
- **`CONTRIBUTING.md`:** as in New Behavior 4. It covers:
  - how to start, the setup, and what every PR needs;
  - what CI runs, including that `e2e` can go red from upstream drift;
  - the maintainer's approval of a first-time contributor's run;
  - how a PR lands: squash-merged, and protected paths split out;
  - what not to touch, the agents note, and the licence.
- **`SECURITY.md`:** as in New Behavior 5, with private vulnerability reporting, the scope and the supported version. It has no email address.
- **`AGENTS.md`:**
  - the opening paragraph gains the contributors sentence;
  - Workflow gains one bullet holding New Behavior 6: CI green is not sufficient, review from `main` on the fetched SHA, mutations become review comments, `--match-head-commit`, the protected paths, and no ruleset. Also: a `check` run must exist for the reviewed SHA, since a `[skip ci]` head commit gets no run at all, not a red one (`security-auditor`, Task 26).

  Nothing else changes (New Behavior 11).

**Acceptance criteria:**
- [x] The three files read as in New Behavior 4–6 and 11 (Success Criterion 5)
- [x] `test_archive.py` passes with `RELEASE` unchanged: neither new file ships
- [x] No token or email address in any file (Boundaries, Never)
- [x] `claims-checker` finds the GitHub claims (the fork-PR approval default, private vulnerability reporting, `--match-head-commit`) supported by the cited pages

**Verification:**
- [x] `make check`; `git diff a42b086 -- AGENTS.md` shows only the first paragraph and the new bullet

**Dependencies:** Checkpoint J (CONTRIBUTING describes CI and `make secrets-range`)

**Files likely touched:** `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`

**Estimated scope:** M

**Evidence (2026-12-24, VM):**
- **`security-auditor`, three Required findings, fixed, then approved on a re-check.** The protected paths named "the hook", so a PR's new `.githooks/post-merge` could be merged and run on the owner's next pull; they left out `CLAUDE.md` and `.mcp.json` (a `CLAUDE.md` stops Claude Code reading `AGENTS.md`); and they left out `.gitignore` (measured: ruff reports `All checks passed!` on a tracked file with a lint error once `.gitignore` matches it). The list is now kinds with examples, and the spec's New Behavior 6 is widened to match. The owner sees this widening at Checkpoint K.
- **`code-reviewer`:** approve; its Optional finding on `make e2e`'s formats is fixed.
- **`claims-checker`:** 29 claims; every GitHub one it could open is supported. Fixed: `make e2e`'s formats, stderr also leaving the container, the hook's own index checks, the ruleset bypass. Left: README's "for people and coding agents alike" (Task 29). To click once the repository is public (Task 32): the report form's URL in `SECURITY.md`, which GitHub's docs don't give.
- **The spec says "the Security tab"; `SECURITY.md` says "Security and quality",** the name in GitHub's docs today.
- `make check`: 361 passed.

### Task 29: README Requirements and Development

**Description:**
- **Measure first:** what markitdown v0.1.10 gives for an image with no network and no LLM. Read upstream's image converter at the tag, and convert an image fixture with the dev image (`make e2e` or the CLI, via an **(owner step)** if Docker isn't in the VM). Then write the images sentence, or drop it.
- **README, a Requirements section before Install** (New Behavior 2): platforms, the tools to use it, the tools to develop it, the first build's needs, and what doesn't convert. It replaces the requirement sentences in the opening paragraph and in Install.
- **README, Development:**
  - contributors go to `CONTRIBUTING.md`, and `AGENTS.md` becomes "the owner's agent workflow";
  - `make release`'s comment drops "on the macOS host" (Objective, item 3; line 81 already says it needs `gh` logged in);
  - the Install sentence that calls `gh` logged in the way without a clone gives way to the Requirements section;
  - one sentence names the vendored agent tooling (New Behavior 3).
- **`CHANGELOG.md` `[Unreleased]`, `### Added`:** "Requirements and supported platforms in the README".

**Acceptance criteria:**
- [x] README reads as in Success Criterion 3, with Intel macOS, arm64 Linux and WSL marked untested
- [x] No claim about a platform nobody has run, beyond "untested" (Boundaries, Ask first)
- [x] `claims-checker` finds every claim supported by a file, a measurement or a cited page

**Verification:**
- [x] `make check`; `claims-checker` on README against `Makefile`, `install`, `SPEC.md` and the cited pages

**Dependencies:** Checkpoint J (README describes CI), 27 (the Requirements name the `curl` line's tools and replace the Install sentence 27 edits), 28 (README links to `CONTRIBUTING.md`, so it exists first)

**Files likely touched:** `README.md`, `CHANGELOG.md`

**Estimated scope:** S

**Evidence (2026-12-24, VM):**
- **Images, measured first** in upstream's source at `v0.1.10`: `_image_converter.py` writes only the fields it finds of a fixed list (`ImageSize`, `Title`, `DateTimeOriginal`, ...) and adds a description only with an `llm_client`, which this tool never sets; it holds no OCR. The `Dockerfile` installs exiftool. The VM can't reach Docker, so the real conversion is CI's `make e2e`, which converts `pixel.png`. No owner step was needed.
- **`code-reviewer`, one Required finding, fixed:** Requirements didn't lead to the tools for developing (Success Criterion 3); it now points to Development, the list's one home.
- **`security-auditor`:** approve; its Optional finding is taken: README says the `docker` group gives root-level access.
- **`claims-checker`:** 30 claims. Fixed: the audio reason (SpeechRecognition bundles a `flac` for x86_64 Linux, so "the image lacks `flac`" holds only on arm64; transcription needs a web service on both), `docker` without `sudo`, `grep` for a clone's install, and "every check". Left, older than this task and harmless: `--help` and `SPEC.md` still give the `flac` reason (`lib/` must not change here, Success Criterion 10); the wording on pushed tags, on which images uninstall removes, and on gitleaks 8.30 as the minimum.
- `make check`: 361 passed.

### Task 30: `LICENSE` names Eugene Naydenov

**Description:**
- `LICENSE`: `Copyright (c) 2026 Eugene Naydenov`, still MIT. `ai-library/LICENSE` is not touched.
- **`CHANGELOG.md` `[Unreleased]`, `### Changed`:** "The licence's copyright holder is Eugene Naydenov".

**Acceptance criteria:**
- [x] `git grep -n 'f0t0n' -- LICENSE` finds nothing (Success Criterion 4)
- [x] The MIT text is otherwise unchanged

**Verification:**
- [x] `make check`

**Dependencies:** None (ordered here with the docs)

**Files likely touched:** `LICENSE`, `CHANGELOG.md`

**Estimated scope:** XS

**Evidence (2026-12-24, VM):** `LICENSE` differs from `a42b086` in the holder's name only; `make check`: 361 passed.

### Checkpoint K: Ready to go public
- [x] Success Criteria 1–5 and 8–10 are met
- [x] `git diff --stat a42b086..HEAD -- lib bin install uninstall .gitattributes .githooks pyproject.toml uv.lock routewise ai-library .claude` is empty (Success Criterion 10)
- [x] `make check` passes through the hook in the VM within 30 s (Success Criterion 9)
- [x] The owner pushes `main`, and CI is green on it
- [x] Review with the owner before Phase 3 (approved 2026-12-24, with Task 28's wider protected paths)

  Evidence, 2026-12-24:
  - Push run 51574610972 (`2d5c416`): success, `check` 1m 3s and `e2e` 1m 13s, both on ubuntu (the owner's screenshot).
  - CI has no macOS job since `779308a` (the owner's decision: GitHub's macOS runners often never start, https://github.com/actions/runner-images/issues/15291). macOS: the owner's commit of `779308a` ran the hook on the Mac, 362 passed; `2d5c416` changes only docs.
  - Success Criterion 10's diff is empty. The hook in the VM took 13 to 29 s across the day, within the 30 s limit but close to it.
  - Backlog B10 (the hook failing on the Mac) is fixed in `4ddb002`: the tests started Apple's git through a link, which hid `git-receive-pack` from it.

## Phase 3: Go public, then ship

### Task 31: The pre-public host scan, then the owner makes the repository public

**Description:**
- **Measure first, in the VM:** does gitleaks 8.30.1 read commit messages? Commit a token-shaped string in a temp repo's message only, scan it, and record the result here. Step 5's review of messages relies on it. Measured 2026-12-18 during Task 25: it does not (`no leaks found`), so step 5 is the only check on messages.
- **(owner step)** The agent writes `tmp/pre-public.sh`, which runs Success Criterion 7, steps 1–4, in order. It stops at the first failure:
  1. fetch the heads, the tags and `refs/pull/*`;
  2. `git cat-file -e` on every object ID `git ls-remote origin` prints;
  3. `make secrets-history`, and its binary notice;
  4. the `gh api --paginate` activity calls for `force_push` and `branch_deletion`:
     - each `before` SHA is checked against `^[0-9a-f]{40}$` and passed after `--end-of-options`;
     - the SHAs no fetched ref holds are scanned, if the clone has them, and printed otherwise after one `git fetch origin <sha>` attempt;
     - the scan is first `git log --diff-merges=first-parent --numstat --format= <shas>` under the scan's config, stopping if git fails and listing binary rows, then gitleaks with `secrets-history`'s environment and flags, only `--log-opts` differing.

  The script runs no write on GitHub and no `make release`.
- The agent reads `tmp/output.txt` and reports each finding. Any finding stops the switch, and the owner decides.
- **The scan is the last thing before the switch:** any push after `tmp/pre-public.sh` ran (a fix for a finding included) means running it again.
- **(owner step)** Step 5: the owner reviews the commit and tag messages, issues, PR descriptions and comments, Release notes and Actions run logs.
- **(owner step)** The owner makes the repository public and turns on private vulnerability reporting.

**Acceptance criteria:**
- [x] `tmp/output.txt` shows steps 1–4 clean, or every finding settled by the owner (Success Criterion 7)
- [x] The owner confirms each binary path listed in step 3's notice or step 4's numstat, since gitleaks can't read them
- [x] The owner confirms step 5, the switch and private vulnerability reporting

**Verification:**
- [x] `security-auditor` reviews `tmp/pre-public.sh` before the owner runs it: no credential printed, the SHA check before use, step 4's numstat guard and isolated environment, and read-only apart from the fetches

**Dependencies:** Checkpoint K

**Files likely touched:** `tmp/pre-public.sh` (gitignored, not committed)

**Estimated scope:** S

**Done 2026-12-24:**
- `security-auditor` found one Required finding in `tmp/pre-public.sh` (a failed `sort` could still end in CLEAN), fixed and re-approved before the owner ran it.
- The owner's run on the Mac, for `main` at `470907b`: 8 refs on GitHub, all in the clone; 84 commits scanned, `no leaks found`; no binaries; no force-pushes; 2 deleted branches (`ci-red`, `ci-green`), both held by their PR refs. `RESULT: CLEAN`.
- The owner did step 5, made the repository public and turned on private vulnerability reporting. Confirmed from the VM without a login: GitHub's API answers `public` and `"enabled": true`.

### Task 32: The post-public check, then fold the spec and release v0.2.0

**Description:**
- **(owner step)** A `tmp/` host check, which reads only, apart from the install (Success Criterion 7, After):
  - the README `curl` line, run verbatim, installs v0.1.1 on the Mac, and a re-run reports `installed v0.1.1 (was v0.1.1)` with no build;
  - the same line works in a throwaway Linux container with Docker;
  - `releases/latest` and the tag tarball answer without login;
  - the report form linked in `SECURITY.md` opens for a logged-in user;
  - a public repository of the owner's with no Release redirects `releases/latest` to `/releases`. If it doesn't, the fake and test 4 follow what it does, as a fix before the release.
- **Fold** (Success Criterion 12):
  - `SPEC.md`: Decision 11 gains path C; Install gets its table row and README line; Commands gets the targets; Testing Strategy and Out of Scope are updated. Audio's reason becomes README's (no network for the web service that transcribes it), not New Behavior 2's `flac` one (Task 29);
  - `SPEC-open-source.md`: `Status: implemented`;
  - `tasks/backlog.md`: row B9 is removed;
  - `CHANGELOG.md`: `[Unreleased]` becomes `## [0.2.0] - <date>`, with a fresh empty `[Unreleased]` above it.
- **(owner step)** On the Mac, on the fold's commit: `make check` and `make e2e` pass (CONSTRAINTS.md, SHIP row; CI has no macOS job).
- `make release-check V=0.2.0`, then `make tag V=0.2.0`. The agent hands over the printed command.
- **(owner step)** `make release V=0.2.0`, then the README `curl` line on the Mac installs v0.2.0.

**Acceptance criteria:**
- [x] The post-public check passes, or the fake is fixed to match GitHub first
- [x] `SPEC.md`, `tasks/backlog.md` and `SPEC-open-source.md` read as in Success Criterion 12. `git grep -n 'B9' -- SPEC.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing
- [x] v0.2.0 is a GitHub Release, and the `curl` line installs it on the host

**Verification:**
- [x] `make check`; `make release-check V=0.2.0`
- [x] `claims-checker` checks the `SPEC.md` changes against the `Makefile`, README and tests

**Dependencies:** 31

**Files likely touched:** `SPEC.md`, `SPEC-open-source.md`, `tasks/backlog.md`, `CHANGELOG.md`

**Estimated scope:** M

**Post-public check, 2026-12-24** (`tmp/post-public.sh`, run by the owner; Docker 29.10.1):
- README's `curl` line, verbatim, on the Mac (Darwin arm64) and in a throwaway `docker:28-dind` container (Linux aarch64): v0.1.1 installed and its image built; the re-run printed `installed v0.1.1 (was v0.1.1)` with no build; a CSV converted to a Markdown table.

Checked separately, not by that script:
- From the VM, without a login: `releases/latest` answers 200 with v0.1.1's page, the tag tarball downloads, and it holds only what a release ships.
- By the owner, in a browser, logged in: the report form opens.
- From the VM: a public repository of the owner's with no Release (`f0t0n/claude-mem`) redirects `releases/latest` to `/releases` (200), as `tests/fake_curl.py` assumes.

**Released 2026-12-24:**
- `claims-checker` checked the fold: 25 claims, 5 problems, all fixed before the commit (`03d6858`).
- After the fold, at the owner's request, the README was rewritten for newcomers (`4802063`, `aa621ac`), with a banner, badges and `tests/coverage_badge.py`. `code-reviewer` and `security-auditor` approved both commits.
- On the Mac, at `aa621ac`, CI green: `make check` (367 passed) and `make e2e` passed, then `make release V=0.2.0` pushed the tag and created the Release.
- From the VM, without a login: `releases/latest` is v0.2.0, not a draft; GitHub's `main` is `aa621ac`; the tarball holds only what a release ships.
- The owner, given README's `curl` line for it, reported v0.2.0 installed on the Mac and `convert-to-markdown --help` running. In the VM, the same line, with the real download and a fake Docker, printed `installed v0.2.0 (was v0.1.1)`.

### Checkpoint L: Complete
- [x] All Success Criteria 1–12 of SPEC-open-source.md are met, but for the hook's time below (Criterion 9)
- [x] `make check` passes through the hook in the VM within 30 s: **not always.** On 2026-12-24 its tests alone took 14 to 38 s. The owner accepted this for v0.2.0; backlog B11 is the fix
- [x] Approved by the owner, 2026-12-24. Review with the owner. The commit that records the owner's approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/open-source/`
