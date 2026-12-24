"""Shared test isolation (SPEC.md, Testing Strategy, Isolation).

Every test that runs git, the Makefile, the installer or the fakes uses `isolated`, and runs its
subprocesses through `TempRepo`, so nothing reaches the owner's real home, `gh` login, Docker
images or the index of the commit the pre-commit hook is checking.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from fake_docker import Image, find, load_images, save_images

PROJECT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git") or "git"


@pytest.fixture
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A home in tmp_path, no GitHub tokens and no reachable Docker daemon."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GH_CONFIG_DIR", str(home / ".config" / "gh"))
    for token in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"):
        monkeypatch.delenv(token, raising=False)
    # A context or config folder would point a real docker past DOCKER_HOST.
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.setenv("DOCKER_CONFIG", str(home / ".docker"))
    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent")
    return home


@dataclass(frozen=True)
class FakeDocker:
    """The state of `tests/fake_docker.py`, first on PATH as `docker`."""

    state: Path

    def add_image(self, ref: str, image_id: str | None = None, labeled: bool = True) -> str:
        """Tag `ref` on the image `image_id` (a new one when it doesn't exist); return its ID."""
        images = load_images(self.state)
        image_id = image_id or f"sha256:{ref}"
        image = find(images, image_id)
        if image is None:
            image = Image(id=image_id, tags=[], labeled=labeled)
            images.append(image)
        image["tags"].append(ref)
        save_images(self.state, images)
        return image_id

    def images(self) -> list[str]:
        """Every tag, sorted."""
        return sorted(tag for image in load_images(self.state) for tag in image["tags"])

    def image_ids(self) -> list[str]:
        """Every image's ID, tagged or not."""
        return [image["id"] for image in load_images(self.state)]

    def calls(self) -> list[list[str]]:
        """Every call's arguments, in order."""
        log = self.state / "argv.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def calls_of(self, command: str) -> list[list[str]]:
        return [call for call in self.calls() if call[:1] == [command]]


@pytest.fixture
def fake_docker(isolated: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeDocker:
    """A `docker` shim first on PATH that runs the fake, asserted before any test uses it."""
    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    shim = bin_dir / "docker"
    fake = Path(__file__).resolve().parent / "fake_docker.py"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
    shim.chmod(0o755)
    state = tmp_path / "fake-docker"
    state.mkdir()
    monkeypatch.setenv("FAKE_DOCKER_STATE", str(state))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    for name in (
        "FAKE_DOCKER_DAEMON",
        "FAKE_DOCKER_BUILD",
        "FAKE_DOCKER_BUILD_EXTRA",
        "FAKE_DOCKER_BUILD_ID",
        "FAKE_DOCKER_INSPECT",
        "FAKE_DOCKER_IN_USE",
        "FAKE_DOCKER_RUN",
    ):
        monkeypatch.delenv(name, raising=False)
    assert shutil.which("docker") == str(shim)
    return FakeDocker(state)


@dataclass(frozen=True)
class FakeGh:
    """The state of `tests/fake_gh.py`, first on PATH as `gh`."""

    state: Path

    def publish(self, repo: "TempRepo", tag: str) -> None:
        """Make `tag` of `repo` the newest release, its tarball as GitHub serves it: one top
        folder named after the repository and the tag without its `v`."""
        releases = self.state / "releases"
        releases.mkdir(exist_ok=True)
        tarball = releases / f"{tag}.tar.gz"
        prefix = f"--prefix=markitdown-converter-{tag.removeprefix('v')}/"
        repo.git("archive", "--format=tar.gz", prefix, "-o", str(tarball), f"refs/tags/{tag}")
        (self.state / "latest").write_text(f"{tag}\n", encoding="utf-8")

    def calls(self) -> list[list[str]]:
        """Every call's arguments, in order."""
        log = self.state / "argv.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def notes(self, tag: str) -> str | None:
        """The notes of the Release `release create` made for `tag`, or None."""
        notes = self.state / "releases" / f"{tag}.notes"
        return notes.read_text(encoding="utf-8") if notes.exists() else None


@pytest.fixture
def fake_gh(isolated: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    """A `gh` shim first on PATH that runs the fake, asserted before any test uses it."""
    bin_dir = tmp_path / "fake-gh-bin"
    bin_dir.mkdir()
    shim = bin_dir / "gh"
    fake = Path(__file__).resolve().parent / "fake_gh.py"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
    shim.chmod(0o755)
    state = tmp_path / "fake-gh"
    state.mkdir()
    monkeypatch.setenv("FAKE_GH_STATE", str(state))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    for name in ("FAKE_GH_AUTH", "FAKE_GH_CREATE", "FAKE_GH_DOWNLOAD"):
        monkeypatch.delenv(name, raising=False)
    assert shutil.which("gh") == str(shim)
    return FakeGh(state)


@dataclass(frozen=True)
class FakeCurl:
    """The state of `tests/fake_curl.py`, first on PATH as `curl`."""

    state: Path

    def calls(self) -> list[list[str]]:
        """Every call's arguments, in order."""
        log = self.state / "argv.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def fake_curl(fake_gh: FakeGh, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeCurl:
    """A `curl` shim first on PATH that runs the fake, asserted before any test uses it. It serves
    the releases `fake_gh.publish` made."""
    bin_dir = tmp_path / "fake-curl-bin"
    bin_dir.mkdir()
    shim = bin_dir / "curl"
    fake = Path(__file__).resolve().parent / "fake_curl.py"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
    shim.chmod(0o755)
    state = tmp_path / "fake-curl"
    state.mkdir()
    monkeypatch.setenv("FAKE_CURL_STATE", str(state))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    for name in ("FAKE_CURL_DOWNLOAD", "FAKE_CURL_LATEST"):
        monkeypatch.delenv(name, raising=False)
    assert shutil.which("curl") == str(shim)
    return FakeCurl(state)


def index_archive(home: Path) -> bytes:
    """`git archive` (tar) of the project's index, what a release of it would ship.

    The archive is of the index (`git write-tree`), not of HEAD, so under the pre-commit hook it
    holds the files being committed: the inherited GIT_INDEX_FILE names it on purpose. write-tree
    runs on a private copy, since it locks and rewrites the index it is given: test workers
    running at once would fail on the shared lock. No git config or attributes from outside the
    repository are read (`home` stands in for HOME), which GitHub's source tarball never sees.
    """
    env = {
        k: v
        for k, v in os.environ.items()
        if k != "XDG_CONFIG_HOME" and not k.startswith("GIT_CONFIG_")
    }
    env |= {
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1",
    }
    index = subprocess.run(
        [GIT, "rev-parse", "--git-path", "index"],
        cwd=PROJECT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    with tempfile.TemporaryDirectory() as private:
        env["GIT_INDEX_FILE"] = str(Path(private) / "index")
        shutil.copyfile(PROJECT / index, env["GIT_INDEX_FILE"])
        tree = subprocess.run(
            [GIT, "write-tree"], cwd=PROJECT, env=env, capture_output=True, text=True, check=True
        ).stdout.strip()
        return subprocess.run(
            [GIT, "archive", "--format=tar", tree],
            cwd=PROJECT,
            env=env,
            capture_output=True,
            check=True,
        ).stdout


@pytest.fixture(scope="session")
def release_tar(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    """The release archive of the index, made once per test run."""
    return index_archive(tmp_path_factory.mktemp("archive-home"))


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
