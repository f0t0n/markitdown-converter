"""The Makefile's commit and release checks and the pre-commit hook (backlog B1).

Each check blocks a deliberate violation, passes a clean control and fails when its tool is
missing (CONSTRAINTS.md, Proving each check works). Everything runs in a temp repo holding a
copy of the project's Makefile (and hook), never in the project itself.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import GIT, PROJECT, TempRepo

MAKE = shutil.which("make") or "make"

# Every command the Makefile's recipes and the hook call by name.
TOOLS = (
    "awk",
    "cat",
    "echo",
    "env",
    "git",
    "gitleaks",
    "grep",
    "make",
    "rm",
    "sed",
    "shellcheck",
    "sort",
    "tail",
    "uname",
    "uv",
    "xargs",
)

# A GitHub token shape gitleaks' default rules catch. Joined at run time, so neither this file
# nor its bytecode holds one (Python folds "a" + "b" when it compiles). Not a real token.
FAKE_TOKEN = "".join(("ghp_", "8x3Kq9Lm2Np7Rt5Vw1Yz4Bc6Df0Gh3Jk8Mn2"))
ALLOW_MARKER = "".join(("gitleaks", ":allow"))


def tools_path(tmp_path: Path, without: str = "") -> str:
    """A PATH holding links to every tool in TOOLS but `without`."""
    folder = tmp_path / f"bin-without-{without or 'nothing'}"
    folder.mkdir()
    for name in TOOLS:
        if name != without:
            found = shutil.which(name)
            assert found, f"{name} is needed on PATH to run these tests"
            (folder / name).symlink_to(found)
    return str(folder)


def make(repo: TempRepo, *args: str, path: str) -> subprocess.CompletedProcess[str]:
    return repo.run(MAKE, "-f", "Makefile", "--no-print-directory", *args, path=path)


def head(repo: TempRepo) -> str:
    return repo.git("rev-parse", "HEAD")


# The temp-repo helper


def test_temp_repo_ignores_an_inherited_git_index_file(
    temp_repo: TempRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    foreign_index = tmp_path / "foreign" / "index"
    foreign_index.parent.mkdir()
    monkeypatch.setenv("GIT_INDEX_FILE", str(foreign_index))
    (temp_repo.path / "a.txt").write_text("a\n")

    temp_repo.git("add", "a.txt")

    assert not foreign_index.exists()
    assert temp_repo.git("ls-files").split() == ["Makefile", "a.txt"]


def test_isolated_moves_home_and_hides_tokens_and_docker(isolated: Path, tmp_path: Path) -> None:
    assert os.environ["HOME"] == str(isolated)
    assert isolated.is_relative_to(tmp_path)
    assert os.environ["GH_CONFIG_DIR"].startswith(str(isolated))
    assert "GH_TOKEN" not in os.environ
    assert "GITHUB_TOKEN" not in os.environ
    assert os.environ["DOCKER_HOST"] == "unix:///nonexistent"


# make binaries


def test_binaries_blocks_a_staged_binary(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "blob.bin").write_bytes(b"\x00\x01\x02")
    temp_repo.git("add", "blob.bin")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "blob.bin" in result.stderr
    assert "binaries: git shows these as binary" in result.stderr


def test_binaries_passes_staged_text(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_binaries_fails_without_git(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "binaries", path=tools_path(tmp_path, without="git"))

    assert result.returncode != 0


# make secrets


def test_secrets_blocks_a_staged_token(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "config.txt").write_text(f"token = {FAKE_TOKEN}\n")
    temp_repo.git("add", "config.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert FAKE_TOKEN not in result.stdout + result.stderr  # --redact


def test_secrets_blocks_a_token_marked_gitleaks_allow(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "config.txt").write_text(f"token = {FAKE_TOKEN}  # {ALLOW_MARKER}\n")
    temp_repo.git("add", "config.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0


def test_secrets_blocks_a_gitleaksignore(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / ".gitleaksignore").write_text("")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "would change or skip gitleaks' rules" in result.stderr


def test_secrets_passes_staged_text_without_secrets(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_secrets_fails_without_gitleaks(temp_repo: TempRepo, tmp_path: Path) -> None:
    (temp_repo.path / "notes.txt").write_text("plain text\n")
    temp_repo.git("add", "notes.txt")

    result = make(temp_repo, "secrets", path=tools_path(tmp_path, without="gitleaks"))

    assert result.returncode != 0


# make release-check

DATED_CHANGELOG = """# Changelog

## [Unreleased]

