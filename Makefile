# The one place this repo's checks and release steps run from: you, the pre-commit hook and
# agents all call these targets. Each check recipe holds the literal command from the "Checked by"
# column of CONSTRAINTS.md.
# Works with GNU Make 3.81 (macOS) and 4.x (Linux): no .ONESHELL, !=, $(file) or .RECIPEPREFIX.

SHELL := /bin/sh
.DEFAULT_GOAL := help
# Never rebuild this file: make's built-in rules would copy a newer Makefile.sh over it and run that.
Makefile: ;
# Checks run in the listed order, cheapest first, even under `make -j`.
.NOTPARALLEL:
# Every git call reads the real objects, gitleaks', xargs' sh's and git archive's included: a
# refs/replace/ ref could show a check, or an install, another object than the one committed.
export GIT_NO_REPLACE_OBJECTS := 1

.PHONY: help doctor setup build rebuild clean e2e install update uninstall staged binaries secrets secrets-range secrets-history shell lint types test cover check version release-check release-notes tag release

# One venv per platform: the macOS host and the Linux VM share this clone, and each needs its own
# binaries. --locked fails when uv.lock no longer matches pyproject.toml; --exact removes from the
# venv any package the lock doesn't hold (pytest would load a stray plugin).
VENV := .venv-$(shell uname -s)-$(shell uname -m)
UV_RUN := env UV_PROJECT_ENVIRONMENT=$(VENV) uv run --locked --exact
# Release versions X.Y.Z (no v), oldest first, by number: release-check and install pick the newest.
SORT_VERSIONS := sort -t. -k1,1n -k2,2n -k3,3n
# A recipe line refusing any V but X.Y.Z (no v), before V names a ref: release-check and release.
CHECK_V = @printf '%s\n' "$$V" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$$' || { \
	  echo "$@: set V=X.Y.Z, a semver version without the v (got '$$V')" >&2; exit 2; }

help: ## List targets (default)
	@echo "To convert a document, run bin/convert-to-markdown (see bin/convert-to-markdown --help)."
	@echo "Targets (staged = checks only what is staged for commit; V = a semver version, e.g. V=1.2.0):"
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(firstword $(MAKEFILE_LIST))

doctor: ## Missing tools, and whether the pre-commit hook is on (read-only)
	@missing=0; \
	for tool in git gitleaks shellcheck uv; do \
	  if ! command -v $$tool >/dev/null 2>&1; then \
	    echo "doctor: $$tool not found: install it (macOS: brew install $$tool)" >&2; \
	    missing=1; \
	  fi; \
	done; \
	if [ "$$(git config --get core.hooksPath)" != .githooks ]; then \
	  echo "doctor: notice: the pre-commit hook is off; turn it on once with: git config core.hooksPath .githooks"; \
	fi; \
	exit $$missing

setup: ## Install the locked dev tools into this platform's venv
	env UV_PROJECT_ENVIRONMENT=$(VENV) uv sync --locked

# This clone's image (SPEC.md, The image): the command builds it, so its name, source and build
# live only in lib/docker.py; lib/images.py then removes this clone's other dev images. A failed
# build stops make before any removal.
build: ## Build the dev image if it is missing, then remove older dev images
	bin/convert-to-markdown --prepare
	lib/run-python lib/images.py prune

rebuild: ## Rebuild the dev image from scratch, then remove older dev images
	bin/convert-to-markdown --rebuild
	lib/run-python lib/images.py prune

clean: ## Remove every dev image (markitdown-converter-dev); regular images are untouched
	lib/run-python lib/images.py remove

