"""Read and validate the library's skills before anything is written (SPEC Installer behaviour 3).

Every problem is collected, so one run names them all, each as `<file>: <rule>` relative to the
library. After a clean validation, `skills/` holds only skill folders, and every skill holds only
regular files and folders: no symlinks, no special files.

Frontmatter is read without a YAML library (the standard library has none): the UTF-8 text
(a BOM is fine) must start with a `---` line and close with another. Inside, top-level
`key: value` lines, with plain, single- or double-quoted values, and a folded (`>`) or literal
(`|`) value continued on indented lines, with or without a chomping or indent indicator (`>-`,
`|+`, `>2`). Not read: a comment after a value (`name: x  # note` keeps the comment), and a plain
value continued on the next lines (only its first line counts). Indented lines under any other
key are skipped, except the `- item` lines of a list. A list is a one-line `[a, b]` or indented
`- item` lines, blank lines between them allowed (`tools`, and later `skills`).

Agents (`agents/<name>.md`) follow the same name and description rules, and must list their
`tools` as categories `harness.toml` knows, a known `tier` and `effort` if they have them
(SPEC Installer behaviour 3, SPEC-v0.9.0.md D1), and a `max-turns` in ASCII digits if they have
one (SPEC-v0.12.0.md D4). An agent's frontmatter holds only lines this
reader understands (`key: value`, indented under a key, blank, `#` comments; no tab indentation,
no `\r` inside a line) and no quote or bracket left open on a key's line: anything else could make
Claude Code read `tools` differently from the installer, and an agent without `tools` gets every
tool there. `model` is not a neutral key: rendering writes it from `tier`, and maps `effort` to
Claude Code's level in place.

It also holds the rule for how a name is shown on the terminal (`escaped`), which `plan`
re-exports for the commands.

Standard library only (CONSTRAINTS.md, Stdlib only).
"""

import os
import re
import unicodedata
from dataclasses import dataclass, field, replace
from pathlib import Path

NAME = re.compile(r"[a-z0-9][a-z0-9-]*")  # always used with fullmatch
KEY_LINE = re.compile(r"^([A-Za-z_][\w-]*):[ \t]*(.*)$")
FENCE = "---"
BLOCK = {">": " ", "|": "\n"}  # a block value's marker -> how its lines are joined
TURNS = re.compile(r"[1-9][0-9]*")  # fullmatch; ASCII only, as `int` and `isdigit` are not
BLOCK_HEADER = re.compile(r"^[>|][+-]?[0-9]?[+-]?$")  # `>`, `>-`, `|+`, `>2`, `|2-`...
# the keys harness.render rewrites (skills is kept as written): each may be set only once
RENDERED = ("tools", "tier", "effort", "max-turns", "skills")
OPEN = "opens a quote or bracket it doesn't close on the same line"
STRAY = "is not `key: value`, an indented line under a key, or a comment"
PAIRS = {'"': '"', "'": "'", "[": "]", "{": "}"}  # what a one-line value must close
LIST_ITEM = re.compile(r"^[ \t]+-[ \t]+(.*?)[ \t\r]*$")  # an indented `- item` line


@dataclass(frozen=True)
class Known:
    """What an agent may name: tool categories, tiers and effort levels (harness.toml), and this
    library's skills (filled in by `validate`)."""

    categories: tuple[str, ...]
    tiers: tuple[str, ...]
    efforts: tuple[str, ...]
    skills: frozenset[str] = field(default_factory=frozenset[str])


@dataclass(frozen=True)
class Agent:
    """A validated agent from agents/<name>.md, still in the neutral format."""

    name: str
    tools: tuple[str, ...]  # categories, in the order the file lists them
    tier: str | None
    effort: str | None
    max_turns: str | None  # `[1-9][0-9]*`, rendered as Claude Code's `maxTurns`
    skills: tuple[str, ...]  # `name` or `plugin:name`, in the order the file lists them
    text: str  # the whole file, without a BOM


