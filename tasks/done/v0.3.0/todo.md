# Todo: a short install command (v0.3.0)

Source spec: SPEC-v0.3.0.md

Each task: a failing test first, then the code, then `code-reviewer` and `security-auditor` on the diff, then one commit.

### Task 33: `install.sh` and its tests

**Acceptance criteria:**
- [x] Installs the newest release, and updates an older one, against the fakes
- [x] Refuses, changing nothing: no release, a prerelease tag, a `HOME` that is unset, empty or relative, a `DEST.new` it didn't create
- [x] Does nothing when the script is cut off anywhere before its final call
- [x] Removes its `DEST.new` after a failed, half-finished or interrupted download, and a signal during its `mkdir` leaves nothing behind
- [x] Hands over with `exec`: the installer's exit code is passed on, Ctrl-C works in it, and a `DEST.new` that appears later is left alone
- [x] `AGENTS.md` and `CONTRIBUTING.md` list `install.sh` as a protected path of its own kind

**Verification:** each test fails without the behaviour it names; `make check`.

**Files:** `install.sh`, `tests/test_install.py`, `tests/fake_curl.py`, `AGENTS.md`, `CONTRIBUTING.md`

**Done 2026-12-24:** 18 tests. Thirteen deliberate breaks of `install.sh`, each caught by at least one test (two of them after a test was strengthened or added). `code-reviewer` and `security-auditor` approved. Not yet run under macOS's `sh`: Task 35's first owner step.

### Task 34: README shows the short command

**Acceptance criteria:**
- [x] README's Install has one command to paste, at most 100 characters, then how to read the script first; Update says to run it again; the two cases that leave `DEST.new` behind are named
- [x] A test runs the command exactly as README shows it
- [x] The `gh` line, its tests and the parts of the fakes only it used are gone; the published releases live in `FakeCurl`
- [x] `SECURITY.md` names `install.sh`; `CHANGELOG.md` has the change under `[Unreleased]`

**Verification:** `make check`; `claims-checker` on the new README text.

**Dependencies:** 33

**Done 2026-12-24:** `claims-checker` checked 25 claims and found 4 problems, all fixed. `security-auditor` had the read-first steps split in two, so that pasting them can't run a script the reader has just decided against. `code-reviewer` approved, and its two suggested breaks are caught.

### Task 35: Fold the spec and release v0.3.0

**Acceptance criteria:**
- [x] `SPEC.md` reads as `SPEC-v0.3.0.md`'s "Documents to change" says; the delta is `implemented`; the changelog is dated
- [x] **(owner step)** Before the push, `make check` on the Mac: `install.sh` goes live with the push, and only macOS's `sh` is bash 3.2. **Not done in that order as far as recorded:** it passed after the push, before the release
- [x] **(owner step)** After the push and a green CI, a `tmp/` script runs README's command for real on the Mac and in a clean Linux container, twice each
- [x] **(owner step)** `make check` and `make e2e` on the Mac, then `make release V=0.3.0`

**Dependencies:** 34

**Released 2026-12-24:**
- `code-reviewer`, `security-auditor` and `claims-checker` checked the fold (`4889085`). A rule it had lost, where `install.sh` may write, was put back.
- `tmp/short-install.sh` on the Mac after the push, CI green: GitHub served the same `install.sh` as `4889085`. README's command, on macOS (arm64) and in a clean Linux container (aarch64), installed v0.2.0, the newest release then; a second run printed `installed v0.2.0 (was v0.2.0)` and built nothing; a CSV converted.
- On the Mac: `make check` (377 passed, `install.sh` under macOS's own `sh`), `make e2e` and `make release V=0.3.0`, in one go. This `make check` ran after the push; whether one ran before it isn't recorded.
- From the VM, without a login: `releases/latest` is v0.3.0, its commit is `4889085`, and the tarball holds only what a release ships. README's command, with a fake Docker, printed `installed v0.3.0`.
- Right after the release, README's command on the Mac still installed v0.2.0, twice. GitHub's `releases/latest` redirect answered v0.3.0 when checked 80 seconds after the release was published, so it was most likely behind for a moment. Run again later, it printed `installed v0.3.0 (was v0.2.0)`.

### Checkpoint M: Complete
- [x] Success Criteria 1–7 of SPEC-v0.3.0.md are met
- [x] Approved by the owner, 2026-12-24. Review with the owner. The commit that records the approval `git mv`s `tasks/plan.md` and `tasks/todo.md` into `tasks/done/v0.3.0/`
