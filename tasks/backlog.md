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
| B9 | Not ready for anyone but the owner to install or contribute to. (1) The README install line needs `gh` logged in (`gh release view`/`download`), which `gh` demands even for a public repo. (2) The README states no supported platforms (only macOS with Docker Desktop is tested end to end; Linux is untested against real Docker; Windows is out of scope) and an incomplete requirements list (`tar`, `curl` or `gh`, `git` for a clone, a running Docker daemon, the `docker` group or rootless Docker on Linux, network and ~1 GB at the first build; audio doesn't convert, and images give metadata only). (3) The contributor docs assume the owner's setup ("macOS host", "sbx VM", owner commits, routewise and ai-library agents) with no `CONTRIBUTING.md`, and `make e2e`/`make release` messages say "macOS host" where they mean "a running Docker daemon"/"gh logged in". (4) No CI, so nothing checks a pull request. (5) The vendored agent tooling (`routewise/`, `ai-library/`, `.claude/`, `logs/`) is unexplained. (6) `LICENSE` names the copyright holder `f0t0n`, and the owner wants `Eugene Naydenov`, MIT. (7) No `SECURITY.md` | `README.md`, `LICENSE`, `Makefile` messages, `AGENTS.md`, new `CONTRIBUTING.md`, `SECURITY.md` and CI workflow | A `curl … \| tar -xz` install line from GitHub's tag tarball (newest tag from the `releases/latest` redirect), shown first, with the `gh` line kept as the alternative; a Requirements and Platforms section; `CONTRIBUTING.md` (what's required of everyone versus the owner's agent workflow); generic `Makefile` messages; `make secrets-range` and `make secrets-history` (gitleaks over a PR's commits or all refs) and a CI workflow (owner commits) running `make check` on ubuntu and macOS, the commit scan and `make e2e` on ubuntu; a full-history scan before going public; how an outside PR lands (`AGENTS.md`); a README note on the agent tooling; `LICENSE` holder `Eugene Naydenov`; `SECURITY.md`. `SPEC-open-source.md` has the design | L | `SPEC-open-source.md`, approved 2026-12-16: plan it next, before the repository is made public |
