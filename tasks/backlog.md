# Backlog

Small known issues and leftovers not fixed yet. Each entry says where it is, the cheapest fix, and when to pick it up. A finding becomes an entry only when it has a realistic trigger and real harm: a secret leaked, data lost, the wrong thing written or deleted, or a crash on input the owner could plausibly produce. Anything less is noted in the review that found it and dropped. A release takes the entries it fixes into a small delta spec with its own plan and tasks, built like every other task: a failing test first, then `reviewer` and `auditor`. An entry stays here while its fix is planned and built, and leaves in the commit that fixes it.

Bigger deferred ideas with a trigger live in `SPEC.md`, Out of Scope.

## Open

| # | Issue | Where | Cheapest fix | Pick up |
|---|---|---|---|---|
| B2 | Binary test fixtures (PDF, DOCX, XLSX: likely for a converter) are blocked by `make binaries`, so each needs an owner `--no-verify` commit (CONSTRAINTS.md, Floor) | `Makefile` `binaries`, CONSTRAINTS.md | Decide in the first spec: keep owner-only commits, or let `binaries` accept a committed list of fixture paths (with gitleaks still scanning the rest) | The first spec that adds a binary fixture |
| B3 | Nothing enforces SPEC's "standard library only" for `lib/`: its imports resolve against the dev venv (typing_extensions, packaging, jinja2, ...), so an import of one passes ruff, pyright and pytest, then `bin/convert-to-markdown` crashes with `ModuleNotFoundError` under the host's system `python3` | `lib/`, `pyproject.toml` | A test that imports each `lib/*.py` with the system interpreter in isolated mode (`python3 -I -S`), or ruff's `flake8-tidy-imports` banning the dev packages | Task 5 (entry script), which first runs `lib/` outside the venv |
| B4 | The success line on stdout prints the output path raw, and that name comes from INPUT's: a file someone else named with a terminal escape (OSC 52 writes the clipboard on terminals that allow it) reaches the terminal on a successful interactive run. Escaping it would break "stdout is exactly the path" | `lib/cli.py` `_deliver` | A new path rule (owner's approval: SPEC.md, Boundaries, Ask first): refuse with exit 2 an input or output name holding a control character, before Docker | The owner's decision on the rule; at the latest Task 7, whose `--help` prints the path rules |
