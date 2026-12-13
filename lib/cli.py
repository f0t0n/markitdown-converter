"""The command's contract: its arguments, exit codes and streams (SPEC.md, Command).

stdout holds exactly the result: the absolute path written, or the Markdown with `-o -`.
Everything else goes to stderr.
"""

import argparse
import os
import shutil
import sys
import tempfile
import unicodedata
from collections.abc import Callable
from enum import IntEnum
from pathlib import Path
from typing import NoReturn

import docker
from docker import ConversionFailedError, DockerUnavailableError, ImageFailedError
from paths import OutputExistsError, UsageError, default_output, resolve_output

PROG = "convert-to-markdown"
# The folder holding bin/ and lib/; INSTALLED there picks the image (docker.repository).
ROOT = Path(__file__).resolve().parent.parent
EXCEPTION_PREFIX = "markitdown._exceptions."


class ExitCode(IntEnum):
    """The exit codes callers rely on; --help prints this table."""

    OK = 0
    CONVERSION_FAILED = 1
    USAGE = 2
    OUTPUT_EXISTS = 3
    DOCKER_UNAVAILABLE = 4
    IMAGE_FAILED = 5
    INTERRUPTED = 130


class ConversionError(Exception):
    """A failed conversion, with markitdown's message: exit 1."""


# Each error's exit code, in this one place. OSError: a path the tool can't read or write.
# The first isinstance match wins, so a subclass goes before its base.
ERRORS: dict[type[Exception], ExitCode] = {
    ConversionError: ExitCode.CONVERSION_FAILED,
    UsageError: ExitCode.USAGE,
    OSError: ExitCode.USAGE,
    OutputExistsError: ExitCode.OUTPUT_EXISTS,
    DockerUnavailableError: ExitCode.DOCKER_UNAVAILABLE,
    ImageFailedError: ExitCode.IMAGE_FAILED,
}


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parse(argv)
    except SystemExit as exit_:
        # argparse has printed its usage error (2) or the help (0).
        return ExitCode.USAGE if exit_.code else ExitCode.OK
    # --rebuild replaces the build-if-missing; the image never changes without one of the flags.
    prepare = docker.rebuild_image if args.rebuild else docker.ensure_image
    try:
        if args.input is None:
            prepare(docker.image(ROOT))
        else:
            source = Path(args.input)
            _convert(source, args.output, bool(args.force), bool(args.keep_data_uris), prepare)
    except KeyboardInterrupt:
        return ExitCode.INTERRUPTED
    except tuple(ERRORS) as error:
        return fail(error)
    return ExitCode.OK


def fail(error: Exception) -> ExitCode:
    """Print the error, escaped, and return its exit code from ERRORS."""
    print(f"{PROG}: error: {_printable(_describe(error))}", file=sys.stderr)
    return next(code for kind, code in ERRORS.items() if isinstance(error, kind))


def _printable(text: str) -> str:
    """Control characters but newline and tab as escapes: a document or a file name can hold
    terminal sequences (OSC 52 writes the clipboard)."""
    return "".join(
        char if char in "\n\t" or unicodedata.category(char) != "Cc" else repr(char)[1:-1]
        for char in text
    )


def _describe(error: Exception) -> str:
    if isinstance(error, OSError) and error.filename is not None:
        return f"{error.filename}: {error.strerror}"
    return str(error)


class _Parser(argparse.ArgumentParser):
    """argparse, with its error messages (which echo the arguments) escaped."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(ExitCode.USAGE, f"{self.prog}: error: {_printable(message)}\n")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    """The arguments; a usage error exits 2 through argparse (SystemExit)."""
    parser = _parser()
    args = parser.parse_args(argv)
    if args.prepare and (args.input is not None or args.rebuild):
        parser.error("--prepare takes no INPUT and no --rebuild")
    if args.input is None and not (args.prepare or args.rebuild):
        parser.error("the following arguments are required: INPUT")
    return args


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog=PROG,
        description="Convert one document to Markdown with markitdown, in a sandboxed container.",
        allow_abbrev=False,
    )
    parser.add_argument("input", metavar="INPUT", nargs="?", help="the file to convert")
    parser.add_argument(
        "-o", "--output", metavar="PATH", help="a file, a directory, or - for stdout"
    )
    parser.add_argument("-f", "--force", action="store_true", help="replace an existing output")
    parser.add_argument(
        "--keep-data-uris",
        action="store_true",
        help="(markitdown option) keep embedded images inline as base64 data URIs",
    )
    parser.add_argument(
        "--prepare", action="store_true", help="build the image if it is missing, then exit"
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="rebuild the image from scratch (docker build --pull --no-cache), then convert INPUT"
        " if given",
    )
    return parser


def _convert(
    source: Path,
    output: str | None,
    force: bool,
    keep_data_uris: bool,
    prepare: Callable[[str], None],
) -> None:
    """Convert into a temp file beside the output, then move it into place or copy it to stdout.

    The temp file comes first, so an output folder the tool can't write fails before `prepare`
    builds the image.
    """
    target = resolve_output(source, output, force)
    ref = docker.image(ROOT)
    folder = tempfile.gettempdir() if target is None else target.parent
    name = default_output(source).name if target is None else target.name
    try:
        fd, temp = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=folder)
    except OSError as error:
        raise UsageError(f"{folder}: cannot write the output there: {error.strerror}") from error
    try:
        with os.fdopen(fd, "wb") as out:
            prepare(ref)
            try:
                docker.convert(ref, source, out, keep_data_uris)
            except ConversionFailedError as failed:
                captured = Path(temp).read_text(encoding="utf-8", errors="replace")
                message = failure_message(failed.stderr, captured, failed.returncode)
                raise ConversionError(f"conversion failed: {message}") from failed
        _deliver(Path(temp), source, output, force)
    finally:
        Path(temp).unlink(missing_ok=True)


def _deliver(temp: Path, source: Path, output: str | None, force: bool) -> None:
    # The rules again: the output may have appeared during a long build or conversion.
    target = resolve_output(source, output, force)
    if target is None:
        with temp.open("rb") as markdown:
            shutil.copyfileobj(markdown, sys.stdout.buffer)
        sys.stdout.flush()
        return
    umask = os.umask(0)
    os.umask(umask)
    temp.chmod(0o666 & ~umask)
    # On the path as given: a symlink there is replaced, never followed.
    os.replace(temp, target)
    print(os.path.abspath(target))


def failure_message(stderr: str, captured: str, returncode: int) -> str:
    """markitdown's message: the last `markitdown._exceptions.` line and those after it.

    Without one, the stderr text whole; with an empty stderr, what it printed on stdout.
    """
    text = (stderr if stderr.strip() else captured).strip()
    if not text:
        return f"markitdown exited with code {returncode} and no message"
    lines = text.splitlines()
    for index in reversed(range(len(lines))):
        if lines[index].startswith(EXCEPTION_PREFIX):
            return "\n".join(lines[index:])
    return text


if __name__ == "__main__":
    sys.exit(main())
