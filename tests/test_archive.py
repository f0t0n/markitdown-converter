"""What a release ships (SPEC.md, Installation, What a release ships; Testing Strategy, Archive).

The archive is of the index (`git write-tree`), not of HEAD, so the pre-commit hook checks the
`.gitattributes` and files being committed. These git calls keep the inherited GIT_INDEX_FILE on
purpose: under the hook it is the index being committed. They read no git config or attributes
from outside the repository, which GitHub's source tarball never sees either.
"""

import io
import os
import subprocess
import tarfile
from pathlib import Path, PurePosixPath

import docker
from conftest import GIT, PROJECT

RELEASE = {"bin", "lib", "install", "uninstall", "README.md", "LICENSE", "CHANGELOG.md"}
# The release set minus `install` and `uninstall`, which Tasks 10 and 11 add.
SHIPPED_NOW = RELEASE - {"install", "uninstall"}


def archive_members() -> list[str]:
    """Every path in `git archive` of the project's index; run under `isolated` (HOME in tmp)."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k != "XDG_CONFIG_HOME" and not k.startswith("GIT_CONFIG_")
    }
    env |= {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1"}
    tree = subprocess.run(
        [GIT, "write-tree"], cwd=PROJECT, env=env, capture_output=True, text=True, check=True
    ).stdout.strip()
    tar = subprocess.run(
        [GIT, "archive", "--format=tar", tree],
        cwd=PROJECT,
        env=env,
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        return archive.getnames()


def test_the_archive_holds_nothing_outside_the_release_set(isolated: Path) -> None:
    top_level = {PurePosixPath(name).parts[0] for name in archive_members()}

    assert top_level - RELEASE == set()
    assert top_level >= SHIPPED_NOW


def test_the_archive_holds_no_installed_marker(isolated: Path) -> None:
    assert [name for name in archive_members() if PurePosixPath(name).name == "INSTALLED"] == []


def test_the_repo_root_resolves_to_the_dev_repository() -> None:
    assert docker.repository(PROJECT) == docker.DEV_REPOSITORY
