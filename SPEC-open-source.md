# Spec Delta: anyone can install, use and contribute once the repository is public (backlog B9)

Status: implemented 2026-12-24 (v0.2.0; folded into `SPEC.md`). Approved by the owner 2026-12-16. Proposed 2026-12-14. Revised 2026-12-16 after `software-architect`'s first review (one Critical, six Required and five Optional findings, all folded in; the owner's answers of 2026-12-16 settled its three open decisions), again after its second review (no Critical; six Required and four Optional findings, all folded in) and its third (one Required, four Optional, all folded in). Its fourth review approved, and its two Optional findings are folded in. Widened 2026-12-24 during Task 28, after `security-auditor`: the protected paths (New Behavior 6) also cover all of `.githooks/`, `.gitignore` and `.ignore`, and any agent instruction file. Changed 2026-12-24 at the owner's request: CI runs on ubuntu only, since GitHub's macOS runners often never start (https://github.com/actions/runner-images/issues/15291); macOS is checked by `make check` and `make e2e` on the owner's Mac, before each release, and by `make check` after an outside PR is merged; contributors on a Mac must run CI's steps there before opening a PR (`CONTRIBUTING.md`). Where the text below still says `macos-15`, a matrix or both `check` jobs, this replaces it. Release: v0.2.0. Size L (`tasks/backlog.md`).

## Objective

The repository is about to turn public. Today only its owner can install it from the README or work on it as documented. A stranger hits these walls:

1. **Install needs `gh` logged in.** The README line runs `gh release view` and `gh release download`, and `gh` refuses every API call until `gh auth login`, public repo or not.
2. **The README doesn't say what a machine needs.** There is no platform statement. The requirements line ("only Docker and Python 3.11 or newer") leaves out:
   - `tar`, and `curl` or `gh`;
   - `git`, for a clone;
   - a running Docker daemon, and on Linux the `docker` group or rootless Docker;
   - network access and about 1 GB of disk at the first build.

   It also doesn't say that audio doesn't convert.
3. **Contributor docs assume the owner's setup.** `AGENTS.md` (the owner's agent workflow: the sbx VM, the macOS host, owner commits, routewise and ai-library agents) is presented as "the rules, for people and coding agents alike". There is no `CONTRIBUTING.md`, and nothing says how an outside pull request lands. `make e2e` says "macOS host only" and `make release` says "run on the macOS host", where each means "needs Docker running" and "needs `gh` logged in".
4. **Nothing checks a pull request.** There is no CI, although `CONSTRAINTS.md` already lists "CI" under Runs at for lint, format, complexity, types, tests and coverage. Nothing has scanned the full history and every ref for secrets before publishing, and publishing can't be undone.
5. **The vendored agent tooling is unexplained.** That is `routewise/`, `ai-library/`, `.claude/`, `ROUTING-BINDING.md` and `logs/`.
6. **`LICENSE` names the holder `f0t0n`.** The owner wants `Eugene Naydenov`, MIT.
7. **There is no `SECURITY.md`.**

After this change, a stranger with a Mac or a Linux machine:
- finds the requirements in the README;
- installs with one `curl` line, with no account or token;
- can report a vulnerability privately;
- can open a pull request that CI checks with the hook's own checks (lint, format, types, tests, shellcheck, the `.gitleaks*` refusal), plus a gitleaks scan and a binary refusal over the PR's commits. Diff coverage stays a hook-only check (Out of Scope).

The owner sees the full history scanned clean before making the repository public. The owner's own workflow (`AGENTS.md`, the hook, the review gate, owner commits, `make release`) is unchanged.

The trigger: the owner asked for this on 2026-12-14, before making the repository public.

## What was shown

**2026-12-14, VM, curl 8.x, no GitHub login:**

