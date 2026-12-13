# Spec Delta: binary test fixtures (backlog B2) and the `.gitattributes` gap in `make binaries`

Status: implemented 2026-12-13. Proposed 2026-12-13, reviewed by `software-architect` the same day; widened the same day at the owner's request to fix the `.gitattributes` gap the review surfaced, and reviewed again. Approved by the owner 2026-12-13. A change to how this repo is developed; it ships no release and adds no `CHANGELOG.md` line. Size M (`tasks/backlog.md`): the check and its tests (one task) across the `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`, `SPEC.md` and the backlog, with an owner commit for the `Makefile`.

## Objective

Two changes to the binary gate, decided together because the second is what makes the first safe to rely on.

1. **Settle backlog B2** before a spec needs a binary fixture, so that spec doesn't have to stop and decide. B2 asked the first spec that adds a binary fixture to choose between keeping owner-only commits and letting `binaries` accept a committed list of fixture paths. The owner's decision (2026-12-13): keep the gate. A fixture is text, or is generated at test time; a fixture that can't be generated is the owner's commit. No allowlist. Why: no fixture needs to be binary today; every binary format the e2e run needs (DOCX, XLSX, ZIP, PNG, WAV, a random `.bin`) is already generated in `tests/e2e/run.py`; an allowlist adds a moving part to the checks for a need that hasn't arrived, and a path-only list would let a listed file's contents change with nothing reading them.
2. **Close the `.gitattributes` gap.** `make binaries` exists because gitleaks reads only the text of a diff. It decides what is binary from `git diff --cached --numstat`, and git takes that from `.gitattributes`, which any commit can change. Shown in a scratch repo on 2026-12-13 (git 2.53.0, gitleaks 8.30.1):
   - a binary file (NUL bytes) with a staged `*.pdf diff` or `*.pdf text` line shows as `2 0` instead of `- -`, so `make binaries` passes it; gitleaks then sees its raw bytes, and a secret inside compressed content (PDF streams, a DOCX or XLSX zip) is out of its reach;
   - a text file with a staged `*.txt -diff` (or `binary`) line hides a GitHub-token-shaped string from gitleaks completely (exit 0, against exit 1 without the line); `make binaries` does refuse that one, because `numstat` then shows `- -`.

   So the two checks already cover each other in one direction, and the gap is only the first case. The owner chose (2026-12-13) to fix it in this spec rather than leave it in the backlog.

## Current Behavior

- `Makefile` `binaries` (lines 94–98) refuses any staged row `git diff --cached --numstat` shows as `-`, with `binaries: git shows these as binary, so gitleaks can't read them: …`. Tests: `test_binaries_blocks_a_staged_binary`, `test_binaries_passes_staged_text`, `test_binaries_fails_without_git`, `test_hook_blocks_a_staged_binary_through_the_real_check` (`tests/test_checks.py`).
- `CONSTRAINTS.md`, Enforced with numbers, row "Binary diffs": "0 staged (gitleaks reads only the text of a diff)", checked by "`make binaries` (`git diff --cached --numstat`, binary rows)".
- `CONSTRAINTS.md`, Floor: binary files the owner has agreed to are an owner commit with `--no-verify`, alone, after `make secrets` passes. The `Makefile` is one of the checks' own files, so a change to it is an owner commit.
- `SPEC.md`, Testing Strategy: "**Fixtures stay text:** an ASCII PDF has no NUL bytes, so git treats it as text and `make binaries` passes; the DOCX is generated at test time. Backlog B2 stays deferred."
- `SPEC.md`, Out of Scope: "Binary fixtures (backlog B2): not needed while fixtures stay text."
- `tasks/backlog.md`: row B2 is open. No tracked file holds a NUL byte today (checked 2026-12-13 over all 126 tracked files).

## New Behavior

### `make binaries` (owner commit)

1. It refuses a staged file when **either** test says binary:
   - **as today**, `git diff --cached --numstat` shows its row as `-` (this is what catches a text file hidden from gitleaks with `-diff` or `binary`, so it stays);
   - **new**, the file's staged blob holds a NUL byte anywhere in it. NUL is git's own binary signal; reading the whole blob, not git's first 8,000 bytes, is stricter on purpose. The blob is read by its object id, so no attributes file (`.gitattributes`, `core.attributesFile`, `$GIT_DIR/info/attributes`) plays a part: attributes change how git *shows* a diff, not the bytes it stores.
