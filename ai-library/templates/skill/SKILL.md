---
# Copy this folder to skills/<area>-<role>/ (e.g. skills/docs-reviewer/) and delete these
# comment lines. The installer copies the folder unchanged into .claude/skills/.
#
# name: the folder's name, exactly. Lowercase letters, digits and `-`; start with a letter or
# a digit. Prefix it with its area (`docs-reviewer`, not `reviewer`): project skills share
# one flat namespace, so a bare role clashes with other skills of the same name.
name: area-role
# description: one line saying what the skill does and when to use it. The harness reads it
# to decide when to load the skill, so name the situations ("Use when ...").
description: Does one thing for one area. Use when the task is that thing.
---

# Area role

<!-- The body is what the agent reads once the skill loads. Keep it to steps it can follow:
what to check, in what order, and what to return. Put long reference material in other files
in this folder and link to them, so they load only when needed. -->

## When to use

- The situation this skill is for.

## Steps

1. The first thing to do.
2. The next one.

## Output

What to return, and in what shape.
