# The one place this repo's checks and release steps run from: you, the pre-commit hook and
# agents all call these targets. Each check recipe holds the literal command from the "Checked by"
# column of CONSTRAINTS.md. The first spec adds lint, types, test and cover once it picks the stack.
# Works with GNU Make 3.81 (macOS) and 4.x (Linux): no .ONESHELL, !=, $(file) or .RECIPEPREFIX.

SHELL := /bin/sh
.DEFAULT_GOAL := help
# Never rebuild this file: make's built-in rules would copy a newer Makefile.sh over it and run that.
Makefile: ;
# Checks run in the listed order, cheapest first, even under `make -j`.
.NOTPARALLEL:

.PHONY: help doctor staged binaries secrets check version release-check release-notes tag

help: ## List targets (default)
	@echo "Targets (staged = checks only what is staged for commit; V = a semver version, e.g. V=1.2.0):"
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(firstword $(MAKEFILE_LIST))

doctor: ## Missing tools, and whether the pre-commit hook is on (read-only)
	@missing=0; \
	for tool in git gitleaks; do \
	  if ! command -v $$tool >/dev/null 2>&1; then \
	    echo "doctor: $$tool not found: install it (macOS: brew install $$tool)" >&2; \
	    missing=1; \
	  fi; \
	done; \
	if [ "$$(git config --get core.hooksPath)" != .githooks ]; then \
	  echo "doctor: notice: the pre-commit hook is off; turn it on once with: git config core.hooksPath .githooks"; \
	fi; \
	exit $$missing

staged:
	@git diff --cached --quiet && echo "check: nothing is staged, so binaries and secrets check nothing" || true

binaries: ## Staged binary diffs, whose text gitleaks never sees (staged)
	@stats=$$(git diff --cached --numstat) && binary=$$(printf '%s\n' "$$stats" | awk -F'\t' '$$1 == "-" {print $$3}') && [ -z "$$binary" ] || { \
	  printf '%s\n' "$$binary" >&2; \
	  echo "binaries: git shows these as binary, so gitleaks can't read them: remove them, or the owner commits them alone (CONSTRAINTS.md, Floor)" >&2; \
	  exit 1; }

# gitleaks reads a root .gitleaks.toml as its config, a root .gitleaksignore as findings to skip
# (whatever --gitleaks-ignore-path says, tested with 8.30.1) and inline gitleaks:allow markers:
# any of them could switch the scan off, so only its default rules count. The test on disk is what
# gitleaks opens (on macOS .GITLEAKSIGNORE opens as .gitleaksignore); git's icase match adds a
# tracked one deleted from disk. GITLEAKS_CONFIG(_TOML) would replace the rules too.
secrets: ## gitleaks on staged changes, default rules only (staged)
	@found=$$(git ls-files --cached --others -- ':(icase).gitleaks.toml' ':(icase).gitleaksignore') && \
	for name in .gitleaks.toml .gitleaksignore; do \
	  if [ -e "$$name" ] || [ -L "$$name" ]; then found="$$found $$name"; fi; \
	done; \
	[ -z "$$found" ] || { \
	  echo "secrets: $$found would change or skip gitleaks' rules: remove them (changing the rules is an owner decision, CONSTRAINTS.md)" >&2; exit 1; }
	env -u GITLEAKS_CONFIG -u GITLEAKS_CONFIG_TOML gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow

check: doctor staged binaries secrets ## Everything the pre-commit hook runs

# Releases (AGENTS.md, Workflow): semver tags vX.Y.Z on main, notes from CHANGELOG.md.
# V comes from the command line (make exports it to recipes), so recipes read it as "$$V".

version: ## The nearest release tag reachable from HEAD
	@git describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null || echo "version: no release tag yet" >&2

release-check: ## Ready to tag V: semver, on main, clean tree, new tag, a dated CHANGELOG.md section
	@printf '%s\n' "$$V" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$$' || { \
	  echo "release-check: set V=X.Y.Z, a semver version without the v (got '$$V')" >&2; exit 2; }
	@[ "$$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "release-check: releases are tagged on main" >&2; exit 1; }
	@[ -z "$$(git status --porcelain)" ] || { echo "release-check: the working tree is not clean: commit or stash first" >&2; exit 1; }
	@! git rev-parse -q --verify "refs/tags/v$$V" >/dev/null || { echo "release-check: tag v$$V already exists" >&2; exit 1; }
	@last=$$(git tag --list 'v[0-9]*.[0-9]*.[0-9]*' | sed 's/^v//' | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1); \
	if [ -n "$$last" ] && [ "$$(printf '%s\n%s\n' "$$last" "$$V" | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)" != "$$V" ]; then \
	  echo "release-check: $$V is not newer than the latest release v$$last" >&2; exit 1; \
	fi
	@awk -v h="## [$$V] - " 'index($$0, h) == 1 && substr($$0, length(h) + 1) ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$$/ {f = 1} END {exit !f}' CHANGELOG.md || { \
	  echo "release-check: CHANGELOG.md has no '## [$$V] - YYYY-MM-DD' section: move [Unreleased] into it and commit" >&2; exit 1; }
	@$(MAKE) -s release-notes | grep -q '^- ' || { echo "release-check: the CHANGELOG.md section for $$V has no entries" >&2; exit 1; }

release-notes: ## Print V's CHANGELOG.md section (the GitHub Release notes)
	@awk -v h="## [$$V] - " 'index($$0, "## [") == 1 {p = (index($$0, h) == 1); next} /^\[[^]]*\]: / {p = 0} p' CHANGELOG.md

tag: release-check ## Tag V on main as an annotated vX.Y.Z (local only: the owner pushes)
	git tag -a "v$$V" -m "v$$V"
	@echo "tag: v$$V created. On the macOS host: git push --atomic origin main v$$V"
	@echo "tag: then: make -s release-notes V=$$V | gh release create v$$V --verify-tag --title v$$V --notes-file -"
