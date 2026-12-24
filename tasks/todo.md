# Todo: a short install command (v0.3.0)

Source spec: SPEC-v0.3.0.md

Each task: a failing test first, then the code, then `code-reviewer` and `security-auditor` on the diff, then one commit.

### Task 33: `install.sh` and its tests

**Acceptance criteria:**
- [ ] Installs the newest release, and updates an older one, against the fakes
- [ ] Refuses, changing nothing: no release, a prerelease tag, a `HOME` that is unset, empty or relative, a `DEST.new` it didn't create
- [ ] Does nothing when the script is cut off anywhere before its final call
- [ ] Removes its `DEST.new` after a failed, half-finished or interrupted download, and a signal during its `mkdir` leaves nothing behind
- [ ] Hands over with `exec`: the installer's exit code is passed on, Ctrl-C works in it, and a `DEST.new` that appears later is left alone
- [ ] `AGENTS.md` and `CONTRIBUTING.md` list `install.sh` as a protected path of its own kind

**Verification:** each test fails without the behaviour it names; `make check`.

**Files:** `install.sh`, `tests/test_install.py`, `tests/fake_curl.py`, `AGENTS.md`, `CONTRIBUTING.md`

### Task 34: README shows the short command

**Acceptance criteria:**
- [ ] README's Install has one command to paste, at most 100 characters, then how to read the script first; Update says to run it again; the two cases that leave `DEST.new` behind are named
- [ ] A test runs the command exactly as README shows it
- [ ] The `gh` line, its tests and the parts of the fakes only it used are gone; the published releases live in `FakeCurl`
- [ ] `SECURITY.md` names `install.sh`; `CHANGELOG.md` has the change under `[Unreleased]`

**Verification:** `make check`; `claims-checker` on the new README text.

**Dependencies:** 33

### Task 35: Fold the spec and release v0.3.0

**Acceptance criteria:**
- [ ] `SPEC.md` reads as `SPEC-v0.3.0.md`'s "Documents to change" says; the delta is `implemented`; the changelog is dated
- [ ] **(owner step)** After the push and a green CI, a `tmp/` script runs README's command for real on the Mac and in a clean Linux container, twice each
- [ ] **(owner step)** `make check` and `make e2e` on the Mac, then `make release V=0.3.0`

**Dependencies:** 34

### Checkpoint M: Complete
- [ ] Success Criteria 1–7 of SPEC-v0.3.0.md are met
- [ ] Review with the owner. The commit that records the approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.3.0/`
