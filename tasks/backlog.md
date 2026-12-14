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
