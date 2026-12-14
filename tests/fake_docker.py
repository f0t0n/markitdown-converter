"""A fake `docker` for the tests (SPEC.md, Testing Strategy), run through the shim the
`fake_docker` fixture puts first on PATH.

Its state lives in $FAKE_DOCKER_STATE: `images.json` (each image's ID, its tags and whether it
carries the tool's label) and `argv.jsonl` (each call's arguments, one JSON list per line). Like
Docker, a tag names one image: building a tag takes it off the image that had it, which stays
behind untagged. Environment variables pick its behaviour:

- FAKE_DOCKER_DAEMON=down: every call fails as if the daemon were stopped.
- FAKE_DOCKER_BUILD=fail: `docker build` fails. FAKE_DOCKER_BUILD=interrupt:PID: it sends
  SIGINT to the process PID (a Ctrl-C that reaches the caller), then fails with 130.
- FAKE_DOCKER_BUILD_EXTRA: a tag `docker build` also puts on the image it builds, as if another
  build ran at the same time (taking that tag off the image that had it).
- FAKE_DOCKER_INSPECT=missing: `docker image inspect` without `--format`, or with OWNERSHIP
  (the check every conversion and `--prepare` makes), finds no image, so the tool builds on every
  run.
- FAKE_DOCKER_BUILD_ID: the ID `docker build` gives its image (the build cache reusing one);
  without it, every build makes a new ID.
- FAKE_DOCKER_IN_USE: tags or IDs, comma-separated, of images a running container uses: Docker
  refuses to remove such an image (it still takes off a tag the image has others besides).
  Removing by ID is refused when the image's tags span more than one repository.
- FAKE_DOCKER_RUN: what the container does. `markdown` (the default) prints `# converted` and
  its stdin, but fails like markitdown on a type it can't convert (`-x` in UNSUPPORTED);
  `traceback` and `partial` fail as markitdown does on a bad input (`partial` after
  printing some Markdown); `hostile` fails with terminal escapes in its message;
  `usage` prints an argument error on stdout and exits 2; `exit:N`
  exits N with one line on stderr.
"""

import json
import os
import signal
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

# The value-taking options of `docker run` the tool uses; the image is the first other argument.
RUN_OPTIONS_WITH_VALUES = {"--pull", "--network", "--cap-drop", "--security-opt", "--tmpfs"}
LABEL = "io.github.f0t0n.markitdown-converter=1"
LS_FORMAT = "{{.Repository}}:{{.Tag}}"
OWNERSHIP = "{{.Id}} {{json .Config}}"
INSPECT_FORMATS = {"{{.Id}}", "{{len .RepoTags}}", OWNERSHIP}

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

# The types markitdown can't convert in the image: random bytes, and audio (no flac).
UNSUPPORTED = {".bin", ".wav"}
NOT_SUPPORTED = (
    "markitdown._exceptions.UnsupportedFormatException: Could not convert stream to Markdown."
    " No converter attempted a conversion, suggesting that the filetype is simply not supported.\n"
)

USAGE = "usage: markitdown [-h] [-v] [-o OUTPUT] ... error: unrecognized arguments: --bad"


class Image(TypedDict):
    id: str
    tags: list[str]
    labeled: bool


def load_images(state: Path) -> list[Image]:
    path = state / "images.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save_images(state: Path, images: list[Image]) -> None:
    (state / "images.json").write_text(json.dumps(images), encoding="utf-8")


def find(images: list[Image], target: str) -> Image | None:
    """The image a tag or an ID names."""
    return next((i for i in images if target == i["id"] or target in i["tags"]), None)


