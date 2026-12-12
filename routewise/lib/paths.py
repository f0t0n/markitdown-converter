"""Paths the installer and the miss log may touch: always inside the project root.

Every path is checked when the run is planned and again right before each write or delete.
A process that swaps a folder for a symlink in the moment between that check and the write
can still win the race; routewise is not meant to run while another program rewrites the
project.
"""

import os
import pwd
import stat
from pathlib import Path, PurePosixPath


class PathError(Exception):
    """A path that would leave the project root, or a project that does not hold routewise."""


def where(file: str) -> Path:
    """The routewise folder, as the user reached it (a symlinked routewise/ is not followed)."""
    return Path(os.path.abspath(file)).parent.parent


def relative(name: str, what: str) -> PurePosixPath:
    """A setting that names a file: relative, with no `..` part, and not the project itself."""
    path = PurePosixPath(name)
    bad = not name or "\x00" in name or path.is_absolute() or ".." in path.parts
    if bad or name.endswith("/") or path.name in ("", "."):
        raise PathError(f"{what} {name!r} must be a path inside the project, such as logs/x")
    return path


def inside(root: Path, path: Path) -> Path:
    """`path` when it, and every symlink on the way to it, stays inside `root`.

    A dangling symlink is followed too, so a write cannot create a file outside the project.
    """
    real_root = Path(os.path.realpath(root))
    real = Path(os.path.realpath(path))
    if real != real_root and real_root not in real.parents:
        raise PathError(f"{label(path, root)} leads outside the project (to {real})")
    return path


def holds(root: Path, home: Path) -> None:
    """Refuse a project root that is neither this routewise folder nor the folder holding it.

    Generated files name routewise paths relative to the project; from outside, they would
    hold absolute paths, and a folder further up (`--project ~`) would write global config.
    The routewise folder itself is a project too: routewise runs on its own repo (spec S9).
    """
    if root not in (home, home.parent):
        raise PathError(
            f"{root} must hold {home} directly, or be it; copy routewise/ into the project first"
        )
    if root == home and home.is_symlink():
        raise PathError(
            f"{home} is a symlink, so its files belong to every project that links to it; "
            "install into the project that holds it, or run in the real routewise folder"
        )
    if is_home_or_above(root):
        raise PathError(
            f"{root} is your home folder or above it, where agents and CLAUDE.md are global; "
            "copy routewise/ into a project folder instead"
        )


def not_a_repo(root: Path, home: Path) -> None:
    """Refuse a vendored copy whose project root is itself a routewise repo (spec R12).

    There the copy would rewrite the repo's own agents and block with vendored spelling;
    the repo installs on itself instead. The self-install (`root == home`) is never refused.
    """
    if root != home.parent or not is_repo(root):
        return
    name = label(home, root)
    raise PathError(
        f"{root} is a routewise repo, so {name}/ inside it is not its installer; "
        f"run ./install --project . there (make self in a clone), "
        f"and delete {name}/ if a download put it there"
    )


def is_repo(root: Path) -> bool:
    """`root` holds what the wrapper and the renderer need: routewise's own layout."""
    return (
        (root / "install").is_file()
        and (root / "lib" / "install.py").is_file()
        and (root / "roles").is_dir()
        and (root / "harness.toml").is_file()
    )


def home_folders() -> list[Path]:
    """The user's home folder as `$HOME` says, as the password database says, and, under sudo,
    the invoking user's (`$SUDO_USER`), as ai-library finds them (spec R15)."""
    homes: list[Path] = []
    env = os.environ.get("HOME")
    if env is not None:
        if not os.path.isabs(env):
            raise PathError("HOME is empty or not an absolute path; set it to your home folder")
        homes.append(Path(env))
    try:
        account_home = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:  # no password entry (a container's arbitrary uid): $HOME alone, if set
        account_home = ""
    if account_home:
        homes.append(Path(account_home))
    sudo_user = os.environ.get("SUDO_USER", "")
    try:
        sudo_home = pwd.getpwnam(sudo_user).pw_dir if sudo_user else ""
    except KeyError:  # an unknown name: the other homes still apply
        sudo_home = ""
    if sudo_home:
        homes.append(Path(sudo_home))
    if not homes:
        raise PathError("cannot find your home folder; set HOME")
    return homes


