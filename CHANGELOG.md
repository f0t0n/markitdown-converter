# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-24

### Added

- The uninstaller is easy to find: the installer and `convert-to-markdown --help` show its path, and `convert-to-markdown --uninstall` answers with the command to run. It removes nothing itself.

## [0.3.0] - 2026-12-24

### Added

- `install.sh`, and one short command to install or update: `curl -fsSL https://raw.githubusercontent.com/f0t0n/markitdown-converter/main/install.sh | sh`. After a failed or interrupted download, the same command works again with nothing to clean up. The longer `curl` line from 0.2.0 keeps working.

### Removed

- The install line for the GitHub CLI (`gh`) in the README. It was only needed while the repository was private.

## [0.2.0] - 2026-12-24

### Added

- Install and update with one `curl` line, with no GitHub login (README, Install).
- Requirements and supported platforms in the README.
- The README says why to convert to Markdown, why to use this tool rather than MarkItDown itself, how it works, and what each exit code means.

### Changed

- The licence's copyright holder is Eugene Naydenov.

## [0.1.1] - 2026-12-14

### Fixed

- A conversion, `--prepare`, the installer and `make build` no longer use an image tagged `markitdown-converter:<version>` (or `-dev`) that this tool didn't build, such as one you tagged by hand, and `--rebuild` no longer takes its tag over and deletes it: they refuse it (the command exits 5; the installer exits 1 and keeps the old installation; `make build` fails) and say how to clear the tag (`docker image rm`, after a `docker tag` if you want to keep the image). Before, such an image ran every conversion. `uninstall` and `make clean` still leave such an image alone, since the tool didn't build it.

## [0.1.0] - 2026-12-13

### Added

- MIT license.
- Project setup: agent workflow (`AGENTS.md`), quality bar (`CONSTRAINTS.md`), backlog, `Makefile` checks and release targets, pre-commit hook.
- Development checks in `make check` and the pre-commit hook: shellcheck, ruff lint and format with per-function complexity limits, pyright strict, pytest, and 90% coverage of changed lines (diff-cover); `make setup` installs the locked tools.
- Convert one document to Markdown with markitdown 0.1.10 in a sandboxed Docker container (no network, no capabilities, read-only): `-o PATH|-`, `-f` and `--keep-data-uris`. The image is built on first use; the output is written atomically, and exit codes 0–5 and 130 say what happened.
- `bin/convert-to-markdown`, the command: it works through a symlink (such as one on `PATH`) and runs on `python3` 3.11 or newer, else through `uv`; with neither it exits 2 and says so.
- `--prepare` builds the image only if it is missing, then exits (0 when ready): a warm-up before a batch and a health check. `--rebuild` rebuilds it from scratch (`docker build --pull --no-cache`), then converts `INPUT` if given, and removes the image it replaced unless another tag still uses it.
- `make build` and `make rebuild` run `--prepare` and `--rebuild`, then remove this clone's older dev images; `make clean` removes every dev image (`markitdown-converter-dev`). Images of other repositories, or without the tool's label, are never touched, and an image in use is kept with a warning (`make clean` then fails, since it leaves one behind).
- `--help` is the full reference: usage, formats, options, the output path rules, examples, the stdout/stderr contract, exit codes and the image. Its text is the same bytes on a terminal or in a pipe, never coloured or wrapped to the window. `make help` starts by pointing at `bin/convert-to-markdown`.
- `make e2e`, the end-to-end run on the macOS host against real Docker: it removes every dev image, then checks that the first conversion builds the image once and the second builds nothing, that a fixture of each of PDF, DOCX, XLSX, CSV, HTML, JSON, XML, ZIP and PNG converts with the sandbox on, that random bytes and audio fail with one error message and no `.md`, and that regular images are untouched. Where Docker isn't reachable it refuses before changing anything.
- `install vX.Y.Z`, the installer a release ships: run from the release unpacked into `~/.local/share/convert-to-markdown.new`, it builds the release's image (`markitdown-converter`) if missing, swaps the release in as `~/.local/share/convert-to-markdown`, links `~/.local/bin/convert-to-markdown` and removes older `markitdown-converter` images (an image in use is kept with a warning). It prints the version installed and the one it replaced, and, when `~/.local/bin` isn't on `PATH`, the line to add to your shell's startup file. It refuses (exit 2) anything at those paths that isn't its own, and never follows a link there; a failed build or a Ctrl-C before the swap leaves the old installation and its image as they were. Run from a clone, it refuses and touches nothing.
- `uninstall`, which an installation ships: run from `~/.local/share/convert-to-markdown`, it removes the `~/.local/bin/convert-to-markdown` link, every `markitdown-converter` image, then the installation and any leftover `.new` or `.old` folder beside it. Dev images (`markitdown-converter-dev`) are untouched. It refuses (exit 2) and touches nothing when the link or those folders aren't its own; if Docker isn't running or an image is in use, it exits 1 keeping the installation, and a re-run finishes. With no `docker` installed it removes the rest. It leaves Docker's build cache, which other projects share, and says so. Run from a clone, it refuses and removes nothing.
- `make install`, `make update` and `make uninstall`, for regular use from a clone on the macOS host. `make install` exports the newest release tag on `origin/main` (a tag whose commit isn't on `origin/main` is ignored) into `~/.local/share/convert-to-markdown.new` and runs its `install`; a leftover `.new` folder from an earlier try is refused with the command that clears it. `make update` runs `git fetch --tags origin`, then `make install`: the image is built only when the release pins a new markitdown version, and older images are removed either way. `make uninstall` runs the installation's own `uninstall`, or prints `not installed`.
- Install without a clone: README's one-line command downloads the newest GitHub Release with `gh` (already logged in; the token never appears on a command line) into `~/.local/share/convert-to-markdown.new` and runs its `install`. Running it again updates. A leftover `.new` folder from an earlier try is refused with the command that clears it.
- README documents usage, Install (the one-line command, or `make install` from a clone), Update, Uninstall (`make uninstall`, or the installation's own `uninstall`) and Development (`bin/convert-to-markdown` in a clone, dev images, `make build`, `make rebuild`, `make clean`).
- `make release V=X.Y.Z`, the owner's one command to publish a release from the macOS host: with `gh` logged in, it tags `vX.Y.Z` if the tag is missing (after `release-check`), or checks that the tag is at `HEAD` on a clean `main`; then pushes `main` and the tag together or neither, and creates the GitHub Release with the changelog section as notes, refusing empty ones. Run again after a failure, it finishes the job and publishes once. `make tag` now points at it.
- A release's source archive (`git archive` of the tag, and GitHub's source tarball) holds only what the tool runs from: `bin/`, `lib/`, `install`, `uninstall`, `README.md`, `LICENSE` and `CHANGELOG.md`. Tests, specs, plans and dev tooling stay in the repository.

### Security

- The command's error messages on stderr escape control characters, so a document or a file name can't send terminal escape sequences (such as a clipboard write) through them.
- A path holding a control character is refused (exit 2, before Docker): `INPUT` as given, or the output's absolute path, since the success line prints it on stdout. A file name can no longer send terminal escape sequences through that line.
