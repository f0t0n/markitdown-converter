# Spec: convert-to-markdown — V1 (v0.4.0)

Status: implemented (v0.4.0, 2026-12-24; v0.3.0, 2026-12-24; v0.2.0, 2026-12-24; v0.1.1, 2026-12-14; v0.1.0, 2026-12-13). v0.4.0 folds in `SPEC-v0.4.0.md` (the installer and `--help` show the uninstaller's path, and `--uninstall` answers with it; backlog B12). v0.3.0 folds in `SPEC-v0.3.0.md` (one short install command, served by `install.sh`; the `gh` line is gone). v0.2.0 folds in `SPEC-open-source.md` (the repository is public: a `curl` install line, requirements and platforms in the README, contributor and security docs, CI). v0.1.1 folds in `SPEC-v0.1.1.md` (backlog B5: use and replace only an image that carries the tool's label). Proposed 2026-12-12. Interface designed with the `software-architect` agent from the owner's brief, over several rounds (the core command, the options, the Makefile split, then distribution and image lifecycle); markitdown facts read from its repo (README, raw `Dockerfile`, `__main__.py`, `_markitdown.py`) on 2026-12-12.

## Decisions

The owner's answers of 2026-12-12; each shapes a section below.

1. **Name:** `convert-to-markdown` (the owner chose it over `convert2markdown`, which is ambiguous when heard).
2. **Runtime:** Python ≥ 3.11, standard library only, behind a POSIX sh entry script. The macOS host has Python 3.13 and uv 0.11.6.
3. **Overwrite:** an existing output file is refused with a message unless `-f` is given.
4. **No network in the container.** Speech transcription needs a web service and isn't wanted. So audio doesn't convert: it fails with exit 1 (host proof, 2026-12-12).
5. **Image source:** upstream's Dockerfile at git tag `v0.1.10`, not `main` and not `markitdown:latest`. The first run needs GitHub and PyPI; upstream installs unpinned dependencies, so two builds of the same tag can differ in dependency versions.
6. **Public interface:** the exit codes and the stdout/stderr contract below are approved as what callers rely on.
7. **markitdown options:** only an option that works offline and leaves stdout as the Markdown alone is exposed, under markitdown's own name, as this tool's flag. V1 exposes `--keep-data-uris`. No general passthrough: some of markitdown's flags (`-v`, `--list-plugins`, `-o`) would save their own output, or nothing, as the `.md` and still exit 0.
8. **One input per call.** Batch conversion is a shell loop for now.
9. **Makefile for setup and releases, the command for converting.** `make build` and `make rebuild` call `bin/convert-to-markdown --prepare` and `--rebuild` (then remove older dev images, Decision 12), so the image name, source and build command live only in `lib/docker.py`; the flags stay in the command for agents. No `make convert` wrapper: make turns every failed recipe into exit 2 (losing codes 1, 3, 4, 5), can print on stdout, and has no positional arguments; `make help`'s first line points at the command instead.
10. **`make release V=X.Y.Z`** is the owner's one host command to publish a release: it creates the tag if it is missing, pushes `main` and the tag together, and creates the GitHub Release; re-running it after a failure finishes the job. `make tag` stays as the agents' last Ship step in the VM.
11. **Regular use is an installation, not a clone; clones are for development.** A release is exported (never cloned) into `~/.local/share/convert-to-markdown/` and linked from `~/.local/bin/convert-to-markdown`; both paths are fixed, with no override. Two ways in, one installer: from a clone, `make install` / `make update` export the newest pushed release tag with `git archive`; with no clone, README's one short command pipes `install.sh` into `sh`, which downloads the GitHub Release's source tarball with no login. Both unpack into a staging folder and run the `install` script it ships, so the install rules live once (`lib/install.py`). Re-running either is the update: it installs the newest release over the old one, builds that release's image only if it is missing (always, after a `MARKITDOWN_VERSION` bump) and removes the older ones. "Newest" means this tool's newest release, never markitdown's newest upstream. The installation ships an `uninstall` script; `make uninstall` runs it.
12. **One image per context, nothing left behind.** An installation (it holds an `INSTALLED` file, written only by the installer) uses the repository `markitdown-converter`; anything else (every clone or worktree, the tests) uses `markitdown-converter-dev`. Each side removes only its own repository's images: installing and updating keep only the current regular image and uninstalling removes them all; in a clone, `make build`, `make rebuild` and `make e2e` keep only the current dev image and `make clean` removes them all. Dev work never touches the image regular use runs, and no old version of either is left behind by those commands. Clones share the dev repository, so a `make build` in a worktree on another markitdown version removes this one's dev image, which rebuilds on next use (accepted by the owner).

## Objective

