"""The command's contract: its arguments, exit codes and streams (SPEC.md, Command).

stdout holds exactly the result: the absolute path written, or the Markdown with `-o -`.
Everything else goes to stderr.
"""

import argparse
import os
import shutil
import sys
import tempfile
import textwrap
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
    """The exit codes callers rely on, each with its meaning and what the caller does; --help
    prints this table."""

    meaning: str
    action: str

    def __new__(cls, code: int, meaning: str, action: str = "") -> "ExitCode":
        member = int.__new__(cls, code)
        member._value_ = code
        member.meaning = meaning
        member.action = action
        return member

    OK = 0, "written (or printed with -o -), or the image is ready (--prepare, --rebuild)"
    CONVERSION_FAILED = (
        1,
        "conversion failed: markitdown exited non-zero (unsupported or corrupt input);"
        " nothing written",
        "check the input",
    )
    USAGE = 2, "usage: bad arguments or paths", "fix the call"
    OUTPUT_EXISTS = 3, "the output exists", "re-run with -f"
    DOCKER_UNAVAILABLE = (
        4,
        "Docker unavailable: no docker on PATH, or the daemon is unreachable",
        "start Docker",
    )
    IMAGE_FAILED = (
        5,
        "image build failed, the image is unusable, or its tag holds an image this tool didn't"
        " build",
        "check the network, then --rebuild; for an image this tool didn't build, the docker"
        " image rm its message gives",
    )
    INTERRUPTED = 130, "interrupted (Ctrl-C)"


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
    """argparse, with its error messages (which echo the arguments) escaped, and its usage and
    help as written here: argparse's own wrap to the terminal and colour it (Python 3.14)."""

    def format_usage(self) -> str:
        return _usage() + "\n"

    def format_help(self) -> str:
        return help_text()

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(ExitCode.USAGE, f"{self.prog}: error: {_printable(message)}\n")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    """The arguments; a usage error exits 2 through argparse (SystemExit)."""
    parser = _parser()
    args = parser.parse_args(argv)
    # A signpost, answered before anything else: the command never removes anything itself.
    if args.uninstall:
        parser.error(
            f"--uninstall removes nothing here; to remove the installed {PROG}, run:"
            f"\n  {UNINSTALLER}"
        )
    if args.prepare and (args.input is not None or args.rebuild):
        parser.error("--prepare takes no INPUT and no --rebuild")
    if args.input is None and not (args.prepare or args.rebuild):
        parser.error("the following arguments are required: INPUT")
    return args


def _parser() -> argparse.ArgumentParser:
    # The options' help lives in OPTIONS, which help_text() prints.
    parser = _Parser(prog=PROG, usage=USAGE, allow_abbrev=False)
    parser.add_argument("input", metavar="INPUT", nargs="?")
    parser.add_argument("-o", "--output", metavar="PATH")
    parser.add_argument("-f", "--force", action="store_true")
    parser.add_argument("--keep-data-uris", action="store_true")
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--uninstall", action="store_true")  # not in --help: see _parse
    return parser


# --help (SPEC.md, Help): plain text in fixed 80 columns, the same bytes on a terminal or in a
# pipe. The formats, exit codes and image come from the constants the code runs on.
WIDTH = 80
USAGE = """%(prog)s [-o PATH|-] [-f] [--keep-data-uris] [--rebuild] INPUT
       %(prog)s --prepare
       %(prog)s --rebuild
       %(prog)s -h | --help"""

OPTIONS = """Options:
  INPUT                one existing regular file (symlinks followed); not a
                       directory, - or a URL
  -o, --output PATH    a file, an existing directory, a path ending in /, or -
                       for stdout; default: beside INPUT (see the rules below)
  -f, --force          replace an existing output file
  --keep-data-uris     (markitdown option) keep images embedded in the document
                       (DOCX, PPTX, ...) inline as base64 data URIs; by default
                       markitdown cuts them short, which keeps the output small
  --prepare            build the image if it is missing, then exit; not with
                       INPUT or --rebuild
  --rebuild            rebuild the image from scratch (docker build --pull
                       --no-cache), then convert INPUT if given: after a version
                       bump or a broken image; slow, needs the network, and may
                       pick up newer dependency versions
  -h, --help           show this help and exit"""