2. The new test takes its files from `git diff --cached --raw -z --no-abbrev`, by each row's new mode and new object id, never by a `:<path>` lookup (a file named `1:x` would read as stage 1 of `x`). It reads every row whose new object is a blob (modes `100644`, `100755`, `120000`): added, copied, modified, renamed (the new side) or retyped. It skips a row whose new id is all zeros (a deletion) or whose new mode is `160000` (a gitlink); the `numstat` test still sees those as today. Paths with spaces, quotes, colons or newlines are handled (NUL-separated, no word splitting).
3. It fails closed. A tool the new test needs that is missing or errors, or a blob that can't be read, exits non-zero with a `binaries:` message naming what failed, never a pass (CONSTRAINTS.md, Proving each check works). POSIX sh has no `pipefail`, so the recipe checks each step's status itself.
4. A file the new test refuses is listed on stderr under its own line, `binaries: these hold NUL bytes, so they are binary whatever .gitattributes says, and gitleaks can't read them: remove them, or the owner commits them alone (CONSTRAINTS.md, Floor)`. The existing message and its wording stay for the `numstat` test. Exit status 1 when either test refuses, 0 when neither does.
5. Plain sh, POSIX tools, working with both the macOS host's BSD userland and the VM's GNU one (no `grep -P`, no GNU-only flags). The cost stays within the 30 s hook budget (CONSTRAINTS.md, Hook duration).

### Tests (`tests/test_checks.py`, written first)

Each test below names the half of the check it proves. A test marked **red** fails against today's `Makefile`.

6. **NUL, red:** a staged binary with a staged `.gitattributes` line `*.<ext> diff` is refused; its path is on stderr under the NUL message.
7. **NUL, red:** the same with `*.<ext> text`.
8. **NUL, red:** the same as 6 for a binary whose path holds a space.
9. **NUL, red:** a committed binary renamed under a staged `*.<ext> diff` line is refused (proves the new side of a rename is read).
10. **NUL, red:** a staged text file with a NUL byte after byte 8,000 and no attributes is refused (the whole-blob claim, and the NUL half on its own).
11. **NUL, red:** a binary is staged under a `*.<ext> diff` line, then its working copy is overwritten with text and left unstaged; `make binaries` still refuses it (proves the index is read, not the working tree).
12. **NUL:** each tool the new test adds to the recipe, removed with `tools_path(tmp_path, without=<tool>)`, makes `make binaries` on staged text exit non-zero. The new tools join `TOOLS`.
13. **numstat:** a staged text file with a staged `*.<ext> -diff` line is still refused (removing the `numstat` test must fail this one).
14. **control:** deleting a tracked text file, and renaming one, pass.
15. The existing four `binaries` and hook tests pass unchanged.

### Docs

16. `CONSTRAINTS.md`, "Binary diffs" row: the rule reads "0 staged (gitleaks reads only the text of a diff), whatever `.gitattributes` says", checked by "`make binaries` (`git diff --cached --numstat` binary rows, and a NUL byte in a staged blob)". This raises the bar; it is not a loosening.
17. `SPEC.md`, Testing Strategy: the "Fixtures stay text" bullet becomes the rule, in this order of preference:
    - **Text, committed:** a fixture that is readable text, with no NUL byte and no compressed or encoded stream (an ASCII PDF with plain content streams), is committed under `tests/fixtures/` like any other file.
    - **Binary, generated:** a binary format is built at test time from text in the test (stdlib only, as `tests/e2e/run.py` builds DOCX, XLSX, ZIP, PNG and WAV), into `tmp_path` or the e2e work folder under the gitignored `tmp/`, never into a tracked path.
    - **Binary, committed by the owner:** only a file that can't be generated, such as one that reproduces a conversion bug and can't be rebuilt from text. The owner commits it alone with `--no-verify` (CONSTRAINTS.md, Floor). It is made or cut down for the test, never a real document of the owner's, and its metadata is emptied (author and creator, a PDF's `/Author` and `/Producer`, a DOCX or XLSX `docProps/`, EXIF). gitleaks can't read it, so no scan catches personal data or a secret inside it: the owner checks it before committing, and once pushed it stays in history. Turning the reproducer into a generated fixture is preferred whenever it can be done. The task that needs it says so in `tasks/todo.md`, and the agent stops for that owner commit before its own.
    - A `.gitattributes` line can't turn a binary fixture into a text one: `make binaries` reads the staged bytes.
    - Deleting or renaming an owner-committed binary is an owner commit too: `numstat` shows its row as `-`.
18. `SPEC.md`, Testing Strategy, the "Checks, `test_checks.py`" bullet: `make binaries` is also proved against a `.gitattributes` override in both directions.
19. `SPEC.md`, Out of Scope: the B2 line is replaced by this spec's first two deferred items (an allowlist in `make binaries`; scanning binary contents), each with its trigger. `SPEC.md` Out of Scope is their one home (`tasks/backlog.md`).
20. `tasks/backlog.md`: row B2 is removed in the commit that folds this spec. No B6 row is added: the gap is fixed here.

### Commits

