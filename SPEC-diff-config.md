# Spec Delta: `make secrets` ignores global and system git config, so no diff driver or color setting can hide a secret (backlog B8)

Status: implemented 2026-12-14. Approved by the owner and proposed 2026-12-14. Reviewed by `software-architect` twice the same day. The first review's Required finding (measure `gitleaks dir`'s file-type skip) showed that the first draft's blob scan leaks, and the measurements it led to found a second road; this draft replaces that design. The second review found no Critical or Required finding. Its six Optional ones are folded in, and measuring one of them (Assumption 5) added the git guard in New Behavior 1. `security-auditor`'s Required finding on the spec commit (measured: the scan and `make binaries` can then read different attribute files) made that guard a numstat check under the scan's own config. A change to how this repo is developed: it ships no release and adds no `CHANGELOG.md` line. Size M (`tasks/backlog.md`): one task across the `Makefile` (an owner commit, a check's own file), `tests/test_checks.py` and `CONSTRAINTS.md`, then the fold into `SPEC.md` and the backlog.

## Objective

`make secrets` can pass a staged secret. gitleaks reads the staged change from `git diff`, and git config shapes that output. Two settings in `~/.gitconfig` (or `~/.config/git/config`, or the system config) are each enough:

- **a textconv diff driver**, `diff.<driver>.textconv`, plus a `diff=<driver>` attribute in `.git/info/attributes` or in a `core.attributesFile`. That is backlog B8;
- **`color.ui = always`**, or `color.diff = always` or its old name `diff.color`. Color codes break the added lines, so gitleaks matches nothing. This is a new road, found while measuring this spec.

Neither needs a commit. The hook keeps `HOME`, so `~/.gitconfig` reaches the checks, and in the VM nothing reserves `HOME` or `.git/info/attributes` to the owner. On macOS, Homebrew git's system config sits under the Homebrew prefix, which the user can usually write (not measured).

After this change, gitleaks' git calls read no global or system config. The only config left is the repository's own: `.git/config` and any file it includes or enables (`include.path`, `includeIf`, `config.worktree`); adding one needs a write to `.git/config`. Attribute files outside the repository (`~/.config/git/attributes`, the system one) are still read, but without a driver an attribute can only mark a path binary (`-diff`). Which attribute files apply depends on config: git reads `~/.config/git/attributes` only when no `core.attributesFile` is set, so the scan, without global config, can read a different file from `make binaries`, which keeps it. The guard in New Behavior 1 therefore refuses a binary diff under the scan's own config. Anyone who can write that can already turn the hook off (`core.hooksPath`) or run code from git (`core.fsmonitor`), and the owner's rules gate writes to it. So a diff driver or color setting can no longer hide a staged secret from anyone who can't already beat every check.

The trigger has come: the owner logged B8 on 2026-12-14 as the next spec. This also closes the residual `SPEC-binary-fixtures.md` accepted ("a `diff=<driver>` attribute with a configured `diff.<driver>.textconv`") when the driver comes from global or system config.

## What was shown (2026-12-14, VM, git 2.53.0, gitleaks 8.30.1)

These ran in a scratch repo with an isolated `HOME`: a tracked `a.txt` gains a `FAKE_TOKEN`-shaped line and is staged. "Scan" is `gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow`, today's `make secrets` command.