RULES = """Output path rules, checked in this order before Docker runs:
  1. INPUT, as given, must hold no control character, then exist and be a
     regular file, else exit 2.
  2. No -o: the output is INPUT with its last suffix replaced by .md, in
     INPUT's folder (a.pdf -> a.md, a.tar.gz -> a.tar.md, README -> README.md).
  3. -o -: the Markdown goes to stdout; rules 8 and 9 don't apply.
  4. -o ending in /: it must be an existing directory, else exit 2; the output
     is DIR/<stem>.md.
  5. -o naming an existing directory: the output is DIR/<stem>.md.
  6. -o with a suffix: the output file exactly as given, whatever the
     extension; its parent must be an existing directory, else exit 2. The
     tool never creates directories.
  7. -o with no suffix that doesn't exist: exit 2 (ambiguous: end it with / for
     a directory, or give the file an extension).
  8. The output's absolute path holds a control character (stdout prints it),
     or the output is INPUT itself: exit 2, even with -f.
  9. The output exists: a regular file is exit 3 unless -f is given; anything
     else (a directory, a socket) is exit 2."""

EXAMPLES = """Examples:
  convert-to-markdown report.pdf                  # writes report.md beside it
  convert-to-markdown -o notes/ report.pdf        # writes notes/report.md
  convert-to-markdown -o out.md report.docx       # writes out.md
  convert-to-markdown -o - report.pdf | less      # the Markdown on stdout
  convert-to-markdown -f report.pdf               # replaces report.md
  convert-to-markdown --keep-data-uris deck.pptx  # keeps images inline
  convert-to-markdown --prepare                   # agents: before a batch"""

STREAMS = """Output streams (the same whether a person or an agent runs it):
  stdout  on success, exactly one line: the absolute path written; with -o -,
          the Markdown only. Nothing on failure, or for --prepare or --rebuild
          alone.
  stderr  everything else: error lines, docker build output, and one notice
          line before an automatic build. No prompts, no colour, no TTY
          detection.
  A failed conversion relays only markitdown's exception message:
    convert-to-markdown: error: conversion failed: <message>
  Nothing partial is ever written, and a failure never touches an existing
  output."""


# As a person types it. Where lib/install.py puts it; test_install.py keeps the two the same.
UNINSTALLER = "~/.local/share/convert-to-markdown/uninstall"
UNINSTALL = f"""Uninstall:
  {UNINSTALLER}
  With Docker running, it removes the installed command, its folder and its
  Docker images, without asking. Your documents stay. From a clone: make
  uninstall."""


def help_text() -> str:
    """The full --help, its sections in the order SPEC.md, Help lists them."""
    description = _fill(
        f"Convert one document to Markdown with markitdown {docker.MARKITDOWN_VERSION}, run in a"
        " sandboxed Docker container with no network. Only Docker and Python 3.11+ are needed"
        " on this machine.",
        "",
    )
    sections = [
        _usage(),
        description,
        _formats(),
        OPTIONS,
        RULES,
        EXAMPLES,
        STREAMS,
        _exit_codes(),
        _image(),
        UNINSTALL,
    ]
    return "\n\n".join(sections) + "\n"


def _usage() -> str:
    return "usage: " + USAGE % {"prog": PROG}


def _fill(text: str, indent: str, first: str | None = None) -> str:
    """`text` wrapped to WIDTH, never inside a word or at a hyphen."""
    return textwrap.fill(
        text,
        WIDTH,
        initial_indent=indent if first is None else first,
        subsequent_indent=indent,
        break_long_words=False,
        break_on_hyphens=False,
    )


def _formats() -> str:
    rows = [
        f"  {family:<22}{' '.join(extensions)}" + (f"  ({note})" if note else "")
        for family, extensions, note in docker.FORMATS
    ]
    suffix = _fill(
        "The suffix decides the converter: a misnamed file converts as the wrong type and still"
        " exits 0.",
        "",
    )
    return "\n".join(
        ["Formats (advice, not a closed list: the exit code is the real answer):", *rows, suffix]
    )


def _exit_codes() -> str:
    rows = [
        _fill(
            code.meaning + (f" -> {code.action}" if code.action else ""),
            " " * 7,
            f"  {int(code):<5}",
        )
        for code in ExitCode
    ]
    return "\n".join(["Exit codes:", *rows])


def _image() -> str:
    regular = f"{docker.REPOSITORY}:{docker.MARKITDOWN_VERSION}"
    dev = f"{docker.DEV_REPOSITORY}:{docker.MARKITDOWN_VERSION}"
    about = _fill(
        f"{regular} when run from an installation, {dev} when run from a clone. Built on first"
        f" use (or with --prepare) from {docker.SOURCE}: it {docker.BUILD_COST}, and needs"
        " GitHub and PyPI; later runs reuse it. Each conversion runs it as:",
        "  ",
    )
    run = _fill(f"docker run {' '.join(docker.SANDBOX)} IMAGE [-x .ext]", "    ")
    audio = _fill(f"Audio ({' '.join(docker.AUDIO)}) is not supported: the image lacks flac.", "  ")
    return "\n".join(["Image:", about, run, audio])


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
