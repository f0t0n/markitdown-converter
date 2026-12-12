"""Where the Markdown goes: the output path rules (SPEC.md, Output path)."""

from pathlib import Path


def default_output(source: Path) -> Path:
    """`a.pdf` -> `a.md` beside it; a name with no suffix gains `.md`."""
    return source.with_suffix(".md")
