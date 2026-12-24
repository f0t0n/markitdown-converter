# Contributing

Thank you for helping. For anything bigger than a small fix, open an issue first, so we agree on the change before you build it. Then open a pull request against `main`.

Found a vulnerability? Don't open an issue: see [`SECURITY.md`](SECURITY.md).

## Setup

Install the dev tools ([README, Development](README.md#development)), then, once per clone:

```sh
git config core.hooksPath .githooks   # turns on the pre-commit hook
make setup                            # installs the locked Python dev tools
make doctor                           # says what is still missing
```

## What every pull request needs

- **A green hook.** It runs `make check` on every commit. Never skip it with `--no-verify`.
- **A test that failed before your code and passes after it,** for any change in behaviour.
- **A line in `CHANGELOG.md`** under `[Unreleased]`, for a change a user would notice.
- **No binary files and no secrets,** in any commit: a later commit that removes one doesn't help, since CI scans them all.
- **A rebase onto `main`,** never a merge of `main` into your branch. The merge can bring `main`'s own binary files into the commits CI scans, and it refuses those.

[`CONSTRAINTS.md`](CONSTRAINTS.md) lists the checks and their thresholds. The hook also refuses a commit when the files it checked aren't exactly the ones being committed (untracked files, unstaged edits).

## What CI runs

On every pull request, on Ubuntu:

- a scan of your commits for secrets and binary files (`make secrets-range`), then `make check`;
- `make e2e`: it builds the image and converts sample PDF, DOCX, XLSX, CSV, HTML, JSON, XML, ZIP and PNG files with real Docker.

### On a Mac, run these steps yourself

CI doesn't test macOS, because GitHub's macOS runners often never start ([actions/runner-images#15291](https://github.com/actions/runner-images/issues/15291)). So if you work on a Mac, you must run CI's steps on it before you open the pull request, and again after each change to it. Work on a branch, not on your own `main`: the first command scans what the branch adds to `main`. With the branch rebased onto an up-to-date `main`, and Docker running:

```sh
make secrets-range BASE=main HEAD=HEAD   # scans your commits for secrets and binary files
make check                               # the hook's checks
make e2e                                 # real conversions; it first removes this tool's dev images
```

Say in the pull request that they passed, and on which macOS version. If you don't have a Mac, say that instead: the maintainer runs `make check` on one after your pull request is merged, and `make check` and `make e2e` before each release.

### Approval and failures

If it is your first contribution here, a maintainer has to approve the run before it starts.

`make e2e` can fail for a reason that isn't yours: markitdown's image installs dependencies whose versions aren't pinned, so a new one can break the build. Say so in the pull request, and the fix will be its own change.

## How a pull request lands

A maintainer reviews it, and squash-merges the exact commit that was reviewed. A new push means a new review.

Some files a maintainer commits separately, because they decide what is checked, how the maintainer's coding agents behave, or what people run straight from `main`. If your change needs one of them, say what and why in the pull request; after the review you'll be asked to take that part out, and the maintainer commits it:

- the checks: `Makefile`, `.githooks/`, `.github/`, `pyproject.toml`, `uv.lock`, `.gitattributes`, `.gitignore`, `CONSTRAINTS.md`, and any file that configures one of the tools they run or hides files from it (a `ruff.toml` or an `.ignore`, for example);
- the agent setup: any file a coding agent loads as instructions or configuration (`AGENTS.md`, `CLAUDE.md`, `.claude/`, `.mcp.json`, for example), and `routewise/`, `ai-library/`, `routewise.toml`, `ai-library.toml`, `ROUTING-BINDING.md`;
- `install.sh`, which every new install runs as soon as it is pushed.

Please don't edit the vendored folders (`routewise/`, `ai-library/`, and the copies in `.claude/`), which are replaced whole on every update, or the thresholds in `CONSTRAINTS.md`.

## Coding agents

[`AGENTS.md`](AGENTS.md) is the owner's own agent workflow. You don't need to read it or follow it. If you work with a coding agent, it may.

## License

Your contribution is licensed under the project's [MIT license](LICENSE).
