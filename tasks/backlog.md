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
| B12 | **Top priority (the owner, 2026-12-24).** Uninstalling without a clone means knowing the path `~/.local/share/convert-to-markdown/uninstall`; nothing in the command or its `--help` leads there | `lib/cli.py` (option, help), README's Uninstall, the message after an install | `convert-to-markdown --uninstall`, which runs the installation's own `uninstall`: alone only (with INPUT or another option: exit 2, nothing removed), refused from a clone, no prompt, the old path still works. Its delta spec settles the exit codes: the script's 1 (images remain) is not the command's 1 (conversion failed). It also settles the reversal of `SPEC.md`'s rule that the command can't delete images, and how an agent, or a file named `--uninstall` in a loop over files, can't set it off by accident; and weighs the smaller fix, `--help` and the installer naming the `uninstall` path | M | Next: right after v0.3.0 ships, before B11, as v0.4.0 |
| B11 | The pre-commit hook can take longer than the 30 s `CONSTRAINTS.md` allows: on 2026-12-24 the tests alone took 14 to 38 s in the VM. A slow hook tempts people to skip it | `tests/`, mostly the tests that run `make`, `git` or `sh` as subprocesses | List the slowest tests (`pytest --durations=30`), then share or drop repeated setup in them, without removing a check | M | After B12, or sooner if the hook takes over 45 s |
