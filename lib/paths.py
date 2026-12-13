"""Where the Markdown goes: the output path rules (SPEC.md, Output path).

Messages here say what is wrong and what to do; the CLI adds the
`convert-to-markdown: error:` prefix and maps each error to its exit code.
"""

import os
import unicodedata
from pathlib import Path

STDOUT = "-"


class UsageError(Exception):
    """Bad arguments or paths: exit 2."""


class OutputExistsError(Exception):
    """The output file exists and `-f` was not given: exit 3."""


def default_output(source: Path) -> Path:
    """`a.pdf` -> `a.md` beside it; a name with no suffix gains `.md`."""
    return source.with_suffix(".md")


def resolve_output(source: Path, output: str | None, force: bool) -> Path | None:
    """Apply the output path rules 1-9 in order; None means stdout (`-o -`).

    Reads the file system but writes nothing: the tool never creates directories.
    """
    _check_input(source)
    if output == STDOUT:
        return None
    target = default_output(source) if output is None else _target(source, output)
    _check_target(source, target, force)
    return target


def _check_input(source: Path) -> None:
    """Rule 1."""
    if _has_control(str(source)):
        raise UsageError(f"{source}: input path holds a control character; rename it")
    if not source.exists():
        raise UsageError(f"{source}: input not found")
    if not source.is_file():
        raise UsageError(f"{source}: input is not a regular file")


def _target(source: Path, output: str) -> Path:
    """Rules 4-7: where `-o` puts the output. Checked on the raw string: Path drops a final /."""
    if not output:
        # Path("") is ".": an empty $OUTDIR must not quietly mean the current directory.
        raise UsageError("-o needs a path: a file, a directory ending in /, or - for stdout")
    path = Path(output)
    name = default_output(source).name
    if output.endswith("/"):
        if not path.is_dir():
            raise UsageError(f"{output}: no such directory; the tool never creates directories")
        return path / name
    if path.is_dir():
        return path / name
    if path.suffix:
        if not path.parent.is_dir():
            raise UsageError(
                f"{output}: no such directory {path.parent}; the tool never creates directories"
            )
        return path
    if not _entry_exists(path):
        raise UsageError(
            f"{output}: ambiguous: end it with / for a directory, or give the file an extension"
        )
    return path


def _check_target(source: Path, target: Path, force: bool) -> None:
    """Rules 8 and 9."""
    # Rule 8: the success line prints this path raw on stdout, so a terminal escape can't be in it.
    printed = os.path.abspath(target)
    if _has_control(printed):
        raise UsageError(
            f"{printed}: output path holds a control character, which stdout would print; pick"
            " another with -o"
        )
    if not _entry_exists(target):
        return
    if target.exists() and target.samefile(source):
        raise UsageError(f"{target}: output is the same file as the input; pick another with -o")
    if not target.is_file():
        raise UsageError(f"{target}: output exists and is not a regular file; pick another with -o")
    if not force:
        raise OutputExistsError(f"{target}: output exists; re-run with -f to replace it")


def _entry_exists(path: Path) -> bool:
    """True for anything at `path`, a dangling symlink included."""
    return path.is_symlink() or path.exists()


def _has_control(text: str) -> bool:
    """True when `text` holds a control character (newline and tab included)."""
    return any(unicodedata.category(char) == "Cc" for char in text)
