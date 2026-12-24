"""A fake `gh` for the tests (SPEC.md, Testing Strategy), run through the shim the `fake_gh`
fixture puts first on PATH.

Its state lives in $FAKE_GH_STATE: `releases/<tag>.notes` (the notes of each Release `release
create` made) and `argv.jsonl` (each call's arguments, one JSON list per line). It answers the
three calls `make release` makes, in the repository it runs in:

- `gh auth status` succeeds, unless FAKE_GH_AUTH=out.
- `gh release view TAG` succeeds when TAG has a Release.
- `gh release create TAG --verify-tag --title TAG --notes-file -` saves stdin as TAG's notes.
  Like gh's --verify-tag, it refuses a tag that isn't on the remote `origin` yet (so a Release
  can't come before the push), and it refuses a TAG that already has a Release.

FAKE_GH_CREATE=fail makes `release create` fail creating nothing, as gh does on a network or auth
error.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

CREATE = ["--verify-tag", "--title"]


def released(state: Path, tag: str) -> bool:
    return (state / "releases" / f"{tag}.notes").is_file()


def create(state: Path, tag: str) -> int:
    if os.environ.get("FAKE_GH_CREATE") == "fail":
        print("error connecting to api.github.com", file=sys.stderr)
        return 1
    pushed = subprocess.run(
        ["git", "ls-remote", "--exit-code", "origin", f"refs/tags/{tag}"],
        capture_output=True,
        check=False,
    )
    if pushed.returncode != 0:
        print(f"tag {tag} doesn't exist in the repo, aborting due to --verify-tag", file=sys.stderr)
        return 1
    if released(state, tag):
        print("a release with the same tag name already exists", file=sys.stderr)
        return 1
    notes = state / "releases" / f"{tag}.notes"
    notes.parent.mkdir(exist_ok=True)
    notes.write_text(sys.stdin.read(), encoding="utf-8")
    return 0


def fail(message: str, code: int = 1) -> int:
    print(message, file=sys.stderr)
    return code


def main(argv: list[str]) -> int:
    state = Path(os.environ["FAKE_GH_STATE"])
    with (state / "argv.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(argv) + "\n")
    match argv:
        case ["auth", "status"]:
            logged_out = os.environ.get("FAKE_GH_AUTH") == "out"
            code = fail("You are not logged into any GitHub hosts.") if logged_out else 0
        case ["release", "view", tag]:
            code = 0 if released(state, tag) else fail("release not found")
        case ["release", "create", tag, *rest] if rest == [*CREATE, tag, "--notes-file", "-"]:
            code = create(state, tag)
        case _:
            code = fail(f"fake gh: unexpected call: {argv}", 2)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
