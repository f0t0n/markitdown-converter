# Constraints

Last reviewed: 2026-12-12. Adapted from the generic rules of ai-library's `CONSTRAINTS.md`. The stack is Python (SPEC.md, Tech Stack): its tools are locked in `uv.lock` and configured in `pyproject.toml`, and run through `uv run --locked` in a per-platform venv (`make setup`). Every check runs from the `Makefile`; the pre-commit hook (`.githooks/pre-commit`) runs `make check`.

This file is the quality bar for every change. Read it before writing code. **Never weaken it to make a change pass.** Raising a bar is a normal change. Lowering one is its own commit, approved by the owner, with the reason in the commit message.

## Floor (always enforced)

- **Suppressions only for one line, with a reason.** A new lint, type-checker, shell-checker or secrets-scanner suppression must name the rule and give a reason on the same line (e.g. `# noqa: PLR0913 - argparse handler mirrors the CLI flags`). Never use bare forms (a rule-less `# noqa`, `# type: ignore`), file-wide forms, coverage exclusions (`# pragma: no cover`), or `gitleaks:allow`.
- **No unfinished work:** no `NotImplementedError`-style stubs, no empty `except`/`catch` bodies, no catch-all exception handlers that swallow errors, and no `TODO` where the implementation should be.
- **No easier tests:** no skipped or expected-to-fail tests, no deleted test files, and no assertions removed from tests that remain. The only exception is a skip for a tool missing on the machine, with a reason.
- **No secrets** in source, fixtures or commit messages.
- **Review before commit:** the `code-reviewer` and `security-auditor` subagents (installed by ai-library) review the task's diff. Their Critical and Required findings are fixed, or the owner explicitly waives them, before `git commit`.
- **Loosening is approved by the owner, and only by the owner:** when a check blocks a change the owner has agreed to (a reworded or loosened rule, a hook, Makefile or CI edit, or binary files), the owner makes that commit themselves with `git commit --no-verify`, as its own commit holding only that change, never together with the change that failed the check, and only after `make secrets` passes on it (`--no-verify` skips the hook's secrets scan too). Agents never pass `--no-verify`.
- **The checks' own files are the owner's:** the pre-commit hook, the `Makefile` (or whatever runs the checks), the CI workflows and the tool configs decide what is checked. Any change to them is an owner commit.
- **Dependencies are the owner's:** any change to the lock file (a package added, removed or re-pinned) is an owner commit. A new package can switch on test plugins or behaviour with no config line.
- **This file and the configs it names** are never loosened in the same commit as a change that failed them.

## Enforced with numbers

| Dimension | Rule | Checked by | Runs at |
|---|---|---|---|
| Secrets | 0 findings in the staged diff, gitleaks' default rules only (no root `.gitleaks.toml` or `.gitleaksignore` in any case, tracked or only on disk; no `GITLEAKS_CONFIG*` variables; `gitleaks:allow` markers ignored; git's replace refs ignored (`GIT_NO_REPLACE_OBJECTS`, exported by the `Makefile`); no global or system git config (`GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`), so no diff driver or color setting rewrites what gitleaks reads). The same over commits, each merge read against its first parent: a range (a PR's commits) and every ref's history | `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow` (`make secrets`, after refusing those files, and a git failure or a binary row in `git diff --cached --numstat` under the same config). Over commits, the same environment and flags without `--pre-commit --staged`: `--log-opts="--diff-merges=first-parent <base>..<head>"` (`make secrets-range BASE=<rev> HEAD=<rev>`, after refusing those files, a shallow clone, a revision that isn't a commit, and a git failure or a binary row in `git log --numstat` over the range) and `--log-opts="--all --diff-merges=first-parent"` (`make secrets-history`, after refusing those files, a shallow clone and a git failure in `git log --all --numstat`; binary rows are listed, not refused) | commit; CI (`make secrets-range` on a PR, `make secrets-history` on a push to `main`) |
| Binary diffs | 0 staged (gitleaks reads only the text of a diff), whatever `.gitattributes` says | `make binaries` (`git diff --cached --numstat` binary rows, and a NUL byte in a staged blob) | commit |
| Lint | 0 errors (ruff; shellcheck on tracked sh scripts); no file-wide or coverage suppressions | `ruff check` and a `git grep` for `ruff: noqa`, `pyright: basic…`, `pragma: no cover` (`make lint`); `shellcheck --norc` (`make shell`) | edit, commit, CI |
| Format | no diff | `ruff format --check` (`make lint`) | edit, commit, CI |
| Complexity | per function: cyclomatic ≤ 8, branches ≤ 8, statements ≤ 30, args ≤ 5, returns ≤ 4 | `ruff check` (C901, PLR0911–PLR0915; limits in `pyproject.toml`) (`make lint`) | edit, commit, CI |
| Types | 0 errors, strict | `pyright` (strict, Python 3.11) (`make types`) | edit, commit, CI |
| Tests | 0 failures | `pytest -n auto --cov --cov-report=xml:coverage.xml` (`make test`, one worker per CPU: pytest-xdist) | commit, CI |
| Coverage | ≥ 90% of changed lines, branch coverage on `lib/` | `diff-cover coverage.xml --compare-branch=HEAD --fail-under=90` (`make cover`) | commit, `/agent-skills:test`, CI |
| Release | semver `vX.Y.Z` on `main`, clean tree, new tag, a dated non-empty `CHANGELOG.md` section | `make release-check V=X.Y.Z` (also run by `make tag` and `make release`) | `/agent-skills:ship` |
| Hook duration | ≤ 30 s for the full pre-commit run where agents commit (the sbx Linux VM) | `time git commit` at each checkpoint | checkpoint |

**Why these numbers:**
- **Complexity limits:** a function past these can't be understood in one read. Readability wins over brevity.
- **90% of changed lines:** every line is written test-first, so anything less means a branch was skipped. Counting only changed lines keeps the number within the agent's control on each change.
- **30 s:** the hook runs once per task, at commit. Slower than that, and people start bypassing it. If it's exceeded, move slow tests to `/agent-skills:test` and `/agent-skills:ship`; never drop a check.

**Proving each check works:** once wired, each row must fail on a deliberate violation, fail when its tool errors or is missing, and pass on a clean control.

## Where each check runs

| Phase | Command | What runs | Budget |
|---|---|---|---|
| BUILD | `/agent-skills:build` (after each edit) | lint and types on the changed files | a few seconds |
| VERIFY | `/agent-skills:test` | the full test suite plus coverage on changed lines | ≤ 90 s where agents commit |
| REVIEW | before each task commit | `code-reviewer` + `security-auditor` on the diff, then the full pre-commit hook | hook ≤ 30 s where agents commit |
| CI | `.github/workflows/check.yml`, on every PR and every push to `main` | on ubuntu-24.04, first `make secrets-range` (PR) or `make secrets-history` (push), before any of the PR's code runs, then `make check`; `make e2e` in its own job. No macOS job: GitHub's macOS runners often never start ([runner-images#15291](https://github.com/actions/runner-images/issues/15291)), so macOS is checked on the owner's Mac (SHIP row). Diff coverage runs only in the hook: in CI `make cover` (part of `make check`, so the Coverage row lists CI) compares a clean checkout with HEAD and checks no lines | `check` 20 min, `e2e` 30 min (the jobs' timeouts) |
| SHIP | `/agent-skills:ship` | everything, plus `make check` and `make e2e` on the owner's Mac, on the `main` commit to be tagged: nothing else checks macOS. Then `make tag V=X.Y.Z`; the owner then runs `make release V=X.Y.Z` on the host | no limit |

## Exceptions

| ID | Rule | Path | Reason | Owner | Expires |
|---|---|---|---|---|---|
| E1 | all lint, type and floor checks | `routewise/**`, `ai-library/**`, the copies they install in `.claude/` | Vendored tools, replaced whole on update, never edited here | f0t0n | when the tool is removed |
