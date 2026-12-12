"""routewise/update X.Y.Z: replace the routewise folder with release vX.Y.Z and install it (spec
R15, Update), as ai-library's update does, without a token: the routewise repo is public.

The release archive is fetched with `curl -q` (no `~/.curlrc`) and unpacked by `tar` into
`<folder>.new`. The swap keeps the old folder as `<folder>.old` until the new release's own
`install` has run as a child process; any failure puts the old folder back. While update runs,
Ctrl-C only stops the child programs (curl, tar, the new install: a started program gets the
default handler back) and is recorded, never raised, so the run cannot stop between two moves:
before the swap it changes nothing, after it the old folder comes back. Standard library only.
"""

import argparse
import contextlib
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
from collections.abc import Iterator
from pathlib import Path

import paths

URL = "https://github.com/f0t0n/routewise/archive/refs/tags/v{version}.tar.gz"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
CANNOT_RUN = 126  # the shell's code for a program it can't run
INTERRUPTED = 130  # the shell's code for Ctrl-C


class UpdateError(Exception):
    """A clear error for the user: printed on stderr, exit code 2."""


def version_arg(text: str) -> str:
    """`update`'s VERSION: X.Y.Z, digits only, so it can only name a release tag."""
    if not VERSION.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not X.Y.Z (for example 0.5.0)")
    return text