class LibraryError(Exception):
    """The library is invalid: every problem, each `<file>: <rule>`. Exit code 2."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("the library is invalid:\n  " + "\n  ".join(problems))
        self.problems = problems


def frontmatter_end(lines: list[str]) -> int:
    """The index of the line that closes the frontmatter, or 0 when there is none."""
    fences = [line.rstrip() == FENCE for line in lines]  # a CRLF line's "\r" goes with rstrip()
    return fences.index(True, 1) if fences[0] and True in fences[1:] else 0


def key_of(line: str) -> str | None:
    """The key a top-level `key: value` line sets."""
    match = KEY_LINE.match(line)
    return match[1] if match else None


def frontmatter_lines(text: str) -> list[str] | None:
    """The lines between the fences, or None when there is no frontmatter (or it never closes)."""
    lines = text.split("\n")
    end = frontmatter_end(lines)
    return lines[1:end] if end else None


def frontmatter(text: str) -> dict[str, str] | None:
    """The top-level keys of `text`'s frontmatter, or None when it has none (or never closes)."""
    body = frontmatter_lines(text)
    if body is None:
        return None
    keys: dict[str, str] = {}
    for index, line in enumerate(body):
        if match := KEY_LINE.match(line):
            keys[match[1]] = value(match[2].strip(), body[index + 1 :])
    return keys


def listed(body: list[str], key: str) -> list[str] | None:
    """`key`'s list: `[a, b]` on its line, or the indented `- item` lines below it. None when
    the value is not a list: a plain value, an empty item, or an indented line that isn't an
    item. Items may be quoted."""
    index = next(i for i, line in enumerate(body) if key_of(line) == key)
    raw = body[index].split(":", 1)[1].strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1]
        items = [value(item.strip(), []) for item in inner.split(",")] if inner.strip() else []
    elif raw:
        return None
    else:
        items = indented_items(body[index + 1 :])
    return None if "" in items else items


def indented_items(following: list[str]) -> list[str]:
    """The items of the indented lines after a key; a line that isn't `- item` gives ""."""
    items: list[str] = []
    for line in following[: value_end(following, 0, len(following))]:
        if line.strip():
            match = LIST_ITEM.match(line)
            items.append(value(match[1], []) if match else "")
    return items


def value_end(lines: list[str], start: int, stop: int) -> int:
    """The index after the indented lines of a value that begins at `lines[start]` (or after
    it), blank lines between them included; blank lines after the last one are not part of it.
    Shared by the reader and `harness.render`, so both see the same lines as the value."""
    index = start
    while index < stop and (not lines[index].strip() or lines[index][:1].isspace()):
        index += 1
    while index > start and not lines[index - 1].strip():
        index -= 1
    return index


def value(raw: str, following: list[str]) -> str:
    """A key's value: unquoted, or joined from the indented lines of a `>` or `|` block."""
    if BLOCK_HEADER.match(raw):
        block: list[str] = []
        for line in following:
            if line and not line[0].isspace():
                break
            block.append(line.strip())
        return BLOCK[raw[0]].join(line for line in block if line)
    if len(raw) > 1 and raw[0] == raw[-1] and raw[0] in "'\"":
        return raw[1:-1]
    return raw


def validate(library: Path, known: Known) -> list[Agent]:
    """The library's agents, once every skill and agent is valid; otherwise LibraryError naming
    every problem in both."""
    agents, agent_found = read_agents(library, replace(known, skills=skill_names(library)))
    if found := skills_problems(library) + agent_found:
        raise LibraryError(found)
    return agents


def skill_names(library: Path) -> frozenset[str]:
    """The skill folders in `<library>/skills/` (real folders only), which agents may name.
    A symlinked `skills/` itself is refused by `skills_problems`."""
    skills = library / "skills"
    if not skills.is_dir():
        return frozenset()
    return frozenset(e.name for e in skills.iterdir() if e.is_dir() and not e.is_symlink())


def skills_problems(library: Path) -> list[str]:
    """Every problem in `<library>/skills/`."""
    skills = library / "skills"
    if skills.is_symlink():
        return ["skills: is a symlink"]
    found: list[str] = []
    for entry in sorted(skills.iterdir()) if skills.is_dir() else []:
        found += skill_problems(entry, library)
    return found


def skill_problems(folder: Path, library: Path) -> list[str]:
    """The problems of one entry in `skills/`: its files, then its SKILL.md."""
    name = shown(folder, library)
    if folder.is_symlink():
        return [f"{name}: is a symlink"]
    if not folder.is_dir():
        hint = " (macOS Finder makes it: delete it)" if folder.name == ".DS_Store" else ""
        return [f"{name}: is not a skill folder{hint}"]
    if not readable(folder):
        return [f"{name}: can't be read"]
    found = [
        problem for path in sorted(folder.rglob("*")) if (problem := file_problem(path, library))
    ]
    return found + skill_md_check(folder, name, library)


