# Spec Delta: the checks ignore git's replace refs (backlog B7)

Status: implemented 2026-12-14. Approved by the owner 2026-12-14. Proposed 2026-12-14, reviewed by `software-architect` the same day; its one Required finding (measure diff drivers) and three Optional ones are folded in. A change to how this repo is developed: it ships no release and adds no `CHANGELOG.md` line. Size M (`tasks/backlog.md`): one task across the `Makefile` (an owner commit, a check's own file), `tests/test_checks.py`, `CONSTRAINTS.md`, `SPEC.md` and the backlog.

## Objective

`make secrets` can pass a staged secret. gitleaks' git calls follow `refs/replace/`, and anyone who can write to the local repository can make one. `make binaries` already ignores replace refs; `make secrets` and every other target don't. After this change no git call any `Makefile` target makes follows a replace ref, so each check reads the objects the commit will hold.

The backlog row's trigger has come: the owner opened this spec, which counts the agent's local git state as part of the threat model. This spec closes only the replace-ref road. A second road through local git state, a `textconv` diff driver, was measured during review and leaks too. It is not closed here; see Out of Scope.

## What was shown (2026-12-14, VM, git 2.53.0, gitleaks 8.30.1)

These were run in scratch repos with `gitleaks git --pre-commit --staged --redact --no-banner`, the scan `make secrets` runs. The token is `FAKE_TOKEN`'s shape from `tests/test_checks.py`.

| Case | gitleaks | with `GIT_NO_REPLACE_OBJECTS=1` |
|---|---|---|
| A. A tracked file gains a token line and is staged; its **HEAD blob** is replaced by the staged blob (`git replace <HEAD:path> <:path>`) | exit 0 (passes) | exit 1 |
| B. A new file holding a token is staged; its **staged blob** is replaced by a clean blob; the working copy is left as staged | exit 1 | — |
| C. As B, then the working copy is edited after staging | exit 0 (passes) | exit 1 |
| D. HEAD's **tree** is replaced by the staged tree | exit 0 | exit 1 |

- In case A, `git commit` then commits normally. The new commit's real blob holds the token, and the replace ref is never pushed, so the secret reaches `origin` unscanned.
- Case B is caught only because `git diff` reads an up-to-date working file instead of the blob, which is why the backlog row's own test, a replaced staged blob, passes today. It needs the edit in case C to show the hole.
- Through the hook, case C is already refused, because the hook rejects a file whose disk bytes differ from its staged blob. It stays open when `make secrets` runs on its own, which is the owner's `make secrets && git commit --no-verify` path (CONSTRAINTS.md, Floor). That is why it gets a test.
- Case D is harmless today, because `git commit` sees the same replaced tree and refuses with "nothing to commit". It is covered by the same fix and gets no test of its own.

## Current Behavior

- `Makefile` `binaries` sets `export GIT_NO_REPLACE_OBJECTS=1;` at the start of its own recipe, with a comment above it. `test_binaries_reads_the_staged_blob_not_a_replacement` proves it.
- `Makefile` `secrets` runs `env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML gitleaks git --pre-commit --staged …` with replace refs on. No test stages a secret behind a replace ref.
- Every other target's git calls (`doctor`, `shell`, `lint`, `check`'s staged notice, `install`, `update`, `version`, `release-check`, `release-notes`, `tag`, `release`) follow replace refs.
- The hook runs `make` under `env -i`, so a variable has to come from the `Makefile`, not from the caller.

## New Behavior

