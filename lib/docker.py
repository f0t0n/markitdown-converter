"""Every call to Docker: the image's name and build, and the sandboxed conversion.

SPEC.md, The image.

Failures are exceptions whose message says what is wrong and what to do; the CLI adds the
`convert-to-markdown: error:` prefix and maps each one to its exit code.
"""

import shutil
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO

MARKITDOWN_VERSION = "0.1.10"
REPOSITORY = "markitdown-converter"
DEV_REPOSITORY = "markitdown-converter-dev"
LABEL = "io.github.f0t0n.markitdown-converter=1"
SOURCE = f"https://github.com/microsoft/markitdown.git#v{MARKITDOWN_VERSION}"

# No network, no capabilities, no privilege gain, a read-only root, and never a TTY or a mount.
# --pull never stops Docker from fetching a Docker Hub image of the same name.
SANDBOX = (
    "--rm",
    "-i",
    "--pull",
    "never",
    "--network",
    "none",
    "--cap-drop",
    "ALL",
    "--security-opt",
    "no-new-privileges",
    "--read-only",
    "--tmpfs",
    "/tmp",
)

STDERR = 2
# `docker run`'s own failures, before or instead of markitdown's exit code.
DOCKER_RUN_FAILED = 125
IMAGE_UNUSABLE = {126, 127}


class DockerUnavailableError(Exception):
    """No `docker` on PATH, or the daemon is unreachable: exit 4."""


class ImageFailedError(Exception):
    """The image build failed, or the image is unusable: exit 5."""


class ConversionFailedError(Exception):
    """markitdown exited non-zero: exit 1. Holds what it printed, for the CLI to relay."""

    def __init__(self, returncode: int, stderr: str) -> None:
        super().__init__(f"markitdown exited with code {returncode}")
        self.returncode = returncode
        self.stderr = stderr


def repository(root: Path) -> str:
    """The regular repository in an installation (a regular file INSTALLED at `root`), else dev."""
    return REPOSITORY if (root / "INSTALLED").is_file() else DEV_REPOSITORY


def image(root: Path) -> str:
    return f"{repository(root)}:{MARKITDOWN_VERSION}"


def ensure_image(ref: str) -> None:
    """Build the image if it is missing; its build output goes to stderr, never stdout."""
    docker = _docker()
    if _quiet(docker, "image", "inspect", ref):
        return
    if not _quiet(docker, "version"):
        raise DockerUnavailableError("cannot reach the Docker daemon; start Docker, then re-run")
    print(
        f"convert-to-markdown: building the image {ref} (once; takes a few minutes and about"
        " 1 GB of disk)",
        file=sys.stderr,
        flush=True,
    )
    build = [docker, "build", "--label", LABEL, "-t", ref, SOURCE]
    if subprocess.run(build, stdin=subprocess.DEVNULL, stdout=STDERR, check=False).returncode:
        raise ImageFailedError(
            f"building the image {ref} failed (its output is above); check the network, then re-run"
        )


def convert(ref: str, source: Path, out: BinaryIO, keep_data_uris: bool) -> None:
    """Run markitdown on `source` in the sandbox, its Markdown streamed into `out`."""
    args = [*SANDBOX, ref]
    if source.suffix:
        args += ["-x", source.suffix]
    if keep_data_uris:
        args.append("--keep-data-uris")
    with source.open("rb") as stdin:
        result = subprocess.run(
            [_docker(), "run", *args],
            stdin=stdin,
            stdout=out,
            stderr=subprocess.PIPE,
            check=False,
        )
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode == DOCKER_RUN_FAILED:
        raise DockerUnavailableError(f"docker could not run the container: {stderr.strip()}")
    if result.returncode in IMAGE_UNUSABLE:
        raise ImageFailedError(f"the image {ref} is unusable: {stderr.strip()}")
    if result.returncode:
        raise ConversionFailedError(result.returncode, stderr)


def _docker() -> str:
    docker = shutil.which("docker")
    if docker is None:
        raise DockerUnavailableError("docker not found on PATH; install Docker, then re-run")
    return docker


def _quiet(docker: str, *args: str) -> bool:
    """Run a docker command for its exit code alone."""
    result = subprocess.run(
        [docker, *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0
