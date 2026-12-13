"""Remove this clone's images: the private entry for the Makefile only (SPEC.md, The image).

`prune` keeps the current image (`make build`, `make rebuild`); `remove` keeps none
(`make clean`). Both act on `repository(root)`, so a clone only ever touches dev images. Not
part of the command: agents can't delete images through convert-to-markdown.
Usage: lib/run-python lib/images.py prune|remove
"""

import sys

import cli
import docker
from cli import ExitCode

USAGE = "usage: images.py prune|remove"


def main(argv: list[str]) -> int:
    if argv not in (["prune"], ["remove"]):
        print(f"images.py: error: {USAGE}", file=sys.stderr)
        return ExitCode.USAGE
    keep = docker.image(cli.ROOT) if argv == ["prune"] else None
    try:
        refused = docker.remove_images(docker.repository(cli.ROOT), keep)
    except docker.DockerUnavailableError as error:
        return cli.fail(error)
    for ref in refused:
        print(
            f"convert-to-markdown: warning: kept {ref}: Docker refused to remove it (its reason"
            " is above); re-run once nothing uses it",
            file=sys.stderr,
        )
    # make clean promises no image left; a prune after a build has done its job either way.
    return 1 if refused and keep is None else ExitCode.OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