def fetch(url: str, target: Path) -> bool:
    """`curl url | tar -xz --strip-components=1 -C target`; whether both succeeded."""
    curl = subprocess.Popen(
        [
            "curl",
            "-q",
            "-fsSL",
            "--proto",  # https only, for every transfer, redirects included
            "=https",
            "--proto-redir",  # the same, spelled out for redirects (curl 7.20.2+)
            "=https",
            "--connect-timeout",
            "30",
            "--max-time",
            "600",
            url,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
    )
    assert curl.stdout is not None  # a pipe
    try:
        tar = subprocess.Popen(
            ["tar", "-xz", "--strip-components=1", "-C", str(target)], stdin=curl.stdout
        )
    except OSError:  # no tar: stop curl too
        curl.kill()
        curl.wait()
        raise
    curl.stdout.close()  # tar holds its own copy; curl stops if tar does
    return (tar.wait(), curl.wait()) == (0, 0)


def download(version: str, target: Path) -> None:
    """Release `version` unpacked into `target`, a new folder; on any failure, `target` is
    removed and UpdateError raised."""
    url = URL.format(version=version)
    target.mkdir()
    try:
        fetched = fetch(url, target)
    except OSError as err:  # no curl or no tar
        shutil.rmtree(target, ignore_errors=True)
        raise UpdateError(f"cannot run {err.filename}: {err.strerror}; nothing changed") from None
    shipped = (target / "install").is_file() and (target / "lib" / "run.sh").is_file()
    if not fetched or not shipped:
        shutil.rmtree(target, ignore_errors=True)
        what = (
            "is not a release update can install (it has no install or lib/run.sh; update "
            "needs 0.5.0 or newer)"
            if fetched
            else "could not be downloaded"
        )
        raise UpdateError(f"v{version} {what} ({url}); nothing changed")
    if os.path.lexists(target / ".git"):
        shutil.rmtree(target, ignore_errors=True)
        raise UpdateError(f"v{version} holds .git, which a release never has; nothing changed")
    try:
        odd = first_special(target)
    except (UpdateError, OSError) as err:
        shutil.rmtree(target, ignore_errors=True)
        raise UpdateError(f"cannot read the unpacked release ({err}); nothing changed") from None
    if odd:
        shutil.rmtree(target, ignore_errors=True)
        raise UpdateError(
            f"v{version} holds {odd}, a symlink or special file, which routewise never "
            "installs; nothing changed"
        )


def first_special(folder: Path) -> str:
    """The first path under `folder` that is not a plain file or folder (a symlink, a pipe, a
    device), relative to it, or "" (S5: a release holds none). An unreadable folder counts."""

    def unreadable(err: OSError) -> None:
        raise err

    for here, dirs, files in os.walk(folder, onerror=unreadable):
        for name in sorted([*dirs, *files]):
            mode = os.lstat(Path(here) / name).st_mode
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                return (Path(here) / name).relative_to(folder).as_posix()
    return ""


@contextlib.contextmanager
def recorded_interrupts() -> Iterator[list[int]]:
    """While the block runs, Ctrl-C (SIGINT) is recorded in the yielded list instead of raising
    KeyboardInterrupt, so no move is cut short; the previous handler comes back afterwards."""
    presses: list[int] = []
    if signal.getsignal(signal.SIGINT) is signal.SIG_IGN:  # a background job: keep it ignored
        yield presses
        return
    previous = signal.signal(signal.SIGINT, lambda signum, _frame: presses.append(signum))
    try:
        yield presses
    finally:
        signal.signal(signal.SIGINT, previous)


def run_install(folder: Path, root: Path) -> int:
    """Run the new release's `install` on `root` as a child; its exit code. A program that
    can't be started, or Ctrl-C, counts as a failure like any other exit."""
    try:
        return subprocess.run(
            [str(folder / "install"), "--project", str(root)], check=False
        ).returncode
    except OSError:
        return CANNOT_RUN


def roll_back(folder: Path, previous: Path, version: str, code: int) -> UpdateError:
    """Put `previous` back as `folder`; the error to raise, which says what is where and the
    install command that finishes the job. The root is always the folder's parent (S9, and
    `refuse` turns away the folder itself), so the command needs no --project."""
    try:
        shutil.rmtree(folder)
    except OSError as err:  # part of the new release may be left in `folder`
        return UpdateError(
            f"v{version} did not install (exit {code}), and putting the previous release back "
            f"failed ({err.strerror}): it is in {previous}; delete {folder}, then move "
            f"{previous} back to {folder}"
        )
    try:
        previous.rename(folder)
    except OSError as err:
        return UpdateError(
            f"v{version} did not install (exit {code}), and putting the previous release back "
            f"failed ({err.strerror}): it is in {previous}; move it back to {folder} by hand"
        )
    # Even an exit 2 may follow a write that failed partway (a full disk), so the hint is always
    # given: re-running the old release's install is safe and puts its files back.
    return UpdateError(
        f"v{version} did not install (exit {code}), so the previous release is back in "
        f"{folder.name}/; if the install stopped partway, the project may be half updated: "
        f"run {folder.name}/install"
    )


def swap(folder: Path, fresh: Path, previous: Path, version: str) -> None:
    """`folder` becomes `previous` and `fresh` becomes `folder`; if either move fails, the old
    folder is back where it was, `fresh` is removed and UpdateError raised."""
    try:
        folder.rename(previous)
    except OSError as err:
        shutil.rmtree(fresh, ignore_errors=True)
        raise UpdateError(
            f"cannot move {folder.name}/ aside ({err.strerror}); nothing changed"
        ) from None
    try:
        fresh.rename(folder)
    except OSError as err:
        try:
            previous.rename(folder)
        except OSError:
            raise UpdateError(
                f"cannot move v{version} into place ({err.strerror}), nor the previous release "
                f"back: it is in {previous}; move it back to {folder} by hand"
            ) from None
        shutil.rmtree(fresh, ignore_errors=True)
        raise UpdateError(
            f"cannot move v{version} into place ({err.strerror}); nothing changed"
        ) from None


def within(path: Path, folder: Path) -> bool:
    """`path` is `folder` or lies inside it. Symlinks are resolved first (a link into a
    subfolder counts), then each existing folder on the way is compared as a file with
    `samefile`, so another letter case (macOS) or Unicode form is still the same folder; a path
    that does not exist yet, or a dangling link, counts by the folders that do."""
    real = Path(os.path.realpath(path))
    return any(
        os.path.exists(step) and os.path.samefile(step, folder) for step in (real, *real.parents)
    )


def checkout_error(folder: Path, version: str) -> UpdateError:
    """The refusal for a routewise folder that holds `.git`: git updates it, not this command.
    A submodule of the project (spec R16) gets the git commands for `version`."""
    if not paths.is_submodule_of_parent(folder):
        return UpdateError(f"{folder} is a clone of the routewise repo; update it with git")
    git = f"git -C {shlex.quote(str(folder))}"
    install = shlex.quote(str(folder / "install"))  # a name from .gitmodules may hold `$(…)`
    return UpdateError(
        f"{folder} is a git submodule; update it with git: {git} fetch --tags && {git} checkout "
        f"v{version}, then {install}, and commit the new submodule commit"
    )


def refuse(folder: Path, root: Path, kept: list[str], version: str) -> None:
    """UpdateError when the swap could lose or misplace a folder, or a project file in `kept`
    (paths from routewise.toml) that lives inside `folder`; runs before any download."""
    if os.path.lexists(folder / ".git"):
        raise checkout_error(folder, version)
    if folder.is_symlink():  # the swap would move the link, not the folder it points to
        raise UpdateError(f"{folder} is a symlink; replace it with a copy of the folder")
    if os.path.samefile(folder, root):
        raise UpdateError(
            f"{root} is the project itself (routewise installed on its own folder): the swap "
            "would move the project's routewise.toml, binding and miss log aside; update it "
            "with git, or unpack the release over it by hand"
        )
    for name in kept:
        if within(root / name, folder):
            raise UpdateError(
                f"routewise.toml keeps {name} inside {folder.name}/, which update replaces; move "
                f"it out of {folder.name}/ and change routewise.toml, then update"
            )
    fresh = folder.with_name(f"{folder.name}.new")
    previous = folder.with_name(f"{folder.name}.old")
    if os.path.lexists(fresh):
        raise UpdateError(f"{fresh} is left from an update that stopped; delete it")
    if os.path.lexists(previous):
        raise UpdateError(
            f"{previous} is left from an update that stopped: if {folder.name}/ is missing or "
            f"incomplete, move this folder back to {folder.name}/; otherwise delete it"
        )


def update(folder: Path, version: str, root: Path, kept: list[str]) -> str:
    """Replace `folder` with release `version` and run its `install` on `root`; return what
    was done. On any failure the old folder comes back and UpdateError is raised. `kept` are
    the project's own paths from routewise.toml, which must not live inside `folder`."""
    refuse(folder, root, kept, version)
    fresh = folder.with_name(f"{folder.name}.new")
    previous = folder.with_name(f"{folder.name}.old")
    with recorded_interrupts() as presses:
        download(version, fresh)
        if presses:  # curl and tar may have finished before the Ctrl-C reached them
            shutil.rmtree(fresh, ignore_errors=True)
            raise UpdateError(
                f"interrupted (Ctrl-C) before v{version} was swapped in; nothing changed"
            )
        swap(folder, fresh, previous, version)
        code = INTERRUPTED if presses else run_install(folder, root)
        if code != 0:
            raise roll_back(folder, previous, version, code)
        try:
            shutil.rmtree(previous)
        except OSError as err:  # installed all the same: say so, and what blocks the next update
            return (
                f"updated {folder.name}/ to v{version}, but cannot delete {previous} "
                f"({err.strerror}): delete it before the next update"
            )
    return f"updated {folder.name}/ to v{version}"
