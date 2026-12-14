# Spec Delta: v0.1.1, use and replace only the tool's own image (backlog B5)

Status: implemented 2026-12-14 (v0.1.1; folded into `SPEC.md`). Approved by the owner 2026-12-14, with exit 5's widened meaning (an Ask first item in `SPEC.md` Boundaries). Proposed 2026-12-14 and reviewed by `software-architect` the same day; its one Required finding and three Optional ones are folded in. A fix to the shipped v0.1.0 (`SPEC.md`, The image): a PATCH release, v0.1.1, with a `### Fixed` line in `CHANGELOG.md`. Size M (`tasks/backlog.md`): `lib/docker.py`, its tests and the fake `docker`, plus `SPEC.md` and `CHANGELOG.md`. No check's own file changes, so no owner commit is needed.

## Objective

The tool trusts any image tagged with its name. `ensure_image` asks `docker image inspect <ref>` only whether the tag exists, so an image the tool didn't build is used if it carries `markitdown-converter:0.1.10` (or `markitdown-converter-dev:0.1.10`). For example, the unlabelled one `tmp/prove-docker.sh` left behind at Checkpoint D. Such an image runs every conversion, and the installer's `--prepare` accepts it. Then `uninstall`, which removes only labelled images, leaves it behind and still exits 0. `--rebuild` has the other half: it takes that tag over and then removes the replaced image by ID, deleting an image the tool never built.

After this change the label `io.github.f0t0n.markitdown-converter=1` decides what is the tool's in every place, not only in `remove_images`. The tool uses and replaces only images that carry its label, and tells the person how to clear a foreign one.

## Current Behavior

- `SPEC.md`, The image: "Each conversion and `--prepare`: `docker image inspect` the image. If it is missing: … `docker build --label io.github.f0t0n.markitdown-converter=1 -t <image> <source>`". `lib/docker.py` `ensure_image` runs `docker image inspect <ref>` for its exit code alone (`_quiet`).
- `SPEC.md`, The image: "`--rebuild` also removes the image it replaced: it reads the old image ID first and, after the build, runs `docker image rm <old-id>` only if that ID changed **and has no tags left**". `rebuild_image` reads `{{.Id}}` and never looks at the label.
- `remove_images` already filters on the label, so `make clean`, `make build`'s prune, the installer's prune and `uninstall` never touch a foreign image. That stays.

## New Behavior

1. **One question, asked once: is the tag ours?** `lib/docker.py` reads a tag's image ID and labels in one call, `docker image inspect --format '{{.Id}} {{json .Config}}' <ref>`, and Python reads `Labels` from that JSON (a config of `null` and a missing or `null` `Labels` both count as no labels; `{{json .Config.Labels}}` could fail as a template error on an image with no config, which would read as "missing" and let a build take the tag over). The answer is one of three:
   - no such image (inspect fails);
   - ours: the labels hold `io.github.f0t0n.markitdown-converter` with the value `1`;
   - foreign: anything else, including no labels at all (`null`), another value, or output that doesn't parse.

   The label's key and value come from `LABEL`, which stays the one place that spells them.
2. **`ensure_image` (each conversion and `--prepare`):** missing → unchanged (`docker version`, notice, build). Ours → used, as today. Foreign → `ImageFailedError` (exit 5), nothing built, nothing run, with this message:

   `the image <ref> was not built by this tool (it lacks the label io.github.f0t0n.markitdown-converter=1); to keep it, first run: docker tag <ref> <name>; then clear the tag with: docker image rm <ref>, and re-run`

   The keep step comes first: if `<ref>` is the image's only tag, `docker image rm <ref>` deletes it.

   The ref goes through the CLI's existing control-character escaping, like every other error message.
3. **`rebuild_image` (`--rebuild`):** after `_require_daemon`, it inspects the tag as in 1. Foreign → the same `ImageFailedError` (exit 5) before `docker build` runs, so the tag is never taken over. Missing or ours → unchanged: build, then remove the old ID only if it changed and has no tags left. The old image therefore always carries the label. An image ID is the digest of its config, labels included, so an ID checked as ours stays ours until the `docker image rm`.
4. **What follows, with no code of its own:**
   - The installer's step 6 (`--prepare`) exits 5 on a foreign tag, so the installer exits 1 with its existing message ("the reason is above; the old installation is untouched"), and the command's message above names the `docker image rm`.
   - `make build`, `make rebuild` and `make e2e` fail the same way, with make's exit 2.
   - `uninstall` and `make clean` stay as they are. A foreign image is not the tool's to remove, and after this change the tool never uses one.
5. **The rule, in `SPEC.md` Boundaries, Never:** "use, replace or remove an image without the tool's label". This is stated once and covers `ensure_image`, `rebuild_image` and `remove_images`.

Exit code 5's meaning ("Image build failed, or the image is unusable"; remedy "Check the network, then `--rebuild`") gains a case: "or the tag holds an image this tool didn't build". The remedy for that case is the `docker image rm` the message names, not `--rebuild`. `ExitCode.IMAGE_FAILED` in `lib/cli.py`, the table's one home that `--help` prints, and `SPEC.md`'s copy of the table both say so.

