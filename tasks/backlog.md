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
| B7 | `make secrets` follows `refs/replace/`: gitleaks' own git calls read through a `git replace` ref, so such a ref could show gitleaks another blob than the one committed, and a secret in the real blob would pass the scan (`make binaries` already ignores replace refs) | `Makefile` `secrets` (and every other target's git calls) | `export GIT_NO_REPLACE_OBJECTS = 1` once at the top of the `Makefile`, covering every target, with a test for `secrets` that stages a secret behind a replace ref; an owner commit (a check's own file) | M | The next spec that changes the `Makefile`'s checks, or the owner counting an agent's local git state as part of the threat model |
| B8 | `make secrets` reads the staged diff through git's diff drivers: a `diff=<driver>` line in `.git/info/attributes` (or any attributes file) and a `diff.<driver>.textconv` in `~/.gitconfig`, `~/.config/git/config` or `.git/config` (or an attributes file named by `core.attributesFile`) rewrite the text gitleaks scans, so a staged token passes (exit 0, measured 2026-12-14 with git 2.53.0 and gitleaks 8.30.1; `diff.external` and `diff.<driver>.command` don't get through). Ignoring replace refs (`SPEC-replace-refs.md`) can't help, since the objects are unchanged, and `make binaries` misses it: its numstat half follows the same attributes and its NUL half looks only for NUL bytes | `Makefile` `secrets` | Besides today's scan, write each added or modified staged blob by its object id (from `git diff --cached --raw -z --no-abbrev`, as `binaries` reads them) into a temp folder and run `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML gitleaks dir --redact --no-banner --ignore-gitleaks-allow` on it, so no attribute or diff driver plays a part (measured: catches the token textconv hides). Read each blob only with `git cat-file blob <oid>`: `git show :<path>`, `cat-file --textconv` or `--filters` and `checkout-index` apply the same drivers. The temp folder holds staged secrets on disk, so it comes from `mktemp -d` and a `trap` removes it, only when its variable is set. It scans whole files, not only added lines, which is stricter. Tests stage a token behind a textconv driver; an owner commit (a check's own file) | M | After `SPEC-replace-refs.md` ships: the owner logged it on 2026-12-14 to be the next spec |
