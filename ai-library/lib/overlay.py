"""Read and check the consumer's `ai-library.toml`: the skills a project adds to this library's
agents (SPEC-v0.11.0.md D1 and D2); and the library's `ai-library.defaults.toml`, the plugin
skills it adds itself, by the same format rules (SPEC-v0.12.0.md D1, see `defaults`).

The file holds one table, `[agents]`; each agent's table holds only `skills`, a list of `name`
or `plugin:name`. Every problem is collected, so one run names them all, each name escaped.
The checks, in order:

- the path, with lstat, before anything is opened: no entry is no overlay; a folder, a special
  file (a named pipe would block a read), a dangling link or a link out of the project is
  refused; a link to a file inside the project is read through;
- the TOML (UTF-8, `tomllib`), then the shape and the types;
- each name through `library.skill_format` before it is joined to any path;
- a plain name must be this library's skill or the project's own: a real folder
  `<root>/<skills_dir>/<name>/` inside the project, holding a regular `SKILL.md`, that the
  manifest doesn't list (a skill a release dropped is still installed until this run removes it);
  a `plugin:name` is checked for its form only: nothing outside the project is read;
- no name twice in one list;
- an agent the library doesn't ship: a note when its list is empty, a refusal when it lists
  skills, which would otherwise be dropped without a word.

`counted` then checks every shipped agent, with or without the file: at most 32 distinct skills
across its own, the defaults and the file's (SPEC-v0.12.0.md D2), since Claude Code preloads only
the first 32.

Standard library only (CONSTRAINTS.md, Stdlib only).
"""

import os
import stat
import tomllib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import library

FILE = "ai-library.toml"
DEFAULTS_FILE = "ai-library.defaults.toml"  # in the library folder, beside harness.toml
MAX_SKILLS = 32  # Claude Code preloads the first 32 distinct skills of an agent
# The head of the file install creates (D8). Its bytes, with the tables below it, are a contract
# across releases: uninstall deletes only a file equal to them (D6).
HEADER = (
    "# ai-library.toml: skills this project adds to ai-library's agents.\n"
    "# Add a skill to an agent's list: `name` for a skill in .claude/skills/, or\n"
    "# `plugin:name` for an installed plugin's skill (not checked: the agent names a\n"
    "# missing one in its report). Then run ai-library/install again.\n"
)

Skills = dict[str, tuple[str, ...]]  # agent -> the skills the file adds, in its order
Result = tuple[Skills, list[str], bytes | None]  # the skills, the notes, the bytes parsed


class OverlayError(Exception):
    """`file` (`ai-library.toml` or `ai-library.defaults.toml`) is refused: every problem.
    Exit code 2."""

    def __init__(self, file: str, problems: list[str]) -> None:
        super().__init__(f"{file} is invalid:\n  " + "\n  ".join(problems))
        self.problems = problems


class CountError(Exception):
    """An agent would have more than MAX_SKILLS distinct skills after the merge. Exit code 2."""


@dataclass(frozen=True)
class Lookup:
    """Where a plain skill name may be found: the library, or the project's own skills."""

    root: Path
    skills_dir: str
    library_skills: frozenset[str]
    manifest_skills: frozenset[str]  # every skill folder the manifest lists: installed, not own

    def has(self, skill: str) -> bool:
        """Whether a plain name that passed the format rule is a library or a project skill."""
        return skill in self.library_skills or self.project_skill(skill)

    def project_skill(self, skill: str) -> bool:
        """A real folder inside the project, with a regular SKILL.md, not the manifest's."""
        if skill in self.manifest_skills:
            return False
        folder = self.root / self.skills_dir / skill
        real_root = Path(os.path.realpath(self.root))
        if real_root not in Path(os.path.realpath(folder)).parents:
            return False
        return real_folder(folder) and regular(folder / "SKILL.md")


def real_folder(path: Path) -> bool:
    """A folder that isn't a symlink."""
    return not path.is_symlink() and path.is_dir()


def regular(path: Path) -> bool:
    """A regular file, not a symlink, read with lstat."""
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except OSError:
        return False


def read(
    root: Path,
    skills_dir: str,
    agents: list[library.Agent],
    library_skills: frozenset[str],
    manifest_skills: frozenset[str],
) -> Result:
    """The skills `<root>/ai-library.toml` adds to each library agent it names, the notes for
    the user, and the bytes it parsed; `({}, [], None)` with no file. OverlayError names every
    problem. `manifest_skills` are the skill folders the project's manifest lists."""
    data = file_bytes(root)
    if data is None:
        return {}, [], None
    tables, problems = agent_tables(parsed(data, FILE))
    lookup = Lookup(root, skills_dir, library_skills, manifest_skills)
    own = {agent.name: agent.skills for agent in agents}
    skills: Skills = {}
    notes: list[str] = []
    for name, table in tables.items():
        added, found, note = agent_skills(name, table, own, lookup)
        problems += found
        notes += note
        if added is not None:
            skills[name] = added
    if problems:
        raise OverlayError(FILE, problems)
    return skills, notes, data


