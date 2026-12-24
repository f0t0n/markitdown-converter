# Spec Delta: a short install command (v0.3.0)

Status: implemented 2026-12-24 (v0.3.0; folded into `SPEC.md`). Approved by the owner 2026-12-24. Made more precise the same day after `software-architect`, `security-auditor` and `code-reviewer` (no Critical finding; the command and the design are unchanged)

## Objective

Installing should take one short command that a person can read, remember and trust:

```sh
curl -fsSL https://raw.githubusercontent.com/f0t0n/markitdown-converter/main/install.sh | sh
```

Today's `curl` line (`SPEC.md`, Install, path C) is a whole script squeezed into about 600 characters. Nobody can check it by eye, and it is the first thing a newcomer meets. It is that long because `SPEC.md`'s Boundaries say never to pipe `curl` into `sh`. The rule buys little here: the long line already runs downloaded code unread, from the same repository, over the same HTTPS. The owner asked for the short form on 2026-12-24.

## Current behavior

`SPEC.md`, Install, update, uninstall: three ways in. A: `make install` from a clone. B: README's `gh` line. C: README's `curl` line. B and C are long one-liners tested verbatim. If a download fails, both leave the staging folder `DEST.new` behind, and the next run stops until the user removes it.

## New behavior

1. **`install.sh`, at the repository root,** is a POSIX `sh` script that does what path C's line does, in the same order:
   1. It refuses a `HOME` that is unset, empty or not an absolute path, before any download or write.
   2. It finds the newest release from where `releases/latest` redirects, and refuses anything but `vX.Y.Z` with `no release found`, before writing anything.
   3. It creates `DEST.new` with `mkdir`, so two installs can't share it.
   4. It downloads and unpacks the release's tarball. `tar` must succeed and `install` must exist: a tarball cut off partway can already hold `install`.
   5. It hands over with `exec DEST.new/install <tag>`, standard input reading from `/dev/null`, so the installer's exit code is the command's.

   Both of its `curl` calls keep `--proto '=https'`. It asks no questions, never uses `sudo`, and takes no options.
2. **A script that arrives incomplete does nothing,** wherever it is cut off. All the work is in functions, and the call that starts it is the last line.
3. **`DEST.new` has one owner at a time.**
   - From its own successful `mkdir` until the `exec`, it is `install.sh`'s. If the download fails or is interrupted (Ctrl-C, a closed terminal), `install.sh` removes it, so the next run just works. A signal that arrives during the `mkdir` can't leave it behind.
   - From the `exec` on, it is the installer's, whose rules don't change. `install.sh` is gone by then, so it can never remove a folder that a second install has created since.
   - One that `install.sh` didn't create is never removed: it stops and names the folder, with the `rm -r` command, since another install may be running.
   - Some cases after the handover still leave it behind, as today: no Python 3.11 that `uv` can get either, an interrupt while `uv` gets one, and a terminal closed while the image builds. The next run names it, and README keeps saying so.
