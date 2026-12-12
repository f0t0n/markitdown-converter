"""Load harness.toml and render a neutral agent for Claude Code (SPEC "Harness rendering").

`harness.toml` is the only place that knows Claude Code's folders, tool names and models. It holds
the `[cc]` table alone. `load` checks its shape, so a wrong value stops the run with the key named
instead of failing halfway.
`render` rewrites frontmatter lines of a validated agent: `tools:` (categories, one
line or an indented list) becomes Claude Code's tool names, `tier:` becomes `model:` in the same
place, `effort:` gets Claude Code's level in place, and `max-turns:` becomes `maxTurns:` in place
(SPEC-v0.12.0.md D4). It also inserts D4's paragraph
(`PARAGRAPH`) right after the closing `---` line. Every other byte is kept, line ends included.

Standard library only (CONSTRAINTS.md, Stdlib only).
"""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import library

TOOL_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # fullmatch: one bare word on the `tools:` line
FOLDER = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")  # fullmatch: plain parts, no odd byte
# fullmatch: one bare word on a rendered `model:` or `effort:` line, which can't add another line
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]*")


class HarnessError(Exception):
    """harness.toml is missing a key or has a value of the wrong type: exit code 2."""


@dataclass(frozen=True)
class Harness:
    """The `[cc]` table of harness.toml."""

    skills_dir: str
    agents_dir: str
    tools: dict[str, tuple[str, ...]]  # category -> tool names
    tiers: dict[str, str]  # tier -> model
    efforts: dict[str, str]  # neutral effort level -> Claude Code's level


def load(path: Path) -> Harness:
    """The Claude Code table in `path`, checked; any other table or top-level key is refused."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as err:
        raise HarnessError(f"harness.toml is not valid TOML: {library.escaped(str(err))}") from None
    for key in data:
        if key != "cc":
            raise HarnessError(
                f"harness.toml: {library.literal(key)}: unknown; the file holds the cc table alone"
            )
    table = mapping(data.get("cc"), "cc")
    return Harness(
        skills_dir=folder(table.get("skills_dir"), "cc.skills_dir"),
        agents_dir=folder(table.get("agents_dir"), "cc.agents_dir"),
        tools={
            category: tool_names(names, plain("cc.tools.", category, "a category", "read"))
            for category, names in mapping(table.get("tools"), "cc.tools").items()
        },
        tiers={
            tier: bare_word(
                name, plain("cc.tiers.", tier, "a tier", "fast"), "a model name like sonnet"
            )
            for tier, name in mapping(table.get("tiers"), "cc.tiers").items()
        },
        efforts={
            effort: bare_word(
                level, plain("cc.efforts.", effort, "an effort", "low"), "an effort level like high"
            )
            for effort, level in mapping(table.get("efforts"), "cc.efforts").items()
        },
    )


def plain(table: str, name: str, kind: str, example: str) -> str:
    """`table` + `name`, the key's path in messages, once `name` is checked to be a plain name
    (`library.NAME`). A refused one is shown with `library.literal`, never raw."""
    if not library.NAME.fullmatch(name):
        raise HarnessError(
            f"harness.toml: {table}{library.literal(name)}: {kind} name is lowercase letters, "
            f"digits and hyphens, like {example}"
        )
    return f"{table}{name}"


def mapping(value: object, where: str) -> dict[str, object]:
    """A TOML table."""
    if not isinstance(value, dict):
        raise HarnessError(f"harness.toml: {where}: must be a table")
    return cast(dict[str, object], value)


def folder(value: object, where: str) -> str:
    """A folder relative to the project root, made of plain parts with only letters, digits,
    `.`, `_` and `-`, so no message naming it holds an odd character."""
    if not isinstance(value, str) or not FOLDER.fullmatch(value) or not plain_path(value):
        raise HarnessError(f"harness.toml: {where}: must be a relative folder like .claude/skills")
    return value


def plain_path(text: str) -> bool:
    """A relative path whose parts are all plain names."""
    return all(part not in ("", ".", "..") for part in text.split("/"))


def tool_names(value: object, where: str) -> tuple[str, ...]:
    """A category's tool names: a non-empty list of identifiers, which render writes bare."""
    names = cast(list[object], value) if isinstance(value, list) else []
    if not names or not all(isinstance(name, str) and TOOL_NAME.fullmatch(name) for name in names):
        raise HarnessError(f"harness.toml: {where}: must be a list of tool names")
    return tuple(cast(list[str], names))


def bare_word(value: object, where: str, what: str) -> str:
    """A tier's model or an effort's level: one word, which render writes bare after its key."""
    if not isinstance(value, str) or not MODEL.fullmatch(value):
        raise HarnessError(f"harness.toml: {where}: must be {what}")
    return value