def defaults(library_dir: Path) -> Skills:
    """The plugin skills the library adds to each agent its `ai-library.defaults.toml` names, in
    the file's order. The file ships with the library, so a missing or broken one is a broken
    library: OverlayError names every problem. It must be a regular file, checked with lstat
    before it is opened: never a link, a folder or a special file. The shape and each name are
    checked by the overlay's rules; that each name is a `plugin:name` and each agent a shipped
    one is held by a test of the shipped file, as for harness.toml (SPEC-v0.12.0.md D1)."""
    path = library_dir / DEFAULTS_FILE
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        raise OverlayError(DEFAULTS_FILE, ["it is missing from the library folder"]) from None
    if not stat.S_ISREG(mode):
        raise OverlayError(
            DEFAULTS_FILE, ["it is a link, a folder or a special file, not a regular file"]
        )
    tables, problems = agent_tables(parsed(path.read_bytes(), DEFAULTS_FILE))
    skills: Skills = {}
    for name, table in tables.items():
        where = f"agents.{library.escaped(name)}"
        items, found = skill_items(where, table)
        problems += found + name_problems(where, items, library.skill_format)
        skills[name] = tuple(item for item in items if isinstance(item, str))
    if problems:
        raise OverlayError(DEFAULTS_FILE, problems)
    return skills


def file_bytes(root: Path) -> bytes | None:
    """The file's bytes, or None when nothing is at the path. Checked before it is opened."""
    path = root / FILE
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(mode):
        mode = linked_mode(root, path)
    if not stat.S_ISREG(mode):
        raise OverlayError(FILE, ["it is a folder or a special file, not a regular file"])
    return path.read_bytes()


def linked_mode(root: Path, link: Path) -> int:
    """The mode of the file a link leads to, once it is inside the project."""
    real = Path(os.path.realpath(link))
    if Path(os.path.realpath(root)) not in real.parents:
        raise OverlayError(
            FILE, [f"it links outside the project (to {library.escaped(str(real))})"]
        )
    try:
        return real.stat().st_mode
    except OSError:
        raise OverlayError(FILE, ["it is a link to a missing file or a link loop"]) from None


def parsed(data: bytes, file: str) -> dict[str, object]:
    """The TOML document of `file`'s bytes `data`."""
    try:
        return tomllib.loads(data.decode("utf-8"))
    except UnicodeDecodeError:
        raise OverlayError(file, ["it is not UTF-8 text"]) from None
    except (tomllib.TOMLDecodeError, ValueError, RecursionError) as err:
        # ValueError: an integer past Python's digit limit; RecursionError: arrays nested deep
        raise OverlayError(file, [f"it is not valid TOML: {library.escaped(str(err))}"]) from None


def agent_tables(document: dict[str, object]) -> tuple[dict[str, dict[str, object]], list[str]]:
    """Each agent's table under `[agents]`, and the problems of the document's shape."""
    problems = [
        f"{library.literal(key)} is not allowed at the top level: the file holds only [agents]"
        for key in document
        if key != "agents"
    ]
    agents = document.get("agents", {})
    if not isinstance(agents, dict):
        return {}, [*problems, "agents must be a table: [agents.<name>]"]
    tables: dict[str, dict[str, object]] = {}
    for name, table in cast(dict[str, object], agents).items():
        if isinstance(table, dict):
            tables[name] = cast(dict[str, object], table)
        else:
            problems.append(f"agents.{library.escaped(name)} must be a table with a skills list")
    return tables, problems


def agent_skills(
    name: str, table: dict[str, object], own: dict[str, tuple[str, ...]], lookup: Lookup
) -> tuple[tuple[str, ...] | None, list[str], list[str]]:
    """One agent's added skills (None for an agent the library doesn't ship), its problems and
    its notes."""
    where = f"agents.{library.escaped(name)}"
    items, problems = skill_items(where, table)
    problems += name_problems(where, items, lambda skill: name_rule(skill, lookup))
    added = tuple(item for item in items if isinstance(item, str))
    if name not in own:
        if items:
            return None, [*problems, f"{where}: is not an agent this library ships"], []
        note = f"{FILE} names {library.literal(name)}, which this library doesn't ship"
        return None, problems, [f"{note}; its empty table is ignored"]
    return added, problems, []