def skill_md_check(folder: Path, name: str, library: Path) -> list[str]:
    """A skill's SKILL.md: missing, or its frontmatter rules. A symlinked one is reported by
    `file_problem` and never read through."""
    skill_md = folder / "SKILL.md"
    if skill_md.is_symlink():
        return []
    if not skill_md.is_file():
        return [f"{name}: has no SKILL.md"]
    return skill_md_problems(skill_md, folder.name, library)


def file_problem(path: Path, library: Path) -> str | None:
    """The first problem of one path inside a skill: the installer copies regular files only,
    lists each in the manifest by name (one per line, UTF-8), and must see every folder."""
    link = path.is_symlink()
    checks = [
        (not plain_name(path.name), "has a control character or a non-UTF-8 byte in its name"),
        (link, "is a symlink"),
        (not link and not (path.is_file() or path.is_dir()), "is not a regular file or folder"),
        (not link and path.is_dir() and not readable(path), "can't be read"),
    ]
    return next((f"{shown(path, library)}: {rule}" for bad, rule in checks if bad), None)


def plain_name(name: str) -> bool:
    """A file name the manifest can hold: valid UTF-8, no control characters."""
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:  # a byte that isn't UTF-8, kept by Python as a surrogate
        return False
    return not any(unicodedata.category(char) == "Cc" for char in name)  # a control character


def readable(folder: Path) -> bool:
    """Whether a folder can be listed: glob silently skips one it can't read."""
    return os.access(folder, os.R_OK | os.X_OK)


# The categories `escaped` writes out. `Cn` (unassigned) follows the running Python's Unicode
# version: a character assigned since then shows as `\uXXXX`, which is safe, only less readable.
ESCAPED = frozenset({"Cc", "Cs", "Cf", "Zl", "Zp", "Co", "Cn"})
LAST_BMP = 0xFFFF  # beyond it, `\UXXXXXXXX`
FILLERS = frozenset("\u115f\u1160\u3164\uffa0")  # Hangul fillers: letters (Lo) that print blank
# Other characters that print blank (U+2800, U+13441, U+13442, U+1D159) or change only the one
# before them (combining and variation marks, Mn): default-ignorable or blank, not in `ESCAPED`.
BLANKS = frozenset(
    "\u034f\u17b4\u17b5\u180b\u180c\u180d\u180f\u2800\U00013441\U00013442\U00016fe4\U0001d159"
    + "".join(map(chr, range(0xFE00, 0xFE10)))  # variation selectors 1-16
    + "".join(map(chr, range(0xE0100, 0xE01F0)))  # variation selectors 17-256
)


def written_out(char: str) -> bool:
    """Whether `escaped` writes `char` out: its category is in `ESCAPED`, it is a space separator
    (Zs) other than U+0020, or it is a filler or in `BLANKS`."""
    category = unicodedata.category(char)
    return (
        category in ESCAPED
        or (category == "Zs" and char != " ")
        or char in FILLERS
        or char in BLANKS
    )


def escaped(text: str) -> str:
    """`text` with each control character (category Cc, C1 included), each lone surrogate (a
    file-name byte that isn't UTF-8, category Cs), each format character (Cf, such as a
    right-to-left override or a zero-width space, which can reorder or hide part of a line), each
    line or paragraph separator (Zl, Zp), each private-use or unassigned code point (Co, Cn,
    which a terminal shows as nothing or a box), each space separator (Zs) but U+0020, each Hangul
    filler and each of `BLANKS` (which print blank, or change only the character before them)
    written the way `repr` writes that character alone (`\\x1b`, `\\udc9b`, `\\u202e`, `\\xa0`),
    and one `repr` leaves as it is (a filler, a blank) as `\\uXXXX`, or `\\UXXXXXXXX` beyond the
    BMP; the rest, backslashes too, is left as it is, so ordinary text prints unchanged."""
    return "".join(written_form(char) if written_out(char) else char for char in text)


def written_form(char: str) -> str:
    """One written-out character, as `repr` writes it, or as its code point where `repr` leaves
    it as it is."""
    shown = repr(char)[1:-1]
    if shown != char:
        return shown
    return f"\\u{ord(char):04x}" if ord(char) <= LAST_BMP else f"\\U{ord(char):08x}"


def literal(value: str) -> str:
    """`value` quoted as `repr` quotes it, with what `repr` leaves raw but `escaped` writes out
    (the Hangul fillers, `BLANKS`) escaped too: a quoted name in a message can't hide part of
    itself."""
    return escaped(repr(value))


