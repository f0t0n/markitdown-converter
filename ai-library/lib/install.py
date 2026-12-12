"""ai-library/install, uninstall and update: install this library's skills and agents into a
project, remove them, or move to another release (lib/update.py). `lib/run.sh` runs this file
with the command first: `install.py <install|uninstall|update> [args]`.

The project root is the folder that holds `ai-library/`, or `--project DIR`. The run refuses the
home folder and every folder above it, `/` included. The home folder is both `$HOME` and the
account's home in the password database, and folders are compared as files (`samestat`), so a
symlink, another letter case on macOS or a firmlink is still the same folder. Without
`--project`, it also refuses a library folder that is a git clone: that is this repo, not an
installed copy, and its parent is not a project.

Standard library only (CONSTRAINTS.md, Stdlib only): it runs on the consumer's `python3`.
Exit codes: 0 done, 2 a clear error (message on stderr). A refusal writes nothing; a write that
fails partway (a full disk) also exits 2, and can leave some files written for the next run to
finish or name (SPEC Installer behaviour 5).
"""

import argparse
import os
import pwd
import sys
from pathlib import Path

import block
import harness
import library
import overlay
import plan
import update

LIBRARY = Path(os.path.abspath(__file__)).parent.parent  # ai-library/, as the user reached it
HARNESS_TOML = "harness.toml"  # in the library: Claude Code's folders, tool names and models
# Antigravity CLI's skills and agents folders, which releases before v0.8.0 wrote: their manifest
# entries stay valid, so a run removes them like any dropped item, and `.agents/` is never pruned.
LEGACY_DIRS = (".agents/skills", ".agents/agents")

COMMANDS = {  # command: (what it does, examples)
    "install": (
        "Install this library's skills and agents into a project.",
        "ai-library/install                 install into the folder that holds ai-library/\n"
        "ai-library/install --project DIR   install into DIR instead",
    ),
    "uninstall": (
        "Remove every file ai-library/install put in a project, then its manifest and the "
        "ai-library blocks in AGENTS.md and CLAUDE.md.",
        "ai-library/uninstall                 uninstall from the folder that holds ai-library/\n"
        "ai-library/uninstall --project DIR   uninstall from DIR instead",
    ),
    "update": (
        "Replace this ai-library folder with release vVERSION and install it. If the download "
        "or the install fails, the current release stays. The GitHub token comes from "
        "$GITHUB_TOKEN, else from `gh auth token`.",
        "ai-library/update 0.2.0                 update the folder that holds ai-library/\n"
        "ai-library/update 0.2.0 --project DIR   update and install into DIR instead",
    ),
}


class InstallError(Exception):
    """A clear error for the user: printed on stderr, exit code 2."""


def project_arg(text: str) -> Path:
    """`--project`'s value: an empty one would quietly mean the current folder."""
    if not text:
        raise argparse.ArgumentTypeError("must name a folder")
    return Path(text)