4. **Messages** start with `convert-to-markdown install: error:` and go to stderr. Its own failures exit 1, and an interrupt exits 130.
5. **README shows the short command alone** under Install, followed by a way to read the script first:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/f0t0n/markitdown-converter/main/install.sh -o convert-to-markdown-install.sh && less convert-to-markdown-install.sh
   ```

   and, in a block of its own, so that pasting the first can't run a script the reader has just decided against:

   ```sh
   sh convert-to-markdown-install.sh
   ```

   The file gets a name of its own so that it can't overwrite, or be mistaken for, an `install.sh` already in the folder.
   Update is the same command again. "What the install line does" becomes a short list with a link to the script.
6. **Path B, the `gh` line, goes away.** It existed because the repository was private. From a clone, `make install` stays as it is.
7. **`install.sh` stays out of releases** (`.gitattributes` leaves out what it doesn't list): it is always fetched from `main`. So `install`, `uninstall`, `lib/`, `bin/` and the `Makefile` don't change.

## What this trades away

- **`install.sh` is live as soon as it is pushed,** while the tool itself still changes only with a release. A broken push breaks new installs until it is fixed; existing installations keep working. The tests, the review gate and CI cover it, and an outside pull request that touches it goes the way of a protected path: the owner commits that part (AGENTS.md).
- **If the first `curl` fails, the command still exits 0,** because `sh` receives an empty script. `curl` prints its error, but a calling script can't rely on the exit code. Such a script should download the file, then run it.
- **The pasted command has no `--proto '=https'`,** to stay short: it relies on GitHub not redirecting that address to plain HTTP. On 2026-12-24 it answered directly, with no redirect. Both `curl` calls inside the script keep the flag.
- **Considered and rejected:** serving `install.sh` as a release asset, so that it changes only with a release. It makes `make release` upload a file, and a broken script could then be fixed only by a new release.

## Testing

- `tests/test_install.py` takes the command from README as written and runs it with `sh -c`, against `tests/fake_curl.py`, which now also serves the working tree's `install.sh`. The current tests of the `curl` line carry over (install, update, no release, prerelease tag), and the failed-download test now expects a clean retry.
- New tests:
  - the script cut off at the end of each line, and inside each top-level line, writes nothing and calls nothing;
  - `HOME` unset, empty or relative is refused before any call;
  - an interrupted download, and a tarball cut off halfway, remove `DEST.new`;
  - an existing `DEST.new` is refused and left untouched;
  - a `DEST.new` that appears after the handover is left alone;
  - the installer's exit code is passed on.
- The `gh` line's tests go, with the parts of `tests/fake_gh.py` only they use. `make release`'s tests keep the rest. The published releases that `fake_curl` serves move from `FakeGh` to `FakeCurl`, their only user.
- `make shell` already checks every tracked `sh` script, so `install.sh` needs no change to the `Makefile`.

## Success criteria

1. README's Install has exactly one command to paste, at most 100 characters, and it installs the newest release with no GitHub login.
2. Running it again updates, and builds no image unless the release pins a new markitdown version.
3. A script cut off anywhere before its final call changes nothing and downloads nothing.
4. After a failed or interrupted download, the same command works again with no manual cleanup.
5. With no usable release, no usable `HOME`, or a `DEST.new` it didn't create, it stops with a message that says what to do, and changes nothing.
6. After the push, the command works for real on the owner's Mac and in a clean Linux container.
7. What must not change: `make install`, `make update`, `make uninstall`, the files a release ships, and the two long lines in the READMEs of v0.1.x and v0.2.0, which keep working.

## Boundaries

Changes to `SPEC.md`'s; the rest stays.

- **Dropped from Never:** pipe `curl` into `sh`.
- **Added to Never:** change the command's address (owner, repository, branch `main`, file name) or stop `install.sh` working under `sh` with no arguments, since published READMEs hold that command; let `install.sh` install anything but a published release, use `sudo`, or write outside the paths the installer may already write.
- **Added to the compatibility rule** (`SPEC.md`, Install): `install.sh` relies only on `DEST.new`, `install <tag>` and its exit code, and must work with the newest published release and with the next one.
- **Added to the protected paths,** in `AGENTS.md` and `CONTRIBUTING.md`: `install.sh`, as a kind of its own: a file users run straight from `main`.

## Documents to change

- `SPEC.md`: Decision 11, the three ways in, the text and README lines after them, "both README lines" under Releasing, the test files and tests, Success Criteria 18 and 20, Boundaries.
- `README.md`: Requirements (`gh` is no longer a way to install), Install, Update.
- `SECURITY.md`: its scope names `install.sh`. `AGENTS.md` and `CONTRIBUTING.md`: the protected paths. `CHANGELOG.md`: the new command, and the `gh` line removed.

## Out of scope

- `wget` for machines without `curl`: when a user asks.
- An option to install a given version: with the first bad release, as `SPEC.md` already says for `make install V=`.
- Checksums or signatures: unchanged from `SPEC.md`.
- A Homebrew formula or a custom domain.

## Open questions

None.