The v0.1.0 pattern (`tasks/done/v0.1.0/plan.md`, "The checks' own files are the owner's"): the agent prepares the `Makefile` change and the failing tests in the working tree; after `code-reviewer` and `security-auditor`, the owner commits the `Makefile` alone with the command the agent hands over, `git add Makefile && make secrets && git commit --no-verify -m …` (the hook would refuse it while the task's other files differ on disk, and `--no-verify` skips its secrets scan, so `make secrets` runs first: CONSTRAINTS.md, Floor); the agent waits until `git log -1 -- Makefile` shows that commit; then the agent commits the tests, `CONSTRAINTS.md`, `SPEC.md` and the backlog through the hook, which now runs the new `binaries` on that commit.

## Success Criteria

1. With the new `Makefile`, the tests in New Behavior 6–14 pass; against today's `Makefile`, every test marked red (6–11) fails (shown before the owner commit, recorded in the task).
2. Mutations the tests catch (run by the agent, then restored): dropping the NUL test fails 6–11; dropping the `numstat` test fails 13; reading renames' old side, or skipping renames, fails 9; reading only the first 8,000 bytes fails 10; reading the working tree instead of the blob fails 11; letting a missing tool or a failed read pass fails 12.
3. `make binaries` on a clean index in this repo passes, on the macOS host and in the VM; `make check` passes through the hook in the VM within 30 s (CONSTRAINTS.md, Hook duration).
4. `CONSTRAINTS.md` "Binary diffs" row and `SPEC.md` Testing Strategy read as in New Behavior 16–18; `SPEC.md` Out of Scope has no B2 line and holds the allowlist and binary-scanning items with their triggers.
5. `git grep -n 'B2' -- SPEC.md AGENTS.md README.md CONSTRAINTS.md tasks/backlog.md` finds nothing. (`tests/` holds two unrelated `B2` strings, an XLSX cell in `tests/e2e/run.py` and a fake token in `tests/test_install.py`, and they stay.) `tasks/backlog.md` has no B6 row, and B5 is unchanged.
6. What must NOT change: `.githooks/pre-commit`, `pyproject.toml`, `uv.lock`, `.gitattributes`, every `Makefile` target but `binaries`, and every test outside the `binaries` section of `tests/test_checks.py` (`TOOLS` only gains the new test's tools). `git diff --stat <base>..<ship>`, from the commit before this spec to the one that marks it implemented, lists only `Makefile`, `tests/test_checks.py`, `CONSTRAINTS.md`, `SPEC.md`, `SPEC-binary-fixtures.md`, `tasks/backlog.md`, and the plan and todo under `tasks/done/binary-fixtures/`.
7. `code-reviewer` and `security-auditor` report no Critical or Required finding on the task's diff.
8. When it ships: this file's `Status:` reads `implemented`, its content is folded into `SPEC.md`, and the plan and todo are in `tasks/done/binary-fixtures/`.

## Boundaries

Only the deltas; everything else is inherited from `SPEC.md` and `CONSTRAINTS.md`.

- Always: the `Makefile` change is the owner's commit, alone, made after review with the command the agent hands over.
- Never: loosen `make binaries` (drop the `numstat` test, add an allowlist or a list file, skip a path class beyond deletions and gitlinks); never edit the hook, the tool configs or `.gitattributes` for this change.
- Never: commit a binary file as an agent, or commit a real document as a fixture.
- Ask first: a fixture that seems impossible to generate. Bring the case to the owner before writing the task around an owner commit.

## Out of Scope (Deferred)

- An allowlist in `make binaries` (path, or path plus blob hash): brought in if owner commits of binary fixtures become frequent enough to slow a release. It changes the checks' own files, so it would be an owner commit with its own delta spec.
- Scanning binary contents (text extraction before gitleaks, an EXIF or metadata check): brought in with an allowlist, if ever, since only then do agents commit binaries.
- A shared fixture-generator helper for pytest: brought in when a second test, besides `tests/e2e/run.py`, needs a generated binary.
- Making gitleaks itself ignore `.gitattributes` (`GIT_ATTR_SOURCE` or `--attr-source` pointing at the empty tree): rejected, not deferred. It needs git 2.42 or newer on the macOS host, still leaves `core.attributesFile` and `info/attributes` in play, and the `numstat` test already refuses every file a `-diff` line would hide.
- Refusing in the hook any commit that adds or changes a `.gitattributes` file: rejected. It is already one of the checks' own files and so an owner commit (`tasks/done/v0.1.0/plan.md`), it would not cover `core.attributesFile` or `$GIT_DIR/info/attributes`, and the NUL test makes an attributes file alone harmless. What remains needs git config as well, which a commit can't carry: a `diff=<driver>` attribute with a configured `diff.<driver>.textconv` could still show a text file's secret to gitleaks rewritten. Config is outside what an agent commit changes. It can still be set outside a commit: in `.git/config` (the owner's), and in `~/.gitconfig` or `$GIT_DIR/info/attributes`, which the hook still reads (it passes `HOME`) and which no rule reserves to the owner in the VM. This residual is accepted, not closed.

## Open Questions

None.
