"""A fake `gh` for the tests (SPEC.md, Testing Strategy), run through the shim the `fake_gh`
fixture puts first on PATH.

Its state lives in $FAKE_GH_STATE: `latest` (the newest release's tag), `releases/<tag>.tar.gz`
(each release's source tarball) and `argv.jsonl` (each call's arguments, one JSON list per line).
It answers the two calls README's one-liner makes:

- `gh release view -R REPO --json tagName -q .tagName` prints the newest tag.
- `gh release download TAG -R REPO --archive=tar.gz -O -` writes TAG's tarball to stdout.

FAKE_GH_DOWNLOAD=fail makes `release download` fail with nothing on stdout, as gh does on a
network or auth error.
"""

import json
import os
import sys
from pathlib import Path

VIEW = ["--json", "tagName", "-q", ".tagName"]
DOWNLOAD = ["--archive=tar.gz", "-O", "-"]


def download(state: Path, tag: str) -> int:
    if os.environ.get("FAKE_GH_DOWNLOAD") == "fail":
        print("error connecting to api.github.com", file=sys.stderr)
        return 1
    tarball = state / "releases" / f"{tag}.tar.gz"
    if not tarball.is_file():
        print("release not found", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(tarball.read_bytes())
    return 0


def main(argv: list[str]) -> int:
    state = Path(os.environ["FAKE_GH_STATE"])
    with (state / "argv.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(argv) + "\n")
    match argv:
        case ["release", "view", "-R", _, *rest] if rest == VIEW:
            sys.stdout.write((state / "latest").read_text(encoding="utf-8"))
            return 0
        case ["release", "download", tag, "-R", _, *rest] if rest == DOWNLOAD:
            return download(state, tag)
        case _:
            print(f"fake gh: unexpected call: {argv}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