| Case | Scan | Scan under `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1` |
|---|---|---|
| No config (control) | exit 1 | — |
| `*.txt diff=hide` in `.git/info/attributes`, `diff.hide.textconv = true` in `~/.gitconfig` | **exit 0** | exit 1 |
| As above, plus `color.ui = always` in `~/.gitconfig` | **exit 0** | exit 1 |
| `color.ui = always` alone in `~/.gitconfig` | **exit 0** | exit 1 |
| `color.diff = always` alone; `diff.color = always` with `color.diff.new = red` | **exit 0** each | — |
| `core.attributesFile` naming a file with `*.txt diff=hide`, plus the driver, both in `~/.gitconfig` | **exit 0** | exit 1 |
| The driver and attribute in `.git/config` and `.git/info/attributes` (the repository's own config) | exit 0 | **exit 0**: accepted, see Objective |
| `diff.noprefix`, `diff.mnemonicPrefix`, `diff.suppressBlankEmpty`, `diff.relative`, `core.quotePath`, `diff.wsErrorHighlight`, `diff.colorMoved` in `~/.gitconfig` | exit 1 each (harmless) | — |
| `color.ui = always` in `~/.config/git/config` (XDG) | **exit 0** | exit 1 |
| `color.ui = always` in a file named by `GIT_CONFIG_SYSTEM` | **exit 0** | exit 1 (`GIT_CONFIG_NOSYSTEM` wins) |
| `*.txt -diff` in `~/.config/git/attributes` | exit 0 | exit 0, but `git diff --cached --numstat` shows `-`, so `make binaries` refuses it |
| As above, plus `core.attributesFile` naming an empty file in `~/.gitconfig` | exit 1 (numstat with global config: `1 0 a.txt`) | **exit 0**: without global config git falls back to `~/.config/git/attributes` (numstat `- - a.txt`), while `make binaries`, which keeps global config, sees text. This is why the guard runs numstat under the scan's config |
| git fails under gitleaks: `GIT_DIR=/nonexistent`, outside a repository, or a corrupt index (`GIT_INDEX_FILE` naming a garbage file; `git diff --cached --name-only` exits 128) | **exit 0** each: gitleaks passes when its own git call fails | — |
| `git status` in this repository under `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1` | — | exit 0: git needs no global config here (no `safe.directory`; the VM user owns the clone) |

Two other designs were measured and rejected (see Assumptions 2):

- **A scan of the staged blobs** (`git cat-file blob <oid>` into a temp folder, then `gitleaks dir`, the backlog row's fix): `gitleaks dir` and `gitleaks stdin` skip a NUL-free text file whose first bytes look like a binary type. A token after a first line of `{\rtf1`, `%PDF-1.4` or `%!PS-Adobe` was skipped ("skipping binary file mime_type=application/rtf") and exited 0. The diff scan has no such skip: the same `{\rtf1` file with no driver exits 1. Also, `gitleaks dir` loads a `.gitleaks.toml` from the folder it scans.
- **Pinning single settings** (`GIT_CONFIG_COUNT` with `color.ui=never` and `color.diff=never`): it closes the color road, but a textconv driver can't be turned off without knowing its name, and every other setting would need the same enumeration.

## Current Behavior

- `Makefile` `secrets` refuses a root `.gitleaks.toml` or `.gitleaksignore` (any case, tracked or only on disk), then runs `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow`. gitleaks' git calls read the global and system config.
- The top-level `export GIT_NO_REPLACE_OBJECTS := 1` (`SPEC-replace-refs.md`) keeps those calls on the real objects.
- `tests/conftest.py` `TempRepo.env` already runs every test's git and `make` with `GIT_CONFIG_NOSYSTEM=1` and `GIT_CONFIG_GLOBAL` pointing at an empty file, `TempRepo.empty_config`.

## New Behavior

1. **The scan runs without global or system config, and only after git shows it can read the index under the same config** (owner commit). After the refusals, unchanged, the recipe runs:
   - a guard, `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git diff --cached --numstat`, with two refusals:
     - if git fails, it prints `secrets: git cannot read the staged changes without global config, so gitleaks would scan nothing` and exits non-zero. gitleaks exits 0 when its own git call fails (What was shown). Without this, a clone that needs global config (a `safe.directory` on the host) would pass every staged secret, while `git commit`, which reads that config, goes through;
     - if any row's first field is `-`, it prints those paths and `secrets: without global config git shows these as binary, so gitleaks can't read them`, and exits non-zero. Under the scan's config a path can be binary that `make binaries`, reading global config, shows as text (What was shown), and gitleaks matches nothing in "Binary files differ";
   - `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow`.

   The reason goes in the comment block above `secrets:`, not inside the recipe (a tab-indented `#` line would be echoed and would break Success Criterion 4's count): global and system config can rewrite the diff gitleaks reads (a textconv driver, color); the repository's own config is trusted like the hook; and gitleaks passes when git fails.
2. **Only these two lines.** The variables are not exported at the top of the `Makefile`: `release` needs the owner's global config (`gh`'s credential helper, `user.*`), and no other check reads diff text.
3. **Tests (`tests/test_checks.py`, `make secrets` section).** Each stages a token line in a committed `config.txt` and asserts a precondition first. The first three then assert that `make secrets` fails through `assert_leak_found` (a `leaks found` line, no token in the output); the last two assert the guard's own line instead, since the guard stops the run before gitleaks starts, and that the token is not in the output:
   - **global textconv:** `*.txt diff=hide` in `.git/info/attributes`, `diff.hide.textconv = true` written to `temp_repo.empty_config` (the test's global config). Precondition: `FAKE_TOKEN` is not in `git diff --cached` under `TempRepo.env`.
   - **global color:** `color.ui = always` in `temp_repo.empty_config`. Precondition: today's scan command, run directly under `TempRepo.env`, exits 0, so color really hides the token with this gitleaks.
   - **system config:** the textconv driver in a separate file named by `GIT_CONFIG_SYSTEM`, with `GIT_CONFIG_NOSYSTEM` removed from the environment `make` gets. Precondition: as in the first test, under that environment. This proves `GIT_CONFIG_NOSYSTEM=1` on the scan line.
   - **git can't read the index:** a staged token, then `make secrets` with `GIT_INDEX_FILE` naming a file of garbage bytes. Precondition: today's scan command, run directly under that environment, exits 0 (gitleaks still passes on a git failure). Then `make secrets` exits non-zero, its output holds the guard's `secrets: git cannot read` line, and the token is not in it.

   - **attribute files disagree:** in the test's isolated `HOME`, `*.txt -diff` in `.config/git/attributes`, and `core.attributesFile` naming an empty file in `temp_repo.empty_config`; `XDG_CONFIG_HOME` is dropped from the environment so git uses `HOME/.config`. Preconditions: `git diff --cached --numstat` under that environment shows counts, not `-`, for `config.txt`; and the scan command run directly with `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1` exits 0. Then `make binaries` passes and `make secrets` exits non-zero with the guard's `secrets: without global config git shows these as binary` line naming `config.txt`. Against today's `Makefile` it is red only on that line: `make secrets` already fails there (today's scan reads global config and finds the token), so the test guards the gap this change would open rather than one open today. It is red against the new scan line without the guard's numstat refusal.

   The third, fourth and fifth tests need an environment `TempRepo.env` doesn't give, and `tests/conftest.py` stays unchanged. Each builds its own in `test_checks.py`. It follows `make_in`'s `subprocess.run([MAKE, "-f", "Makefile", "--no-print-directory", ...])` shape and its strip of an inherited `MAKEFLAGS`, `MFLAGS` and `MAKELEVEL` (still needed under `make test`), but takes its environment from `temp_repo.env(tools_path(tmp_path))` minus or plus the variables it needs, never from `os.environ`, so no host `GIT_*` variable reaches it. Its precondition runs under the same environment. A precondition that runs gitleaks directly uses the `tools_path` PATH and the same `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML`.

   Existing `make secrets` tests stay as they are.
4. **Docs:**
   - `CONSTRAINTS.md`, the "Secrets" row: the rule's parenthesis gains "no global or system git config (`GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`), so no diff driver or color setting rewrites what gitleaks reads", and the "Checked by" command matches the new line. This raises the bar; it is not a loosening.
   - `SPEC.md`, Testing Strategy, the "Checks, `test_checks.py`" bullet: `make secrets` is proved against a textconv driver and `color.ui=always` in global and system config. Out of Scope loses the B8 line and gains this spec's Out of Scope items.
   - `SPEC-binary-fixtures.md` is not edited (it is implemented). `SPEC.md` records that the textconv residual it accepted is closed for global and system config.
   - `tasks/backlog.md`: row B8 leaves in the commit that fixes it.

### Commits

As in `SPEC-replace-refs.md`, Commits:

1. The agent writes the failing tests, shows them red against today's `Makefile`, and prepares the `Makefile` change.
2. After `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone with the command the agent hands over: `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …`.
3. The agent waits until `git log -1 -- Makefile` shows that commit.
4. The agent commits the tests and `CONSTRAINTS.md` (Task 23), then `SPEC.md`, this spec's status and the backlog (Task 24), through the hook. Task numbers continue from Task 23, checkpoints from I.

## Success Criteria

1. All five new tests fail against today's `Makefile` and pass with the new one. The fifth (attribute files disagree) fails today only on the guard's line, not on `make secrets` failing; the task records that, and that it also fails against the new scan line with the guard's numstat refusal removed. Each checks its precondition and the finding line, not the exit code alone. The red run is recorded in the task before the owner commit.
2. Mutations the tests catch (the agent runs each, then restores): dropping `GIT_CONFIG_GLOBAL=/dev/null` fails the textconv and color tests; dropping `GIT_CONFIG_NOSYSTEM=1` fails the system-config test; dropping the guard fails the unreadable-index and attribute-files tests; dropping the guard's refusal of `-` rows fails the attribute-files test; dropping the two variables from the guard alone (so it reads global config while gitleaks does not) fails the attribute-files test.
3. `make check` passes through the hook in the VM within 30 s (CONSTRAINTS.md, Hook duration). On the macOS host, `make secrets` passes on a clean index and the owner's commit command passes with only `Makefile` staged.
4. `git grep -n 'GIT_CONFIG_GLOBAL\|GIT_CONFIG_NOSYSTEM' -- Makefile | grep -v ':#'` prints exactly two lines, the guard and the scan line in `secrets`.
5. `CONSTRAINTS.md`'s "Secrets" row, `SPEC.md` and `tasks/backlog.md` read as in New Behavior 4. `git grep -n 'B8' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing.
6. What must NOT change: `.githooks/pre-commit`, `pyproject.toml`, `uv.lock`, `.gitattributes`, `tests/conftest.py`, every `Makefile` recipe except the `secrets` guard and scan lines (the comment block above `secrets:` gains the reason, and nothing else in it changes), and every test outside the `make secrets` section. `git diff --stat <base>..<ship> -- . ':!logs'` lists only `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`, `SPEC.md`, `SPEC-diff-config.md`, `tasks/backlog.md`, and the plan and todo under `tasks/done/diff-config/`. Any unrelated owner commit in that range is listed in the task.
7. `code-reviewer` and `security-auditor` report no Critical or Required finding on the task's diff.
8. When it ships: this file's `Status:` reads `implemented`, its content is folded into `SPEC.md`, and the plan and todo are in `tasks/done/diff-config/`.

## Boundaries

These are only the deltas; everything else inherits from `SPEC.md` and `CONSTRAINTS.md`.

- **Always:** the `Makefile` change is the owner's commit, alone, made after review with the command the agent hands over.
- **Never:** remove or weaken the refusals in front of the scan. Never export the two variables for other targets. Never edit the hook, the owner's git config or any attributes file for this change: the check ignores them; it doesn't clean them up.

## Assumptions (correct me now, or the plan proceeds with them)

1. **No release.** As with `SPEC-replace-refs.md`, only a development check changes; nothing an installed user runs.
2. **Ignore config, don't scan around it.** The backlog row's blob scan is dropped: gitleaks' file-type skip lets a token through it (measured), and it would put staged secrets in a temp folder. Pinning single settings can't name an unknown driver. Dropping global and system config is one line and covers settings nobody has measured yet.
3. **The color road belongs in this spec.** It is not in B8, but the same line closes it, and its harm is the same leaked secret.
4. **`.git/config` is trusted.** Whoever can write it can already turn the hook off (`core.hooksPath`), so the check does not try to defend against it. The owner's rules gate edits to it in the VM.
5. **gitleaks' git calls need no global config.** They read a local repository, so no credential helper, `user.*` or `safe.directory` is needed. Measured in the VM; the owner's host check (Success Criterion 3) confirms it on macOS. If a clone ever needs `safe.directory` (one owned by another user), the guard in New Behavior 1 fails the target. gitleaks alone would pass (measured), so the guard is what makes this fail closed.

## Out of Scope (Deferred)

- `GIT_CONFIG_COUNT` or `GIT_CONFIG_PARAMETERS` in the caller's environment: the hook's `env -i` already drops them. Only the owner's own `make secrets && git commit --no-verify` path keeps them, and that runs as the owner. Revisit only if a check starts running outside the hook as someone else.
- `make binaries`' numstat half still reads global config, which the scan no longer does, so the two can disagree about what is binary. A textconv driver can show a binary file as text, but the NUL half still refuses any blob holding a NUL byte, and a secret in NUL-free text now reaches gitleaks. Any such disagreement in the direction that hides text from gitleaks is refused by the guard's numstat check, which runs under the scan's config. The other direction (the scan sees text that `binaries` calls binary) only refuses more. Revisit if a staged binary without a NUL byte is shown to hide a secret.
- A `doctor` notice when global config sets a textconv driver or `color.ui=always`: only if someone here uses one on purpose. The scan ignores them.

## Open Questions

None, if the Assumptions stand.
