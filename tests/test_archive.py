"""What a release ships (SPEC.md, Installation, What a release ships; Testing Strategy, Archive).

The archive is of the index (`conftest.index_archive`), so the pre-commit hook checks the
`.gitattributes` and files being committed.
"""

import io
import shutil
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

import pytest

import docker
from conftest import GIT, PROJECT, index_archive

RELEASE = {"bin", "lib", "install", "uninstall", "README.md", "LICENSE", "CHANGELOG.md"}
# The release set minus `uninstall`, which Task 11 adds.
SHIPPED_NOW = RELEASE - {"uninstall"}


def archive_members(home: Path) -> list[str]:
    """Every path in `git archive` of the project's index."""
    with tarfile.open(fileobj=io.BytesIO(index_archive(home))) as archive:
        return archive.getnames()


def test_the_archive_holds_nothing_outside_the_release_set(isolated: Path) -> None:
    top_level = {PurePosixPath(name).parts[0] for name in archive_members(isolated)}

    assert top_level - RELEASE == set()
    assert top_level >= SHIPPED_NOW


def test_the_archive_holds_no_installed_marker(isolated: Path) -> None:
    names = archive_members(isolated)

    assert [name for name in names if PurePosixPath(name).name == "INSTALLED"] == []


def test_the_repo_root_resolves_to_the_dev_repository() -> None:
    assert docker.repository(PROJECT) == docker.DEV_REPOSITORY


def test_archiving_the_index_never_locks_it(
    isolated: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Test workers archive the index at once: a lock on the shared index would fail all but one.
    real = subprocess.run(
        [GIT, "rev-parse", "--git-path", "index"],
        cwd=PROJECT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    index = tmp_path / "index"
    shutil.copyfile(PROJECT / real, index)
    before = index.read_bytes()
    (tmp_path / "index.lock").touch()
    monkeypatch.setenv("GIT_INDEX_FILE", str(index))

    assert archive_members(isolated)
    assert index.read_bytes() == before
