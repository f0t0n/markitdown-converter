"""Shared test isolation (SPEC.md, Testing Strategy, Isolation).

Every test that runs git, the Makefile, the installer or the fakes uses `isolated`, and runs its
subprocesses through `TempRepo`, so nothing reaches the owner's real home, `gh` login, Docker
images or the index of the commit the pre-commit hook is checking.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git") or "git"


@pytest.fixture
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A home in tmp_path, no GitHub tokens and no reachable Docker daemon."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GH_CONFIG_DIR", str(home / ".config" / "gh"))
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent")
    return home


@dataclass(frozen=True)
class TempRepo:
    """A git repository in tmp_path, and the one way tests run commands in it."""

    path: Path
    empty_config: Path

    def env(self, path: str | None = None) -> dict[str, str]:
        """The current environment without any GIT_* variable, and with no git config.

        The hook keeps GIT_INDEX_FILE for `make check`: a git call that inherited it (or
        GIT_DIR, GIT_WORK_TREE, ...) would read and write the real repository, and
        GIT_CONFIG_COUNT or GIT_CONFIG_PARAMETERS would add config even with the files off.
        """
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_CONFIG_GLOBAL"] = str(self.empty_config)
        if path is not None:
            env["PATH"] = path
        return env

    def run(self, *args: str, path: str | None = None) -> subprocess.CompletedProcess[str]:
        """Run a command in the repo; its exit code is the caller's to check."""
        return subprocess.run(
            args, cwd=self.path, env=self.env(path), capture_output=True, text=True, check=False
        )

    def git(self, *args: str) -> str:
        """Run git in the repo, fail the test if it fails, and return its stdout."""
        result = self.run(GIT, *args)
        assert result.returncode == 0, result.stderr
        return result.stdout


@pytest.fixture
def temp_repo(isolated: Path, tmp_path: Path) -> TempRepo:
    """A repo on main holding a copy of the project's Makefile, committed."""
    empty_config = tmp_path / "empty.gitconfig"
    empty_config.touch()
    repo = TempRepo(tmp_path / "repo", empty_config)
    repo.path.mkdir()
    repo.git("init", "-q", "-b", "main")
    repo.git("config", "user.name", "Test")
    repo.git("config", "user.email", "test@example.invalid")
    shutil.copy(PROJECT / "Makefile", repo.path / "Makefile")
    repo.git("add", "Makefile")
    repo.git("commit", "-q", "-m", "initial")
    return repo
