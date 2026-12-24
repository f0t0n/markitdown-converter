"""A fake `curl` for the tests (SPEC.md, Testing Strategy), run through the shim the `fake_curl`
fixture puts first on PATH.

It serves the releases `FakeGh.publish` made, from $FAKE_GH_STATE (`latest` and
`releases/<tag>.tar.gz`, see fake_gh.py), and logs each call's arguments to `argv.jsonl` in its
own $FAKE_CURL_STATE. It answers the two calls README's `curl` line and install.sh make, each
matched exactly, so a dropped flag fails:

- `curl -fsSL --proto =https -o /dev/null -w %{url_effective} URL/releases/latest` prints where
  GitHub's redirect ends: `URL/releases/tag/<latest>`, or `URL/releases` with no release published.
- `curl -fsSL --proto =https URL/archive/refs/tags/<tag>.tar.gz` writes the tag's tarball to
  stdout, or fails as `-f` does on a 404.

FAKE_CURL_LATEST=fail makes the first call fail as curl does with no network, printing no address.
FAKE_CURL_DOWNLOAD changes the tarball call: `fail` fails with nothing on stdout, `half` stops
halfway through the tarball and fails as curl does when a connection drops, and `hang` sends its
first bytes, then waits to be interrupted.
"""

import json
import os
import sys
import time
from pathlib import Path

URL = "https://github.com/f0t0n/markitdown-converter"
HTTPS_ONLY = ["-fsSL", "--proto", "=https"]
EFFECTIVE_URL = [*HTTPS_ONLY, "-o", "/dev/null", "-w", "%{url_effective}"]
ARCHIVE = f"{URL}/archive/refs/tags/"


def latest(releases: Path) -> int:
    if os.environ.get("FAKE_CURL_LATEST") == "fail":
        print("curl: (6) Could not resolve host: github.com", file=sys.stderr)
        return 6
    newest = releases / "latest"
    tag = newest.read_text(encoding="utf-8").strip() if newest.is_file() else None
    sys.stdout.write(f"{URL}/releases/tag/{tag}" if tag else f"{URL}/releases")
    return 0


def download(releases: Path, name: str) -> int:
    tarball = releases / "releases" / name
    mode = os.environ.get("FAKE_CURL_DOWNLOAD")
    if mode == "fail" or not tarball.is_file():
        print("curl: (22) The requested URL returned error: 404", file=sys.stderr)
        return 22
    content = tarball.read_bytes()
    if mode == "half":
        sys.stdout.buffer.write(content[: len(content) // 2])
        print("curl: (18) transfer closed with bytes remaining to read", file=sys.stderr)
        return 18
    if mode == "hang":
        sys.stdout.buffer.write(content[:10])
        sys.stdout.flush()
        time.sleep(30)
    sys.stdout.buffer.write(content)
    return 0


def main(argv: list[str]) -> int:
    log = Path(os.environ["FAKE_CURL_STATE"]) / "argv.jsonl"
    with log.open("a", encoding="utf-8") as calls:
        calls.write(json.dumps(argv) + "\n")
    releases = Path(os.environ["FAKE_GH_STATE"])
    match argv:
        case [*flags, url] if flags == EFFECTIVE_URL and url == f"{URL}/releases/latest":
            return latest(releases)
        case [*flags, url] if flags == HTTPS_ONLY and url.startswith(ARCHIVE):
            return download(releases, url.removeprefix(ARCHIVE))
        case _:
            print(f"fake curl: unexpected call: {argv}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