| Request | Result |
|---|---|
| `curl -sS -o /dev/null -L --proto '=https' -w '%{http_code} %{url_effective}' https://github.com/f0t0n/routewise/releases/latest` (a public repo of the owner's with Releases) | `200 https://github.com/f0t0n/routewise/releases/tag/v0.5.1` |
| The same for `microsoft/markitdown` | `200 …/releases/tag/v0.1.10` |
| `curl -fsSL --proto '=https' https://github.com/microsoft/markitdown/archive/refs/tags/v0.1.0.tar.gz \| tar -tz` | one top folder, `markitdown-0.1.0/` (GitHub drops the tag's `v`), so `--strip-components=1` applies as with `gh` |
| The same two requests for `f0t0n/markitdown-converter` and `f0t0n/ai-library` (private) | `404`: nothing here can be measured until the repository is public (Success Criterion 7) |

**2026-12-16, VM, read-only.** The full-history scan the Critical finding asked for, ahead of its Success Criterion:

| Check | Result |
|---|---|
| Local refs | `refs/heads/main`, `refs/remotes/origin/main`, `refs/tags/v0.1.0`, `refs/tags/v0.1.1` |
| `gitleaks git --redact --no-banner --ignore-gitleaks-allow --log-opts=--all`, with `make secrets`' isolation | 66 commits, ~1.25 MB, `no leaks found` |
| Binary rows in `git log --all --numstat` (scan config) | none |

Checkpoint A of v0.1.0 already proved on the host that GitHub's tag tarball honours `.gitattributes` `export-ignore` (SPEC.md, Install). `gh release download --archive=tar.gz` serves that same tarball. `.gitattributes` is an allowlist, so `CONTRIBUTING.md`, `SECURITY.md` and `.github/` stay out of releases with no edit.

## Current Behavior

- **Install** (`SPEC.md`, Install, update, uninstall; Decision 11): there are two ways in, A (a clone: `make install`) and B (the README `gh` line). The spec already allows that "if the repo turns public, README may add a `curl -fsSL --proto '=https'` line".
- **README:** the requirements are in one sentence of its opening paragraph and one in Install. Development points to `AGENTS.md` as the rules for everyone.
- **Makefile:**
  - `e2e`'s help reads `macOS host only: …`, and `tests/e2e/run.py` refuses with `Docker is not reachable: make e2e runs on the macOS host with Docker running`;
  - `release` refuses with `release: run on the macOS host with gh logged in`;
  - `tests/test_checks.py` asserts both strings;
  - `secrets` scans only the index (`gitleaks git --pre-commit --staged`), after the `.gitleaks*` refusal and the B8 guard.
- **The hook** runs `env -i PATH HOME [GIT_INDEX_FILE] make -f Makefile check`, and refuses a `GNUmakefile` or `makefile`, which make would read first (`.githooks/pre-commit`).
- **`LICENSE`:** MIT, `Copyright (c) 2026 f0t0n`.
- **Missing:** no `CONTRIBUTING.md`, no `SECURITY.md`, no `.github/`.

## New Behavior

1. **Path C, a `curl` install line, shown first in the README.** Path B (`gh`) stays, below it, as the alternative for anyone who has `gh` or if the repository ever goes private again. The `curl` line is:

   ```sh
   r=https://github.com/f0t0n/markitdown-converter; u=$(curl -fsSL --proto '=https' -o /dev/null -w '%{url_effective}' "$r/releases/latest") && t=${u##*/} && { printf '%s\n' "$t" | grep -Eqx 'v[0-9]+\.[0-9]+\.[0-9]+' || { echo "no release found at $r" >&2; false; }; } && d="$HOME/.local/share/convert-to-markdown.new" && mkdir -p "${d%/*}" && { mkdir "$d" || { echo "a leftover from an earlier try: rm -r '$d', then run this again" >&2; false; }; } && curl -fsSL --proto '=https' "$r/archive/refs/tags/$t.tar.gz" | tar -xz --strip-components=1 -C "$d" && [ -f "$d/install" ] && "$d/install" "$t"
   ```

   - **Newest tag:** it comes from the redirect of `releases/latest`, the newest non-draft, non-prerelease Release, which `make release` creates for every tag. No API call is made, so GitHub's unauthenticated rate limit doesn't apply.
   - **Bad answers are refused before any write:** the tag must match the installer's exact pattern, `^v[0-9]+\.[0-9]+\.[0-9]+$` (step 1), before `mkdir`. That refuses:
     - a failed request (`-f`);
     - a redirect to `/releases` when the repository has no Release yet (the likely answer; measured in Success Criterion 7);
     - `v1.2.3-rc1` and other near misses, which a glob would pass, leaving `DEST.new` behind for the installer to refuse.
   - **HTTPS only:** `--proto '=https'` on both calls. `-L` follows GitHub's HTTPS redirects to `codeload.github.com`. `security-auditor` confirms that the curl macOS and Ubuntu ship refuses a redirect to any other protocol (Success Criterion 11).
   - **Unchanged from path B:** the rest is path B's line word for word. That covers the staging folder, the leftover refusal with its `rm -r` hint, the `[ -f "$d/install" ]` check (no `pipefail`, and macOS tar accepts empty input) and running `install <tag>`.
   - **Credentials:** nothing on the command line carries a credential, and the line needs none.
   - **Same installer, same result:** both lines run the same `install`, so an installation made either way is the same. Re-running either updates.

2. **README, a Requirements section** before Install, replacing the requirement sentences. It covers:
   - **Platforms:**
     - macOS on Apple Silicon with Docker Desktop: tested end to end by the owner on a Mac before each release; not in CI (GitHub's macOS runners often never start).
     - macOS on Intel: expected to work, untested.
     - Linux (x86_64): CI runs the checks and the end-to-end conversion against real Docker. arm64 Linux is expected to work and is untested.
     - Windows: only inside WSL 2 with Docker, and untested.
   - **To use it:**
     - Docker, with the daemon running. On Linux, the user must be in the `docker` group, or use rootless Docker. The tool calls only the `docker` CLI; Docker-compatible runtimes (Colima, OrbStack, Podman's `docker`) are untested.
     - Python 3.11 or newer, or uv.
     - `curl`, `tar` and `grep`, or `gh`, for the install line; `git` and GNU make for a clone.
     - The first build needs GitHub and PyPI, a few minutes and about 1 GB of disk.
   - **What doesn't convert:**
     - Audio, because upstream's image lacks `flac` (Decision 4).
     - Images give metadata only: there is no OCR or description, since the container has no network and no LLM. The plan verifies this sentence against markitdown v0.1.10 before writing it, or drops it.

3. **README, Development:** it points contributors to `CONTRIBUTING.md`. `AGENTS.md` becomes "the owner's agent workflow". One sentence names the vendored agent tooling (`routewise/`, `ai-library/`, `.claude/`, `ROUTING-BINDING.md`, `logs/`): the tooling the owner's coding agents use, not needed to use or contribute, and never edited by hand.

4. **`CONTRIBUTING.md`** (new; not shipped in releases) says:
   - **How to start:** open an issue first for anything bigger than a fix; then a pull request against `main`.
   - **Setup:** the dev tools (README, Development), `make setup`, and `git config core.hooksPath .githooks`.
   - **What every PR needs:**
     - the hook green: `make check`, and never `--no-verify`;
     - a failing test before the code;
     - a `CHANGELOG.md` line under `[Unreleased]` for a change a user would notice;
     - no binary files and no secrets;
     - rebased onto `main`, not merged with it (a merge of `main` brings its owner-committed binaries into the PR's range scan).
   - **What CI runs:** see item 7. A maintainer must approve a first-time contributor's run (GitHub's default for public repositories; `claims-checker` checks the sentence).
   - **How a PR lands:** see item 6. PRs are squash-merged. A PR that changes a protected path (item 6) is reviewed, and that part is committed by the maintainer, so the contributor is asked to split it out.
   - **What not to touch:** don't edit the vendored folders or `CONSTRAINTS.md`'s thresholds.
   - **Agents:** `AGENTS.md` is optional reading for contributors, and their own agents may follow it.
   - **Licence:** contributions are under the MIT licence.

5. **`SECURITY.md`** (new; not shipped) says:
   - report a vulnerability through GitHub's private vulnerability reporting (the Security tab, "Report a vulnerability"), never in a public issue;
   - what is in scope: the command, the installer, the install lines, and the image's isolation (`--network none`, stdin and stdout only);
   - the supported version: the newest release.

   No email address appears. The owner turns on private vulnerability reporting when making the repository public (Success Criterion 7).

6. **How an outside PR lands**, a new short item in `AGENTS.md` Workflow (the owner's answer of 2026-12-16):
   - **CI green is necessary, not sufficient.** `pull_request` runs the PR's own workflow and `Makefile`, so CI can't vouch for a PR that edits a check's own file.
   - **Review first, from `main`:** before merging, the owner runs `code-reviewer` and `security-auditor` on the PR's diff, with the review gate's bar for findings.
     - **Getting the diff:** the owner runs `git fetch origin pull/N/head` on the host and records `sha=$(git rev-parse FETCH_HEAD)` in `tmp/output.txt`. The session then runs `git diff main...<sha>`. One fetch gives both the diff and the SHA, so they can't describe different heads.
     - **The session stays on a `main` checkout** and never checks out the PR branch, so the PR's `AGENTS.md` and agent files never load into the session that judges it.
     - **A PR's code runs only in CI,** never on the host or in the VM. So for an outside PR, `code-reviewer`'s mutation suggestions are not run. Each becomes a review comment asking for the missing test, and the PR isn't merged until CI is green with that test.
   - **Squash-merge exactly what was reviewed:** the owner merges with `gh pr merge N --squash --match-head-commit <reviewed SHA>`, which GitHub refuses if the head has moved. A new head means a new review.
   - **Protected paths:** a PR's change to any of these is not merged from the PR. The owner reviews it and commits it alone (CONSTRAINTS.md, Floor), and the contributor drops it from the PR:
     - the checks' own files: `.githooks/`, the `Makefile`, `.github/`, `pyproject.toml`, `uv.lock`, `.gitattributes`, `CONSTRAINTS.md`;
     - any file that configures one of the checks' tools or hides files from one (`.gitignore`, `.ignore`), existing or new, at any depth. That covers `ruff.toml`, `.ruff.toml`, `pyrightconfig.json`, `pytest.ini`, `.coveragerc`, `setup.cfg`, `tox.ini`, `uv.toml`, `.python-version`, `.shellcheckrc`, any `.gitattributes`, and a `GNUmakefile` or `makefile`;
     - any file a coding agent loads as instructions or configuration, existing or new, at any depth (`CLAUDE.md`, `CLAUDE.local.md` and `.mcp.json` included), and the owner's agent tooling: `AGENTS.md`, `.claude/`, `routewise/`, `ai-library/`, `routewise.toml`, `ai-library.toml`, `ROUTING-BINDING.md`.
   - **No branch ruleset requiring checks on `main`:** it would refuse `make release`'s direct push. The fork-PR approval setting stays at GitHub's default.

7. **CI, `.github/workflows/check.yml`** (new; an owner commit, as a check's own file). It runs on `pull_request` and on `push` to `main`. It uses:
   - `permissions: contents: read` at the top level, no secrets, never `pull_request_target`;
   - every action pinned to a full commit SHA, with its version in a comment;
   - `persist-credentials: false` on checkout, and fixed runner labels (`ubuntu-24.04`, `macos-15`, arm64), not `-latest`.

   Every `make` call has the hook's form, `env -i PATH="$PATH" HOME="$HOME" make -f Makefile --no-print-directory <target>`, so a PR's own `GNUmakefile` or `makefile` can't replace the checks. The workflow has two jobs:
   - **`check`**, a matrix of `ubuntu-24.04` and `macos-15`, the latter for the BSD tools and GNU Make 3.81, with `timeout-minutes: 20`. Steps:
     1. Checkout, with full history (`fetch-depth: 0`).
     2. Install the tools. gitleaks at the VM's version (8.30.1), its tarball checked against the SHA-256 written into the workflow for each platform (linux x64, darwin arm64), not read from the release's own checksums file. shellcheck at a pinned version, its tarball checked the same way. uv through `astral-sh/setup-uv`, pinned.
     3. `make setup`, then `make check`. In CI the staged-only parts (`binaries`, `secrets`' index scan) see an empty index. Their refusals still run; in particular, `secrets` still refuses a committed `.gitleaks.toml` or `.gitleaksignore`.
     4. The commit scan (item 8): `make secrets-range BASE=<PR base SHA> HEAD=<PR head SHA>` on a pull request; `make secrets-history` on a push to `main`. The SHAs reach the step through `env:` (`github.event.pull_request.base.sha`, `.head.sha`), never as `${{ }}` inside a `run:` line. Nothing the PR author controls (branch name, title, body) is ever interpolated into a `run:` line.
   - **`e2e`**, on `ubuntu-24.04`, with `timeout-minutes: 30`: `make setup`, then `make e2e` against the runner's Docker. It needs network, and a red run can come from upstream's unpinned dependencies (Decision 5), the same drift a user would hit.

   `CONSTRAINTS.md`: the Secrets row gains the two targets with "CI" under Runs at, and a new CI row reads "every PR and push to `main`: `make check` on ubuntu and macOS, `make secrets-range` (PR) or `make secrets-history` (push), `make e2e` on ubuntu". This adds checks and removes none.

8. **Two `Makefile` targets for scanning commits** (owner commit). Each check has one home and one set of tests, and the flags stay next to `secrets`' (Makefile:1-3, CONSTRAINTS.md:3). Both use `secrets`' isolation (`env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1`, plus the exported `GIT_NO_REPLACE_OBJECTS`) and `--redact --no-banner --ignore-gitleaks-allow`.
   - **The shared refusal:** today's `.gitleaks*` refusal (Makefile:150-155) moves into one recipe-line variable, `REFUSE_GITLEAKS_FILES`, defined beside `secrets` the way `CHECK_V` is (Makefile:26-27), with `$@` in its message. `secrets`, `secrets-history` and `secrets-range` each start with it. That gives one list of the files that switch gitleaks off, so a name added later reaches all three targets. `secrets`' behaviour and message text are unchanged (`test_secrets_blocks_a_gitleaksignore` stays green).
   - **`make secrets-history`**, in order:
     1. the shared refusal;
     2. a guard under the scan's config: `git log --all --diff-merges=first-parent --numstat --format=`. If git fails, it refuses with `secrets-history: git cannot read the history without global config, so gitleaks would scan nothing`; gitleaks passes when its own git call fails (`SPEC-diff-config.md`). Binary rows are printed as a notice (`secrets-history: binary in history, unread by gitleaks:` and the paths) without refusing, since the owner's binary commits on `main` are allowed (CONSTRAINTS.md, Floor). This notice is also Success Criterion 7's listing;
     3. gitleaks with `--log-opts="--all --diff-merges=first-parent"`. That is every commit on every ref, merges included, with the content a merge resolution adds shown against its first parent.

     CI runs it on each push to `main` (a small repo, a few seconds), so there is no `before..after` arithmetic and no blind spot after a force-push. The owner runs it before going public (Success Criterion 7).
   - **`make secrets-range BASE=<rev> HEAD=<rev>`**, for a PR. In order:
     1. the shared refusal;
     2. both arguments are given, and each resolves once with `git rev-parse --verify --end-of-options "<rev>^{commit}"`. Otherwise it refuses with `secrets-range: <rev> is not a commit in this clone, so gitleaks would scan nothing`. Steps 3 and 4 use only the resolved SHAs, so what is checked is what is scanned;
     3. `git log --numstat --format= --diff-merges=first-parent <base>..<head>`, under the scan's config. If git fails, it refuses with `secrets-range: git cannot read the PR's commits without global config, so gitleaks would scan nothing`. A `-` row refuses, naming the paths (`secrets-range: these are binary in the PR's commits, or in main merged into them, so gitleaks can't read them; rebase onto main rather than merging it in`). An outside PR never adds a binary or a `-diff` line that hides text, because no hook ran on it;
     4. gitleaks with `--log-opts="--diff-merges=first-parent <base>..<head>"`.

   No other recipe's logic changes. `secrets`' first recipe line becomes `$(REFUSE_GITLEAKS_FILES)`, with the same text, and `.PHONY` gains the two targets.

9. **Generic messages** (`Makefile`, the same owner commit; `tests/e2e/run.py`):
   - `e2e`'s help becomes `needs Docker running: remove every dev image, then build and convert every fixture with real Docker`;
   - its refusal becomes `Docker is not reachable: make e2e needs Docker running`;
   - `release`'s refusal becomes `release: needs gh installed and logged in (gh auth login)`;
   - the comments above `e2e:` and `release:` drop "macOS host" where they mean "with Docker" or "with `gh`";
   - the two assertions in `tests/test_checks.py` follow, as does `make doctor`'s wording if it says "host".

10. **`LICENSE`:** MIT, `Copyright (c) 2026 Eugene Naydenov`. The vendored `ai-library/LICENSE` is not edited (vendored; its holder changes upstream).

11. **`AGENTS.md`:**
    - its opening paragraph gains "This is the owner's agent workflow; contributors start at `CONTRIBUTING.md`.";
    - Workflow gains a new bullet holding item 6.

    The rest is unchanged.

12. **Release v0.2.0** (MINOR: a new install path is a feature; the owner's answer of 2026-12-16). The installed copy's `README.md` and `LICENSE` then match. `CHANGELOG.md` `[Unreleased]` gets:
    - under `### Added`: "Install and update with one `curl` line, with no GitHub login (README, Install)" and "Requirements and supported platforms in the README";
    - under `### Changed`: "The licence's copyright holder is Eugene Naydenov".

    `CONTRIBUTING.md`, `SECURITY.md`, CI and the two scan targets are not shipped and get no line.

### Tests (written first)

- **`tests/fake_curl.py` and a `fake_curl` fixture** in `tests/conftest.py`. It reads the `fake_gh` fixture's state (`latest`, `releases/<tag>.tar.gz`), so one `publish` serves both lines, and logs to its own `argv.jsonl`. Like `fake_gh.py`, it matches each call's argv exactly:
  - `curl -fsSL --proto =https -o /dev/null -w %{url_effective} <r>/releases/latest` prints `<r>/releases/tag/<latest>`. With no Release it prints `<r>/releases`, GitHub's likely redirect. Any other argv, `-L` dropped included, fails, so test 1 catches a dropped flag;
  - `curl -fsSL --proto =https <r>/archive/refs/tags/<tag>.tar.gz` writes that tarball to stdout. It fails (exit 22, nothing on stdout) for an unknown tag, or under `FAKE_CURL_DOWNLOAD=fail`;
  - any other argv fails loudly.
- **New tests in `tests/test_install.py`**, next to the `gh` line's. The `curl` line is extracted from README as written (the one line holding `archive/refs/tags`) and run with `sh -c`:
  1. it installs the newest release: `INSTALLED`, the link, one build, `installed vX.Y.Z`, and the exact two calls;
  2. a second run updates, with one build, and prunes;
  3. a failed download leaves an empty `DEST.new`, and the next run gives the `rm -r` hint;
  4. no Release (the redirect to `/releases`) refuses with `no release found` before `DEST.new` exists, with no download and no build;
  5. a `latest` of `v1.2.3-rc1` refuses the same way.
- **New tests in `tests/test_checks.py`** for item 8, in a temp repo as the `secrets` tests do:
  - `secrets-range`:
    - a token committed inside the range is found (`assert_leak_found`);
    - a clean range passes;
    - a token added only in a merge's conflict resolution is found;
    - a missing `BASE` (an unknown SHA) refuses with its line, with a precondition that gitleaks alone exits 0 there;
    - a binary file or a `-diff` attribute hiding a token in the range refuses with its line;
    - a binary added only in a merge's resolution refuses with its line;
    - a missing blob in the range refuses with step 3's git-failure line, with a precondition that gitleaks alone exits 0 there;
    - a committed `.gitleaks.toml` is refused;
    - gitleaks missing fails.
  - `secrets-history`:
    - a token on a second branch, not `main`, is found;
    - a token added only in a merge's resolution on `main` is found;
    - a clean history passes, and a committed binary is listed in the notice without failing;
    - git can't read the history (a missing object) refuses with the guard's line, with a precondition that gitleaks alone exits 0 there;
    - a committed `.gitleaks.toml` is refused;
    - gitleaks missing fails.

  Each scan-finding test also asserts that the token is not in the output (`--redact`).
- **Messages:** the two message assertions in `tests/test_checks.py` change with item 9, red first against today's `Makefile`.
- **Existing tests:** the `gh` line's tests stay as they are; README keeps exactly one line with `gh release download`. `test_archive.py`'s `RELEASE` set doesn't change.
- **No tests** for the prose files or the workflow file. The first CI runs are the workflow's test (Success Criterion 6).

### Commits

As in `SPEC-diff-config.md`: the agent writes the failing tests and prepares the owner's files. After `code-reviewer` and `security-auditor`, the owner commits each check file alone with the command the agent hands over: the `Makefile` (both targets and the messages), and `.github/workflows/check.yml`, each in its own commit. The agent commits everything else through the hook. The workflow may land while the repository is still private; a run costs a few minutes of the free private allowance. Task numbers continue from Task 25, checkpoints from J.

## Success Criteria

1. The five `curl` line tests fail before the change (the line isn't in README) and pass after it. The `secrets-range`, `secrets-history` and message tests are red against today's `Makefile` and green after the owner's commit. Each checks the installed state or the finding or refusal line, not only the exit code.
2. Mutations the tests catch (each run, then restored):
   - dropping `secrets-range`'s `rev-parse --verify` check fails the missing-`BASE` test;
   - dropping its numstat refusal fails the binary test, and dropping its git-failure refusal fails the missing-blob test;
   - dropping `--diff-merges=first-parent` from its numstat call fails the binary-in-merge test;
   - dropping it from its gitleaks call fails its token-in-merge test;
   - dropping `secrets-history`'s guard fails its unreadable-history test;
   - dropping `--diff-merges=first-parent` from its gitleaks call fails its token-in-merge test;
   - dropping `--all` from it fails the second-branch test;
   - dropping `$(REFUSE_GITLEAKS_FILES)` from either new target fails its `.gitleaks.toml` test;
   - replacing the `curl` line's `grep -Eqx` with the glob `v[0-9]*.[0-9]*.[0-9]*` fails the `v1.2.3-rc1` test.
3. README, in a Requirements section above Install, states the platforms (Intel as untested), the tools for using and for developing, the first build's needs, and what doesn't convert, as in New Behavior 2. It shows the `curl` line first and the `gh` line as the alternative, and points contributors to `CONTRIBUTING.md`. `claims-checker` finds every claim supported by a file, a measurement or a cited page.
4. `LICENSE` reads MIT with `Copyright (c) 2026 Eugene Naydenov`. `git grep -n 'f0t0n' -- LICENSE` finds nothing.
5. `CONTRIBUTING.md`, `SECURITY.md` and `AGENTS.md`'s new paragraph and Workflow item read as in New Behavior 4–6 and 11. `git archive HEAD` still holds exactly `RELEASE` (`test_archive.py`).
6. CI:
   - on the first PR after the workflow lands, and on the next push to `main`, both `check` jobs and `e2e` pass;
   - a draft PR from a throwaway branch with a lint error turns `check` red (a branch push alone runs nothing). There is no fake-token PR: GitHub keeps every PR's ref for good, and a token-shaped string there would block Success Criterion 7. The `test_checks.py` tests prove the scan finds a token;
   - the workflow has `contents: read`, no `pull_request_target`, no secrets, SHA-pinned actions, written tool hashes, and the hook's `make` form, all confirmed by `security-auditor`.
7. **Before the owner makes the repository public**, a `tmp/` host script (the host and the VM share the clone, Makefile:18-19). In order:
   1. `git fetch origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' '+refs/pull/*:refs/remotes/origin-pull/*'`. This brings in the PR refs GitHub keeps for good, which a normal fetch skips.
   2. Every object ID `git ls-remote origin` prints passes `git cat-file -e`, so nothing on GitHub is missing from the clone (object IDs, not only ref names).
   3. `make secrets-history` passes. Its `--all` now covers the PR refs, and its notice lists the binary rows for the owner.
   4. **Commits GitHub dropped from a ref but still serves by SHA** (and lists publicly in the repository's Activity view), taken from GitHub's own record, not from memory:
      - the script lists them with `gh api --paginate 'repos/f0t0n/markitdown-converter/activity?activity_type=force_push'`, and the same with `activity_type=branch_deletion`;
      - each `before` SHA must match `^[0-9a-f]{40}$` and is passed after `--end-of-options`; for each one no ref fetched in step 1 still holds (a deleted PR branch is still held by its `refs/pull/N/head`), it checks `git cat-file -e <sha>`;
      - the ones the clone holds are scanned: first `git log --diff-merges=first-parent --numstat --format= <shas>` under the scan's config, stopping if git fails; then gitleaks with `secrets-history`'s environment and flags, only `--log-opts="--diff-merges=first-parent <shas>"` differing;
      - the ones it doesn't hold, the SHAs printed, go to the owner after one `git fetch origin <sha>` attempt. The owner can ask GitHub Support to purge them before the switch.
   5. The owner looks over the commit and tag messages (gitleaks reads diffs, not messages; the plan measures this for 8.30.1), the issues, PR descriptions and comments, Release notes and Actions run logs, which also turn public with the switch, for anything that shouldn't.

   Any finding stops the switch, and the owner decides. A history rewrite would reopen Assumption 5. Measured ahead on 2026-12-16 over the local refs (What was shown): clean, with no binaries.

   **After** the switch and turning on private vulnerability reporting, a `tmp/` host check (it reads only, apart from the install it is asked to do):
   - the README `curl` line, run verbatim on the Mac, installs the newest Release. A re-run reports `installed vX.Y.Z (was vX.Y.Z)` with no build;
   - the same line installs on Linux, in a CI step or a throwaway container with Docker;
   - `releases/latest` and the tag tarball answer without login;
   - a public repository with no Release (any of the owner's) redirects `releases/latest` to `/releases`, as the fake assumes; if it doesn't, the fake and test 4 follow what it does.
8. `git grep -n 'macOS host' -- Makefile tests/e2e/run.py` finds no user-facing message (comments that describe the owner's host check may stay).
9. `make check` passes through the hook in the VM within 30 s (CONSTRAINTS.md, Hook duration).
10. What must NOT change:
    - `lib/`, `bin/`, `install`, `uninstall`, `.gitattributes`, `.githooks/pre-commit`, `pyproject.toml` and `uv.lock`;
    - every existing `Makefile` recipe's logic. Only messages, comments, the two new targets and `REFUSE_GITLEAKS_FILES` change; `secrets`' first line becomes that variable with the same text;
    - the `gh` install line;
    - `AGENTS.md` beyond its first paragraph and the new Workflow bullet;
    - the vendored folders.
11. `code-reviewer` and `security-auditor` report no Critical or Required finding on each task's diff. `security-auditor` reviews:
    - the `curl` line: protocols, including redirects in the shipped curl versions; the tag check before any write; tar extraction;
    - the two targets;
    - the workflow.
12. When it ships:
    - v0.2.0 is released with the changelog lines above, and the `curl` line installs it on the host;
    - this file's `Status:` reads `implemented`, and its content is folded into `SPEC.md` (Decision 11 gains path C, Install's table and README line, the targets in Commands, Testing Strategy, Out of Scope);
    - backlog row B9 is gone;
    - the plan and todo are in `tasks/done/open-source/`.

## Boundaries

These are only the deltas; everything else inherits from `SPEC.md` and `CONSTRAINTS.md`.

- **Always:**
  - the `Makefile` and the workflow are the owner's commits, each alone, after review;
  - the `curl` line refuses before any write when it has no valid tag;
  - CI is read-only, runs no secrets and calls `make -f Makefile` the hook's way;
  - the full-history scan passes before the repository is made public.
- **Ask first:**
  - adding a CI job or a third-party action beyond `actions/checkout` and `astral-sh/setup-uv`;
  - any README claim about a platform nobody has run.
- **Never:**
  - make the repository public, or change its settings: that is the owner's action on GitHub;
  - put a token or an email address in any file;
  - use `pull_request_target`;
  - check out an outside PR's branch in an agent session, or run its code on the host or in the VM;
  - edit the vendored folders;
  - pipe `curl` into `sh`. The line unpacks the tarball and runs the release's own `install`, which the user can read first.

## Assumptions (correct me now, or the plan proceeds with them)

1. **Free CI.** GitHub's docs say standard GitHub-hosted runners are free and unlimited for public repositories (not checked here; `claims-checker` checks the sentence if README or CONTRIBUTING states it). GitHub's macOS runners can't run Docker (no nested virtualization on Apple Silicon), so `e2e` runs only on ubuntu, and macOS end to end stays the owner's host check at SHIP.
2. **`releases/latest` is the source of the newest tag.** `make release` always creates a Release, never a draft or prerelease, so it matches the newest semver tag that path B's `gh release view` finds.
3. **The repo stays at `github.com/f0t0n/markitdown-converter`.** Both lines and the image label name it. A fork edits `r=` in the line, and the label stays.
4. **`git log -p` shows no diff for a merge by default,** so content added while resolving a merge would go unscanned without `--diff-merges=first-parent`. The merge test proves the option works, and the plan measures that gitleaks passes it through.
5. **The git history stays as it is.** The owner's email in commits is already public elsewhere (the owner, 2026-12-14).

## Out of Scope (Deferred)

- **Diff coverage against the PR base in CI** (`COVER_BASE` passed to `make cover`): if an outside PR is merged with changed lines no test covers.
- **`make check` on macOS in CI:** when https://github.com/actions/runner-images/issues/15291 is closed as fixed. The matrix is in git (`225014d`).
- **`make e2e` on macOS in CI:** only if GitHub's macOS runners gain Docker.
- **arm64 Linux, Intel macOS and Windows/WSL in CI:** after the first user report from one of them.
- **A branch ruleset requiring CI on `main`:** it would refuse `make release`'s direct push. Revisit with an owner bypass if a red PR is ever merged by mistake.
- **A release asset, checksums or signatures for the tarball:** the tag tarball over HTTPS is what both lines install. Revisit if a user asks to verify the download offline, or if releases ever ship build output.
- **Issue and PR templates, a code of conduct, Dependabot:** after the first outside contributions show a need.
- **Moving the root `SPEC*.md` files into `docs/`:** it changes `AGENTS.md`'s conventions and `/build`'s spec lookup, for tidiness only.
- **Changing the vendored `ai-library/LICENSE` holder:** upstream, then re-vendor.

## Open Questions

None, if the Assumptions stand.