## [1.0.0] - 2026-12-12

### Added

- The first release.
"""


def commit_changelog(repo: TempRepo, text: str = DATED_CHANGELOG) -> None:
    (repo.path / "CHANGELOG.md").write_text(text)
    repo.git("add", "CHANGELOG.md")
    repo.git("commit", "-q", "-m", "changelog")


def test_release_check_passes_a_ready_release(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_release_check_refuses_a_version_that_is_not_semver(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=v1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "a semver version without the v" in result.stderr


def test_release_check_refuses_a_branch_other_than_main(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("switch", "-q", "-c", "feature")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "releases are tagged on main" in result.stderr


def test_release_check_refuses_a_dirty_tree(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)
    (temp_repo.path / "stray.txt").write_text("not committed\n")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "the working tree is not clean" in result.stderr


def test_release_check_refuses_an_existing_tag(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("tag", "v1.0.0")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "tag v1.0.0 already exists" in result.stderr


def test_release_check_refuses_a_version_older_than_the_latest(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo)
    temp_repo.git("tag", "v1.10.0")

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "is not newer than the latest release v1.10.0" in result.stderr


def test_release_check_orders_versions_by_number_not_text(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("[1.0.0]", "[1.10.0]"))
    temp_repo.git("tag", "v1.9.0")

    result = make(temp_repo, "release-check", "V=1.10.0", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr


def test_release_check_refuses_an_undated_changelog_section(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("## [1.0.0] - 2026-12-12", "## [1.0.0]"))

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "has no '## [1.0.0] - YYYY-MM-DD' section" in result.stderr


def test_release_check_refuses_an_empty_changelog_section(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    commit_changelog(temp_repo, DATED_CHANGELOG.replace("- The first release.\n", ""))

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "has no entries" in result.stderr


def test_release_check_fails_without_git(temp_repo: TempRepo, tmp_path: Path) -> None:
    commit_changelog(temp_repo)

    result = make(temp_repo, "release-check", "V=1.0.0", path=tools_path(tmp_path, without="git"))

    assert result.returncode != 0


# The pre-commit hook


def enable_hook(repo: TempRepo, makefile: str | None = None) -> None:
    """Commit the project's hook (and a stand-in Makefile, if given), then turn the hook on."""
    hooks = repo.path / ".githooks"
    hooks.mkdir()
    shutil.copy(PROJECT / ".githooks" / "pre-commit", hooks / "pre-commit")
    if makefile is not None:
        (repo.path / "Makefile").write_text(makefile)
    repo.git("add", ".")
    repo.git("commit", "-q", "-m", "hook")
    repo.git("config", "core.hooksPath", ".githooks")


PASSING_CHECK = "check:\n\t@echo check ran\n"


def test_hook_blocks_a_staged_binary_through_the_real_check(
    temp_repo: TempRepo, tmp_path: Path
) -> None:
    enable_hook(temp_repo)
    before = head(temp_repo)
    (temp_repo.path / "blob.bin").write_bytes(b"\x00\x01\x02")
    temp_repo.git("add", "blob.bin")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "binary", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "binaries: git shows these as binary" in result.stderr
    assert head(temp_repo) == before


def test_hook_blocks_an_untracked_file(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")
    (temp_repo.path / "left-out.txt").write_text("untracked\n")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "left-out.txt" in result.stderr
    assert "untracked files" in result.stderr
    assert head(temp_repo) == before


def test_hook_blocks_a_file_edited_after_staging(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    notes = temp_repo.path / "notes.txt"
    notes.write_text("staged\n")
    temp_repo.git("add", "notes.txt")
    notes.write_text("edited\n")  # same size: only the bytes differ

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode != 0
    assert "differ on disk from what is staged" in result.stderr
    assert head(temp_repo) == before


def test_hook_commits_when_check_passes(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")

    result = temp_repo.run(GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "check ran" in result.stderr  # git sends hook output to stderr
    assert head(temp_repo) != before


def test_hook_fails_without_make(temp_repo: TempRepo, tmp_path: Path) -> None:
    enable_hook(temp_repo, makefile=PASSING_CHECK)
    before = head(temp_repo)
    (temp_repo.path / "notes.txt").write_text("staged\n")
    temp_repo.git("add", "notes.txt")

    result = temp_repo.run(
        GIT, "commit", "-q", "-m", "change", path=tools_path(tmp_path, without="make")
    )

    assert result.returncode != 0
    assert "pre-commit: make not found" in result.stderr
    assert head(temp_repo) == before
