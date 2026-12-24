"""A fake `curl` for the tests (SPEC.md, Testing Strategy), run through the shim the `fake_curl`
fixture puts first on PATH.

Its state lives in $FAKE_CURL_STATE: `latest` (the newest release's tag), `releases/<tag>.tar.gz`
(each release's source tarball), both written by `FakeCurl.publish`, and `argv.jsonl` (each call's
arguments, one JSON list per line). It answers the calls README's install commands and install.sh
make, each matched exactly, so a dropped flag fails:

- `curl -fsSL RAW/main/install.sh`, with or without `-o FILE`, serves the project's install.sh.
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
SCRIPT_URL = "https://raw.githubusercontent.com/f0t0n/markitdown-converter/main/install.sh"
INSTALL_SH = Path(__file__).resolve().parent.parent / "install.sh"
HTTPS_ONLY = ["-fsSL", "--proto", "=https"]
EFFECTIVE_URL = [*HTTPS_ONLY, "-o", "/dev/null", "-w", "%{url_effective}"]
ARCHIVE = f"{URL}/archive/refs/tags/"


def latest(state: Path) -> int:
    if os.environ.get("FAKE_CURL_LATEST") == "fail":
        print("curl: (6) Could not resolve host: github.com", file=sys.stderr)
        return 6
    newest = state / "latest"
    tag = newest.read_text(encoding="utf-8").strip() if newest.is_file() else None
    sys.stdout.write(f"{URL}/releases/tag/{tag}" if tag else f"{URL}/releases")
    return 0


def download(state: Path, name: str) -> int:
    tarball = state / "releases" / name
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
    state = Path(os.environ["FAKE_CURL_STATE"])
    with (state / "argv.jsonl").open("a", encoding="utf-8") as calls:
        calls.write(json.dumps(argv) + "\n")
    match argv:
        case ["-fsSL", url, *rest] if url == SCRIPT_URL and rest[:1] in ([], ["-o"]):
            Path(rest[1] if rest else "/dev/stdout").write_bytes(INSTALL_SH.read_bytes())
            return 0
        case [*flags, url] if flags == EFFECTIVE_URL and url == f"{URL}/releases/latest":
            return latest(state)
        case [*flags, url] if flags == HTTPS_ONLY and url.startswith(ARCHIVE):
            return download(state, url.removeprefix(ARCHIVE))
        case _:
            print(f"fake curl: unexpected call: {argv}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