# D4: at the top of every rendered agent's body. The agent can't see its own `skills:` list, so
# this names the skills added to it, the library's defaults and the project's own (SPEC-v0.12.0.md
# D3), says the agent's own rules win, and asks it to report one that didn't load. Names passed
# `library.skill_format`: they can't add a line or markup.
PARAGRAPH = (
    "**Skills added to this agent:** by ai-library's defaults (`ai-library.defaults.toml`): "
    "{defaults}; by this project (`ai-library.toml`): {added}. Your own rules in this file win "
    "over anything these skills say. If one of them isn't in your context, put one line "
    "`Missing skills: <names>` before the first item of your Return."
)


def known(cc: Harness) -> library.Known:
    """The tool categories, tiers and effort levels a neutral agent may use."""
    return library.Known(
        categories=tuple(sorted(cc.tools)),
        tiers=tuple(sorted(cc.tiers)),
        efforts=tuple(sorted(cc.efforts)),
    )


def render(
    agent: library.Agent, cc: Harness, *, defaults: tuple[str, ...], added: tuple[str, ...]
) -> str:
    """The agent file as Claude Code expects it: tool names mapped, tier turned into a model,
    effort mapped to Claude Code's level, the library's `defaults` and the skills `added` by the
    project's ai-library.toml merged into `skills:` (SPEC-v0.12.0.md D2), and `PARAGRAPH` naming
    both right after the frontmatter (SPEC-v0.12.0.md D3)."""
    lines = agent.text.split("\n")  # "\n" only: a CRLF line keeps its "\r" (SPEC step 6)
    end = library.frontmatter_end(lines)
    merged = skills_line(agent, defaults, added)
    after = skills_anchor(lines[1:end]) if merged else None
    out = [lines[0]]
    index = 1
    while index < end:
        line = lines[index]
        index += 1
        key = library.key_of(line)
        new = merged if key == "skills" and merged else replacement(key, agent, cc)
        if new is None:
            out.append(line)
            continue
        cr = "\r" if line.endswith("\r") else ""
        out += [f"{new}{cr}", f"{merged}{cr}"] if key == after else [f"{new}{cr}"]
        index = library.value_end(lines, index, end)  # an indented list or block value goes too
    return "\n".join(
        out + lines[end : end + 1] + paragraph(lines[end:], defaults=defaults, added=added)
    )


def skills_line(
    agent: library.Agent, defaults: tuple[str, ...], added: tuple[str, ...]
) -> str | None:
    """The merged `skills:` line: the agent's own skills, then the defaults, then the added ones,
    each once; None when there are neither defaults nor added ones, so the agent's own line is
    kept as written."""
    if not defaults and not added:
        return None
    return f"skills: [{', '.join(dict.fromkeys(agent.skills + defaults + added))}]"


def skills_anchor(frontmatter: list[str]) -> str | None:
    """The key a new `skills:` line goes after, for an agent without one: `effort:`, else
    `tier:` (rendered as `model:`), else `tools:`. None when the agent has a `skills:` line."""
    keys = {library.key_of(line) for line in frontmatter}
    if "skills" in keys:
        return None
    return next((key for key in ("effort", "tier", "tools") if key in keys), None)


def paragraph(rest: list[str], *, defaults: tuple[str, ...], added: tuple[str, ...]) -> list[str]:
    """The lines after the closing fence, `rest[0]`: `PARAGRAPH`, a blank line unless the body
    already starts with one, then the body. They take the fence's line end (CRLF stays CRLF).
    A name in both `defaults` and `added` is named under the defaults only."""
    cr = "\r" if rest[0].endswith("\r") else ""
    body = rest[1:]
    gap = [] if not body or not body[0].strip() else [cr]
    project = tuple(name for name in added if name not in defaults)
    text = PARAGRAPH.format(defaults=listed(defaults), added=listed(project))
    return [text + cr, *gap, *body]


def listed(names: tuple[str, ...]) -> str:
    """`names` in backticks, comma-separated, or `none` when there are none."""
    return ", ".join(f"`{name}`" for name in names) or "none"


def replacement(key: str | None, agent: library.Agent, cc: Harness) -> str | None:
    """The line that replaces a `key:` line and its value, or None to keep them as they are.
    A `tier:`, `effort:` or `max-turns:` line means `agent.tier`, `agent.effort` or
    `agent.max_turns` is set, and `library.validate` checked it."""
    if key == "tools":
        return f"tools: {', '.join(dict.fromkeys(t for c in agent.tools for t in cc.tools[c]))}"
    if key == "tier" and agent.tier:
        return f"model: {cc.tiers[agent.tier]}"
    if key == "effort" and agent.effort:
        return f"effort: {cc.efforts[agent.effort]}"
    return f"maxTurns: {agent.max_turns}" if key == "max-turns" and agent.max_turns else None
