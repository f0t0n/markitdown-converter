"""The installer and uninstaller (SPEC.md, Install, update, uninstall), run by the shipped
`install` and `uninstall` scripts.

`install vX.Y.Z` runs only from the staging folder DEST.new that make install or the README line
unpacked a release into. It marks the release INSTALLED, builds its image, swaps it in for DEST,
links it on ~/.local/bin and removes older regular images. `uninstall` runs only from DEST itself:
it removes our link, every regular image, then DEST, DEST.new and DEST.old. Every removal
lstat-checks its fixed path and never follows a link. Exit codes: 0 done; 1 a step failed
(install: before the swap the old installation is intact; after it, the new one is in place and a
re-run through make install or the README line finishes the job; uninstall: images remain, DEST is
kept and a re-run finishes); 2 refused (nothing changed but, for install, the removal of DEST.new);
130 interrupted.
Usage: lib/run-python lib/install.py install vX.Y.Z | uninstall
"""

import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import docker

PREFIX = "convert-to-markdown"
# The release's root: the folder holding bin/ and lib/: DEST.new to install, DEST to uninstall.
ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
RUN_IT_RIGHT = "run it through make install or the README line"

OK = 0
FAILED = 1
REFUSED = 2
INTERRUPTED = 130


class RefusedError(Exception):
    """Something here isn't ours, or the call is wrong: exit 2."""


class FailedError(Exception):
    """A step failed: exit 1."""


@dataclass(frozen=True)
class Paths:
    """The fixed paths of an installation (never renamed: older releases use them)."""

    dest: Path
    new: Path
    old: Path
    link: Path

    @property
    def link_target(self) -> str:
        """What our link holds, exactly (readlink, never resolved)."""
        return str(self.dest / "bin" / "convert-to-markdown")


def paths(home: Path) -> Paths:
    dest = home / ".local" / "share" / "convert-to-markdown"
    return Paths(
        dest=dest,
        new=dest.with_name(f"{dest.name}.new"),
        old=dest.with_name(f"{dest.name}.old"),
        link=home / ".local" / "bin" / "convert-to-markdown",
    )


def main(argv: list[str]) -> int:
    command = "uninstall" if argv[:1] == ["uninstall"] else "install"
    try:
        if command == "uninstall":
            uninstall(argv)
        else:
            install(argv)
    except KeyboardInterrupt:
        return INTERRUPTED
    except RefusedError as error:
        print(f"{PREFIX} {command}: error: {error}", file=sys.stderr)
        return REFUSED
    except (FailedError, OSError, docker.DockerUnavailableError) as error:
        print(f"{PREFIX} {command}: error: {error}", file=sys.stderr)
        return FAILED
    return OK


def install(argv: list[str]) -> None:
    """SPEC.md's steps 1-10, in order."""
    tag, home = _arguments(argv)
    own = paths(home)
    _check_own_root(ROOT, own.new)
    # From here DEST.new is proven ours: a refusal or a failure before the swap removes it.
    try:
        _check_link(own)
        _check_dest(own.dest)
        _remove_folder(own.old)
        was = _installed_tag(own.dest)
        (own.new / "INSTALLED").write_text(f"{tag}\n", encoding="utf-8")
        _prepare(own.new)
    except BaseException:
        _remove_folder(own.new)
        raise
    _swap(own)
    _remove_folder(own.old)
    _link(own)
    for ref in docker.remove_images(docker.REPOSITORY, keep=docker.image(own.dest)):
        print(
            f"{PREFIX} install: warning: kept {ref}: Docker refused to remove it (its reason is"
            " above); the next install removes it once nothing uses it",
            file=sys.stderr,
        )
    print(f"installed {tag}" + (f" (was {was})" if was else ""))
    print(f"to uninstall, run: {shlex.quote(str(own.dest / 'uninstall'))}")
    if not _on_path(own.link.parent):
        print(f"{own.link.parent} is not on PATH; add this line to your shell's startup file:")
        print('  export PATH="$HOME/.local/bin:$PATH"')


def uninstall(argv: list[str]) -> None:
    """SPEC.md's uninstall steps 1-4, in order; every refusal comes before the first removal."""
    if argv != ["uninstall"]:
        raise RefusedError("usage: uninstall (no arguments)")
    own = paths(_home())
    _check_installation(ROOT, own.dest)
    _check_link(own)
    for leftover in (own.new, own.old):
        _check_folder(leftover)
    tag = _installed_tag(own.dest)
    if _is_our_link(own):
        os.unlink(own.link)
    # No docker: no image can be left to remove.
    if shutil.which("docker") is not None:
        kept = docker.remove_images(docker.REPOSITORY, keep=None)
        if kept:
            raise FailedError(
                f"kept {', '.join(kept)}: Docker refused to remove them (its reason is above);"
                f" stop what uses them, then re-run {shlex.quote(str(own.dest / 'uninstall'))}"
            )
    for folder in (own.dest, own.new, own.old):
        _remove_folder(folder)
    print("uninstalled" + (f" {tag}" if tag else ""))
    print(
        "Docker's build cache is shared by all projects and was left as it is;"
        " `docker builder prune` clears it for every project"
    )


