"""Plan the installer's writes and apply them (SPEC Installer behaviour steps 4 and 5).

A plan maps each target, a path relative to the project root (`.claude/skills/<n>/...`), to the
library file it is copied from, or to the bytes of a rendered agent (`.claude/agents/<n>.md`).
Applying it checks every target first, so a target that leads outside the project, or one the
user owns (foreign: it exists but the manifest doesn't list it, or a path on the way to it isn't
a real folder), stops the run before anything is written. Each file then goes through a temp
file in its own folder and an `os.replace`, with its mode set from the source's executable bit
(a rendered agent is never executable) and the umask (never setuid, setgid or sticky). The
manifest, the sorted targets one per line, is written last, the same way. No symlink is ever
created.

The old manifest drives every deletion, so its entries are checked before anything is written or
removed (`ManifestError`). A re-run removes the entries it no longer plans, and `uninstall` every
entry; each takes the folders it leaves empty with it, never a top folder (the first part of
each folder an entry may be in, `.claude/` or a legacy one, which may be the user's own).

Standard library only (CONSTRAINTS.md, Stdlib only).
"""

import os
import stat
import tempfile
from collections.abc import Callable
from pathlib import Path

import library

# How a name is shown on the terminal lives in `library` (which `plan` imports, not the other
# way round); these names stay here for the callers that use them through `plan`.
ESCAPED = library.ESCAPED
FILLERS = library.FILLERS
BLANKS = library.BLANKS
written_out = library.written_out
escaped = library.escaped

MANIFEST = ".ai-library-manifest"
TEMP_PREFIX = ".ai-library-tmp-"
EXECUTABLE = stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH

Plan = dict[str, Path | bytes]  # target, relative to the root -> library file or rendered bytes
Dirs = tuple[str, ...] | list[str]  # harness folders, from harness.toml
# Where a manifest entry may live: `<skill_dir>/<skill>/<file...>` or `<agent_dir>/<agent>.md`.
SKILL_DIRS = (".claude/skills",)
SKILL_AND_FILE = 2  # parts an entry has below its skill dir: at least <skill>/<file>
AGENT_SUFFIX = ".md"


class PlanError(Exception):
    """A clear error for the user: printed on stderr, exit code 2, nothing written."""


class ForeignError(PlanError):
    """Paths the run would write, or write through, that the user owns: exit code 2. Each is
    printed escaped (`escaped`): its name comes from the library or the project."""

    def __init__(self, paths: list[str]) -> None:
        listed = "".join(f"  {escaped(path)}\n" for path in paths)
        super().__init__(
            f"these paths exist but ai-library didn't install them (they aren't in {MANIFEST}):\n"
            f"{listed}delete them or move them aside, then run again"
        )
        self.paths = paths


class ManifestError(PlanError):
    """Manifest entries ai-library would never install, so it won't delete or replace them. An
    entry is printed escaped (`escaped`): it is read from a file, not written by ai-library, so
    it must not drive the terminal or disguise the line."""

    def __init__(self, entries: list[str]) -> None:
        listed = "".join(f"  {escaped(entry)}\n" for entry in entries)
        super().__init__(
            f"{MANIFEST} lists paths ai-library never installs, so it won't delete or replace "
            f"them:\n{listed}fix or delete {MANIFEST} (then the files it listed count as yours)"
        )
        self.entries = entries


def plan_skills(library: Path, skills_dir: str) -> Plan:
    """Every file under `<library>/skills/<n>/`, mapped to `<skills_dir>/<n>/...` (none when the
    library has no `skills/` folder). The library is validated first (`library.validate`),
    so it holds only regular files and folders."""
    skills = library / "skills"
    return {
        f"{skills_dir}/{path.relative_to(skills).as_posix()}": path
        for path in sorted(skills.rglob("*"))
        if path.is_file()
    }


def apply(root: Path, planned: Plan, skill_dirs: Dirs = SKILL_DIRS, agent_dirs: Dirs = ()) -> None:
    """Write every planned file, remove the old entries no longer planned, then write the
    manifest. Every target, old entry and source is checked first, so a target that leaves the
    project, a foreign path, a bad old entry or an unreadable source stops the run before
    anything is written or removed. Before the first write, the manifest lists old and planned
    entries together, so a run that stops anywhere is finished by a plain re-run."""
    for target in [*planned, MANIFEST]:
        inside(root, root / target)
    listed = owned(root)
    if bad := bad_entries(root, listed, skill_dirs, agent_dirs):
        raise ManifestError(bad)
    if found := foreign(root, planned, listed):
        raise ForeignError(found)
    mask = current_umask()
    contents = {target: content(source) for target, source in planned.items()}
    write_manifest(root, listed | planned.keys(), mask)
    for target, (data, mode) in contents.items():
        write(root / target, data, mode & ~mask, root)
    remove(root, listed - planned.keys(), top_folders(skill_dirs, agent_dirs))
    write_manifest(root, set(planned), mask)


