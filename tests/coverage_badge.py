"""Draws README's coverage badge, assets/coverage.svg, from the coverage.xml `make check` leaves.

Run it before a release (AGENTS.md, Ship): python3 tests/coverage_badge.py
The badge is a file in the repository, so it needs no outside service and CI needs no write access.
"""

import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SVG = """\
<svg xmlns="http://www.w3.org/2000/svg" width="104" height="20" role="img" \
aria-label="coverage: {percent}">
  <title>coverage: {percent}</title>
  <clipPath id="r"><rect width="104" height="20" rx="3"/></clipPath>
  <g clip-path="url(#r)">
    <rect width="63" height="20" fill="#444d56"/>
    <rect x="63" width="41" height="20" fill="#1f7a3f"/>
  </g>
  <g fill="#fff" font-family="Verdana, 'DejaVu Sans', sans-serif" font-size="11" \
text-anchor="middle">
    <text x="31.5" y="14">coverage</text>
    <text x="83.5" y="14">{percent}</text>
  </g>
</svg>
"""


def badge(coverage_xml: str) -> str:
    """The badge for a coverage.xml: its line coverage, rounded down so it never flatters."""
    line_rate = ET.fromstring(coverage_xml).attrib["line-rate"]
    return SVG.format(percent=f"{int(Decimal(line_rate) * 100)}%")


if __name__ == "__main__":
    svg = badge((ROOT / "coverage.xml").read_text(encoding="utf-8"))
    (ROOT / "assets" / "coverage.svg").write_text(svg, encoding="utf-8")