1. **One export, at the top of the `Makefile`** (owner commit): `export GIT_NO_REPLACE_OBJECTS := 1`, beside the other top-level settings, with a one-line comment saying why: a `refs/replace/` ref could show a check, or `git archive`, another object than the one committed. make exports it into every recipe and every process a recipe starts, including gitleaks, xargs' `sh` in `binaries`, `uv run` and the installer.
2. **`binaries` drops its own `export GIT_NO_REPLACE_OBJECTS=1;`**, so the rule lives in one place. Its comment no longer says "exported once" about itself; it keeps the reason (the blob is read by its object ID). `test_binaries_reads_the_staged_blob_not_a_replacement` now proves that the top-level export reaches xargs' `sh`.
3. **The `secrets` recipe is otherwise unchanged.** It keeps the same scan, the same refusals of `.gitleaks.toml` and `.gitleaksignore`, and the same `env -u`.
4. **Tests (`tests/test_checks.py`, `make secrets` section), written first and red against today's `Makefile`:**
   - case A: a committed file, then a staged token line in it, then `git replace` of its HEAD blob by the staged blob. Precondition, asserted first: `git diff --cached --quiet` exits 0 under `TempRepo.env`, so the replacement really hides the change. Then `make secrets` exits non-zero, its output names a finding (gitleaks' `leaks found` line), and the token is not in its output (`--redact`).
   - case C: a staged new file holding a token, its staged blob replaced by a clean staged blob, then its working copy overwritten. Precondition, asserted first: `git cat-file -p :<path>` holds no token under `TempRepo.env`. Then `make secrets` exits non-zero and its output names a finding.

   The preconditions keep the tests honest if a later git or gitleaks stops following replace refs in this setup: the tests would then fail on their setup instead of passing with or without the export.

   `TempRepo.env` already drops every inherited `GIT_*` variable, so the tests see only what the `Makefile` sets.
5. **Docs:**
   - `CONSTRAINTS.md`, "Secrets" row: the rule's parenthesis gains "git's replace refs ignored (`GIT_NO_REPLACE_OBJECTS`, exported by the `Makefile`)". This raises the bar; it is not a loosening.
   - `SPEC.md`, Testing Strategy, the "Checks, `test_checks.py`" bullet: `make secrets` and `make binaries` are proved against a `refs/replace/` ref.
   - `SPEC.md`, Out of Scope, gains this spec's Out of Scope items with their triggers (their one home once this spec is implemented, `tasks/backlog.md`). The fold names no backlog id in `SPEC.md`'s `Status:` line.
   - `tasks/backlog.md`: row B7 leaves in the commit that fixes it.

### Commits

These follow the pattern in `SPEC-binary-fixtures.md`, Commits:

1. The agent writes the failing tests, shows them red against today's `Makefile`, and prepares the `Makefile` change.
2. After `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone with the command the agent hands over: `git add Makefile && [ "$(git --no-replace-objects diff --cached --name-only)" = Makefile ] && make -f Makefile binaries secrets && git commit --no-verify -m …` (the middle test stops it if anything else is staged, even behind a replace ref; `-f Makefile` keeps a planted `GNUmakefile` out; `binaries` refuses a NUL-bearing blob a clean filter could stage; `security-auditor`, Task 21).
3. The agent waits until `git log -1 -- Makefile` shows that commit.
4. The agent commits the tests and `CONSTRAINTS.md` (Task 21), then `SPEC.md` and the backlog (Task 22), through the hook, which now runs with the export.

## Success Criteria

1. Both new tests fail against today's `Makefile` and pass with the new one. Both check their precondition (New Behavior 4) and the finding line, not the exit code alone. The red run is recorded in the task before the owner commit.
2. Mutations the tests catch (the agent runs each, then restores): dropping the top-level export fails both new tests and `test_binaries_reads_the_staged_blob_not_a_replacement`; moving it into the `binaries` recipe alone (today's state) fails both new tests.
3. `make check` passes through the hook in the VM within 30 s (CONSTRAINTS.md, Hook duration). `make secrets` and `make binaries` on a clean index pass on the macOS host.
4. `git grep -n GIT_NO_REPLACE_OBJECTS -- Makefile | grep -v ':#'` prints exactly one line, the top-level `export`. No recipe sets it.
5. `CONSTRAINTS.md`'s "Secrets" row, `SPEC.md` Testing Strategy and Out of Scope, and `tasks/backlog.md` read as in New Behavior 5. `git grep -n 'B7' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing.
6. What must NOT change: `.githooks/pre-commit`, `pyproject.toml`, `uv.lock`, `.gitattributes`, every `Makefile` recipe except `binaries`' first line and its comment, and every test outside the `make secrets` section. `git diff --stat <base>..<ship> -- . ':!logs'`, from the commit before this spec to the one that marks it implemented, lists only `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`, `SPEC.md`, `SPEC-replace-refs.md`, `tasks/backlog.md`, and the plan and todo under `tasks/done/replace-refs/`. `logs/delegation-misses.jsonl` may change (AGENTS.md, Delegation). Any unrelated owner commit in that range is listed in the task.
7. `code-reviewer` and `security-auditor` report no Critical or Required finding on the task's diff.
8. When it ships: this file's `Status:` reads `implemented`, its content is folded into `SPEC.md`, and the plan and todo are in `tasks/done/replace-refs/`. Task numbers continue from Task 21, checkpoints from H.

## Boundaries

These are only the deltas; everything else inherits from `SPEC.md` and `CONSTRAINTS.md`.

- **Always:** the `Makefile` change is the owner's commit, alone, made after review with the command the agent hands over.
- **Never:** delete, list in output or otherwise touch replace refs in the owner's repository. The checks ignore them; they don't clean them up. Never edit the hook for this change. Never set the variable per recipe again.

## Assumptions (correct me now, or the plan proceeds with them)

1. **No release.** The `Makefile` ships in a release's export, but every target this changes is a development or owner command, and no installed behaviour changes. A side effect is that `make install` now exports the tag's real objects even if the host clone holds a replace ref. That is the intended reading of a tag, not a feature. Like `SPEC-binary-fixtures.md`, the change gets no changelog line.
2. **A global export, not a per-target one.** The backlog's cheapest fix is right. One line covers the targets that read objects today and any future one, and the hook's `env -i` can't drop it.
3. **`GIT_NO_REPLACE_OBJECTS` wins over config.** git reads the variable before `core.useReplaceRefs`, so no repository or global config can turn replace refs back on for these calls. Checked 2026-12-14: case A with `core.useReplaceRefs=true` in the repository's config and the variable set still exits 1. The plan's red test pins only the observable result.
4. **No test per target.** The two `secrets` tests and the existing `binaries` test prove that the export reaches gitleaks and a nested `sh`. Other targets get the same variable from the same line, so Success Criterion 4's single-definition check is enough for them.

## Out of Scope (Deferred)

- **A `textconv` diff driver hides a staged secret from gitleaks** (measured 2026-12-14, git 2.53.0, gitleaks 8.30.1): `*.txt diff=hide` in `.git/info/attributes` plus `diff.hide.textconv = true` in `~/.gitconfig` makes the scan of case A's staged token exit 0, with `GIT_NO_REPLACE_OBJECTS=1` set. The objects are unchanged, so this spec's export can't help. `make binaries` doesn't catch it either: its numstat half follows the same attributes, and its NUL half looks only for NUL bytes. The hook keeps `HOME`, so `~/.gitconfig` reaches the checks, and in the VM nothing reserves `.git/info/attributes` to the owner. `diff.<driver>.command` and `diff.external` were measured too: gitleaks still catches the token through them. gitleaks has no flag to turn textconv off, so the fix needs its own design. The owner logged it as backlog row B8 (2026-12-14), to get its own delta spec. `SPEC-binary-fixtures.md` accepted part of this road as a residual; that spec's harm was a rewritten diff, and this measurement shows the harm is a leaked secret.

- A `doctor` notice or a hook refusal when `refs/replace/` is non-empty: if a replace ref is ever found in this repository. The export already makes the checks blind to replace refs. A warning would only help someone who uses replace refs on purpose, and nobody does here.
- Grafts (`.git/info/grafts`) and other ways to change what git reads (alternates, `GIT_OBJECT_DIRECTORY`): only if one is shown to change what `gitleaks --staged` or `git diff --cached` reads. Grafts change only a commit's parents, which neither scan reads. The hook's `env -i` already drops the variables.

## Open Questions

None, if the Assumptions stand.