def parser(command: str) -> argparse.ArgumentParser:
    """`command`'s command line: `--project`, `--help` and `update`'s VERSION (argparse exits 2
    on a bad argument)."""
    description, examples = COMMANDS[command]
    ap = argparse.ArgumentParser(
        prog=f"ai-library/{command}",
        description=description,
        epilog=f"examples:\n{examples}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    if command == "update":
        ap.add_argument("version", metavar="VERSION", type=update.version_arg, help="X.Y.Z")
    ap.add_argument(
        "--project",
        type=project_arg,
        help="project root (default: the folder that holds ai-library/)",
    )
    return ap


def home_folders() -> list[Path]:
    """The user's home folder as `$HOME` says, as the password database says, and, under sudo,
    the invoking user's (`$SUDO_USER`)."""
    homes: list[Path] = []
    env = os.environ.get("HOME")
    if env is not None:
        if not os.path.isabs(env):
            raise InstallError("HOME is empty or not an absolute path; set it to your home folder")
        homes.append(Path(env))
    try:
        account_home = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:  # no password entry (a container's arbitrary uid): $HOME alone, if set
        account_home = ""
    if account_home:
        homes.append(Path(account_home))
    sudo_user = os.environ.get("SUDO_USER", "")  # under sudo, guard the invoking user's home too
    try:
        sudo_home = pwd.getpwnam(sudo_user).pw_dir if sudo_user else ""
    except KeyError:  # an unknown name: $HOME and the account's home still apply
        sudo_home = ""
    if sudo_home:
        homes.append(Path(sudo_home))
    if not homes:
        raise InstallError("cannot find your home folder; set HOME")
    return homes


def is_home_or_above(root: Path, homes: list[Path]) -> bool:
    """Whether `root` is one of `homes` or a folder above one, compared as files."""
    found = os.stat(root)
    for home in homes:
        real = Path(os.path.realpath(home))
        for folder in (real, *real.parents):
            if folder.exists() and os.path.samestat(found, os.stat(folder)):
                return True
    return False


def project_root(project: Path | None, library: Path, homes: list[Path]) -> Path:
    """The resolved project root, or InstallError when it is not a safe place to install into."""
    if project is None:
        if (library / ".git").exists():
            raise InstallError(
                f"{plan.escaped(str(library))} is a clone of the ai-library repo, not an installed "
                "copy, so its parent is not a project; pass --project DIR"
            )
        project = library.parent
    root = Path(os.path.realpath(project))
    if not root.is_dir():
        raise InstallError(f"{plan.escaped(str(project))} is not a folder")
    if is_home_or_above(root, homes):
        raise InstallError(
            f"{plan.escaped(str(project))} is your home folder or a folder above it (/ included); "
            "pick a project folder"
        )
    return root


def install(root: Path) -> str:
    """Install the library into `root`; return what was done. Everything that can refuse runs
    before the first write. AGENTS.md and CLAUDE.md are written last: if that write fails, the
    skills are installed and a re-run adds the blocks. `ai-library.toml` is created after them,
    when nothing was at its path, or gets a table appended for each agent it lacks (D8)."""
    cc = harness.load(LIBRARY / HARNESS_TOML)
    agents = library.validate(LIBRARY, harness.known(cc))
    defaults = overlay.defaults(LIBRARY)  # refuses a missing or broken file
    listed = manifest_skills(plan.owned(root), cc.skills_dir)
    added, overlay_notes, data = overlay.read(
        root, cc.skills_dir, agents, library.skill_names(LIBRARY), listed
    )
    overlay.counted(agents, defaults, added)
    names = [agent.name for agent in agents]
    created = overlay.created(names) if data is None else None
    missing, grown = ([], None) if data is None else overlay.appended(data, names)
    toml = None if grown is None else block.target(root, overlay.FILE)
    planned = plan.plan_skills(LIBRARY, cc.skills_dir) | {
        f"{cc.agents_dir}/{agent.name}.md": harness.render(
            agent, cc, defaults=defaults.get(agent.name, ()), added=added.get(agent.name, ())
        ).encode()
        for agent in agents
    }
    edits, notes = block_edits(root, uninstall=False)
    notes = overlay_notes + notes
    if missing and grown is None:
        notes.append(
            f"couldn't add {', '.join(f'[agents.{name}]' for name in missing)} to "
            f"{overlay.FILE}: the file wouldn't be valid TOML with them (an inline "
            "`agents = {…}` can't be extended); add them by hand"
        )
    plan.apply(root, planned, *folders(cc))  # legacy entries stay removable
    for edit in edits:
        block.save(edit, root)
    done = [f"installed {len(planned)} file(s) into {plan.escaped(str(root))}"]
    if created is not None:
        done += create_overlay(root, created, notes)
    if toml is not None and grown is not None:
        block.save((toml, grown.decode("utf-8")), root)  # `read` decoded it: UTF-8
        done += [f"added [agents.{name}] to {overlay.FILE}" for name in missing]
    return "\n".join([*done, *map("note: {}".format, notes)])


def create_overlay(root: Path, data: bytes, notes: list[str]) -> list[str]:
    """Create `ai-library.toml` (D8); return the line saying so. Something that took the path
    since it was read is left as it is, without a word; any other failure is a note in `notes`,
    and the install still succeeds."""
    try:
        plan.create(root / overlay.FILE, data, 0o666 & ~plan.current_umask(), root)
    except FileExistsError:
        return []
    except OSError as err:
        notes.append(
            f"couldn't create {overlay.FILE} ({err.strerror or err}); create it by hand if you "
            "want to add skills"
        )
        return []
    return [f"created {overlay.FILE}"]


def manifest_skills(entries: set[str], skills_dir: str) -> frozenset[str]:
    """The skill folders the manifest lists, from its entries under `skills_dir`."""
    prefix = skills_dir + "/"
    return frozenset(
        entry[len(prefix) :].split("/")[0] for entry in entries if entry.startswith(prefix)
    )


def folders(cc: harness.Harness) -> tuple[list[str], list[str]]:
    """The skills folders and the agents folders a manifest entry may be in: Claude Code's and
    the legacy ones."""
    legacy_skills, legacy_agents = LEGACY_DIRS
    return [cc.skills_dir, legacy_skills], [cc.agents_dir, legacy_agents]


def block_edits(root: Path, *, uninstall: bool) -> tuple[list[block.Edit], list[str]]:
    """The ai-library block changes in AGENTS.md and CLAUDE.md, worked out before any write,
    and the notes for the user."""
    agents = block.edited(root, uninstall=uninstall)
    claude, notes = block.claude_edits(root, uninstall=uninstall)
    return ([] if agents is None else [agents]) + claude, notes


def uninstall(root: Path) -> str:
    """Remove what the installer put in `root`; return what was done."""
    cc = harness.load(LIBRARY / HARNESS_TOML)
    had_manifest = os.path.lexists(root / plan.MANIFEST)
    edits, _ = block_edits(root, uninstall=True)  # uninstall adds no import, so no notes
    if not had_manifest and not edits and not os.path.lexists(root / overlay.FILE):
        return (
            f"nothing to uninstall: {plan.escaped(str(root))} has no {plan.MANIFEST}, no "
            f"ai-library block and no {overlay.FILE}"
        )
    try:  # only to tell an untouched ai-library.toml: a broken library still uninstalls
        names = [agent.name for agent in library.validate(LIBRARY, harness.known(cc))]
    except library.LibraryError:
        names = None
    removed = plan.uninstall(root, *folders(cc))
    for edit in edits:
        block.save(edit, root)
    toml = overlay.remove(root, names)
    done = [removed_line(root, removed, edits), *([] if toml is None else [toml])]
    return "\n".join(done)


def removed_line(root: Path, removed: int, edits: list[block.Edit]) -> str:
    """What uninstall removed: the files, and the block in each file it was taken from."""
    if not edits:
        return f"removed {removed} file(s) from {plan.escaped(str(root))}"
    names = ", ".join(
        plan.escaped(os.path.relpath(path, os.path.realpath(root))) for path, _ in edits
    )
    return (
        f"removed {removed} file(s) and the ai-library block in {names} from "
        f"{plan.escaped(str(root))}"
    )


def main(argv: list[str] | None = None, command: str = "install") -> int:
    """Run `command` (install, uninstall or update) with `argv`; return the exit code."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)  # a text stream; a test may swap it
    if reconfigure is not None:
        # A strict stdout in a locale that isn't UTF-8 can't encode every folder name: a line
        # that raised after the work was done made `update` roll back (T45). stderr already
        # writes such a character as an escape; stdout does too.
        reconfigure(errors="backslashreplace")
    if command not in COMMANDS:
        print(
            f"ai-library: unknown command {command!r}; run install, uninstall or update",
            file=sys.stderr,
        )
        return 2
    args = parser(command).parse_args(argv)
    try:
        homes = home_folders()
        root = project_root(args.project, LIBRARY, homes)
        if command == "update":
            if is_home_or_above(LIBRARY, homes):  # update replaces the library folder whole
                raise InstallError(
                    f"{plan.escaped(str(LIBRARY))} is your home folder or a folder above it, and "
                    "update replaces that folder whole; nothing changed"
                )
            done = update.update(LIBRARY, args.version, root)
        else:
            done = uninstall(root) if command == "uninstall" else install(root)
    except (
        InstallError,
        update.UpdateError,
        harness.HarnessError,
        library.LibraryError,
        plan.PlanError,
        block.BlockError,
        overlay.OverlayError,
        overlay.CountError,
    ) as err:
        print(f"ai-library: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(
            f"ai-library: cannot read or write {plan.escaped(str(err.filename or 'a file'))}: "
            f"{err.strerror}",
            file=sys.stderr,
        )
        return 2
    for line in done.split("\n"):
        print(f"ai-library: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[2:], sys.argv[1] if len(sys.argv) > 1 else ""))
