# markitdown-converter

`convert-to-markdown` converts one document (PDF, Word, PowerPoint, Excel, HTML, CSV, JSON, XML, EPUB, ZIP, ...) to Markdown with [markitdown](https://github.com/microsoft/markitdown) 0.1.10. markitdown runs in a sandboxed Docker container with no network. It is a standalone tool: install it, or clone it to work on it; it is not a library to add to other projects.

```sh
convert-to-markdown report.pdf                  # writes report.md beside it and prints its path
convert-to-markdown -o notes/ report.pdf        # writes notes/report.md
convert-to-markdown -o - report.pdf | less      # the Markdown on stdout
convert-to-markdown -f report.pdf               # replaces an existing report.md
convert-to-markdown --keep-data-uris deck.pptx  # keeps the images embedded in the document inline
convert-to-markdown --prepare                   # builds the image if it is missing (before a batch)
```

The first conversion builds the image from markitdown's own Dockerfile, and later runs reuse it. `convert-to-markdown --help` gives every option, the formats, the output path rules, the exit codes and what goes to stdout and stderr.

## Requirements

To use it, you need:

- **Docker, running.** On Linux, your user must be able to run `docker` without `sudo`: with Docker in [rootless mode](https://docs.docker.com/engine/security/rootless/), or through the `docker` group, which [gives that user root-level access](https://docs.docker.com/engine/install/linux-postinstall/) to the machine. The tool calls only the `docker` command; Docker-compatible runtimes (Colima, OrbStack, Podman) are untested.
- **Python 3.11 or newer,** or [uv](https://docs.astral.sh/uv/), which finds or installs one.
- **To install:** `curl`, `tar` and `grep`; or `tar` and the [GitHub CLI](https://cli.github.com/) (`gh`), logged in; or `git`, GNU `make`, `tar` and `grep`, from a clone.
- **For the first build of the image:** a network connection to Docker Hub, Debian's package servers, GitHub and PyPI, a few minutes, and about 1 GB of disk. After that, converting needs no network.

To work on it, you need a few more tools: see [Development](#development).

| Platform | Status |
|---|---|
| macOS on Apple Silicon, with Docker Desktop | Tested end to end on the owner's Mac before each release, not by CI: GitHub's macOS runners often [never start](https://github.com/actions/runner-images/issues/15291) |
| Linux on x86_64 | Tested by CI, conversions with real Docker included |
| Linux on arm64 | Should work; tried once, in a container: installing and converting a CSV |
| macOS on Intel | Should work; untested |
| Windows, inside WSL 2 with Docker | Untested. Outside WSL it isn't supported |

What it doesn't convert:

- **Audio:** transcribing it needs a web service, and the container has no network.
- **The content of images:** a JPEG or PNG gives only its metadata, such as its size, title and date. There is no text recognition and no description.

## Install

Without a clone, run this line (it downloads the newest release with `curl`, with no GitHub login):

```sh
r=https://github.com/f0t0n/markitdown-converter; u=$(curl -fsSL --proto '=https' -o /dev/null -w '%{url_effective}' "$r/releases/latest") && t=${u##*/} && { printf '%s\n' "$t" | grep -Eqx 'v[0-9]+\.[0-9]+\.[0-9]+' || { echo "no release found at $r" >&2; false; }; } && d="$HOME/.local/share/convert-to-markdown.new" && mkdir -p "${d%/*}" && { mkdir "$d" || { echo "a leftover from an earlier try: rm -r '$d', then run this again" >&2; false; }; } && curl -fsSL --proto '=https' "$r/archive/refs/tags/$t.tar.gz" | tar -xz --strip-components=1 -C "$d" && [ -f "$d/install" ] && "$d/install" "$t"
```

Or, with the GitHub CLI logged in, run this one (it downloads the same release with `gh`, which handles your token):

```sh
r=f0t0n/markitdown-converter; t=$(gh release view -R "$r" --json tagName -q .tagName) && d="$HOME/.local/share/convert-to-markdown.new" && mkdir -p "${d%/*}" && { mkdir "$d" || { echo "a leftover from an earlier try: rm -r '$d', then run this again" >&2; false; }; } && gh release download "$t" -R "$r" --archive=tar.gz -O - | tar -xz --strip-components=1 -C "$d" && [ -f "$d/install" ] && "$d/install" "$t"
```

From a clone, run `make install`: it installs the newest release tag pushed to `origin/main`.

Either way, the release goes into `~/.local/share/convert-to-markdown`, linked from `~/.local/bin/convert-to-markdown`, and its image `markitdown-converter:0.1.10` is built. If `~/.local/bin` isn't on your `PATH`, the installer prints the line to add to your shell's startup file; it never edits that file itself. A run that stops before the install finishes (a failed download, no Python 3.11, a closed terminal) can leave the staging folder `~/.local/share/convert-to-markdown.new` behind; the next run names it with the `rm -r` command that clears it.

## Update

Run the same command again: either line above, or `make update` from a clone (it fetches the tags, then runs `make install`). It installs the newest release over the old one, builds that release's image only if it is missing, and removes the older `markitdown-converter` images. If the build fails, the old installation keeps working.

## Uninstall

From a clone, run `make uninstall`; without one, run `~/.local/share/convert-to-markdown/uninstall`. Either removes the link, the installation and every `markitdown-converter` image, and leaves the dev images alone (`make uninstall clean` removes both). Docker's build cache is shared with other projects, so it stays: `docker builder prune` clears it if you want.

## Development

A clone needs no install: `bin/convert-to-markdown` runs in place, on dev images named `markitdown-converter-dev`, so work in a clone never touches the image an installation uses.

```sh
bin/convert-to-markdown report.pdf   # converts; the first run builds the dev image
make build                           # build the dev image if it is missing, then remove older dev images
make rebuild                         # rebuild it from scratch, then remove older dev images
make clean                           # remove every dev image
```

To contribute, start at [`CONTRIBUTING.md`](CONTRIBUTING.md). To run the checks, you need:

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

The pre-commit hook runs `make check`: it refuses staged binary files and secrets, runs shellcheck, lint, format, types and the tests, requires 90% coverage of the changed lines, and makes sure what is checked is what gets committed (no untracked files, no unstaged edits). `CONSTRAINTS.md` lists the checks and their thresholds.

Work follows the [agent-skills](https://github.com/addyosmani/agent-skills) lifecycle (spec, plan, build, test, review, ship). `AGENTS.md` is the owner's agent workflow. The work plan lives in `tasks/`: the active spec's `plan.md` and `todo.md`, finished ones in `tasks/done/`, and known issues in `tasks/backlog.md`.

`routewise/`, `ai-library/`, `.claude/`, `ROUTING-BINDING.md` and `logs/` are the tooling the owner's coding agents use: you don't need it to use the tool or to contribute, and it is never edited by hand.

## Releases

Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and are tagged `vX.Y.Z` on `main`. Changes are recorded in [`CHANGELOG.md`](CHANGELOG.md) under `[Unreleased]`; a release renames that section to the version and date.

```sh
make version                       # the nearest release tag behind HEAD
make release-check V=X.Y.Z         # ready to tag? semver, main, clean tree, newer version, changelog section
make tag V=X.Y.Z                   # tag locally and print the command that publishes it
make -s release-notes V=X.Y.Z      # the version's changelog section, used as the Release notes
make release V=X.Y.Z               # tag if missing, push main and the tag, create the GitHub Release
```

`make release` needs [`gh`](https://cli.github.com/) logged in (`gh auth login`). It pushes `main` and the tag together or neither, reads the notes before calling `gh` and refuses empty ones, and checks each step before doing it, so after a failure, running it again finishes the job.

## License

[MIT](LICENSE)