def _arguments(argv: list[str]) -> tuple[str, Path]:
    """Step 1: the tag, and HOME as an absolute path."""
    match argv:
        case ["install", tag] if TAG.fullmatch(tag):
            pass
        case _:
            raise RefusedError("usage: install vX.Y.Z (a release tag)")
    return tag, _home()


def _home() -> Path:
    home = os.environ.get("HOME", "")
    if not os.path.isabs(home):
        raise RefusedError("HOME is not set to an absolute path")
    return Path(home)


def _check_own_root(root: Path, new: Path) -> None:
    """Step 2: this release is DEST.new itself and not a clone. `root` is resolved and only
    DEST.new's parent is, so a link at DEST.new (to a clone, say) never matches."""
    expected = new.parent.resolve() / new.name
    if root != expected or os.path.lexists(root / ".git"):
        raise RefusedError(f"this installer runs only from {new}: {RUN_IT_RIGHT}")


def _check_installation(root: Path, dest: Path) -> None:
    """Uninstall step 1: this release is DEST itself, which holds INSTALLED (as in
    _check_own_root, a link at DEST never matches the resolved root)."""
    expected = dest.parent.resolve() / dest.name
    if root != expected or not _is_file(root / "INSTALLED"):
        raise RefusedError(f"this uninstaller runs only from the installation it removes, {dest}")


def _check_link(own: Paths) -> None:
    """Step 3: nothing at the link, or our link (live or broken)."""
    if os.path.lexists(own.link) and not _is_our_link(own):
        raise RefusedError(
            f"{own.link} exists and is not this tool's link to {own.link_target}; move it away,"
            " then re-run"
        )


def _check_dest(dest: Path) -> None:
    """Step 4: DEST is absent, or a folder (not a link) holding INSTALLED."""
    if os.path.lexists(dest) and not (_is_folder(dest) and _is_file(dest / "INSTALLED")):
        raise RefusedError(
            f"{dest} is not an installation of this tool (no INSTALLED in it); move it away,"
            " then re-run"
        )


def _installed_tag(dest: Path) -> str | None:
    """The tag DEST holds, when it holds one."""
    try:
        text = (dest / "INSTALLED").read_text(encoding="utf-8", errors="replace").strip()
    except FileNotFoundError:
        return None
    return text if TAG.fullmatch(text) else None


def _prepare(new: Path) -> None:
    """Step 6: the new release's own --prepare builds the regular image if it is missing."""
    command = [str(new / "bin" / "convert-to-markdown"), "--prepare"]
    result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=docker.STDERR, check=False)
    if result.returncode:
        raise FailedError(
            f"preparing the image failed (exit {result.returncode}; the reason is above); the old"
            " installation is untouched: fix the cause, then re-run"
        )


def _swap(own: Paths) -> None:
    """Step 7: DEST -> DEST.old, DEST.new -> DEST, with Ctrl-C ignored so it can't split them."""
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        had_dest = os.path.lexists(own.dest)
        if had_dest:
            os.rename(own.dest, own.old)
        try:
            os.rename(own.new, own.dest)
        except OSError as error:
            if had_dest:
                _move_back(own)
            raise FailedError(f"cannot move {own.new} to {own.dest}: {error}") from error
    finally:
        signal.signal(signal.SIGINT, previous)


def _move_back(own: Paths) -> None:
    try:
        os.rename(own.old, own.dest)
    except OSError as error:
        raise FailedError(
            f"cannot move {own.new} to {own.dest}, nor the old installation back: {error}; restore"
            f" it with: mv {shlex.quote(str(own.old))} {shlex.quote(str(own.dest))}"
        ) from error


def _link(own: Paths) -> None:
    """Step 8: link ~/.local/bin/convert-to-markdown, unless our link is already there."""
    own.link.parent.mkdir(parents=True, exist_ok=True)
    if not _is_our_link(own):
        os.symlink(own.link_target, own.link)


def _remove_folder(path: Path) -> None:
    """Remove the folder at this fixed path; refuse a link or a file there, never follow it."""
    _check_folder(path)
    if os.path.lexists(path):
        shutil.rmtree(path)


def _check_folder(path: Path) -> None:
    """Nothing at this fixed path, or a folder (never a link to one)."""
    if os.path.lexists(path) and not _is_folder(path):
        raise RefusedError(f"{path} is not a folder; move it away, then re-run")


def _is_our_link(own: Paths) -> bool:
    return _is_link(own.link) and os.readlink(own.link) == own.link_target


def _is_link(path: Path) -> bool:
    return os.path.lexists(path) and stat.S_ISLNK(os.lstat(path).st_mode)


def _is_folder(path: Path) -> bool:
    return os.path.lexists(path) and stat.S_ISDIR(os.lstat(path).st_mode)


def _is_file(path: Path) -> bool:
    return os.path.lexists(path) and stat.S_ISREG(os.lstat(path).st_mode)


def _on_path(folder: Path) -> bool:
    entries = os.environ.get("PATH", "").split(os.pathsep)
    return any(Path(entry) == folder for entry in entries if entry)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
