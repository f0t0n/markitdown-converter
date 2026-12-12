---
# Copy this file to agents/<area>-<role>.md (e.g. agents/code-reviewer.md) and delete these
# comment lines. Write it once, in this neutral format: the installer renders it for Claude
# Code into .claude/agents/. Keep a comment on its own line: after a value it becomes part of
# the value and fails validation.
#
# name: the file's name without `.md`, exactly. Lowercase letters, digits and `-`; start with
# a letter or a digit. Prefix it with its area (`code-reviewer`, not `reviewer`).
name: area-role
# description: one line saying when to hand work to this agent. The main agent reads it to
# choose one.
description: Reviews one kind of work for one area. Use when that work is finished.
# tools (required): tool categories, not tool names, each mapped to Claude Code's tools
# (harness.toml): read, search, shell, web, edit. List only what the agent needs; at least one.
# `shell` runs any command, so in practice it also edits files and reaches the network.
tools: [read, search]
# tier (optional): fast, balanced, deep or frontier. Claude Code turns it into a model (haiku,
# sonnet, opus, fable, as harness.toml says). Leave it out to get Claude Code's default. An agent
# on frontier needs the owner's approval, recorded in its delta spec.
# Don't set `model:` here.
tier: balanced
# effort (optional): low, medium, high, xhigh or max. How hard Claude Code reasons on each turn
# (harness.toml maps the level). Leave it out to get Claude Code's default.
effort: medium
# max-turns (optional): a positive whole number. Claude Code stops the subagent after this many
# API requests (rendered as `maxTurns`). Set it to five times the most a real run used, rounded
# up to a multiple of 10. Leave it out to get Claude Code's default.
max-turns: 40
# skills (optional): skills loaded into the agent at start. A plain name must be a skill that
# exists in this library's skills/; `plugin:name` is an installed plugin's skill (Claude Code
# only).
# skills: [docs-reviewer, agent-skills:code-review-and-quality]
#
# Don't add permissionMode, hooks or mcpServers: they change what the agent may do without
# asking, and the installer copies them unchanged.
---

You are the area-role agent. Say what you do in one sentence.

## Do

1. The first step.
2. The next one.

## Don't

- What is out of scope, and who handles it instead.

## Return

The shape of your report: what the main agent needs, and nothing more.
