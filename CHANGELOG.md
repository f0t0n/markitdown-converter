# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- MIT license.
- Project setup: agent workflow (`AGENTS.md`), quality bar (`CONSTRAINTS.md`), backlog, `Makefile` checks and release targets, pre-commit hook.
- Development checks in `make check` and the pre-commit hook: shellcheck, ruff lint and format with per-function complexity limits, pyright strict, pytest, and 90% coverage of changed lines (diff-cover); `make setup` installs the locked tools.
