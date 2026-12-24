# Spec Delta: an uninstaller you can find (v0.4.0, backlog B12)

Status: implemented 2026-12-24 (v0.4.0; folded into `SPEC.md`). Approved by the owner 2026-12-24

## Objective

Someone who installed the tool with README's command should find out how to remove it without already knowing where it lives. The owner hit this: the only way is `~/.local/share/convert-to-markdown/uninstall`, and neither the command, its `--help` nor the installer mentions it.

The owner chose this design on 2026-12-24, after three judges and three `software-architect` runs all advised against a deleting `--uninstall` option for now: show the path where people look, and answer a guessed `--uninstall` with the command to run.

## Current behavior

- `--help` has no word on uninstalling, and the installer prints only what it installed and, if needed, the `PATH` line (`SPEC.md`, Help; Install, step 10).
- `convert-to-markdown --uninstall` is a usage error: "unrecognized arguments: --uninstall", exit 2.
- README's Uninstall section gives the path in the middle of a sentence, after the clone instructions.

## New behavior

1. **`--help` ends with an Uninstall section,** the same from a clone and from an installation:

   ```text
   Uninstall:
     ~/.local/share/convert-to-markdown/uninstall
     With Docker running, it removes the installed command, its folder and its
     Docker images, without asking. Your documents stay. From a clone: make
     uninstall.
   ```

2. **`--uninstall` is a signpost: it removes nothing.** It exits 2 like any usage error, with nothing on stdout, no Docker call and no file touched. After the usual usage lines, stderr says:

   ```text
   convert-to-markdown: error: --uninstall removes nothing here; to remove the installed convert-to-markdown, run:
     ~/.local/share/convert-to-markdown/uninstall
   ```

   - It answers the same alone, with INPUT and with any other valid option, before any other check of the arguments. Only `--help` wins over it.
   - `./--uninstall` and `-- --uninstall` still name a file.
   - It isn't listed under usage or Options, because it isn't something the command does.
3. **The installer says how to uninstall,** after every install and update: `to uninstall, run: <path>`, the real path through `shlex.quote`, nothing more. It comes after `installed vX.Y.Z` and before the `PATH` line, which stays last because the user has to act on it.
4. **README's Uninstall section** opens with the path in a code block of its own, then says what it removes, then gives `make uninstall` for a clone.

The `uninstall` script, its checks and its exit codes don't change. Neither do the command's exit codes or its stdout contract.

## Testing

- `tests/test_cli.py`: `--uninstall` alone, with INPUT, with `--prepare` and with `--rebuild` exits 2, prints the path on stderr and nothing on stdout, calls no Docker and leaves the files as they were; `--help` wins over it, exit 0; a file named `--uninstall` still converts after `--`; `--help` has the new section, last, within 80 columns.
- `tests/test_install.py`: the new line, and its place, after a first install, an update, and with a `HOME` that holds a space; the printed command, run as it is, uninstalls; the path that `--help` and README show is the one the installer uses.

## Success criteria

1. After an install or update, the output names the uninstaller's path, and running that line as printed uninstalls.
2. `convert-to-markdown --help` names the same path.
3. `convert-to-markdown --uninstall` prints the command to run, exits 2 and removes and changes nothing, whatever valid arguments come with it, but for `--help`, which wins.
4. What must not change: `uninstall`, `install`, `install.sh`, the `Makefile`, every exit code, and the rule that the command can't delete images.

## Boundaries

No change to `SPEC.md`'s. In particular, "agents can't delete images through `convert-to-markdown`" and the rejected image-removal flags (Out of Scope) stay.

## Documents to change

`SPEC.md` (Command and Help, which say that `--uninstall` removes nothing at all: not the images, the installation or the link; Install, step 10 and Uninstall; the tests; Success Criteria; Out of Scope, with the two ideas below), `README.md` (Uninstall), `CHANGELOG.md`, and `tasks/backlog.md` (row B12 goes).

## Out of scope

- A `--uninstall` that uninstalls: when users see the signpost and still ask for it. It would need a rule against accidents, such as `--uninstall --yes`, its own exit code for "images remain", and a change to the rule above. The signpost can become that without breaking anyone.
- A second link in `~/.local/bin` for the uninstaller: one more path to own and check.

## Open questions

None.