def is_home_or_above(root: Path) -> bool:
    """`root` is one of the user's home folders or a folder above one, compared as files
    (`samestat`), so a symlink, another letter case on macOS or a firmlink is the same folder."""
    found = os.stat(root)
    for home in home_folders():
        written, real = Path(os.path.abspath(home)), Path(os.path.realpath(home))
        for folder in (written, *written.parents, real, *real.parents):
            if folder.exists() and os.path.samestat(found, os.stat(folder)):
                return True
    return False


GITFILE_LIMIT = 4096  # a real `gitdir:` line is far shorter


def read_gitfile(path: Path) -> bytes | None:
    """The bytes of `path` when it is a plain file of at most GITFILE_LIMIT bytes, else None.
    One descriptor, opened without following a link or waiting on a pipe, so the file cannot be
    swapped between the check and the read."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > GITFILE_LIMIT:
            return None
        data = os.read(fd, GITFILE_LIMIT + 1)
    finally:
        os.close(fd)
    # a short read (a network file system, a writer at work) is refused, never half-parsed
    return data if len(data) == info.st_size else None


def gitdir_of(folder: Path) -> Path | None:
    """The git dir a `<folder>/.git` file names, resolved through symlinks, or None when that
    is not a plain file of one `gitdir: <path>` line naming a folder (never raises)."""
    try:
        data = read_gitfile(folder / ".git")
        if data is None:
            return None
        lines = data.decode("utf-8").splitlines()
        if len(lines) != 1 or not lines[0].startswith("gitdir: ") or not lines[0][8:].strip():
            return None
        target = Path(os.path.realpath(folder / lines[0][8:].strip()))
        return target if os.path.isdir(target) else None
    except (OSError, UnicodeDecodeError, ValueError):  # ValueError: a NUL byte in the path
        return None


def is_submodule_of_parent(home: Path) -> bool:
    """`home` is a git submodule of the folder above it (spec R15 decision 7): its `.git` file
    names a git dir strictly inside the parent's git dir, under `modules/` (a worktree of that
    submodule too). A clone, a worktree of a clone and `--separate-git-dir` name other places;
    no `git` program is run."""
    gitdir = gitdir_of(home)
    if gitdir is None:
        return False
    try:
        root_is_folder = stat.S_ISDIR(os.lstat(home.parent / ".git").st_mode)
    except OSError:  # no .git above, or it went away
        return False
    parent_git = (
        Path(os.path.realpath(home.parent / ".git")) if root_is_folder else gitdir_of(home.parent)
    )
    if parent_git is None:
        return False
    modules = parent_git / "modules"
    return gitdir != modules and gitdir.is_relative_to(modules)


def not_a_clone(home: Path) -> None:
    """Refuse the default root of a routewise folder that is a git clone (spec R15): that is
    the repo itself, and the folder above it is not a project. A submodule of the folder
    above is not a clone: that folder is the project that added it."""
    if os.path.lexists(home / ".git") and not is_submodule_of_parent(home):
        raise PathError(
            f"{home} is a clone of the routewise repo, not an installed copy, so its parent is "
            "not a project; pass --project DIR (./install --project . to install on this repo)"
        )


def plain_name(home: Path) -> None:
    """Refuse a routewise folder name that would break the lines routewise writes.

    The name is spelled into agent frontmatter, the block markers and routewise.toml: a line
    break or control character would add lines there, and `-->` would end the marker early.
    """
    name = home.name
    if "-->" in name or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise PathError(
            f"the folder name {name!r} cannot be written into the markers routewise writes; "
            "rename the folder (routewise/ is the usual name)"
        )


def label(path: Path, root: Path) -> str:
    """A path as the user should type it: relative to the project root when inside it."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