def content(source: Path | bytes) -> tuple[bytes, int]:
    """What a target gets: its bytes, and 0o777 for an executable library file, else 0o666
    (the umask is applied when writing)."""
    if isinstance(source, bytes):
        return source, 0o666
    return source.read_bytes(), 0o777 if source.stat().st_mode & EXECUTABLE else 0o666


def write_manifest(root: Path, entries: set[str], mask: int) -> None:
    """The manifest: the sorted entries, one per line, written like any other file."""
    text = "".join(f"{entry}\n" for entry in sorted(entries))
    write(root / MANIFEST, text.encode(), 0o666 & ~mask, root)


def owned(root: Path) -> set[str]:
    """The targets the project's manifest lists: the files ai-library installed there. A
    symlinked manifest isn't one ai-library wrote, so it isn't read: everything present then
    counts as the user's."""
    manifest = root / MANIFEST
    if not has_manifest(root):
        return set()
    try:
        text = manifest.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise PlanError(f"{MANIFEST} isn't UTF-8 text; restore it from version control") from None
    # "\n" only, as it is written (text mode already turns "\r\n" into "\n"): splitlines()
    # would also split a name on U+2028 or U+2029.
    return {line for line in text.split("\n") if line}


def foreign(root: Path, planned: Plan, listed: set[str]) -> list[str]:
    """Sorted paths the user owns that the run would write or write through: a path on the way
    to a target that isn't a real folder (named once, not every target below it), a target that
    exists in any form (a dangling symlink too) but isn't listed, and a manifest that is a real
    folder, a symlink or a special file, which ai-library didn't write (a listed target that is
    a folder is a bad entry)."""
    manifest = root / MANIFEST
    found = {MANIFEST} if os.path.lexists(manifest) and not has_manifest(root) else set[str]()
    for target in planned:
        parts = target.split("/")
        on_the_way = ["/".join(parts[:depth]) for depth in range(1, len(parts))]
        if blocked := [part for part in on_the_way if in_the_way(root / part)]:
            found.add(blocked[0])
        elif target not in listed and os.path.lexists(root / target):
            found.add(target)
    return sorted(found)


def bad_entries(
    root: Path, entries: set[str], skill_dirs: Dirs, agent_dirs: Dirs = ()
) -> list[str]:
    """Sorted manifest entries ai-library would never install: not a relative path made of plain
    parts, not `<skill_dir>/<skill>/<file...>` or `<agent_dir>/<agent>.md`, a real folder, or
    below a file or a symlink (a folder linked elsewhere, even inside the project, would make a
    delete reach the user's own file; a link out of the project is caught the same way). An
    entry that is itself a symlink is fine: it is removed or replaced as the link."""
    return sorted(
        entry
        for entry in entries
        if not plain_entry(entry, skill_dirs, agent_dirs) or blocked(root, entry)
    )


def plain_entry(entry: str, skill_dirs: Dirs, agent_dirs: Dirs = ()) -> bool:
    """`<skill_dir>/<skill>/<file...>` or `<agent_dir>/<agent>.md` (an agent name as the library
    allows it), relative, every part a plain name."""
    parts = entry.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return any(
        entry.startswith(f"{folder}/") and len(parts) - len(folder.split("/")) >= SKILL_AND_FILE
        for folder in skill_dirs
    ) or any(
        entry.startswith(f"{folder}/")
        and len(parts) - len(folder.split("/")) == 1
        and entry.endswith(AGENT_SUFFIX)
        and library.NAME.fullmatch(parts[-1].removesuffix(AGENT_SUFFIX)) is not None
        for folder in agent_dirs
    )


def blocked(root: Path, entry: str) -> bool:
    """An entry that is a real folder, or lies below a file or a symlink."""
    parts = entry.split("/")
    on_the_way = ["/".join(parts[:depth]) for depth in range(1, len(parts))]
    return real_folder(root / entry) or any(in_the_way(root / part) for part in on_the_way)


def top_folders(skill_dirs: Dirs, agent_dirs: Dirs) -> set[str]:
    """The first part of every folder an entry may be in (`.claude` and the legacy one):
    pruning stops below them."""
    return {folder.split("/")[0] for folder in (*skill_dirs, *agent_dirs)}


