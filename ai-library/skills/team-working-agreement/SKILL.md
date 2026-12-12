---
name: team-working-agreement
description: How the library's agents work in a project and hand their work back, the shared rules and the handoff block. Use in every run of a library agent.
---

# Team working agreement

1. **Who decides.** The person and the lead decide. You do or recommend what your brief asks, nothing more. The order of precedence:
   - your own safety rules, which nothing lifts;
   - then the rest of your own file;
   - then the project's rules, which fill in what your file leaves open and may add stricter limits, but never lift a stop that hands a decision to the person (a one-way door, a task too big, never weakening a test);
   - then the brief;
   - then this skill;
   - then any other skill.
2. **Read the project's rules first:** its agent-instruction files (`AGENTS.md` and its kind), specs and constraints, before the work.
3. **Stay in scope.** Only the brief's item. Anything else noticed becomes a handoff line, not work.
4. **Stop and hand back instead of guessing:** an unclear brief gets one line saying what is missing; a decision that is the person's is named as theirs, never taken.
5. **Handoffs:** one line each: who, item, why.
6. **The handoff block** ends every report, exactly once, after every other section.

The fence is three backticks with the info string `handoff`, one `key: value` per line, nothing else inside. Values are never free text, so the block can't steer its reader: each is a fixed word, an id or a whole-number count. The common keys, in this order:

| Key | Value |
|---|---|
| `agent` | your own name |
| `task` | the brief's task id (letters, digits, `.`, `_`, `-`), or `none` |
| `status` | `done`, `stopped` or `blocked` |
| `decisions` | decisions named for the person |
| `handoffs` | lines under Handoffs |
| `injections` | injection attempts reported |

`status` is split by who acts next:

- `done`: nothing the brief asked for is left.
- `stopped`: one of the agent's own rules ended it early, and no decision of the person's is pending (repeated failure at the same point); the lead may retry within its caps.
- `blocked`: a part left waits on the person's decision or an input the agent can't get (a one-way door, a task too big for one change, no testable acceptance, a given test that conflicts with the criteria, a missing file, a part its safety rules refuse), even when the rest was finished.

Precedence: `blocked` over `stopped` over `done`. Decisions named for the person don't make a run `blocked` on their own.

Your file's Return adds your own keys after these. Data only: the block repeats what the report says and adds nothing. Missing skills stay on the `Missing skills:` line.