# Regular use (SPEC.md, Install, update, uninstall): the newest release tag on origin/main, exported
# with git archive into the staging folder DEST.new, whose own install script does the rest. mkdir
# without -p refuses a leftover DEST.new. sh has no pipefail, and tar accepts an empty archive, so
# the install script must have arrived before it runs. Full refnames: a local branch named
# origin/main or vX.Y.Z would win over the short name. The paths are fixed: older releases use them.
install: ## Host: install the newest release on origin/main into ~/.local/share/convert-to-markdown
	@t=$$(git tag --merged refs/remotes/origin/main --list 'v[0-9]*' | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$$' | sed 's/^v//' | $(SORT_VERSIONS) | tail -n 1) && \
	[ -n "$$t" ] || { echo "install: no release yet: no vX.Y.Z tag on origin/main" >&2; exit 1; }; \
	t=v$$t; d="$$HOME/.local/share/convert-to-markdown.new"; \
	mkdir -p "$${d%/*}" || exit 1; \
	mkdir "$$d" || { echo "install: a leftover from an earlier try: rm -r '$$d', then run this again" >&2; exit 1; }; \
	git archive --format=tar.gz "refs/tags/$$t" | tar -xz -C "$$d" && [ -f "$$d/install" ] || { \
	  echo "install: $$t unpacked no install script into $$d: rm -r '$$d', then run this again" >&2; exit 1; }; \
	"$$d/install" "$$t"

# git fetch --tags also fetches the remote's branches, so origin/main moves too.
update: ## Host: git fetch --tags origin, then make install
	git fetch --tags origin
	@$(MAKE) --no-print-directory install

uninstall: ## Host: run the installation's own uninstall (link, folder, regular images; dev images stay)
	@u="$$HOME/.local/share/convert-to-markdown/uninstall"; \
	if [ -e "$$u" ]; then "$$u"; else echo "uninstall: not installed"; fi

# The end-to-end run against real Docker (SPEC.md, Testing Strategy): wherever Docker runs, at SHIP
# and in CI. It removes every dev image first, so the first conversion builds one; regular images
# are untouched. Where Docker isn't reachable (the sbx VM) it refuses before changing anything.
e2e: ## needs Docker running: remove every dev image, then build and convert every fixture with real Docker
	lib/run-python tests/e2e/run.py

staged:
	@git diff --cached --quiet && echo "check: nothing is staged, so binaries and secrets check nothing" || true

# Two halves, each listing what it refuses; exit 1 if either refuses. The numstat half follows
# .gitattributes, so it catches a text file hidden from gitleaks by -diff. The NUL half ignores it:
# it reads each staged blob by the object id in git diff --raw (never a :<path> lookup) and refuses
# one that holds a NUL byte anywhere, past git's first 8,000 bytes too. --no-renames makes every
# record two NUL-separated fields, metadata then path (a rename's new side shows as an addition);
# xargs hands each pair to sh, which skips deletions (all-zero id) and gitlinks (160000), and prints
# the path of a blob that loses bytes when tr deletes its NULs. It fails closed: sh has no pipefail,
# so the tools are checked first, git diff --raw runs once alone for its status, and a record that
# doesn't parse or a blob git can't read exits sh with 1, which makes xargs exit non-zero. A failed
# git cat-file blob in the counting pipe writes "unread" to fd 3, which is the same capture as wc's
# count, so the count holds that word and sh fails instead of reading a short count as a NUL byte.
# Both halves read the staged blob by its object ID, which a refs/replace/ ref would redirect;
# the top-level GIT_NO_REPLACE_OBJECTS keeps each half on the staged blob. tr runs under
# LC_ALL=C so BSD tr counts bytes, not characters, whatever the locale.
binaries: ## Staged binary diffs, whose text gitleaks never sees, and staged blobs holding NUL bytes (staged)
	@refused=0; \
	stats=$$(git diff --cached --numstat) && binary=$$(printf '%s\n' "$$stats" | awk -F'\t' '$$1 == "-" {print $$3}') && [ -z "$$binary" ] || { \
	  printf '%s\n' "$$binary" >&2; \
	  echo "binaries: git shows these as binary, so gitleaks can't read them: remove them, or the owner commits them alone (CONSTRAINTS.md, Floor)" >&2; \
	  refused=1; }; \
	for tool in git tr wc xargs; do \
	  command -v $$tool >/dev/null 2>&1 || { echo "binaries: $$tool not found, so the staged blobs can't be read" >&2; exit 1; }; \
	done; \
	git diff --cached --raw -z --no-abbrev --no-renames >/dev/null || { echo "binaries: git diff --cached --raw failed" >&2; exit 1; }; \
	nul=$$(git diff --cached --raw -z --no-abbrev --no-renames | xargs -0 -n 2 /bin/sh -c ' \
	  fail() { echo "binaries: $$1" >&2; exit 1; }; \
	  [ $$# -eq 0 ] && exit 0; \
	  [ $$# -eq 2 ] || fail "git diff --raw gave a record without a path: $$1"; \
	  path=$$2; set -f; set -- $$1; \
	  [ $$# -eq 5 ] || fail "git diff --raw gave a record that does not parse: $$*"; \
	  case $$4 in (*[!0]*) ;; (*) exit 0 ;; esac; \
	  case $$2 in (100644|100755|120000) ;; (160000) exit 0 ;; (*) fail "unexpected mode $$2 for $$path" ;; esac; \
	  size=$$(git cat-file -s "$$4") || fail "cannot read the staged blob $$4 of $$path"; \
	  kept=$$( { { git cat-file blob "$$4" || echo unread >&3; } | LC_ALL=C tr -d "\000" | wc -c; } 3>&1 ) || fail "cannot count the bytes of $$path"; \
	  case $$kept in (*unread*) fail "cannot read the staged blob $$4 of $$path" ;; esac; \
	  [ $$kept -eq "$$size" ] || printf "%s\n" "$$path"; \
	' sh) || { echo "binaries: reading the staged blobs failed" >&2; exit 1; }; \
	[ -z "$$nul" ] || { \
	  printf '%s\n' "$$nul" >&2; \
	  echo "binaries: these hold NUL bytes, so they are binary whatever .gitattributes says, and gitleaks can't read them: remove them, or the owner commits them alone (CONSTRAINTS.md, Floor)" >&2; \
	  refused=1; }; \
	exit $$refused

# gitleaks reads a root .gitleaks.toml as its config, a root .gitleaksignore as findings to skip
# (whatever --gitleaks-ignore-path says, tested with 8.30.1) and inline gitleaks:allow markers:
# any of them could switch the scan off, so only its default rules count. The test on disk is what
# gitleaks opens (on macOS .GITLEAKSIGNORE opens as .gitleaksignore); git's icase match adds a
# tracked one deleted from disk. GITLEAKS_CONFIG(_TOML) would replace the rules too.
# A recipe line refusing those files: the first line of every gitleaks target, so one list of them.
REFUSE_GITLEAKS_FILES = @found=$$(git ls-files --cached --others -- ':(icase).gitleaks.toml' ':(icase).gitleaksignore') && \
	for name in .gitleaks.toml .gitleaksignore; do \
	  if [ -e "$$name" ] || [ -L "$$name" ]; then found="$$found $$name"; fi; \
	done; \
	[ -z "$$found" ] || { \
	  echo "$@: $$found would change or skip gitleaks' rules: remove them (changing the rules is an owner decision, CONSTRAINTS.md)" >&2; exit 1; }

# Global and system git config can rewrite the diff gitleaks reads (a textconv driver, color), so
# the scan reads neither; the repository's own config is trusted, like the hook. gitleaks passes
# when its git call fails, so a guard first reads the index under the scan's config, and refuses a
# path that config shows as binary (it can pick other attribute files than make binaries does).
secrets: ## gitleaks on staged changes, default rules only (staged)
	$(REFUSE_GITLEAKS_FILES)
	@staged=$$(GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git diff --cached --numstat) || { \
	  echo "secrets: git cannot read the staged changes without global config, so gitleaks would scan nothing" >&2; exit 1; }; \
	binary=$$(printf '%s\n' "$$staged" | awk -F '\t' '$$1 == "-" { print $$3 }'); \
	[ -z "$$binary" ] || { \
	  printf '%s\n' "$$binary" >&2; \
	  echo "secrets: without global config git shows these as binary, so gitleaks can't read them" >&2; exit 1; }
	env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow

# A pull request's commits, BASE..HEAD (CI passes the PR's base and head SHAs), with secrets'
# isolation. Each revision is resolved once, and only the resolved ids are read and scanned: an
# unknown one makes gitleaks' git call fail, and gitleaks then passes. git log shows a merge no
# diff by default, so both calls read each merge against its first parent: content added while
# resolving a merge is read too. A binary row refuses: no hook ran on an outside PR, and a merge
# of main would bring main's owner-committed binaries into the range, hence the rebase hint. Both
# commit scans refuse a shallow clone: git shows its oldest commit as having no parent.
secrets-range: ## gitleaks on the commits BASE..HEAD, merges against their first parent (CI: a PR)
	$(REFUSE_GITLEAKS_FILES)
	@[ -n "$$BASE" ] && [ -n "$$HEAD" ] || { \
	  echo "secrets-range: set BASE=<rev> and HEAD=<rev>, the base and head commits of the range" >&2; exit 2; }; \
	[ "$$(git rev-parse --is-shallow-repository)" = false ] || { \
	  echo "secrets-range: this clone is shallow, so gitleaks would read its oldest commit as the whole tree and miss what came before: fetch the full history" >&2; exit 1; }; \
	base=$$(git rev-parse -q --verify --end-of-options "$$BASE^{commit}") || { \
	  echo "secrets-range: $$BASE is not a commit in this clone, so gitleaks would scan nothing" >&2; exit 1; }; \
	head=$$(git rev-parse -q --verify --end-of-options "$$HEAD^{commit}") || { \
	  echo "secrets-range: $$HEAD is not a commit in this clone, so gitleaks would scan nothing" >&2; exit 1; }; \
	rows=$$(GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git log --numstat --format= --diff-merges=first-parent "$$base..$$head") || { \
	  echo "secrets-range: git cannot read the PR's commits without global config, so gitleaks would scan nothing" >&2; exit 1; }; \
	binary=$$(printf '%s\n' "$$rows" | awk -F '\t' '$$1 == "-" { print $$3 }' | sort -u); \
	[ -z "$$binary" ] || { \
	  printf '%s\n' "$$binary" >&2; \
	  echo "secrets-range: these are binary in the PR's commits, or in main merged into them, so gitleaks can't read them; rebase onto main rather than merging it in" >&2; exit 1; }; \
	env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 gitleaks git --redact --no-banner --ignore-gitleaks-allow --log-opts="--diff-merges=first-parent $$base..$$head"

# Every commit on every ref, merges against their first parent, with secrets' isolation: CI on each
# push to main, and the owner before the repository turns public. The guard reads the same history
# under the scan's config first, since gitleaks passes when its git call fails. Binaries are listed,
# not refused: the owner's binary commits on main are allowed (CONSTRAINTS.md, Floor).
secrets-history: ## gitleaks on every commit of every ref, merges against their first parent
	$(REFUSE_GITLEAKS_FILES)
	@[ "$$(git rev-parse --is-shallow-repository)" = false ] || { \
	  echo "secrets-history: this clone is shallow, so gitleaks would read its oldest commit as the whole tree and miss what came before: fetch the full history" >&2; exit 1; }; \
	rows=$$(GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git log --all --diff-merges=first-parent --numstat --format=) || { \
	  echo "secrets-history: git cannot read the history without global config, so gitleaks would scan nothing" >&2; exit 1; }; \
	binary=$$(printf '%s\n' "$$rows" | awk -F '\t' '$$1 == "-" { print $$3 }' | sort -u); \
	[ -z "$$binary" ] || { echo "secrets-history: binary in history, unread by gitleaks:"; printf '%s\n' "$$binary"; }
	env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 gitleaks git --redact --no-banner --ignore-gitleaks-allow --log-opts="--all --diff-merges=first-parent"

# --norc: a .shellcheckrc in a parent folder or HOME could disable rules, so only the defaults count.
# Every tracked file whose first line is a /bin/sh shebang, outside the vendored tools (CONSTRAINTS.md,
# Exceptions, E1): names carry no spaces, so splitting on whitespace is safe.
shell: ## shellcheck on every tracked POSIX sh script
	@files=$$(git ls-files -z -- . ':!routewise' ':!ai-library' ':!.claude/agents' ':!.claude/skills' | xargs -0 awk 'FNR == 1 && /^#!\/bin\/sh/ {print FILENAME} {nextfile}') && \
	[ -n "$$files" ] || { echo "shell: no tracked sh scripts found" >&2; exit 1; }; \
	shellcheck --norc $$files

# ruff's PGH catches the bare suppressions; these file-wide and coverage forms it can't (CONSTRAINTS.md, Floor).
lint: ## ruff lint and format check (complexity limits in pyproject.toml), no file-wide suppressions
	@! git grep -nE 'ruff: *noqa|pyright: *(basic|standard|off|report)|pragma: *no *cover' -- lib tests || { \
	  echo "lint: file-wide or coverage suppressions are not allowed: use a one-line '# noqa: RULE - reason' (CONSTRAINTS.md, Floor)" >&2; exit 1; }
	$(UV_RUN) ruff check
	$(UV_RUN) ruff format --check

types: ## pyright, strict
	$(UV_RUN) pyright

# The old report goes first: a run that collects no data writes none, and cover must not read a stale one.
test: ## The full pytest suite, one worker per CPU, with coverage.xml for cover
	rm -f coverage.xml
	$(UV_RUN) pytest -n auto --cov --cov-report=xml:coverage.xml

# HEAD is the base of the commit being made: the hook passes git's index, so staged lines count.
cover: test ## At least 90% of the lines changed since HEAD covered
	$(UV_RUN) diff-cover coverage.xml --compare-branch=HEAD --fail-under=90

check: doctor staged binaries secrets shell lint types test cover ## Everything the pre-commit hook runs

# Releases (AGENTS.md, Workflow): semver tags vX.Y.Z on main, notes from CHANGELOG.md.
# V comes from the command line (make exports it to recipes), so recipes read it as "$$V".

version: ## The nearest release tag reachable from HEAD
	@git describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null || echo "version: no release tag yet" >&2

release-check: ## Ready to tag V: semver, on main, clean tree, new tag, a dated CHANGELOG.md section
	$(CHECK_V)
	@[ "$$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "release-check: releases are tagged on main" >&2; exit 1; }
	@[ -z "$$(git status --porcelain)" ] || { echo "release-check: the working tree is not clean: commit or stash first" >&2; exit 1; }
	@! git rev-parse -q --verify "refs/tags/v$$V" >/dev/null || { echo "release-check: tag v$$V already exists" >&2; exit 1; }
	@last=$$(git tag --list 'v[0-9]*.[0-9]*.[0-9]*' | sed 's/^v//' | $(SORT_VERSIONS) | tail -n 1); \
	if [ -n "$$last" ] && [ "$$(printf '%s\n%s\n' "$$last" "$$V" | $(SORT_VERSIONS) | tail -n 1)" != "$$V" ]; then \
	  echo "release-check: $$V is not newer than the latest release v$$last" >&2; exit 1; \
	fi
	@awk -v h="## [$$V] - " 'index($$0, h) == 1 && substr($$0, length(h) + 1) ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$$/ {f = 1} END {exit !f}' CHANGELOG.md || { \
	  echo "release-check: CHANGELOG.md has no '## [$$V] - YYYY-MM-DD' section: move [Unreleased] into it and commit" >&2; exit 1; }
	@$(MAKE) -s release-notes | grep -q '^- ' || { echo "release-check: the CHANGELOG.md section for $$V has no entries" >&2; exit 1; }

release-notes: ## Print V's CHANGELOG.md section (the GitHub Release notes)
	@awk -v h="## [$$V] - " 'index($$0, "## [") == 1 {p = (index($$0, h) == 1); next} /^\[[^]]*\]: / {p = 0} p' CHANGELOG.md

tag: release-check ## Tag V on main as an annotated vX.Y.Z (local only: the owner pushes)
	git tag -a "v$$V" -m "v$$V"
	@echo "tag: v$$V created; publish on the host: make release V=$$V"

# The owner's one host command (SPEC.md, Releasing). Every step that can fail without side effects
# runs first, and each checks whether it is already done, so a re-run after a failure finishes the
# job. gh is checked before any write (in the VM, gh isn't logged in). A tag made earlier skipped
# release-check, so its section's entries are checked before the push. --atomic pushes both refs or
# neither (a remote main that moved ahead refuses it); --no-follow-tags, so push.followTags can't
# publish another local tag; full refnames, as in install. The notes are read before gh runs: sh has
# no pipefail, so a failed release-notes piped straight into gh would publish empty notes. Agents
# never run this (AGENTS.md, Workflow).
release: ## Host: tag V if missing, push main and the tag together, publish the GitHub Release
	$(CHECK_V)
	@command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1 || { \
	  echo "release: needs gh installed and logged in (gh auth login)" >&2; exit 1; }
	@if git rev-parse -q --verify "refs/tags/v$$V" >/dev/null; then \
	  [ "$$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "release: releases are tagged on main" >&2; exit 1; }; \
	  [ -z "$$(git status --porcelain)" ] || { echo "release: the working tree is not clean: commit or stash first" >&2; exit 1; }; \
	  [ "$$(git rev-parse "refs/tags/v$$V^{commit}")" = "$$(git rev-parse HEAD)" ] || { \
	    echo "release: tag v$$V is not at HEAD: if it isn't pushed, delete it with git tag -d v$$V, then run this again" >&2; exit 1; }; \
	  $(MAKE) -s --no-print-directory release-notes | grep -q '^- ' || { \
	    echo "release: the CHANGELOG.md section for $$V has no entries" >&2; exit 1; }; \
	else \
	  $(MAKE) --no-print-directory tag; \
	fi
	git push --atomic --no-follow-tags origin refs/heads/main "refs/tags/v$$V"
	@if gh release view "v$$V" >/dev/null 2>&1; then echo "release: v$$V is already published"; exit 0; fi; \
	notes=$$($(MAKE) -s --no-print-directory release-notes) || exit 1; \
	printf '%s\n' "$$notes" | gh release create "v$$V" --verify-tag --title "v$$V" --notes-file -