A command that converts one document (PDF, Word, PowerPoint, Excel, HTML, CSV, JSON, XML, EPUB, ZIP, ...) to Markdown with [markitdown](https://github.com/microsoft/markitdown), running markitdown in a Docker container so nothing but Docker and Python is needed on the machine.

**Users:** the owner at a terminal, and coding agents calling it as a deterministic tool. Both read `--help`; agents rely on the exit codes and on stdout holding exactly the result.

**Done looks like:** `bin/convert-to-markdown report.pdf` writes `report.md` next to `report.pdf` on a machine that has never built the image (it builds it once, then converts), and every later run converts without building.

### Command

```
convert-to-markdown [-o PATH|-] [-f] [--keep-data-uris] [--rebuild] INPUT
convert-to-markdown --prepare      # build the image if it is missing, then exit
convert-to-markdown --rebuild      # rebuild the image from scratch, then exit
convert-to-markdown -h | --help
```

| Option | Behaviour |
|---|---|
| `INPUT` | One path to an existing regular file (symlinks followed). A directory, `-` or a URL is refused (exit 2). |
| `-o, --output PATH` | A file path, an existing directory, a path ending in `/`, or `-` for stdout. Default: next to `INPUT`. |
| `-f, --force` | Replace an existing output file. |
| `--keep-data-uris` | (markitdown option) Keep images embedded in the document (DOCX, PPTX, ...) inline as base64 data URIs; by default markitdown cuts them short, which keeps the output small. |
| `--prepare` | Build the image only if it is missing, then exit: 0 when ready, 4 or 5 as for a conversion. The warm-up before a batch and a health check in one. Not with `INPUT` or `--rebuild` (exit 2). |
| `--rebuild` | Rebuild the image from scratch (`docker build --pull --no-cache`): after a version bump or a broken image. With `INPUT`, then convert; alone, exit. Slow, needs the network, and may pick up newer dependency versions. |
| `--uninstall` | A signpost, listed neither under usage nor under Options: it removes nothing at all, not the images, the installation or the link. It exits 2 with the uninstaller's path on stderr, before any other check of the arguments and whatever valid ones come with it; only `--help` wins over it. `./--uninstall` and `-- --uninstall` name a file. |
| `-h, --help` | The full help (see Help). |

markitdown is always given `-x <INPUT's last suffix>` (for example `-x .pdf`) when `INPUT` has a suffix, since on stdin it otherwise guesses the type from content alone, and `--keep-data-uris` when given. No other markitdown option is passed.

**Unknown extensions are not refused before Docker:** markitdown also detects types from content, so a file with no suffix or plain text may still convert. Exit 1 says it couldn't.

**The suffix decides the converter:** markitdown follows the `-x` hint over the content, so a misnamed file converts as the wrong type and still exits 0 (the host proof's PDF named `.txt` came out as raw PDF text). `--help` says so in one line.

### Output path rules (checked in this order, all before Docker is called)

1. `INPUT`, as given, must hold no control character (newline and tab included), then exist and be a regular file, else exit 2.
2. No `-o`: the output is `INPUT` with its last suffix replaced by `.md`, in `INPUT`'s folder (`a.pdf` → `a.md`, `a.tar.gz` → `a.tar.md`, `README` → `README.md`).
3. `-o -`: the Markdown goes to stdout; rules 8 and 9 don't apply.
4. `-o` ends in `/`: it must be an existing directory, else exit 2; the output is `DIR/<stem>.md`.
5. `-o` names an existing directory: the output is `DIR/<stem>.md`.
6. `-o` has a suffix: it is the output file exactly as given, whatever the extension. Its parent must be an existing directory, else exit 2. The tool never creates directories.
7. `-o` has no suffix and doesn't exist: exit 2, "ambiguous: end it with / for a directory, or give the file an extension".
8. The output's absolute path holds a control character (the success line prints it raw on stdout, where a terminal escape such as OSC 52 would reach the terminal), or the output is the same file as `INPUT`: exit 2, even with `-f`.
9. The output exists: a regular file is exit 3 with a message naming `-f`, unless `-f` is given; anything else (a directory, a socket) is exit 2.

### Exit codes

One `IntEnum` in the code is the only home of this table; `--help` prints it from there.

| Code | Meaning | What the caller does |
|---|---|---|
| 0 | Written (or printed with `-o -`), or the image is ready (`--prepare`, `--rebuild`) | — |
| 1 | Conversion failed: markitdown exited non-zero (unsupported or corrupt input); nothing written | Check the input |
| 2 | Usage: bad arguments or paths | Fix the call |
| 3 | The output exists | Re-run with `-f` |
| 4 | Docker unavailable: no `docker` on `PATH`, or the daemon is unreachable | Start Docker |
| 5 | Image build failed, the image is unusable, or its tag holds an image this tool didn't build | Check the network, then `--rebuild`; for an image this tool didn't build, the `docker image rm` its message gives |
| 130 | Interrupted (Ctrl-C) | — |

### Output streams

- **stdout:** on a successful conversion, exactly one line: the absolute path written. With `-o -`, the Markdown only. On failure, and for `--prepare` or `--rebuild` alone, nothing.
- **stderr:** everything else: `convert-to-markdown: error: ...` lines, `docker build` output, and one notice line before an automatic build (it says the build takes a few minutes and about 1 GB of disk).
- **markitdown's errors:** a failed conversion raises a Python exception, so markitdown prints a traceback (about 1.7 KB) on its stderr; an argument error prints one line on its stdout instead (host proof, section 4). The tool captures both and relays only the message: `convert-to-markdown: error: conversion failed: <message>`, where the message is the traceback's final `markitdown._exceptions.<Name>: ...` line and any lines after it (FileConversionException lists each converter's failure there), else the captured text whole.
- No prompts, no colour, no TTY detection, no `-t` on `docker run`: the same call gives the same streams whether a person or an agent runs it.

### Writing the output

The container's stdout streams into a temp file (`.<name>.<random>.tmp`) in the output's folder (in the system temp folder for `-o -`). On exit 0 the tool gives it the mode the umask allows and moves it into place with `os.replace` (or copies it to stdout). On any failure the temp file's contents become the relayed message when the container's stderr is empty (markitdown's argument errors, Output streams), and are dropped otherwise; on every exit, Ctrl-C included, the temp file is removed. A failed or interrupted conversion never leaves a partial or error-filled `.md`, and never touches an existing output.

### The image

- One constant, `MARKITDOWN_VERSION = "0.1.10"`, gives the image tag `0.1.10` and the build source `https://github.com/microsoft/markitdown.git#v0.1.10`. Bumping it is a new image, built on the next run.
- **The repository depends on the context** (Decision 12): `REPOSITORY = "markitdown-converter"` and `DEV_REPOSITORY = "markitdown-converter-dev"` sit beside `MARKITDOWN_VERSION`, and `repository(root)` returns `REPOSITORY` only when the tool's root (the folder holding `bin/` and `lib/`) holds a regular file `INSTALLED`, else `DEV_REPOSITORY`. `image(root)` is `<repository>:<MARKITDOWN_VERSION>`. Nothing else spells either name: the Makefile, `install.py`, `images.py`, e2e and the tests all go through these. `INSTALLED` is never tracked; a test in `make check` asserts the repo root resolves to the dev repository. A user who deletes `INSTALLED` by hand turns the installation into a dev context (its images then belong to `make clean`), and `install`/`uninstall` refuse the folder as not ours.
- **The label decides what is the tool's.** Every image the tool uses, replaces or removes carries `LABEL = "io.github.f0t0n.markitdown-converter=1"`. Before using or replacing the image, the tool reads its ID and config in one call, `docker image inspect --format '{{.Id}} {{json .Config}}' <image>`, and `carries_label` reads `Labels` from that JSON. The image counts as ours only when `Labels` holds that key with the value `"1"`. A config without `Labels` (real Docker 29.10.1 leaves the key out for an image built without labels), `null`, another value or output that doesn't parse all count as foreign. A foreign image at the tag is refused with exit 5 before anything is built, run or removed: `the image <ref> was not built by this tool (it lacks the label io.github.f0t0n.markitdown-converter=1); to keep it, first run: docker tag <ref> <name>; then clear the tag with: docker image rm <ref>, and re-run`. The keep step comes first, since `docker image rm` deletes an image whose only tag it is. The tool never removes, untags or forces anything to clear a foreign tag, and no flag overrides the refusal. Someone retagging between the inspect and the `docker run` or `docker build` is accepted, without a lock. The label proves only that an image carries it: an image built `FROM` the tool's image inherits it.
- Each conversion and `--prepare`: the ownership inspect above. A foreign image → exit 5. If it is missing: `docker version` to tell a stopped daemon (exit 4) from a missing image, print one notice line to stderr, then `docker build --label io.github.f0t0n.markitdown-converter=1 -t <image> <source>` (exit 5 if it fails; `--rebuild` carries the same label). Two first runs at once both build the same tag; that is accepted, without a lock.
- The conversion: `docker run --rm -i --pull never --network none --cap-drop ALL --security-opt no-new-privileges --read-only --tmpfs /tmp <image> [-x .ext] [--keep-data-uris]`, stdin from `INPUT`. `--pull never` stops Docker from fetching a Docker Hub image of the same name. Docker's exit 125 maps to 4, 126 and 127 to 5, any other non-zero to 1. The host proof (`tmp/prove-docker.sh`, 2026-12-12, Docker Desktop 29.10.1, arm64) converted every format in Formats with all these flags on, so all stay.
- The build from the git URL works on Docker Desktop: 100 s, an image of 1.04 GB, running as `nobody:nogroup` with entrypoint `markitdown`.
- `remove_images(repository, keep)` lists `docker image ls <repository> --filter label=io.github.f0t0n.markitdown-converter=1 --format '{{.Repository}}:{{.Tag}}'` (an exact repository match, so the dev and regular repositories never match each other, and the label, so an unrelated image someone tagged `markitdown-converter` is never touched) and removes each image but `keep` with `docker image rm <ref>`, never `-f`: Docker refuses an image a running container uses, so a conversion in progress keeps its image, which is reported and removed by a later run. It returns the refs it couldn't remove. The caller names the repository at the call. It never runs `image prune`, `system prune` or `builder prune`.
- **Who removes images:**

  | Context | Repository | Removes other versions (keep current) | Removes all |
  |---|---|---|---|
  | Installation | `markitdown-converter` | the installer, on every install and update | the shipped `uninstall` |
  | Clone | `markitdown-converter-dev` | `make build`, `make rebuild` | `make e2e` (before its first-run build), `make clean` |

  `--rebuild` refuses a foreign image at the tag before building, so the tag is never taken over. It also removes the image it replaced: it reads the old image ID first, from the ownership inspect (so the old image always carries the label; an image ID is the digest of its config, labels included) and, after the build, runs `docker image rm <old-id>` only if that ID changed **and has no tags left** (a dev and a regular build of one version can share an ID through the build cache; removing it by ID would delete the other context's image). Otherwise `docker build -t` over the tag would leave the old one behind untagged, 1 GB. A conversion, `--prepare` and the automatic build never remove an image.
- **Any change to how the image is built changes its tag.** Today `MARKITDOWN_VERSION` defines the build completely; a later change that keeps the version (a vendored Dockerfile, say) must add a tag suffix, or `--prepare` would keep the stale image.
- `lib/images.py` is a private entry for the clone's Makefile only (`prune`: keep this clone's current image; `remove`: keep none; both on `repository(root)`), run through `lib/run-python`. The installer and `uninstall` call `remove_images` in-process. Neither is part of the command's interface: agents can't delete images through `convert-to-markdown`.

### Formats

A `FORMATS` constant in `lib/docker.py`, beside `MARKITDOWN_VERSION` (both change on an upstream bump), lists the format families and their extensions. `--help` prints it as advice, not a closed list: markitdown also detects content, and the exit code is the real answer. From the v0.1.10 image (host proof: section 2c's converter listing, plus section 3's conversions; the listing misses converters that don't declare their extensions, such as Excel's):

| Family | Extensions | Note |
|---|---|---|
| PDF | `.pdf` | converted in the proof |
| Word | `.docx` | converted; not `.doc` |
| PowerPoint | `.pptx` | not `.ppt` |
| Excel | `.xlsx` | converted; one table per sheet |
| HTML | `.html .htm` | converted |
| CSV | `.csv` | converted, as a table |
| Text, Markdown, JSON | `.txt .text .md .markdown .json .jsonl` | passed through as text (JSON converted) |
| XML | `.xml` | passed through as text (converted) |
| Jupyter | `.ipynb` | |
| Outlook | `.msg` | |
| EPUB | `.epub` | |
| ZIP | `.zip` | each member converted (converted) |
| Images | `.jpg .jpeg .png` | metadata only (PNG converted) |

Audio (`.wav .mp3 .m4a .mp4`) is listed by markitdown but fails in this image (Decision 4), so it is left out.

### Help

`--help` holds, in this order: usage; a one-paragraph description (markitdown 0.1.10, sandboxed, no network); Formats, with the line that the suffix decides the converter; the options (markitdown's own marked "(markitdown option)"); the output path rules; examples (default, `-o dir/`, `-o file.md`, `-o -`, `-f`, `--keep-data-uris`, a `--prepare` warm-up for agents); the stdout/stderr contract; the exit codes; and the image (its name: `markitdown-converter:0.1.10` when run from an installation, `markitdown-converter-dev:0.1.10` from a clone; when it is built and what that costs, the pinned markitdown version, the sandbox flags, and that audio isn't supported); and, last, Uninstall: the uninstaller's path, what it removes, and that it needs Docker running for that. The path is written in `lib/cli.py`, so that the converter never imports the code that deletes; a test keeps it the same as the installer's.

## Tech Stack

- Python ≥ 3.11, standard library only, in `lib/`; a POSIX sh entry `bin/convert-to-markdown`.
- Docker (Docker Desktop on the macOS host), markitdown v0.1.10 built from upstream's Dockerfile.
- Dev tools, locked in `uv.lock` (owner commit): ruff, pyright, pytest, pytest-cov, pytest-xdist (`make test` runs one worker per CPU), diff-cover; shellcheck and gitleaks from the system.

## Commands

```sh
bin/convert-to-markdown report.pdf                   # → report.md beside it; prints its absolute path
bin/convert-to-markdown -o notes/ report.pdf         # → notes/report.md
bin/convert-to-markdown -o out.md -f report.pdf      # → out.md, replacing it
bin/convert-to-markdown -o - report.pdf | less       # Markdown on stdout
bin/convert-to-markdown --keep-data-uris deck.pptx   # → deck.md with its images inline
bin/convert-to-markdown --prepare                    # make sure the image exists (agents: before a batch)

# regular use, from a clone (host); without a clone, README's install command
make install   # export the newest pushed release into ~/.local/share/convert-to-markdown, build its image, link it, remove older regular images
make update    # host only (it fetches): git fetch --tags origin, then make install
make uninstall # run the installation's own uninstall: link, folder, every markitdown-converter image (dev images untouched)

# development (dev images: markitdown-converter-dev)
make build     # bin/convert-to-markdown --prepare, then remove older dev images (optional; the first conversion builds)
make rebuild   # bin/convert-to-markdown --rebuild, then remove older dev images
make clean     # remove every markitdown-converter-dev image; fails if one in use is kept
make setup     # uv sync --locked: dev tools in this platform's venv
make lint      # ruff check + ruff format --check
make types     # pyright strict
make test      # full pytest suite with coverage XML
make check     # what the pre-commit hook runs: doctor, binaries, secrets, shell, lint, types, tests, cover
make secrets-range BASE=<rev> HEAD=<rev>  # gitleaks on the commits BASE..HEAD, merges against their first parent; refuses binaries (CI: a PR)
make secrets-history                      # gitleaks on every commit of every ref; lists binaries (CI: a push to main; the owner, before the repository turned public)
make e2e       # needs Docker running (CI on ubuntu; the owner's Mac): removes every dev image, then rebuilds and converts; regular images untouched

# releases
make tag V=X.Y.Z       # agents, in the VM: release-check, then the local tag; prints "publish on the host: make release V=X.Y.Z"
make release V=X.Y.Z   # owner, on the macOS host: see Releasing
```

### Install, update, uninstall

Regular use runs from an **installation**: a release's export in `DEST = ~/.local/share/convert-to-markdown`, linked from `LINK = ~/.local/bin/convert-to-markdown` → `DEST/bin/convert-to-markdown`. Git clones are for development only. Both paths are fixed and, with `INSTALLED`, `install <tag>` and `uninstall`, form the surface shared between releases: an older release's Makefile or README line, or `install.sh`, runs another release's scripts, so none of them is ever renamed. The other way round, `install.sh` relies only on `DEST.new`, `install <tag>` and its exit code, and must work with the newest published release and with the next one.

**What a release ships** (the tag's `.gitattributes` marks everything else `export-ignore`, so `git archive` and GitHub's source tarball hold the same set): `bin/`, `lib/`, `install`, `uninstall`, `README.md`, `LICENSE`, `CHANGELOG.md`. `tests/test_archive.py` asserts that exact top-level set from `git archive $(git write-tree)` (the index, so the hook sees staged files) and that `INSTALLED` isn't in it. `.gitattributes` decides what installs, so it is an owner commit (Boundaries).

**Two ways in, one installer:**

| Path | Who | Gets the release | Then |
|---|---|---|---|
| A. From a clone | `make install` (host); `make update` = `git fetch --tags origin`, then `make install` | the newest semver `vX.Y.Z` tag whose commit is an ancestor of `origin/main` (pushed); `git archive --format=tar.gz <tag>` unpacked into `DEST.new` | `DEST.new/install <tag>` |
| B. No clone, no login | README's command (below), re-run to update | `install.sh`: the redirect of `releases/latest` for the newest tag; `archive/refs/tags/<tag>.tar.gz` unpacked (`--strip-components=1`) into `DEST.new` | `DEST.new/install <tag>` |

Both create `DEST.new` with `mkdir` (not `-p`), so one that is already there is refused with the `rm -r` command to clear it, and both check that `DEST.new/install` arrived before running it (sh has no `pipefail`, and macOS tar accepts empty input as an empty archive). The semver sort is the one `release-check` uses, in one make variable both share; no pushed tag refuses with "no release yet".

README's command (tested as written, Testing Strategy):

```sh
curl -fsSL https://raw.githubusercontent.com/f0t0n/markitdown-converter/main/install.sh | sh
```

**`install.sh`**, at the repository root, is POSIX `sh`, takes no options, asks nothing and never uses `sudo`. It isn't part of a release: it always runs from `main`, so a push to it is live at once. In order, it:

1. refuses a `HOME` that is unset, empty or not an absolute path;
2. finds the newest release from where `releases/latest` redirects, and refuses anything but `vX.Y.Z` with `no release found`: the redirect to `/releases` that GitHub gives a public repository with no Release, and near misses such as `v1.2.3-rc1`. Nothing is written before this. No API call, so GitHub's unauthenticated rate limit doesn't apply;
3. creates `DEST.new`;
4. downloads and unpacks the tarball. `tar` must succeed and `install` must exist, since a tarball cut off partway can already hold `install`;
5. hands over with `exec DEST.new/install <tag>`, stdin from `/dev/null`, so the installer's exit code is the command's.

- **`DEST.new` has one owner at a time.** From its own `mkdir` until the `exec` it is `install.sh`'s, which removes it after a failed or interrupted download, so the same command then works again. Signals are ignored during the `mkdir`, so none can leave it behind. From the `exec` on it is the installer's, and nothing of `install.sh` is left that could remove a folder another install created since. Some cases after the handover leave it behind, and the next run names it: no Python 3.11 that `uv` can get either, an interrupt while `uv` gets one, a terminal closed during the build.
- **Cut off anywhere, it does nothing:** all the work is in functions, called on the last line.
- The failures it reports exit 1, with the prefix `convert-to-markdown install: error:`. An interrupt during the download exits 130, without a message. Both of its `curl` calls carry `--proto '=https'`, which refuses a redirect to any other protocol; README's command doesn't, to stay short.
- **If README's `curl` itself fails, the command prints an error and exits 0,** because `sh` receives an empty script. README gives scripts a chained form that doesn't.
- README also shows how to read the script before running it, saved under a name of its own, with running it in a separate block.

The longer `curl` and `gh` lines in the READMEs of v0.1.x and v0.2.0 keep working.

**The installer**, `install <tag>` (POSIX sh → `lib/run-python lib/install.py install "$@"`), in order:

1. `HOME` set and the argument matches `^v[0-9]+\.[0-9]+\.[0-9]+$`, else exit 2.
2. Its own root, resolved, is exactly `DEST.new` and holds no `.git`, else exit 2 ("run it through make install or the README line"), touching nothing: `./install` in a clone can never move the clone.
3. `LINK` holds nothing, our link (`readlink`, without `-f`, is exactly `DEST/bin/convert-to-markdown`), or a broken link with that same target; anything else (a live link elsewhere, a file, a folder) → exit 2, naming it.
4. `DEST` is absent or holds `INSTALLED`, else exit 2 ("not ours"). A leftover `DEST.old` is removed.
5. Write `DEST.new/INSTALLED` holding the tag.
6. `DEST.new/bin/convert-to-markdown --prepare`: with the marker it builds the regular image, only if missing (after a version bump it always is; otherwise nothing is built). Exit 4 or 5 → the installer exits 1.
7. Swap: `DEST` → `DEST.old`, `DEST.new` → `DEST`, remove `DEST.old`. The link's target never changes. If the second move fails, `DEST` is moved back; if that fails too, the message gives the `mv` command.
8. `mkdir -p ~/.local/bin`; create the link, or replace the broken one.
9. `remove_images(REPOSITORY, keep=image(DEST))` in-process: one regular image left; one in use is kept with a warning.
10. Print `installed vX.Y.Z (was vA.B.C)` or `installed vX.Y.Z`; then `to uninstall, run: <DEST>/uninstall`, the real path through `shlex.quote`; then the `export PATH="$HOME/.local/bin:$PATH"` line if `~/.local/bin` isn't on `PATH` (shell startup files are never edited).

After a refusal in step 3 or 4, or a failure in 5 or 6, the installer removes `DEST.new` (proved its own by step 2) and leaves the old installation and its image untouched; Ctrl-C after step 2 and before the swap does the same (before step 2 it removes nothing). A failed build therefore costs nothing: the old release keeps working, and a re-run retries. The installer ignores SIGINT across the two renames of step 7, so Ctrl-C can't split the swap. **Every removal** (`DEST.new`, `DEST.old`, `DEST`, the link) `lstat`s the fixed path, refuses a symlink where a folder is expected, and never removes a resolved target.

**`uninstall`** (shipped; POSIX sh → `lib/run-python lib/install.py uninstall`; the installer's output, `--help`, `--uninstall` and README all name its path), in order:

1. Its own root is exactly `DEST` and holds `INSTALLED`, else exit 2.
2. `LINK`: anything but ours (as in install step 3; a broken link with our target counts as ours, since the target is a fixed path) → exit 2, nothing touched. Ours → removed; absent → fine.
3. `remove_images(REPOSITORY, keep=None)` in-process. No `docker` on `PATH` counts as nothing to remove. A stopped daemon or an image in use → exit 1, keeping `DEST` (its code is needed for a re-run, which finishes).
4. Remove `DEST`, `DEST.new` and `DEST.old`. Print a line that Docker's build cache is shared by all projects (`docker builder prune` is the owner's choice).

Dev images are never touched; `make clean` is for those, and `make uninstall clean` does both. `make uninstall` runs `DEST/uninstall` if it exists, else prints `not installed` and exits 0; without any clone, README gives `~/.local/share/convert-to-markdown/uninstall`.

**Exit codes** of `install` and `uninstall` (prefix `convert-to-markdown install:` / `uninstall:`): 0 done; 1 a step failed and the old state is intact (install) or images remain (uninstall); 2 refused, nothing changed but the removal of `DEST.new` (install steps 3 and 4; steps 1 and 2 leave it in place); 130 interrupted. The Makefile targets promise only zero or non-zero (make reports any failure as 2), with the reason on stderr. The exit-code contract callers rely on stays the command's.

**Updating is re-installing.** There is no shipped `update`: re-running README's command or `make update` installs the newest release over the old one; the installer builds only when the pinned version changed and always prunes. No step runs `--rebuild`: `--pull --no-cache` would slow every update and pick up newer unpinned dependencies. Agents never run `make install`, `make update` or `make uninstall`: they fetch, run fetched code or write outside the project (AGENTS.md, Workflow).

**Dev clones** need no install: `bin/convert-to-markdown` works in place, on `markitdown-converter-dev` images (Decision 12).

The tasks that build these also write README's Install (README's command, and from a clone `make install`), Update (re-run either) and Uninstall sections (`make uninstall`, or the installation's `uninstall` without a clone) and its Development notes (`bin/convert-to-markdown`, dev images, `make clean`); AGENTS.md's line that a release is a tag whose export is the installation (replacing "not a package or an archive"), and that `install`, `update`, `uninstall` and `release` are the owner's host commands; and the owner's `.gitattributes` commit, with the exact command handed to the owner. The `security-auditor` reviews `lib/install.py` (the own-root check before any `rm`, the `DEST.new`/`DEST.old` removals, link checks, quoting), the Makefile recipes and `install.sh` (removals, tar extraction).

### Releasing (`make release V=X.Y.Z`)

Every step that can fail without side effects runs first, and each checks whether it is already done, so a re-run after a failure finishes the job:

| Step | Behaviour | On failure |
|---|---|---|
| 1. `gh` usable | `command -v gh` and `gh auth status` | stops: "needs gh installed and logged in (gh auth login)" (this is what stops it in the VM, before any write) |
| 2. Tag | missing: `$(MAKE) tag` (all of `release-check`); present: on `main`, clean tree, the tag's commit is HEAD, and V's `CHANGELOG.md` section has entries (the tag skipped `release-check`) | stops; a tag not at HEAD is named, with `git tag -d vV` to re-tag (it isn't pushed yet) |
| 3. Push | `git push --atomic --no-follow-tags origin main vV` (both refs or neither; a remote `main` that moved ahead refuses it, so no fetch is needed; `push.followTags` can't add another local tag) | stops; the local tag stays, and a re-run pushes again |
| 4. Release | `gh release view vV` succeeds: say so, exit 0. Else read `$(MAKE) -s release-notes` into a variable (step 2 or `release-check` already refused empty notes), then `gh release create vV --verify-tag --title vV --notes-file -` | stops; a re-run's push is a no-op, then it creates the Release |

The tag is the release: no asset is uploaded, since GitHub's source tarball of the tag is expected to honour `.gitattributes` (checked on the host by the one-liner task's `tmp/` script) and is what `install.sh` installs. The notes are read before `gh` runs because `/bin/sh` has no `pipefail`: piping a failed `release-notes` straight into `gh` would publish empty notes. Agents never run `make release` (AGENTS.md, Workflow). The `security-auditor` reviews the recipe: it pushes and publishes with the owner's credentials. The task that adds it also updates AGENTS.md (Ship ends with the owner's `make release`; agents never run it), CONSTRAINTS.md (the Release row: also run by `make tag` and `make release`; the SHIP row) and README (Releases: `make release`, and that it needs `gh` logged in).

`bin/convert-to-markdown` resolves its own symlinks (so a symlink on `PATH` works) and `exec`s `lib/run-python lib/cli.py "$@"`. `lib/run-python` runs `python3` if it is 3.11+, else the interpreter `uv --no-config python find --system '>=3.11'` prints (after `uv --no-config python install --no-bin '>=3.11'` when it finds none), else exits 2 naming both; `install`, `uninstall` and the Makefile (for `lib/images.py`) use it too. Never `uv run`: the command runs from folders holding other people's files, and `uv run` executes a `.venv` in the current folder or above it on the host to read its version (`--no-project` doesn't stop it); `--system` skips virtual environments, `--no-config` skips their `uv.toml`, and `--no-bin` keeps the install from adding a `python3.X` to `~/.local/bin`.

## Project Structure

```
bin/convert-to-markdown → the command (POSIX sh): resolves its symlinks, execs lib/run-python lib/cli.py
install.sh              → what README's command pipes into sh, from main: downloads the newest release, execs its install; not shipped
install, uninstall      → shipped at the release root (POSIX sh): exec lib/run-python lib/install.py install|uninstall
lib/cli.py              → the CLI contract: argparse, help text, ExitCode, error → exit code, the atomic write
lib/paths.py            → resolve_output(input, output, force): the output path rules; reads the file system, writes nothing
lib/docker.py           → MARKITDOWN_VERSION, REPOSITORY, DEV_REPOSITORY, LABEL, repository(root), image(root), FORMATS, build source, carries_label(), ensure_image(), rebuild_image(), convert(), remove_images(repository, keep); raises DockerUnavailableError, ImageFailedError, ConversionFailedError
lib/install.py          → the installer and uninstaller: own-root and ownership checks, INSTALLED, --prepare, swap, link, prune
lib/images.py           → private entry for the clone's Makefile: `prune` (keep this clone's current image) or `remove` (keep none)
lib/run-python          → POSIX sh: the one Python 3.11+ lookup (python3, else uv)
.gitattributes          → export-ignore for everything a release doesn't ship (owner commit)
INSTALLED               → untracked; written only into an installation by the installer, holding its tag
tests/                  → pytest: test_paths.py, test_cli.py, test_entry.py, test_checks.py (Makefile checks, release and hook, B1), test_archive.py (what a release ships), test_install.py (installer, uninstall, Makefile targets, `install.sh`, README's install commands)
tests/fake_docker.py    → a fake `docker` put first on PATH, keeping image state (ls, rm and its in-use refusal, inspect); env vars pick its behaviour; logs its argv
tests/fake_gh.py        → a fake `gh` answering the calls `make release` makes; logs its argv
tests/fake_curl.py      → a fake `curl` serving `install.sh` and `git archive` tarballs as releases; refuses any other argv; logs its argv
tests/coverage_badge.py → draws README's coverage badge, assets/coverage.svg, from coverage.xml; run before a release
assets/                 → README's images (SVG text); not shipped
tests/fixtures/         → text-only fixtures (ASCII PDF, CSV, HTML); DOCX built at test time with zipfile
tests/e2e/              → end-to-end script against real Docker, run by `make e2e`
.github/workflows/check.yml → CI, on every PR and push to main (CONSTRAINTS.md, CI row; owner commit)
CONTRIBUTING.md, SECURITY.md → for contributors, and for reporting a vulnerability privately; not shipped
pyproject.toml, uv.lock → dev tools and their settings (ruff limits mirror CONSTRAINTS.md)
```

## Code Style

ruff (lint and format) and pyright strict; the complexity limits in `CONSTRAINTS.md` set in `pyproject.toml`. Small pure functions where the logic is, subprocess calls kept in `docker.py`, errors as exceptions mapped to exit codes in one place:

```python
class ExitCode(IntEnum):
    """The exit codes callers rely on; --help prints this table."""

    OK = 0
    CONVERSION_FAILED = 1
    USAGE = 2
    OUTPUT_EXISTS = 3
    DOCKER_UNAVAILABLE = 4
    IMAGE_FAILED = 5
    INTERRUPTED = 130


def default_output(source: Path) -> Path:
    """`a.pdf` -> `a.md` beside it; a name with no suffix gains `.md`."""
    return source.with_suffix(".md")
```

Messages start with `convert-to-markdown: error:`, name the path or value, and say what to do.

## Testing Strategy

- **Unit, `test_paths.py`:** every output path rule and its order, on `tmp_path`.
- **CLI, `test_cli.py`:** `cli.main(argv)` in-process (so coverage counts), with `tests/fake_docker` first on `PATH`. Cases: image present or missing, build passes or fails, run writes Markdown, run prints a traceback to stderr and exits 1 (only the exception message is relayed), run prints an argument error to stdout and exits 1, Docker exit 125 / 126, `docker` missing; `--prepare` with the image present (no build) and missing (one build), `--prepare` with `INPUT` or `--rebuild` (exit 2); `--rebuild` alone and with `INPUT`. Image naming and removal: with no `INSTALLED` the argv holds `markitdown-converter-dev:0.1.10`, with one the plain name; `--rebuild` removes the old ID when it changed and has no tags left, keeps it when unchanged, runs no `rm` when another tag still holds it, and still exits 0 when Docker refuses the `rm`. A foreign image at the tag (the fake's `labeled=False`, whose config has no `Labels`, as on real Docker) makes a conversion, `--prepare` and `--rebuild` (alone and with `INPUT`) exit 5 with the message, with no `build`, `run` or `image rm` and the image still tagged; `carries_label` is unit-tested on every config shape; the installer with a foreign regular image exits 1 and keeps the old installation. In-process tests of `images.main()` and `remove_images()`. Asserts: the recorded `docker` argv (`--network none`, `--pull never`, `-x .pdf`, `--keep-data-uris` only when given, no `-t`), the exit code, stdout exactly the path (or the Markdown, or nothing), nothing on stdout on failure, no `.md` and no temp file left after a failure, an existing output untouched. `--uninstall`, alone or with every other kind of argument, calls no Docker and leaves files and images as they were; `--help` wins over it, and a file of that name converts after `--`.
- **Entry, `test_entry.py`:** `bin/convert-to-markdown` as a subprocess: through a symlink, and the message when no Python is found (from `lib/run-python`); `shellcheck` on it, `lib/run-python`, `install` and `uninstall`.
- **Checks, `test_checks.py` (backlog B1):** in a temp git repo, `make binaries`, `make secrets`, `make release-check` and the pre-commit hook each block a deliberate violation, pass a clean control, and fail when their tool is missing (CONSTRAINTS.md, Proving each check works). `make binaries` is also proved against a `.gitattributes` override in both directions: a staged binary that a `diff` line shows as text is refused for the NUL bytes in its staged blob, and staged text that a `-diff` line hides from the diff is refused because `numstat` shows its row as `-`. `make secrets` and `make binaries` are also proved against a `refs/replace/` ref: `make secrets` still finds a staged token when the HEAD blob is replaced by the staged one (with `core.useReplaceRefs=true` in the repo's config) or when the staged blob is replaced by a clean one and the working copy edited after staging, and `make binaries` reads the staged blob, not its replacement. Each `make secrets` case first asserts that the ref really hides the change from plain git. The `Makefile` exports `GIT_NO_REPLACE_OBJECTS` once, at its top, so no target's git call follows a replace ref (`SPEC-replace-refs.md`). `make secrets` is also proved against global and system git config, which its guard and scan don't read (`GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `SPEC-diff-config.md`). It still finds a staged token that a `textconv` driver in global or in system config hides, or that `color.ui=always` in global config hides. It fails with its guard's own line when git cannot read the index (gitleaks alone passes then), and when the attribute files the scan reads show a path as binary that `make binaries` shows as text. Each case first asserts its precondition under plain git or a bare gitleaks scan: the setting hides the token, gitleaks passes on the unreadable index, or global config shows the path as text. `make secrets-range` and `make secrets-history` are proved the same way: a token inside the range, on a second branch, or only in a merge's resolution is found and never printed; a history git can't read, an unknown `BASE` and a committed `.gitleaks.toml` are refused; a binary refuses the range and is only listed for the history. `make release` against a local bare repo as `origin` and a fake `gh` on `PATH`: it refuses with `gh` missing or logged out, off `main`, or with a tag not at HEAD; it creates, pushes and publishes in that order; a re-run after a failing `gh` creates the Release exactly once; empty notes are refused. `make build` and `make rebuild` call the command with `--prepare` and `--rebuild` (fake `docker`) and keep only the current dev image; `make clean` removes only dev images.
- **Archive, `test_archive.py`:** `git archive $(git write-tree)` holds exactly `bin/`, `lib/`, `install`, `uninstall`, `README.md`, `LICENSE`, `CHANGELOG.md` at its top level, and no `INSTALLED`; the repo root resolves to `markitdown-converter-dev` (no stray `INSTALLED`).
- **Install, `test_install.py`:** everything with `HOME` set to `tmp_path`, so nothing is written outside it, and the stateful `fake_docker`.
  - *Installer and uninstall, in-process* (`install.main([...])`, so coverage counts), with `DEST.new` unpacked from `git archive` of the index tree: a first install writes `INSTALLED`, builds `markitdown-converter:<v>` once (never `-dev`), swaps, links and prints the PATH line; each refusal leaves everything but `DEST.new` unchanged (`DEST.new` is removed for steps 3 and 4 and kept for 1 and 2) (bad tag, own root not `DEST.new`, a `.git` in it, a live foreign link, a file or folder at the link, a `DEST` without `INSTALLED`); a failed build removes `DEST.new` and keeps the old `DEST` and its image; a broken link with our target is replaced; the prune removes older regular tags and never a `-dev` or `other:1` image; an image in use is kept with exit 0 and a warning; Ctrl-C before the swap exits 130 with `DEST` intact; a `HOME` with a space works; the uninstall line is printed before the PATH line, and run as printed it uninstalls; `--uninstall` through the installed command leaves the installation whole. Uninstall removes the link, `DEST` and every regular image, and keeps dev images; a foreign link is refused with nothing touched; no `docker` gives 0; a stopped daemon exits 1 with `DEST` kept, and a re-run finishes.
  - *Makefile, as subprocesses*, against a temp repo with tags v0.1.0 and v0.2.0 carrying different `MARKITDOWN_VERSION`s and a local bare repo as `origin` (no network): `make install` installs the newest pushed tag; a tag not on `origin/main` is not installed; no pushed tag refuses; `make update` fetches and moves v0.1.0 → v0.2.0 with one build and the old image removed; v0.1.0 → v0.1.1 with the same version builds nothing and still prunes; no call holds `--pull` or `--no-cache`; a leftover `DEST.new` is refused with the `rm -r` hint; `make uninstall` with nothing installed exits 0.
  - *README's commands*, taken from its fenced blocks as written and run with `sh -c`, `tests/fake_curl.py` first on `PATH`: the short command, at most 100 characters, installs, and a second run with a newer tag updates (one build, the old image pruned); the read-it-first commands run the same script.
  - *`install.sh`*, mostly against a stand-in `install`: no Release, a newest tag of `v1.2.3-rc1`, GitHub unreachable, and a `HOME` unset, empty or relative are refused before anything is written; a `DEST.new` it didn't create is left untouched; cut off at the end of any line, or inside a top-level one, it does nothing; a failed download, half a tarball, a release with no `install`, INT, HUP or TERM during the download, and TERM during the `mkdir` leave no `DEST.new`; the installer runs in the same process, with its exit code passed on, Ctrl-C working and stdin empty.
- **End to end, `make e2e`, with real Docker, in CI on ubuntu and on the owner's Mac at SHIP:** remove every dev image (recording the regular images' IDs); the first run prints the build notice and converts the ASCII PDF; the second run prints no notice; `-o -` equals the file output; every fixture converts with the sandbox flags on (PDF, DOCX, XLSX, CSV, HTML, JSON, XML, ZIP, PNG, the generated ones as in `tmp/prove-docker.sh`); a random `.bin` and a `.wav` give exit 1, one error line on stderr and no `.md`; the regular images' IDs are unchanged at the end. Exit 4 with Docker stopped is checked by hand. After the v0.1.0 release, the owner runs the real README line, then `convert-to-markdown fixture.pdf` from another folder.
- **Isolation, in a shared fixture for every test that runs git, the Makefile, the installer or the fakes:** `HOME` and `GH_CONFIG_DIR` set to `tmp_path`; `GH_TOKEN` and `GITHUB_TOKEN` unset; `DOCKER_HOST=unix:///nonexistent`; `shutil.which("docker")` and `which("gh")` asserted to be the fakes before any call; and every subprocess in a temp repo run without `GIT_INDEX_FILE`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_OBJECT_DIRECTORY` and `GIT_COMMON_DIR`, with `GIT_CONFIG_NOSYSTEM=1` and `GIT_CONFIG_GLOBAL` pointing at an empty file. The hook keeps `GIT_INDEX_FILE` for `make check`, so without this a test's git calls would read and write the real commit's index (a commit from a linked worktree has an absolute one). Only `test_archive.py`'s own `git write-tree` on the project keeps it. A test sets an absolute `GIT_INDEX_FILE` and asserts the temp-repo helper ignores it. This keeps host runs at SHIP off the owner's real Docker images and `gh` login.
- **Coverage:** ≥ 90% of changed lines in `lib/` (CONSTRAINTS.md). The hook runs the suite in the VM, where no Docker daemon is needed.
- **Fixtures, in this order of preference:**
  - *Text, committed:* a fixture that is readable text, with no NUL byte and no compressed or encoded stream (an ASCII PDF with plain content streams), is committed under `tests/fixtures/` like any other file.
  - *Binary, generated:* a binary format is built at test time from text in the test (stdlib only, as `tests/e2e/run.py` builds DOCX, XLSX, ZIP, PNG and WAV), into `tmp_path` or the e2e work folder under the gitignored `tmp/`, never into a tracked path.
  - *Binary, committed by the owner:* only a file that can't be generated, such as one that reproduces a conversion bug and can't be rebuilt from text. The owner commits it alone with `--no-verify` (CONSTRAINTS.md, Floor). It is made or cut down for the test, never a real document of the owner's, and its metadata is emptied (author and creator, a PDF's `/Author` and `/Producer`, a DOCX or XLSX `docProps/`, EXIF). gitleaks can't read it, so no scan catches personal data or a secret inside it: the owner checks it before committing, and once pushed it stays in history. Turning the reproducer into a generated fixture is preferred whenever it can be done. The task that needs it says so in `tasks/todo.md`, and the agent stops for that owner commit before its own.
  - A `.gitattributes` line can't turn a binary fixture into a text one: `make binaries` reads each staged blob by its object id and refuses one holding a NUL byte anywhere.
  - Deleting or renaming an owner-committed binary is an owner commit too: `numstat` shows its row as `-`.

## Boundaries

- **Always:** write a failing test first; keep every output rule, exit code and stream promise in this spec and `--help` in step; check paths before calling Docker; leave no partial output; pass every path to a subprocess as an argument list, never through a shell.
- **Ask first:** a new runtime dependency (the tool stays standard library only); changing an exit code, the stdout contract or a path rule (callers rely on them); exposing another markitdown option (Decision 7); dropping a sandbox flag; changing `MARKITDOWN_VERSION` or the build source (and re-reading `FORMATS` from the new image when it changes); anything in `pyproject.toml`'s tool settings, `uv.lock`, the `Makefile`, the hook or `.gitattributes` (owner commits); a new CI job, or a third-party action beyond `actions/checkout` and `astral-sh/setup-uv`; a README claim about a platform nobody has run; moving or renaming `bin/convert-to-markdown` (installed links point at it).
- **Never:** use, replace or remove an image without the tool's label, or offer a flag that overrides that; mount host folders into the container; give the container network; pass arbitrary arguments through to markitdown; overwrite an existing output without `-f`; create directories for `-o`; prompt for input; print anything but the result on stdout; let `install.sh`, the installer, `uninstall` or a Makefile target write any path outside the project but `~/.local/bin/convert-to-markdown`, `~/.local/share/convert-to-markdown{,.new,.old}` and the parent folders `mkdir -p` creates for them (`~/.local`, `~/.local/bin`, `~/.local/share`); remove an image outside the caller's own context's repository (only `remove_images` on `repository(root)` or `REPOSITORY` from an installation), or any image by ID that still has a tag; use `docker image rm -f`, `image prune`, `system prune` or `builder prune`; remove an image from a conversion, `--prepare` or the automatic build; rename `install`, `uninstall`, `INSTALLED` or the install paths (older releases and `install.sh` run them); change the address of README's command (owner, repository, branch `main`, `install.sh`) or stop it working under `sh` with no arguments (published READMEs hold it); let `install.sh` install anything but a published release or use `sudo`; track `INSTALLED`; put a token on a command line; edit shell startup files; run `make install`, `make update`, `make uninstall` or `make release` as an agent; give CI a secret, write access or `pull_request_target`; put an email address in a file.

## Success Criteria

1. On a host with no image, `bin/convert-to-markdown fixture.pdf` in a clone builds `markitdown-converter-dev:0.1.10` once (one notice line on stderr), writes `fixture.md` beside it, prints its absolute path, exits 0; a second run builds nothing.
2. Each output path rule 1–9 has a test, and the tests pass.
3. Every exit code in the table is produced by its documented cause in `test_cli.py`.
4. After a failed, refused or interrupted run, no `.md` and no temp file exist that didn't before, and an existing output is byte-for-byte unchanged.
5. A failed conversion puts one `convert-to-markdown: error: conversion failed: ...` message on stderr holding markitdown's exception message, never the whole traceback.
6. stdout holds exactly one line on a successful conversion (exactly the Markdown with `-o -`, nothing for `--prepare` and `--rebuild` alone) and is empty on failure.
7. The `docker run` argv holds `--rm -i --pull never --network none --cap-drop ALL --security-opt no-new-privileges --read-only --tmpfs /tmp` (less any flag the host proof drops), `--keep-data-uris` only when given, never `-t` and never `-v`.
8. `--prepare` builds only when the image is missing and exits 0 when it is ready; with `INPUT` or `--rebuild` it exits 2.
9. `--help` contains every section listed under Help, its exit-code table matches `ExitCode`, and its Formats section matches `FORMATS`.
10. `bin/convert-to-markdown` works when called through a symlink, and exits 2 with a clear message when neither Python 3.11+ nor uv is found.
11. `make check` passes in the VM in ≤ 30 s; `make e2e` passes on the macOS host and in CI (ubuntu) for every fixture.
12. B1 is done: `test_checks.py` proves `binaries`, `secrets`, `release-check` and the hook; B1 leaves the backlog in that commit.
13. `make release` passes its tests in Testing Strategy, and the owner's first real release (v0.1.0) goes out with it on the host.
14. `make help`'s first line names `bin/convert-to-markdown`; `make build` and `make rebuild` exit with the command's codes for `--prepare` and `--rebuild` (make reports any failure as 2).
15. The installer and `uninstall` refuse every case listed in Install, update, uninstall with nothing changed, never touch a path outside `~/.local/bin/convert-to-markdown` and `~/.local/share/convert-to-markdown{,.new,.old}` (beyond creating their parent folders), and a failed build leaves the old installation working; all as tested in `test_install.py`.
16. No garbage: after an install or update, `docker image ls markitdown-converter` shows only the installed release's image; after `make uninstall`, none, with dev images untouched; after `make build`, `make rebuild` or `make e2e`, `docker image ls markitdown-converter-dev` shows only the current one, and after `make clean`, none, with regular images untouched (each unless an image was in use); after `--rebuild`, no untagged leftover of the replaced build.
17. A release ships exactly `bin/`, `lib/`, `install`, `uninstall`, `README.md`, `LICENSE`, `CHANGELOG.md` (`test_archive.py`).
18. Installing works on the host from a clone, with `make install`, and without one, with README's command (Success Criterion 20); afterwards, with `~/.local/bin` on `PATH`, `convert-to-markdown report.pdf` works from any folder and uses `markitdown-converter:0.1.10`.
19. An image at the tool's tag without its label is never run, built over or removed: conversions, `--prepare`, `--rebuild` and the installer refuse it with exit 5 (or 1 for the installer) and the message's `docker tag` and `docker image rm` steps; proved with the fake `docker` in `test_cli.py` and `test_install.py`, and against real Docker on the macOS host (v0.1.1, `tasks/done/v0.1.1/todo.md`, Checkpoint F).
20. With no GitHub login, README's one command, at most 100 characters, installs the newest release on macOS and Linux, and a re-run builds nothing unless the release pins a new markitdown version (`test_install.py`: the install and the update through README's command, the re-run without a build through the installer and `make update`; the real run, on the owner's Mac and in a clean Linux container after `install.sh` is pushed and before v0.3.0 is released, is recorded in `tasks/done/v0.3.0/todo.md`). After a failed or interrupted download, the same command works again with nothing to clean up.
21. On every PR and push to `main`, CI on ubuntu scans the commits for secrets and then runs `make check`, and runs `make e2e` in its own job. macOS is checked on the owner's Mac before each release (CONSTRAINTS.md, CI and SHIP rows).
22. Someone who installed the tool can find the uninstaller without knowing its path: the installer prints the command after every install and update, and running it as printed uninstalls; `--help` and README name the same path; `convert-to-markdown --uninstall` names it too, exits 2 and removes nothing (`test_cli.py`, `test_install.py`).

## Out of Scope (Deferred)

Each with the trigger that would bring it in.

- Several inputs per call, stdin or URL input: one file covers the brief; a shell loop does the rest.
- `-p` (markitdown's plugins, for RTF through the image's sample plugin; the host proof converted RTF with it): the first RTF file the owner needs.
- Audio: needs network for the web service that transcribes it, and on arm64 a vendored Dockerfile that adds `flac`: the first audio file the owner needs.
- `.xls`, `.ppt`, `.doc`, RSS/Atom: not shown to work in this image; listed once a conversion proves them.
- `-c/--charset`: a legacy-encoded text or CSV file that comes out garbled.
- `-x/--extension` override: a misnamed file that can't be renamed. `-m/--mime-type`: never, it duplicates `-x`.
- A general passthrough of markitdown's options, or a `--list-formats` flag: rejected, not deferred (Decision 7; Formats).
- Azure Document Intelligence / Content Understanding: needs network and credentials.
- `--version`: no need now, and it needs a version source kept in step with the tags.
- Dry-run, JSON output, timeouts, quiet/verbose modes, creating missing directories.
- `docker builder prune` (the build cache is shared by every project; README names it), base-image layers `--pull` leaves behind, and the untagged image two simultaneous first builds can leave: not this tool's to remove.
- Rebuilding on every update: rejected (the owner: build only when the pinned version changed).
- `wget` for machines without `curl`: when a user asks. A Homebrew formula: likewise.
- A `--uninstall` that uninstalls: when users see the signpost and still ask for it. It would need a rule against accidents, such as `--uninstall --yes`, its own exit code for "images remain", and a change to the rule that the command can't delete images. The signpost can become that without breaking anyone.
- A second link in `~/.local/bin` for the uninstaller: one more path to own and check.
- A shipped `update` script: re-running README's command or `make update` is the update; brought in if that proves awkward.
- An uploaded release asset, checksums or signatures: GitHub's source tarball honours `.gitattributes` (host-checked before v0.1.0); brought in if it stops, if a user asks to verify the download offline, or if releases ever ship build output.
- `make check` on macOS in CI: when https://github.com/actions/runner-images/issues/15291 is closed as fixed (the matrix is in git, `225014d`). `make e2e` there: only if GitHub's macOS runners gain Docker.
- arm64 Linux, Intel macOS and Windows/WSL in CI: after the first user report from one of them.
- Diff coverage against the PR's base in CI: if an outside PR is merged with changed lines no test covers.
- A branch ruleset requiring CI on `main`: it would refuse `make release`'s direct push. Revisit with an owner bypass if a red PR is ever merged by mistake.
- Issue and PR templates, a code of conduct, Dependabot: after the first outside contributions show a need.
- `make install V=` to install an older release (rollback): the first bad release.
- Installing an unreleased HEAD: development runs `bin/convert-to-markdown` in the clone instead.
- Per-clone dev image names, a marker file written by `make install` into a clone, detecting the context from a release tag or an environment variable: rejected, not deferred (garbage when a worktree is deleted; a second copy of "installed" that drifts; git at runtime; a setting agents could flip).
- A vendored Dockerfile pinning `markitdown[all]==0.1.10` from PyPI: the fallback if the git-URL build fails on Docker Desktop, or if exact dependency pins become necessary.
- An allowlist in `make binaries` (path, or path plus blob hash): brought in if owner commits of binary fixtures become frequent enough to slow a release. It changes the checks' own files, so it would be an owner commit with its own delta spec.
- Scanning binary contents (text extraction before gitleaks, an EXIF or metadata check): brought in with an allowlist, if ever, since only then do agents commit binaries.
- `make convert` (a make wrapper around the command): rejected, not deferred (Decision 9).
- A `BINDIR`/`PREFIX` override for the install paths: the first need for folders other than `~/.local/bin` and `~/.local/share` (tests isolate through `HOME`); renaming them needs an expand/contract step, since older releases use them.
- System-wide installs, Windows, shell completion, a man page: no need.
- Public flags for removing images (`--prune-images`, `--remove-images`): rejected; agents would get a way to delete a 1 GB image (Decision 12).
- `uninstall` warning about a foreign `markitdown-converter:*` image it leaves: the first time someone asks why one is still there.
- A permanent `make e2e` case for a foreign tag: once a second regression in real Docker's label output shows that the one-off host check isn't enough.
- Checking the label again just before `docker run` or `docker build` (closing the retag race): if a tag is ever seen changing between the calls in real use. Not needed before `--rebuild`'s `docker image rm`, which removes by an ID already checked. `remove_images` removes by tag after its labelled `ls`, so a retag in that window is the same accepted race.
- A `textconv` driver or color setting in the repository's own config (`.git/config` and any file it includes or enables: `include.path`, `includeIf`, `config.worktree`): accepted, like the hook. Whoever can write it can already turn the hook off (`core.hooksPath`). `make secrets`' guard and scan no longer read global or system config (`SPEC-diff-config.md`), so the textconv residual `SPEC-binary-fixtures.md` accepted is closed when the driver comes from either of them.
- `GIT_CONFIG_COUNT` or `GIT_CONFIG_PARAMETERS` in the caller's environment: the hook's `env -i` already drops them, and only the owner's own `make secrets && git commit --no-verify` path keeps them. Revisit only if a check starts running outside the hook as someone else.
- `make binaries`' numstat half still reads global config, which `make secrets` no longer does, so the two can disagree about what is binary. `secrets`' guard refuses a disagreement that would hide text from gitleaks, and the other direction only refuses more. Revisit if a staged binary without a NUL byte is shown to hide a secret.
- Sharing the installer tests' setup to save time: at most about 1.2 s (`SPEC-test-workers.md`), and those tests would then depend on each other's files. Worth another look if `make check` passes 20 s on a quiet VM.
- Moving slow tests out of the hook: if `make check` passes 30 s on a quiet VM. The owner accepts that it can pass 30 s when the machine is busy. The limit in `CONSTRAINTS.md` stays 30 s.
- A `doctor` notice when global config sets a `textconv` driver or `color.ui=always`: only if someone here uses one on purpose. The scan ignores them.
- A `doctor` notice or a hook refusal when `refs/replace/` is non-empty: if a replace ref is ever found in this repository. The checks already ignore replace refs; a warning would help only someone who uses them on purpose.
- Grafts (`.git/info/grafts`), alternates and `GIT_OBJECT_DIRECTORY`: only if one is shown to change what `gitleaks --staged` or `git diff --cached` reads. Grafts change only a commit's parents, which neither scan reads, and the hook's `env -i` drops the variables.

## Open Questions

None. The host proof (`tmp/prove-docker.sh`, run by the owner on 2026-12-12) answered the last one: the git-URL build works, every listed format converts with all sandbox flags, and Formats holds what the image actually converts.
