"""Output path rules (SPEC.md, Output path)."""

from pathlib import Path

import pytest

from paths import default_output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("docs/a.pdf", "docs/a.md"),
        ("docs/a.tar.gz", "docs/a.tar.md"),
        ("docs/README", "docs/README.md"),
    ],
)
def test_default_output_replaces_the_last_suffix_beside_the_input(
    source: str, expected: str
) -> None:
    assert default_output(Path(source)) == Path(expected)
