"""Every call to Docker: the image's name and build, and the sandboxed conversion.

SPEC.md, The image.

Failures are exceptions whose message says what is wrong and what to do; the CLI adds the
`convert-to-markdown: error:` prefix and maps each one to its exit code.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO, cast

MARKITDOWN_VERSION = "0.1.10"
REPOSITORY = "markitdown-converter"
DEV_REPOSITORY = "markitdown-converter-dev"
LABEL = "io.github.f0t0n.markitdown-converter=1"
LABEL_KEY, LABEL_VALUE = LABEL.split("=", 1)
# An image's ID and config in one call, so the ID belongs to the config whose labels were read.
OWNERSHIP = "{{.Id}} {{json .Config}}"
SOURCE = f"https://github.com/microsoft/markitdown.git#v{MARKITDOWN_VERSION}"
LS_FORMAT = "{{.Repository}}:{{.Tag}}"
BUILD_COST = "takes a few minutes and about 1 GB of disk"

# What the image converts, as advice in --help: family, extensions, note. markitdown also detects
# content, so this isn't a closed list. Re-read it from the image whenever MARKITDOWN_VERSION
# changes (SPEC.md, Formats).
FORMATS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("PDF", (".pdf",), ""),
    ("Word", (".docx",), "not .doc"),
    ("PowerPoint", (".pptx",), "not .ppt"),
    ("Excel", (".xlsx",), "a table per sheet"),
    ("HTML", (".html", ".htm"), ""),
    ("CSV", (".csv",), "as a table"),
    ("Text, Markdown, JSON", (".txt", ".text", ".md", ".markdown", ".json", ".jsonl"), "as text"),
    ("XML", (".xml",), "as text"),
    ("Jupyter", (".ipynb",), ""),
    ("Outlook", (".msg",), ""),
    ("EPUB", (".epub",), ""),
    ("ZIP", (".zip",), "each member"),
    ("Images", (".jpg", ".jpeg", ".png"), "metadata only"),
)
# markitdown lists these, but they fail in this image, which lacks the flac tool.
AUDIO = (".wav", ".mp3", ".m4a", ".mp4")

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


def carries_label(config: str) -> bool:
    """Whether an image's `{{json .Config}}` holds LABEL; anything unexpected counts as no."""
    try:
        parsed: object = json.loads(config)
    except ValueError:
        return False
    if not isinstance(parsed, dict):
        return False
    labels = cast("dict[str, object]", parsed).get("Labels")
    if not isinstance(labels, dict):
        return False
    return cast("dict[str, object]", labels).get(LABEL_KEY) == LABEL_VALUE


def ensure_image(ref: str) -> None:
    """Build the image if it is missing; its build output goes to stderr, never stdout."""
    docker = _docker()
    if _own_image(docker, ref) is not None:
        return
    _require_daemon(docker)
    print(
        f"convert-to-markdown: building the image {ref} (once; {BUILD_COST})",
        file=sys.stderr,
        flush=True,
    )
    _build(docker, ref)


def rebuild_image(ref: str) -> None:
    """Build the image from scratch, then remove the one it replaced if no tag holds it any more.

    An image at the tag without LABEL is refused before the build, so the replaced image, which
    may be removed, always carries LABEL.

    `docker build -t` over the tag leaves the old image behind untagged; removing it by ID while
    another tag holds it (the other context's build of this version, sharing it through the build
    cache) would delete that image too. A refused removal only warns.
    """
    docker = _docker()
    _require_daemon(docker)
    old = _own_image(docker, ref)
    _build(docker, ref, "--pull", "--no-cache")
    # An unchanged ID still holds the tag, so "no tags left" also means the ID changed.
    if old is None or _inspect(docker, "{{len .RepoTags}}", old) != "0":
        return
    if not _remove(docker, old):
        print(
            f"convert-to-markdown: warning: could not remove the replaced image {old}; remove it"
            f" later with: docker image rm {old}",
            file=sys.stderr,
        )


def remove_images(repository: str, keep: str | None) -> list[str]:
    """Remove `repository`'s images that carry LABEL, all but `keep`; return the refs Docker
    refused (an image a running container uses). Never forced, never a prune."""
    docker = _docker()
    listed = subprocess.run(
        [docker, "image", "ls", repository, "--filter", f"label={LABEL}", "--format", LS_FORMAT],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode:
        raise DockerUnavailableError(
            f"cannot list the images: {listed.stderr.strip()}; start Docker, then re-run"
        )
    return [ref for ref in listed.stdout.split() if ref != keep and not _remove(docker, ref)]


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


def _require_daemon(docker: str) -> None:
    if not _quiet(docker, "version"):
        raise DockerUnavailableError("cannot reach the Docker daemon; start Docker, then re-run")


def _build(docker: str, ref: str, *flags: str) -> None:
    build = [docker, "build", *flags, "--label", LABEL, "-t", ref, SOURCE]
    if subprocess.run(build, stdin=subprocess.DEVNULL, stdout=STDERR, check=False).returncode:
        raise ImageFailedError(
            f"building the image {ref} failed (its output is above); check the network, then re-run"
        )


def _own_image(docker: str, ref: str) -> str | None:
    """The ID of the image at `ref`, or None when there is none. An image without LABEL is not
    this tool's to use or replace: ImageFailedError, with how to clear the tag."""
    found = _inspect(docker, OWNERSHIP, ref)
    if found is None:
        return None
    image_id, _, config = found.partition(" ")
    if not carries_label(config):
        raise ImageFailedError(
            f"the image {ref} was not built by this tool (it lacks the label {LABEL}); to keep it,"
            f" first run: docker tag {ref} <name>; then clear the tag with: docker image rm {ref},"
            " and re-run"
        )
    return image_id


def _inspect(docker: str, fmt: str, target: str) -> str | None:
    """One field of an image, or None when there is no such image."""
    result = subprocess.run(
        [docker, "image", "inspect", "--format", fmt, target],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _remove(docker: str, target: str) -> bool:
    """`docker image rm`, never forced, its output on stderr where Docker's reason for a refusal
    stays visible; True when it removed the image."""
    result = subprocess.run(
        [docker, "image", "rm", target], stdin=subprocess.DEVNULL, stdout=STDERR, check=False
    )
    return result.returncode == 0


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
