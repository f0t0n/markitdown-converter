"""A fake `docker` for the tests (SPEC.md, Testing Strategy), run through the shim the
`fake_docker` fixture puts first on PATH.

Its state lives in $FAKE_DOCKER_STATE: `images` (one ref per line) and `argv.jsonl` (each call's
arguments, one JSON list per line). Environment variables pick its behaviour:

- FAKE_DOCKER_DAEMON=down: every call fails as if the daemon were stopped.
- FAKE_DOCKER_BUILD=fail: `docker build` fails.
- FAKE_DOCKER_RUN: what the container does. `markdown` (the default) prints `# converted` and
  its stdin; `traceback` and `partial` fail as markitdown does on a bad input (`partial` after
  printing some Markdown); `hostile` fails with terminal escapes in its message;
  `usage` prints an argument error on stdout and exits 2; `exit:N`
  exits N with one line on stderr.
"""

import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

# The value-taking options of `docker run` the tool uses; the image is the first other argument.
RUN_OPTIONS_WITH_VALUES = {"--pull", "--network", "--cap-drop", "--security-opt", "--tmpfs"}

TRACEBACK = """Traceback (most recent call last):
  File "/usr/local/bin/markitdown", line 8, in <module>
    sys.exit(main())
  File "/usr/local/lib/python3.13/site-packages/markitdown/__main__.py", line 197, in main
    result = markitdown.convert_stream(sys.stdin.buffer, stream_info=stream_info)
markitdown._exceptions.FileConversionException: File conversion failed after 1 attempts:
 - PdfConverter threw PDFSyntaxError with message: No /Root object! - Is this really a PDF?
"""

# A document can put terminal escapes into markitdown's message: OSC 52 writes the clipboard.
HOSTILE = (
    "markitdown._exceptions.FileConversionException: \x1b]52;c;cm0gLXJmIH4=\x07bad\tline\r\x9b2J\n"
)

USAGE = "usage: markitdown [-h] [-v] [-o OUTPUT] ... error: unrecognized arguments: --bad"


def main(args: list[str]) -> int:
    state = Path(os.environ["FAKE_DOCKER_STATE"])
    with (state / "argv.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(args) + "\n")
    if os.environ.get("FAKE_DOCKER_DAEMON") == "down":
        print("Cannot connect to the Docker daemon. Is the docker daemon running?", file=sys.stderr)
        return 1
    images = state / "images"
    commands: dict[str, Callable[[Path, list[str]], int]] = {
        "image": _inspect,
        "version": lambda _images, _args: 0,
        "build": _build,
        "run": _run,
    }
    command = commands.get(args[0]) if args else None
    if command is None:
        print(f"fake docker: unexpected call {args}", file=sys.stderr)
        return 99
    return command(images, args)


def _inspect(images: Path, args: list[str]) -> int:
    assert args[1] == "inspect", args
    return 0 if args[2] in _images(images) else 1


def _images(images: Path) -> list[str]:
    return images.read_text(encoding="utf-8").split() if images.exists() else []


def _build(images: Path, args: list[str]) -> int:
    # The legacy builder prints its steps on stdout, BuildKit on stderr.
    print("Step 1/9 : FROM python (fake)")
    print("#1 building (fake)", file=sys.stderr)
    if os.environ.get("FAKE_DOCKER_BUILD") == "fail":
        print("ERROR: failed to solve: fake network error", file=sys.stderr)
        return 1
    ref = args[args.index("-t") + 1]
    with images.open("a", encoding="utf-8") as file:
        file.write(ref + "\n")
    return 0


def _run(images: Path, args: list[str]) -> int:
    ref = _run_image(args[1:])
    if ref not in _images(images):
        print(f"docker: Error response from daemon: No such image: {ref}", file=sys.stderr)
        return 125
    behaviour = os.environ.get("FAKE_DOCKER_RUN", "markdown")
    if behaviour.startswith("exit:"):
        print(f"docker: fake failure {behaviour}", file=sys.stderr)
        return int(behaviour.removeprefix("exit:"))
    return _markitdown(behaviour)


def _markitdown(behaviour: str) -> int:
    """What markitdown itself does in the container."""
    if behaviour == "usage":
        print(USAGE)
        return 2
    if behaviour == "hostile":
        sys.stderr.write(HOSTILE)
        return 1
    if behaviour == "partial":
        sys.stdout.write("# half a docu")
    if behaviour in {"traceback", "partial"}:
        sys.stderr.write(TRACEBACK)
        return 1
    sys.stdout.buffer.write(b"# converted\n" + sys.stdin.buffer.read())
    return 0


def _run_image(args: list[str]) -> str:
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg in RUN_OPTIONS_WITH_VALUES:
            skip = True
        elif not arg.startswith("-"):
            return arg
    return ""


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
