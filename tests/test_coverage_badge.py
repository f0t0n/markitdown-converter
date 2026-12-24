"""tests/coverage_badge.py: README's coverage badge, drawn from coverage.xml."""

import xml.etree.ElementTree as ET

import pytest

import coverage_badge


@pytest.mark.parametrize(
    ("line_rate", "percent"),
    [("1", "100%"), ("0.994", "99%"), ("0.9999", "99%"), ("0.29", "29%"), ("0", "0%")],
)
def test_the_badge_shows_the_line_coverage_rounded_down(line_rate: str, percent: str) -> None:
    svg = ET.fromstring(coverage_badge.badge(f'<coverage line-rate="{line_rate}"/>'))

    texts = [text.text for text in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert texts == ["coverage", percent]
    assert svg.get("aria-label") == f"coverage: {percent}"