## Success Criteria

1. With a foreign image at the tag (fake `docker`, `labeled=False`): a conversion and `--prepare` exit 5 with the message in New Behavior 2 on stderr and nothing on stdout. No `docker build` and no `docker run` is recorded, and no `.md` or temp file is left behind.
2. With a foreign image at the tag, `--rebuild` (alone, and with `INPUT`) exits 5 with the same message. No `docker build` and no `docker image rm` is recorded, and the foreign image still holds its tag.
3. The fake `docker`'s `FAKE_DOCKER_INSPECT=missing` now applies to the ownership inspect (the one every conversion and `--prepare` makes), so the tests that rely on it (`test_install.py`, `test_checks.py`) still simulate a missing image; one test fails if the setting stops taking effect.
4. With the tool's own image at the tag, a conversion, `--prepare` and `--rebuild` record exactly the docker calls they do today, apart from the inspect's new `--format`. Every existing `test_cli.py`, `test_install.py` and `test_checks.py` test passes unchanged, apart from fake-`docker` setup.
5. The installer with a foreign `markitdown-converter:0.1.10` exits 1 and leaves the old installation, its link and its image as they were, and it removes `DEST.new` (step 6's failure path). Its stderr holds the `docker image rm` line.
6. The three-way answer is unit-tested on the inspect output. It is ours only for `"1"` under the label's key, and foreign for a `null` config, a config without `Labels`, `Labels` of `null` or `{}`, another key, another value (`"0"`, `"true"`) and output that doesn't parse.
7. `ExitCode.IMAGE_FAILED` (so `--help`) and `SPEC.md`'s exit-code table name the new exit-5 case and its remedy. `test_cli.py`'s help test covers the new text.
8. A host check on the macOS host against real Docker (a `tmp/` script, as at Task 16) shows the following. A tag on an image built without the label (`docker tag` of any small local image to `markitdown-converter-dev:0.1.10`) makes `bin/convert-to-markdown --prepare` exit 5 with the message, and `--rebuild` exit 5 with that image still present. After `docker image rm` of the tag, `--prepare` builds and exits 0. Then a conversion uses the built image. This proves real Docker's output for `{{json .Config}}`, which the fake only imitates.
9. Nothing else changes. `make check` passes. The diff touches only `lib/docker.py`, `lib/cli.py` (`ExitCode.IMAGE_FAILED`'s text only), `tests/fake_docker.py`, `tests/conftest.py`, `tests/test_cli.py`, `tests/test_install.py`, `tests/test_checks.py` (fake-`docker` setup only), `SPEC.md`, `SPEC-v0.1.1.md`, `CHANGELOG.md`, `tasks/backlog.md` (B5 leaves in the fixing commit), the plan and todo, and the `tmp/` host script (gitignored). No `Makefile` change.

## Boundaries

These are only the deltas; everything else inherits from `SPEC.md`.

- **Always:** decide "ours" from `LABEL` alone, through one function used by `ensure_image` and `rebuild_image`.
- **Never:** remove, untag or force anything to clear a foreign tag (the person runs the `docker image rm` the message gives); add a flag to override the refusal; use, replace or remove an image without the tool's label.

## Assumptions (correct me now, or the plan proceeds with them)

1. **Refuse, don't work around.** The tool doesn't build under another tag or retag the foreign image aside, which would add a naming rule, and it has no `--force` flag. The backlog's cheapest fix is the right one.
2. **Exit 5, not a new code.** The exit codes are a public interface (Decision 6), and "the image is unusable" already covers this case. A new code would be a breaking change. Widening exit 5's meaning is still an exit-code change, which `SPEC.md` Boundaries puts under Ask first: approving this spec is that approval.
3. **`uninstall` stays as it is.** It doesn't warn about a foreign `markitdown-converter:*` image it leaves behind. After this fix the tool never uses such an image, so `uninstall`'s success is true. A warning is listed under Out of Scope.
4. **A race is accepted.** Someone could retag between the inspect and `docker run` or `docker build`. This is accepted without a lock, like two simultaneous first builds (`SPEC.md`, The image).
5. **v0.1.1 is a PATCH.** This is a fix: an image the tool should never have run is now refused. Nobody relies on that path by design.

## Out of Scope (Deferred)

- `uninstall` warning about a foreign `markitdown-converter:*` image it leaves: the first time someone asks why one is still there.
- A permanent `make e2e` case for a foreign tag: once a second regression in real Docker's label output shows that the one-off host check (Success Criterion 8) isn't enough.
- Checking the label again just before `docker run` or `docker build` (closing the race in Assumption 4): if a tag is ever seen changing between the calls in real use. Not needed before `docker image rm`: it removes by an ID already checked, and the ID covers the labels.

## Open Questions

None, if the Assumptions stand.
