# Backlog

Small known issues and leftovers not fixed yet. Each entry says where it is, the cheapest fix, and when to pick it up. A finding becomes an entry only when it has a realistic trigger and real harm: a secret leaked, data lost, the wrong thing written or deleted, or a crash on input the owner could plausibly produce. Anything less is noted in the review that found it and dropped. A release takes the entries it fixes into a small delta spec with its own plan and tasks, built like every other task: a failing test first, then `reviewer` and `auditor`. An entry stays here while its fix is planned and built, and leaves in the commit that fixes it.

Bigger deferred ideas with a trigger live in `SPEC.md`, Out of Scope.

## Open

| # | Issue | Where | Cheapest fix | Pick up |
|---|---|---|---|---|
| B1 | No automated tests for the `Makefile` checks, release targets and `.githooks/pre-commit`: they were tested by hand in a throwaway repo (2026-12-12), so a later edit can make `binaries`, `secrets` or `release-check` pass silently (a mutation of `binaries` or `check` lets a staged binary through) | `Makefile`, `.githooks/pre-commit` | Tests that build a temp git repo and assert each target and the hook block a deliberate violation, pass a clean control, and fail when the tool is missing (CONSTRAINTS.md, Proving each check works) | The first spec, once it picks the test runner |
| B2 | Binary test fixtures (PDF, DOCX, XLSX: likely for a converter) are blocked by `make binaries`, so each needs an owner `--no-verify` commit (CONSTRAINTS.md, Floor) | `Makefile` `binaries`, CONSTRAINTS.md | Decide in the first spec: keep owner-only commits, or let `binaries` accept a committed list of fixture paths (with gitleaks still scanning the rest) | The first spec that adds a binary fixture |
| B3 | Nothing enforces SPEC's "standard library only" for `lib/`: its imports resolve against the dev venv (typing_extensions, packaging, jinja2, ...), so an import of one passes ruff, pyright and pytest, then `bin/convert-to-markdown` crashes with `ModuleNotFoundError` under the host's system `python3` | `lib/`, `pyproject.toml` | A test that imports each `lib/*.py` with the system interpreter in isolated mode (`python3 -I -S`), or ruff's `flake8-tidy-imports` banning the dev packages | Task 5 (entry script), which first runs `lib/` outside the venv |
