"""What a release ships (SPEC.md, Installation, What a release ships; Testing Strategy, Archive).

The archive is of the index (`conftest.index_archive`), so the pre-commit hook checks the
`.gitattributes` and files being committed.
"""

import io
import tarfile
from pathlib import Path, PurePosixPath

import docker
from conftest import PROJECT, index_archive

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