def shown(path: Path, library: Path) -> str:
    """`path` relative to the library, printed escaped (`escaped`): whatever bytes or control
    characters its name holds, the message can't drive the terminal or disguise itself."""
    return escaped(path.relative_to(library).as_posix())


def skill_md_problems(skill_md: Path, folder: str, library: Path) -> list[str]:
    """The frontmatter rules of one SKILL.md."""
    name = shown(skill_md, library)
    try:
        keys = frontmatter(skill_md.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        return [f"{name}: is not valid UTF-8"]
    if keys is None:
        return [f"{name}: has no frontmatter"]
    return [f"{name}: {rule}" for rule in identity_problems(keys, folder, "folder name")]


def identity_problems(keys: dict[str, str], stem: str, what: str) -> list[str]:
    """The `name` and `description` rules a skill and an agent share."""
    found: list[str] = []
    item = keys.get("name", "")
    if not item:
        found.append("name is missing")
    elif not NAME.fullmatch(item):
        found.append(f"name {literal(item)} must match ^{NAME.pattern}$")
    elif item != stem:
        found.append(f"name {literal(item)} is not the {what} {literal(stem)}")
    if not keys.get("description", "").strip():
        found.append("description is empty")
    return found


def read_agents(library: Path, known: Known) -> tuple[list[Agent], list[str]]:
    """The agents in `<library>/agents/`, and every problem found in them."""
    folder = library / "agents"
    if folder.is_symlink():
        return [], ["agents: is a symlink"]
    agents: list[Agent] = []
    found: list[str] = []
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        result = read_agent(path, library, known)
        if isinstance(result, Agent):
            agents.append(result)
        else:
            found += result
    return agents, found


def read_agent(path: Path, library: Path, known: Known) -> Agent | list[str]:
    """One entry of `agents/`: the agent, or its problems."""
    name = shown(path, library)
    if problem := agent_file_problem(path):
        return [f"{name}: {problem}"]
    try:  # bytes, not text mode: text mode turns "\r\n" and a lone "\r" into "\n"
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        return [f"{name}: is not valid UTF-8"]
    return parse_agent(text, path.stem, name, known)


def agent_file_problem(path: Path) -> str | None:
    """Why an entry of `agents/` is not an agent file the installer reads."""
    if path.is_symlink():
        return "is a symlink"
    if path.is_file() and path.suffix == ".md":
        return None
    hint = " (macOS Finder makes it: delete it)" if path.name == ".DS_Store" else ""
    return f"is not an agent file: agents/ holds only <name>.md files{hint}"


def parse_agent(text: str, stem: str, name: str, known: Known) -> Agent | list[str]:
    """The agent in `text` (an `agents/<stem>.md` shown as `name`), or its problems."""
    body = frontmatter_lines(text)
    keys = frontmatter(text)
    if body is None or keys is None:
        return [f"{name}: has no frontmatter"]
    if shaped := shape_problems(body):  # the other rules can't trust a reading of these lines
        return [f"{name}: {rule}" for rule in shaped]
    rules = [
        *identity_problems(keys, stem, "file name"),
        *tools_problems(keys, body, known),
        *tier_problems(keys, known),
        *effort_problems(keys, known),
        *max_turns_problems(keys),
        *agent_skills_problems(keys, body, known),
        *(
            f"{key} is set twice"
            for key in RENDERED
            if [key_of(line) for line in body].count(key) > 1
        ),
    ]
    if rules:
        return [f"{name}: {rule}" for rule in rules]
    tools = tuple(listed(body, "tools") or ())
    skills = tuple(listed(body, "skills") or ()) if "skills" in keys else ()
    return Agent(
        name=stem,
        tools=tools,
        tier=keys.get("tier"),
        effort=keys.get("effort"),
        max_turns=keys.get("max-turns"),
        skills=skills,
        text=text,
    )


def tools_problems(keys: dict[str, str], body: list[str], known: Known) -> list[str]:
    """An agent's `tools`: required, a non-empty list, each a known category, none twice."""
    categories = ", ".join(known.categories)
    if "tools" not in keys:
        return [f"tools is missing: list the categories it needs ({categories})"]
    tools = listed(body, "tools")
    if not tools:
        return [
            "tools must be a non-empty list, [a, b] or indented `- item` lines "
            "(in Claude Code an agent without tools gets every tool)"
        ]
    unique = dict.fromkeys(tools)
    unknown = [f"tools: unknown category {literal(tool)} (known: {categories})" for tool in unique]
    return [
        *(rule for tool, rule in zip(unique, unknown, strict=True) if tool not in known.categories),
        *(f"tools lists {literal(tool)} twice" for tool in unique if tools.count(tool) > 1),
    ]


def agent_skills_problems(keys: dict[str, str], body: list[str], known: Known) -> list[str]:
    """An agent's `skills`, if set: a list of `name` (a skill in this library) or `plugin:name`
    (only its form can be checked), none twice."""
    if "skills" not in keys:
        return []
    skills = listed(body, "skills")
    if skills is None:
        return ["skills must be a list, [a, b] or indented `- item` lines"]
    unique = dict.fromkeys(skills)
    return [
        *(rule for skill in unique if (rule := skill_rule(skill, known.skills))),
        *(f"skills lists {literal(skill)} twice" for skill in unique if skills.count(skill) > 1),
    ]


def skill_rule(skill: str, available: frozenset[str]) -> str | None:
    """Why one `skills` entry is invalid, if it is."""
    if rule := skill_format(skill):
        return f"skills: {rule}"
    if ":" not in skill and skill not in available:
        return f"skills: {literal(skill)} is not a skill in skills/"
    return None


def skill_format(skill: str) -> str | None:
    """Why a skill name isn't `name` or `plugin:name`, each part `NAME`, if it isn't. It rules out
    `/`, `..`, spaces, commas, brackets, `#` and line ends, so a name that passes is safe to join
    to a path or to write on a frontmatter line."""
    parts = skill.split(":")
    if len(parts) > 2 or not all(NAME.fullmatch(part) for part in parts):  # noqa: PLR2004 - plugin and name
        return f"{literal(skill)} must be name or plugin:name (each part ^{NAME.pattern}$)"
    return None


def tier_problems(keys: dict[str, str], known: Known) -> list[str]:
    """An agent's `tier`, if set: one harness.toml knows. `model` is the harness's key."""
    tiers = ", ".join(known.tiers) or "none"
    found = [f"model is set from tier ({tiers}): remove the model line"] if "model" in keys else []
    tier = keys.get("tier")
    if tier is not None and tier not in known.tiers:
        found.append(f"tier {literal(tier)} is unknown (known: {tiers})")
    return found


def effort_problems(keys: dict[str, str], known: Known) -> list[str]:
    """An agent's `effort`, if set: a level harness.toml knows."""
    effort = keys.get("effort")
    if effort is None or effort in known.efforts:
        return []
    return [f"effort {literal(effort)} is unknown (known: {', '.join(known.efforts) or 'none'})"]


def max_turns_problems(keys: dict[str, str]) -> list[str]:
    """An agent's `max-turns`, if set: a positive whole number in ASCII digits (SPEC-v0.12.0.md
    D4)."""
    turns = keys.get("max-turns")
    if turns is None or TURNS.fullmatch(turns):
        return []
    return [f"max-turns {literal(turns)} must be a positive whole number in digits (1, 2, ...)"]


def shape_problems(body: list[str]) -> list[str]:
    """Agent frontmatter lines this reader doesn't understand. Line numbers count from the
    opening `---` (line 1)."""
    found: list[str] = []
    seen_key = False
    for number, line in enumerate(body, start=2):
        if problem := line_problem(line, seen_key):
            found.append(f"frontmatter line {number} {problem}")
        seen_key = seen_key or KEY_LINE.match(line) is not None
    return found


def line_problem(line: str, seen_key: bool) -> str | None:
    """Why one frontmatter line could make a YAML parser read the agent differently: a line
    break this reader doesn't split on, a tab YAML refuses, a quote or bracket that runs on to
    the next lines, or a line that is no key, no value under a key and no comment."""
    indent = line[: len(line) - len(line.lstrip())]
    match = KEY_LINE.match(line)
    stray = match is None and bool(line.strip()) and not line.startswith("#")
    checks = [
        ("\r" in line[:-1], "has a carriage return inside it (YAML reads it as a line break)"),
        ("\t" in indent, "is indented with a tab (YAML refuses tabs in indentation)"),
        (match is not None and open_value(match[2].strip()), OPEN),
        (line.startswith("- "), "is a `- item` at the left margin: indent it under its key"),
        (stray and (not indent or not seen_key), STRAY),
    ]
    return next((rule for bad, rule in checks if bad), None)


def open_value(raw: str) -> bool:
    """A value that opens a quote or bracket it doesn't close on its line (`"x`, `[a,`, `{`)."""
    return bool(raw) and raw[0] in PAIRS and raw[1:][-1:] != PAIRS[raw[0]]