def main(args: list[str]) -> int:
    state = Path(os.environ["FAKE_DOCKER_STATE"])
    with (state / "argv.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(args) + "\n")
    if os.environ.get("FAKE_DOCKER_DAEMON") == "down":
        print("Cannot connect to the Docker daemon. Is the docker daemon running?", file=sys.stderr)
        return 1
    commands: dict[str, Callable[[Path, list[str]], int]] = {
        "image": _image,
        "version": lambda _state, _args: 0,
        "build": _build,
        "run": _run,
    }
    command = commands.get(args[0]) if args else None
    if command is None:
        return _unexpected(args)
    return command(state, args)


def _unexpected(args: list[str]) -> int:
    print(f"fake docker: unexpected call {args}", file=sys.stderr)
    return 99


def _image(state: Path, args: list[str]) -> int:
    subcommands: dict[str, Callable[[Path, list[str]], int]] = {
        "inspect": _inspect,
        "ls": _ls,
        "rm": _rm,
    }
    subcommand = subcommands.get(args[1]) if len(args) > 1 else None
    if subcommand is None:
        return _unexpected(args)
    return subcommand(state, args[2:])


def _inspect(state: Path, args: list[str]) -> int:
    """`inspect TARGET` or `inspect --format F TARGET`, F one of INSPECT_FORMATS."""
    match args:
        case [target]:
            fmt = None
        case ["--format", fmt, target] if fmt in INSPECT_FORMATS:
            pass
        case _:
            return _unexpected(["image", "inspect", *args])
    image = find(load_images(state), target)
    hidden = fmt in {None, OWNERSHIP} and os.environ.get("FAKE_DOCKER_INSPECT") == "missing"
    if image is None or hidden:
        print(f"Error: No such image: {target}", file=sys.stderr)
        return 1
    if fmt == "{{.Id}}":
        print(image["id"])
    elif fmt == "{{len .RepoTags}}":
        print(len(image["tags"]))
    elif fmt == OWNERSHIP:
        # Like Docker (29.10.1): an image built without labels has no "Labels" in its config.
        key, value = LABEL.split("=", 1)
        config = {"Labels": {key: value}} if image["labeled"] else {}
        print(image["id"], json.dumps(config, separators=(",", ":")))
    return 0


def _ls(state: Path, args: list[str]) -> int:
    """`ls REPOSITORY --filter label=LABEL --format LS_FORMAT`: an exact repository match."""
    if args[1:] != ["--filter", f"label={LABEL}", "--format", LS_FORMAT]:
        return _unexpected(["image", "ls", *args])
    for image in load_images(state):
        for tag in image["tags"]:
            if image["labeled"] and tag.rsplit(":", 1)[0] == args[0]:
                print(tag)
    return 0


def _rm(state: Path, args: list[str]) -> int:
    """`rm TARGET`, never forced: a tag (or an ID's every tag) comes off its image, and an image
    left with no tag goes."""
    if len(args) != 1 or args[0].startswith("-"):
        return _unexpected(["image", "rm", *args])
    target = args[0]
    images = load_images(state)
    image = find(images, target)
    refusal = _refusal(image, target)
    if image is None or refusal:
        print(f"Error response from daemon: {refusal}", file=sys.stderr)
        return 1
    untag = image["tags"] if target == image["id"] else [target]
    for tag in list(untag):
        image["tags"].remove(tag)
        print(f"Untagged: {tag}")
    if not image["tags"]:
        images.remove(image)
        print(f"Deleted: {image['id']}")
    save_images(state, images)
    return 0


def _refusal(image: Image | None, target: str) -> str:
    """Why Docker refuses `rm TARGET` without -f: no such image, an ID whose tags span more than
    one repository, or the last tag of an image in use. Empty when it doesn't: like Docker, an ID
    whose tags are all in one repository loses them all and goes."""
    if image is None:
        return f"No such image: {target}"
    repositories = {tag.rsplit(":", 1)[0] for tag in image["tags"]}
    if target == image["id"] and len(repositories) > 1:
        return f"conflict: unable to delete {target} (must be forced)"
    in_use = set(filter(None, os.environ.get("FAKE_DOCKER_IN_USE", "").split(",")))
    if len(image["tags"]) <= 1 and in_use & {image["id"], *image["tags"]}:
        return (
            f'conflict: unable to remove repository reference "{target}" (must force)'
            " - container 0123abcd is using its referenced image"
        )
    return ""


def _build(state: Path, args: list[str]) -> int:
    # The legacy builder prints its steps on stdout, BuildKit on stderr.
    print("Step 1/9 : FROM python (fake)")
    print("#1 building (fake)", file=sys.stderr)
    behaviour = os.environ.get("FAKE_DOCKER_BUILD", "")
    if behaviour.startswith("interrupt:"):
        os.kill(int(behaviour.removeprefix("interrupt:")), signal.SIGINT)
        return 130
    if behaviour == "fail":
        print("ERROR: failed to solve: fake network error", file=sys.stderr)
        return 1
    refs = [args[args.index("-t") + 1], *filter(None, [os.environ.get("FAKE_DOCKER_BUILD_EXTRA")])]
    images = load_images(state)
    for image in images:
        image["tags"] = [tag for tag in image["tags"] if tag not in refs]
    count = len((state / "argv.jsonl").read_text(encoding="utf-8").splitlines())
    image_id = os.environ.get("FAKE_DOCKER_BUILD_ID", f"sha256:build{count}")
    built = find(images, image_id)
    if built is None:
        labeled = "--label" in args and args[args.index("--label") + 1] == LABEL
        built = Image(id=image_id, tags=[], labeled=labeled)
        images.append(built)
    built["tags"].extend(refs)
    save_images(state, images)
    return 0


def _run(state: Path, args: list[str]) -> int:
    ref = _run_image(args[1:])
    if find(load_images(state), ref) is None:
        print(f"docker: Error response from daemon: No such image: {ref}", file=sys.stderr)
        return 125
    behaviour = os.environ.get("FAKE_DOCKER_RUN", "markdown")
    if behaviour.startswith("exit:"):
        print(f"docker: fake failure {behaviour}", file=sys.stderr)
        return int(behaviour.removeprefix("exit:"))
    if behaviour == "markdown" and "-x" in args and args[args.index("-x") + 1] in UNSUPPORTED:
        sys.stderr.write(NOT_SUPPORTED)
        return 1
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
