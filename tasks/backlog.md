# Backlog

Small known issues and leftovers not fixed yet. Each entry says where it is, the cheapest fix, and when to pick it up. A finding becomes an entry only when it has a realistic trigger and real harm: a secret leaked, data lost, the wrong thing written or deleted, or a crash on input the owner could plausibly produce. Anything less is noted in the review that found it and dropped. A release takes the entries it fixes into a small delta spec with its own plan and tasks, built like every other task: a failing test first, then `code-reviewer` and `security-auditor`. An entry stays here while its fix is planned and built, and leaves in the commit that fixes it.

Bigger deferred ideas with a trigger live in `SPEC.md`, Out of Scope.

**Size** is the effort of the cheapest fix as written, tests, review and docs included, in this project's units:

- **XS**: a one-line or wording fix; a wording fix needs no test, a behaviour fix still starts with a failing assertion added to an existing test.
- **S**: one `tasks/todo.md` task in one module and its tests.
- **M**: one task across several files (code, tests, SPEC or CONSTRAINTS), or one that needs an owner commit for a check's own files.
- **L**: several tasks, each S or M.
- **XL**: too big for the backlog: split it, or move it to `SPEC.md`, Out of Scope.

Every row has a size. Whoever adds a row sizes it, and whoever changes its fix, or learns the fix is bigger or smaller than its size says, re-sizes it in the same commit.

## Open

| # | Issue | Where | Cheapest fix | Size | Pick up |
|---|---|---|---|---|---|
| B2 | Binary test fixtures (PDF, DOCX, XLSX: likely for a converter) are blocked by `make binaries`, so each needs an owner `--no-verify` commit (CONSTRAINTS.md, Floor) | `Makefile` `binaries`, CONSTRAINTS.md | Decide in the first spec: keep owner-only commits, or let `binaries` accept a committed list of fixture paths (with gitleaks still scanning the rest) | M (XS if owner-only commits are kept) | The first spec that adds a binary fixture |
| B5 | The command and the installer use any image tagged `markitdown-converter:0.1.10` (or `-dev`), even one without the tool's label, so they run an image they didn't build, and `uninstall` (which removes only labelled images) leaves it behind yet reports success. Seen at Checkpoint D: in the first host run, `tmp/prove-docker.sh`'s unlabelled image was reused by both installs and kept by both uninstalls; once the owner removed it by hand, the second run built and removed the tool's own image. `--rebuild` has the other half: it takes such a tag over, then removes the replaced image by ID, deleting an image the tool didn't build | `lib/docker.py` `ensure_image` (`docker image inspect` checks the tag only) and `rebuild_image` (removes the replaced `old` without checking its label) | Inspect the label too: in `ensure_image` a tag without it is refused (exit 5) with the `docker image rm` command that clears it; `rebuild_image` refuses the same before building. The tool never removes an image without its label | M | The next release that touches `lib/docker.py` |
| B7 | `make secrets` follows `refs/replace/`: gitleaks' own git calls read through a `git replace` ref, so such a ref could show gitleaks another blob than the one committed, and a secret in the real blob would pass the scan (`make binaries` already ignores replace refs) | `Makefile` `secrets` (and every other target's git calls) | `export GIT_NO_REPLACE_OBJECTS = 1` once at the top of the `Makefile`, covering every target, with a test for `secrets` that stages a secret behind a replace ref; an owner commit (a check's own file) | M | The next spec that changes the `Makefile`'s checks, or the owner counting an agent's local git state as part of the threat model |
