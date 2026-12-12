# markitdown-converter

A standalone tool for converting documents to Markdown, built on [markitdown](https://github.com/microsoft/markitdown). Clone it and run it on its own; it is not a library to install into other projects.

**Status:** not built yet. The repository holds the development setup only. The first spec (`SPEC.md`) will define what it converts, how it is run and its requirements, and this README will then document usage.

## Development

You need:

- `git` and GNU `make`;
- [gitleaks](https://github.com/gitleaks/gitleaks) 8.30 or newer, for the secrets check;
- [shellcheck](https://www.shellcheck.net/), for the shell scripts;
- [uv](https://docs.astral.sh/uv/), which installs the locked Python dev tools (ruff, pyright, pytest, diff-cover).

On macOS: `brew install gitleaks shellcheck uv`.

```sh
git config core.hooksPath .githooks   # once per clone: turns on the pre-commit hook
make doctor                           # reports missing tools and whether the hook is on
make setup                            # the dev tools, in a venv per platform (.venv-<OS>-<arch>)
make                                  # lists every target
```

The pre-commit hook runs `make check`: it refuses staged binary files and secrets, runs shellcheck, lint, format, types and the tests, requires 90% coverage of the changed lines, and makes sure what is checked is what gets committed (no untracked files, no unstaged edits). `CONSTRAINTS.md` lists every check and its threshold.

Work follows the [agent-skills](https://github.com/addyosmani/agent-skills) lifecycle (spec, plan, build, test, review, ship). `AGENTS.md` has the rules, for people and coding agents alike. The work plan lives in `tasks/`: the active spec's `plan.md` and `todo.md`, finished ones in `tasks/done/`, and known issues in `tasks/backlog.md`.

## Releases

Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and are tagged `vX.Y.Z` on `main`. Changes are recorded in [`CHANGELOG.md`](CHANGELOG.md) under `[Unreleased]`; a release renames that section to the version and date.

```sh
make version                       # the nearest release tag behind HEAD
make release-check V=X.Y.Z         # ready to tag? semver, main, clean tree, newer version, changelog section
make tag V=X.Y.Z                   # tag locally and print the push and GitHub Release commands
make -s release-notes V=X.Y.Z      # the version's changelog section, used as the Release notes
```

## License

[MIT](LICENSE)
