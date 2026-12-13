# Backlog

Small known issues and leftovers not fixed yet. Each entry says where it is, the cheapest fix, and when to pick it up. A finding becomes an entry only when it has a realistic trigger and real harm: a secret leaked, data lost, the wrong thing written or deleted, or a crash on input the owner could plausibly produce. Anything less is noted in the review that found it and dropped. A release takes the entries it fixes into a small delta spec with its own plan and tasks, built like every other task: a failing test first, then `reviewer` and `auditor`. An entry stays here while its fix is planned and built, and leaves in the commit that fixes it.

Bigger deferred ideas with a trigger live in `SPEC.md`, Out of Scope.

## Open

| # | Issue | Where | Cheapest fix | Pick up |
|---|---|---|---|---|
| B2 | Binary test fixtures (PDF, DOCX, XLSX: likely for a converter) are blocked by `make binaries`, so each needs an owner `--no-verify` commit (CONSTRAINTS.md, Floor) | `Makefile` `binaries`, CONSTRAINTS.md | Decide in the first spec: keep owner-only commits, or let `binaries` accept a committed list of fixture paths (with gitleaks still scanning the rest) | The first spec that adds a binary fixture |
| B5 | The command and the installer use any image tagged `markitdown-converter:0.1.10` (or `-dev`), even one without the tool's label, so they run an image they didn't build, and `uninstall` (which removes only labelled images) leaves it behind yet reports success. Seen at Checkpoint D: in the first host run, `tmp/prove-docker.sh`'s unlabelled image was reused by both installs and kept by both uninstalls; once the owner removed it by hand, the second run built and removed the tool's own image. `--rebuild` has the other half: it takes such a tag over, then removes the replaced image by ID, deleting an image the tool didn't build | `lib/docker.py` `ensure_image` (`docker image inspect` checks the tag only) and `rebuild_image` (removes the replaced `old` without checking its label) | Inspect the label too: in `ensure_image` a tag without it is refused (exit 5) with the `docker image rm` command that clears it; `rebuild_image` refuses the same before building. The tool never removes an image without its label | The next release that touches `lib/docker.py` |