def counted(agents: list[library.Agent], defaults: Skills, added: Skills) -> None:
    """Refuse, naming every such agent and each source's count, an agent whose own skills, the
    library's `defaults` and the project's `added` hold more than MAX_SKILLS distinct names.
    Every shipped agent is counted, whether or not either file names it."""
    problems: list[str] = []
    for agent in agents:
        sources = (agent.skills, defaults.get(agent.name, ()), added.get(agent.name, ()))
        if (
            count := len(dict.fromkeys(name for source in sources for name in source))
        ) > MAX_SKILLS:
            own, default, extra = (len(source) for source in sources)
            problems.append(
                f"agents.{agent.name}: {count} distinct skills: {own} its own, {default} from "
                f"{DEFAULTS_FILE}, {extra} from {FILE}; Claude Code loads only the first "
                f"{MAX_SKILLS}"
            )
    if problems:
        raise CountError("too many skills for Claude Code to load:\n  " + "\n  ".join(problems))


def skill_items(where: str, table: dict[str, object]) -> tuple[list[object], list[str]]:
    """The items of an agent's `skills` list, and the problems of its table's shape."""
    problems = [
        f"{where}: {library.literal(key)} is not allowed: an agent's table holds only skills"
        for key in table
        if key != "skills"
    ]
    skills = table.get("skills", [])
    if not isinstance(skills, list):
        return [], [*problems, f"{where}: skills must be a list of strings"]
    return cast(list[object], skills), problems


def name_problems(where: str, items: list[object], rule: Callable[[str], str | None]) -> list[str]:
    """The problems of each item: not a string, why `rule` refuses it, listed twice."""
    found = [
        f"{where}: skills item {library.escaped(repr(item))} is not a string"
        for item in items
        if not isinstance(item, str)
    ]
    names = [item for item in items if isinstance(item, str)]
    unique = dict.fromkeys(names)
    found += [f"{where}: skills: {why}" for name in unique if (why := rule(name))]
    return found + [
        f"{where}: skills lists {library.literal(name)} twice"
        for name in unique
        if names.count(name) > 1
    ]


def name_rule(skill: str, lookup: Lookup) -> str | None:
    """Why one name is refused: its format first, before any path is joined, then where it is
    found. A `plugin:name` is checked for its form only."""
    if rule := library.skill_format(skill):
        return rule
    if ":" in skill or lookup.has(skill):
        return None
    return (
        f"{library.literal(skill)} is neither a skill of this library nor a project skill "
        f"({lookup.skills_dir}/{skill}/SKILL.md)"
    )


def created(names: Iterable[str]) -> bytes:
    """The file install creates when none is there (D8): the header, then an empty table for
    each agent, in name order, one blank line before each. The names are library agent names
    (`library.NAME`), so each is a bare TOML key."""
    tables = "".join(f"\n[agents.{name}]\nskills = []\n" for name in sorted(names))
    return (HEADER + tables).encode()


def appended(data: bytes, names: Iterable[str]) -> tuple[list[str], bytes | None]:
    """The library agents `names` that the file's bytes `data` (which `read` accepted) has no
    table for, in name order, and the file with an empty table appended for each (D8): every
    byte kept, a line end added first when the last line has none, the file's line end (CRLF
    when its first line ends in CRLF). None when nothing is missing, or when the new text
    wouldn't parse (an inline `agents = {…}` can't be extended)."""
    present = cast(dict[str, object], parsed(data, FILE).get("agents", {}))
    missing = sorted(set(names) - present.keys())
    if not missing:
        return [], None
    first, found, _ = data.partition(b"\n")
    nl = "\r\n" if found and first.endswith(b"\r") else "\n"
    head = data + nl.encode() if data and not data.endswith(b"\n") else data
    new = head + "".join(f"{nl}[agents.{name}]{nl}skills = []{nl}" for name in missing).encode()
    try:
        parsed(new, FILE)
    except OverlayError:
        return missing, None
    return missing, new


def remove(root: Path, names: Iterable[str] | None) -> str | None:
    """Uninstall's handling of the file (D6): delete a regular file whose bytes equal what this
    release creates for the agents `names`, keep anything else with a note. None when nothing is
    at the path. A link, a folder or a special file is never opened; with `names` None (the
    library couldn't be read) the file is kept. No byte of the file is ever changed."""
    path = root / FILE
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if kept := why_kept(path, mode, names):
        return f"note: kept {FILE}: {kept}"
    path.unlink()
    return f"deleted {FILE}"


def why_kept(path: Path, mode: int, names: Iterable[str] | None) -> str | None:
    """Why uninstall keeps the file at `path` (its lstat `mode`), or None to delete it."""
    if not stat.S_ISREG(mode):
        return "it is a link, a folder or a special file, not the file install creates"
    if names is None:
        return "this library's agents couldn't be read to tell whether you edited it"
    if path.read_bytes() != created(names):
        return "it differs from the file install creates"
    return None
