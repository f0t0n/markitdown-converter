# Todo: an uninstaller you can find (v0.4.0, backlog B12)

Source spec: SPEC-v0.4.0.md

Each task: a failing test first, then the code, then `code-reviewer` and `security-auditor` on the diff, then one commit.

### Task 36: Show the path, and answer `--uninstall`

**Acceptance criteria:**
- [x] `--uninstall`, alone or with any other valid argument, exits 2, names the path on stderr, prints nothing on stdout, calls no Docker, and leaves an installation untouched; `--help` wins over it; `-- --uninstall` is a file
- [x] `--help` ends with the Uninstall section
- [x] The installer prints `to uninstall, run: <path>` after `installed ...` and before the `PATH` line, on installs and updates; the printed command uninstalls, also with a space in `HOME`
- [x] README's Uninstall section opens with the path; README, `--help` and the installer name the same one
- [x] `CHANGELOG.md` has the change under `[Unreleased]`

**Verification:** each test fails without the behaviour it names; `make check`.

**Files:** `lib/cli.py`, `lib/install.py`, `tests/test_cli.py`, `tests/test_install.py`, `README.md`, `CHANGELOG.md`

**Done 2026-12-24:** 12 tests, and ten deliberate breaks, each caught. `code-reviewer` and `security-auditor` approved; `claims-checker` found that a full uninstall needs Docker running, now said in `--help` and README.

### Task 37: Fold the spec and release v0.4.0

**Acceptance criteria:**
- [ ] `SPEC.md` reads as `SPEC-v0.4.0.md`'s "Documents to change" says; the delta is `implemented`; the changelog is dated; backlog row B12 is gone
- [ ] **(owner step)** On the Mac, on the commit to be released: `make check` and `make e2e`, then the push, a green CI and `make release V=0.4.0`
- [ ] **(owner step)** README's install command on the Mac installs v0.4.0 and prints the uninstall line

**Dependencies:** 36

### Checkpoint N: Complete
- [ ] Success Criteria 1–4 of SPEC-v0.4.0.md are met
- [ ] Review with the owner. The commit that records the approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.4.0/`