def remove(root: Path, entries: set[str], kept: set[str]) -> int:
    """Delete each listed file that still exists under its exact name (a symlink as the link),
    then the folders it leaves empty; return how many were deleted. The name must match letter
    for letter: on a case-insensitive disk (macOS), `Notes.md` would also open `notes.md`, which
    may be the user's file or one this run just wrote."""
    removed = 0
    for entry in sorted(entries):
        path = root / entry
        if path.name in names_in(path.parent):
            path.unlink()
            removed += 1
            prune(root, path.parent, kept)
    return removed


def names_in(folder: Path) -> set[str]:
    """The exact names in `folder` (none when it is gone; entries below a file are refused
    before any removal)."""
    try:
        return set(os.listdir(folder))
    except FileNotFoundError:
        return set()


def prune(root: Path, folder: Path, kept: set[str]) -> None:
    """Remove `folder` and the folders above it while they are empty real folders, stopping
    below the root's `kept` folders (`.claude/` and the legacy one). (Entries below a symlink are
    refused before any removal, so `real_folder` here only guards against a later change.)"""
    stops = {root, *(root / name for name in kept)}
    while folder not in stops and real_folder(folder) and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def has_manifest(root: Path) -> bool:
    """Whether the root holds a manifest ai-library wrote: a regular file, not a symlink."""
    manifest = root / MANIFEST
    return manifest.is_file() and not manifest.is_symlink()


def uninstall(root: Path, skill_dirs: Dirs = SKILL_DIRS, agent_dirs: Dirs = ()) -> int:
    """Remove every file the manifest lists, the folders they leave empty, then the manifest;
    return how many files were removed (0, touching nothing, without a manifest). A manifest
    that isn't a regular file (a folder, a symlink, a pipe) isn't one ai-library wrote: nothing
    is removed, and it is never opened."""
    if not os.path.lexists(root / MANIFEST):
        return 0
    if not has_manifest(root):
        raise PlanError(
            f"{MANIFEST} isn't a regular file (a folder, a symlink or a special file), not the "
            "file ai-library wrote; nothing removed"
        )
    listed = owned(root)
    if bad := bad_entries(root, listed, skill_dirs, agent_dirs):
        raise ManifestError(bad)
    removed = remove(root, listed, top_folders(skill_dirs, agent_dirs))
    (root / MANIFEST).unlink()
    return removed


def real_folder(path: Path) -> bool:
    """A folder that isn't a symlink: `os.replace` can't put a file there."""
    return path.is_dir() and not path.is_symlink()


def in_the_way(path: Path) -> bool:
    """A path that must be a folder to write below it but is a file or a symlink."""
    return os.path.lexists(path) and (path.is_symlink() or not path.is_dir())


def inside(root: Path, path: Path) -> None:
    """Refuse `path` when it, or a symlink on the way to it, leads outside `root`. A dangling
    symlink is followed too, so a write can't create a file outside the project."""
    real_root = Path(os.path.realpath(root))
    real = Path(os.path.realpath(path))
    if real != real_root and real_root not in real.parents:
        # The project names the link's target. The path is a planned target, the manifest, or a
        # block file's folder (resolved, so it reaches here only if swapped since: a race).
        shown = escaped(str(real))
        name = escaped(str(path.relative_to(root)))
        raise PlanError(f"{name} leads outside the project (to {shown})")


def current_umask() -> int:
    """The process umask (reading it means setting it, so it is put straight back; safe in this
    single-threaded installer, not in a threaded caller)."""
    mask = os.umask(0o022)
    os.umask(mask)
    return mask


def write(path: Path, data: bytes, mode: int, root: Path) -> None:
    """Write `data` to `path` through a temp file in the same folder and a rename. The folder is
    checked again once it exists, in case it was swapped for a symlink since the first check."""
    put(path, data, mode, root, os.replace)


def create(path: Path, data: bytes, mode: int, root: Path) -> None:
    """Write `data` to `path` only when nothing is there: a temp file in the same folder, then
    `os.link`, which raises FileExistsError if anything (a dangling link too) took the path
    meanwhile. So a file that appears is never overwritten, and a write that fails partway never
    leaves a truncated file at the path."""
    put(path, data, mode, root, os.link)


def put(path: Path, data: bytes, mode: int, root: Path, move: Callable[[str, Path], None]) -> None:
    """Write `data` to a temp file beside `path`, then `move` it there; the temp file never
    stays (after `os.replace` it is already gone, after `os.link` it is removed)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    inside(root, path.parent)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=TEMP_PREFIX)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
            os.fchmod(out.fileno(), mode)
        move(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
