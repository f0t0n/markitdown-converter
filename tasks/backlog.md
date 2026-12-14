# Backlog

Small known issues and leftovers not fixed yet. Each entry says where it is, the cheapest fix, and when to pick it up. A finding becomes an entry only when it has a realistic trigger and real harm: a secret leaked, data lost, the wrong thing written or deleted, or a crash on input the owner could plausibly produce. Anything less is noted in the review that found it and dropped. A release takes the entries it fixes into a small delta spec with its own plan and tasks, built like every other task: a failing test first, then `code-reviewer` and `security-auditor`. An entry stays here while its fix is planned and built, and leaves in the commit that fixes it.

Bigger deferred ideas with a trigger live in `SPEC.md`, Out of Scope.

**Size** is the effort of the cheapest fix as written, tests, review and docs included, in this project's units:

- **XS**: a one-line or wording fix; a wording fix needs no test, a behaviour fix still starts with a failing assertion added to an existing test.
- **S**: one `tasks/todo.md` task in one module and its tests.
- **M**: one task across several files (code, tests, SPEC or CONSTRAINTS), or one that needs an owner commit for a check's own files.
- **L**: several tasks, each S or M.
- **XL**: too big for the backlog: split it, or move it to `SPEC.md`, Out of Scope.

Every row has a size. Whoever adds a row sizes it, and whoever changes its fix, or learns the fix is bigger or smaller than its size says, re-sizes it in the same commit.

## Open

| # | Issue | Where | Cheapest fix | Size | Pick up |
|---|---|---|---|---|---|
| B8 | `make secrets` reads the staged diff through git's diff drivers: a `diff=<driver>` line in `.git/info/attributes` (or any attributes file) and a `diff.<driver>.textconv` in `~/.gitconfig`, `~/.config/git/config` or `.git/config` (or an attributes file named by `core.attributesFile`) rewrite the text gitleaks scans, so a staged token passes (exit 0, measured 2026-12-14 with git 2.53.0 and gitleaks 8.30.1; `diff.external` and `diff.<driver>.command` don't get through). Ignoring replace refs (`SPEC-replace-refs.md`) can't help, since the objects are unchanged, and `make binaries` misses it: its numstat half follows the same attributes and its NUL half looks only for NUL bytes. `color.ui = always` (or `color.diff`) in global config alone does the same (measured 2026-12-14) | `Makefile` `secrets` | Run the scan with `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1`, after a guard that runs `git diff --cached --numstat` under the same config and refuses a git failure (gitleaks then exits 0) or a binary row (the scan can read other attribute files than `make binaries`); tests for global textconv, global color, system config, an unreadable index and disagreeing attribute files; an owner commit (a check's own file). `SPEC-diff-config.md` has the design; the blob scan first proposed here leaks (gitleaks skips NUL-free files it sniffs as binary) | M | `SPEC-diff-config.md`, approved 2026-12-14: plan it next |
