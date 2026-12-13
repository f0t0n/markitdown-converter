# ai-library

[![check](https://github.com/f0t0n/ai-library/actions/workflows/check.yml/badge.svg?branch=main&event=push)](https://github.com/f0t0n/ai-library/actions/workflows/check.yml?query=branch%3Amain)

A personal library of **skills** and **subagents** for Claude Code. One command installs them into a project, updates them, or removes them, the same way [routewise](https://github.com/f0t0n/routewise) installs.

- Plain files and a stdlib-only Python installer: nothing to build.
- One source file per item. Agents are written once, in a neutral format, and rendered for Claude Code.
- The installer only touches files it wrote, and lists them in a manifest.

**Status:** `v0.14.0`, which brings a third skill, `team-lead`: the main session runs your approved todo task by task with the library's agents and their review gate, and you approve each task before it is committed (see Skills). `v0.13.0` brought a fourth and a fifth agent, `code-reviewer` and `security-auditor`: a review gate for your changes that writes nothing (see Agents, and read the note on both there before first use). `v0.12.0` made every agent preload a second skill, `team-working-agreement`, and end its report with a handoff block (see Skills), named each agent's default plugin skills, which every install adds (see Agents), and gave each agent a turn cap. `v0.11.0` let a project add skills to an installed agent without editing it, in its own `ai-library.toml` (see Adding skills to an installed agent), and opened every installed agent with a paragraph naming those skills. `v0.10.0` brought a third agent, `software-engineer`, the first that writes files and runs commands: it builds one task test-first and leaves the change uncommitted (see Agents, and read its caveats there before first use). `v0.9.0` let an agent name its reasoning `effort`, added a `frontier` tier (Fable), and set both agents' effort. `v0.8.0` installs for Claude Code only (see the upgrading note under Update, uninstall and other options) and drops the agents' fallbacks for a harness that can't open a URL or search a folder. `v0.7.0` brought the first skill, `design-principles`, and a second agent, `software-architect` (see Agents and Skills), and gave both agents one short definition of a secrets file instead of `claims-checker`'s long list. `v0.6.0` emptied the backlog again; `v0.5.0` told `claims-checker` never to read a secrets file and hardened `update`'s messages and children; `v0.4.0` hardened `update`; `v0.3.0` brought the first agent, `claims-checker` (see Agents); `v0.1.0` and `v0.2.0` shipped the installer alone. The repo is private, so downloading a release needs a GitHub token.

## Install

From your project's root, with the [GitHub CLI](https://cli.github.com/) logged in (`gh auth token` prints the token it already stores):

```sh
# install
v=0.14.0
mkdir ai-library && curl -fsSL --proto '=https' --proto-redir '=https' -H "Authorization: Bearer $(gh auth token)" "https://api.github.com/repos/f0t0n/ai-library/tarball/v$v" | tar -xz --strip-components=1 -C ai-library && [ -f ai-library/install ] && ai-library/install
```

Where `gh` isn't logged in, use `$GITHUB_TOKEN` (a fine-grained token with read-only Contents access to this repo) in place of `$(gh auth token)`.

The line needs curl 7.58.0 or newer (`curl --version`): older curl sends the token on to the download host the API redirects to (codeload.github.com, still GitHub). While the line runs, the token is on `curl`'s command line: other users of the same machine can see it (with `ps`), and a machine that logs command lines keeps it. Your `~/.curlrc`, if you have one, applies too: a `location-trusted` line there sends the token on even with 7.58+, and `verbose` or `trace` print it. `$(gh auth token)` usually reaches all your repositories, so on a shared or managed machine prefer the fine-grained, read-only `$GITHUB_TOKEN` above. `ai-library/update` hands the token to `curl` on stdin and ignores `~/.curlrc` (`curl -q`), so later updates don't have these problems.

On a machine with no GitHub access (an sbx VM, for example), install from a local clone. `git archive` applies the same `export-ignore` rules as GitHub's tarball, so you get the same files:

```sh
v=0.14.0
mkdir ai-library && git -C /path/to/ai-library archive --format=tar.gz "v$v" | tar -xz -C ai-library && [ -f ai-library/install ] && ai-library/install
```

If the download fails, the line stops after `curl`'s or `git`'s error, without running the installer (macOS `tar` takes an empty download as an empty archive, so the line checks that `ai-library/install` arrived). Remove the `ai-library/` folder it just made with `rmdir ai-library` before you try again (`rmdir` refuses a folder with files in it; use `rm -r ai-library` if a cut-short download left some). If instead the line stops at `mkdir: ai-library: File exists`, an earlier install is there: keep it, and use `ai-library/update` below.

The installer needs Python 3.11 or newer as `python3`. Without it, it runs with [uv](https://docs.astral.sh/uv/) if you have it (uv may download a Python first, and says so); with neither, it exits `2` with a hint. It writes:

- every skill into `.claude/skills/`, and every agent, rendered for Claude Code, into `.claude/agents/`;
- `.ai-library-manifest`, the list of every file it wrote;
- a marked block in `AGENTS.md` (created if missing). Claude Code reads `AGENTS.md` only when there is no `CLAUDE.md`, so an existing `CLAUDE.md` (or else `.claude/CLAUDE.md`) gets a marked `@AGENTS.md` import too, unless it already imports it. `CLAUDE.md` is never created.

It only touches files it wrote. If a target path already holds a file it didn't write (another tool's skill of the same name, say), or an item in the library is invalid, it writes nothing and exits `2`, naming the file. Exit codes: `0` done, `2` clear error (message on stderr, nothing written).

## Update, uninstall and other options

```sh
ai-library/update 0.14.0           # download v0.14.0 and install it; if that fails, the old release stays
ai-library/uninstall
ai-library/install --help          # every command takes --help
ai-library/install --project DIR   # target another root (installing the repo into itself; tests); every command takes it
```

`update` takes the GitHub token from `$GITHUB_TOKEN`, else from `gh auth token`, and hands it to `curl` without putting it on a command line. It needs curl 7.58.0 or newer (`curl --version`); older versions send the token on to GitHub's download host, or, while the repo is private, fail. It unpacks the release into `ai-library.new/`, swaps it in (the old folder waits as `ai-library.old/`), and runs the new `ai-library/install`:

- a failed download changes nothing;
- if the new release's install fails, the old folder comes back and `update` exits `2`. If that install stopped partway (a full disk, a crash), it may have left the project half updated: run `ai-library/install` (with the same `--project DIR`, if you gave one; the message says so) to put the old release's files back;
- a leftover `ai-library.new/` or `ai-library.old/` from an update that stopped is refused by name. Delete `ai-library.new/`. `ai-library.old/` may be the only whole copy of your release: if `ai-library/` is missing or incomplete, move it back with the command the message gives, else delete it. Then run `update` again;
- `update` replaces the `ai-library/` folder whole, so it refuses one that holds anything a release doesn't ship (it names the entry), one that is or holds the project, and your home folder (since v0.4.0): unpack a release into its own `ai-library/`, as the install line above does;
- Ctrl-C never cuts a move short (since v0.4.0): before the new release is moved in, nothing changes; if its install fails or is stopped, the old release comes back (both exit `2`); once its install has succeeded, the update completes (exit `0`).

The install rewrites changed items and removes the ones the new release dropped. Should a released `update` ever be broken, the install one-liner above into a fresh `ai-library/` folder still works.

`uninstall` removes exactly the files in the manifest, the manifest, and the `AGENTS.md` and `CLAUDE.md` blocks (a file left empty is deleted). Folders it leaves empty go, but never `.claude/` itself. Your own files, and other tools' files in `.claude/`, stay. Delete the `ai-library/` folder afterwards if you like. Since v0.2.0, `uninstall` is the only way: the old hidden `install --uninstall` is gone and exits `2` with a usage error.

**Upgrading from v0.7.0 or earlier:** since v0.8.0 the library installs for Claude Code only, so the first `update` or install removes the skills and agents an earlier release wrote into `.agents/skills/` and `.agents/agents/` for Antigravity CLI. It keeps `.agents/` itself and anything else in it. If you edited an installed file there, copy it out first.

## Agents

An install puts every agent into the project. Call one by name.

- **`claims-checker`** fact-checks a finished text before it goes out: an article, or your project's own docs. It gives every URL and relative link in the text a status, checks up to 30 claims against the page or repo file each one cites (or a page it finds by search), and gives each verdict its evidence, the URL or `path:line` with a quote, so you can spot-check any row. It never edits the text; it suggests a fix line for each problem. It loads no plugin skill by default. Ask for it in a session ("Use the claims-checker agent to fact-check article.md"), or start one with it: `claude --agent claims-checker`.
- **`software-architect`** designs the structure of a change before it is built, or reviews a spec or a plan for its structure: boundaries, interfaces, data ownership, dependencies, reversibility. It weighs the principles in the `design-principles` skill (see Skills), recommends one design with its trade-offs, and returns an ADR text for a one-way door; you decide, and you write any file it proposes. By default it also loads three plugin skills: `agent-skills:api-and-interface-design`, `agent-skills:documentation-and-adrs` and `agent-skills:deprecation-and-migration`. Ask for it in a session ("Use the software-architect agent to design …" or "… to review tasks/plan.md"), or start one with it: `claude --agent software-architect`. It reviews a diff for structure only when you ask, alongside code review, never instead of it.
- **`software-engineer`** implements one small task test-first in your project: it writes a failing test, then the code, runs your project's tests and checks, and leaves the change uncommitted for you to review. It weighs the same `design-principles` skill, and by default it also loads two plugin skills: `agent-skills:incremental-implementation` and `agent-skills:debugging-and-error-recovery`. When a task needs a persisted format, a public interface or a new dependency, it stops before writing that part and hands it back to you, with the design for `software-architect`; it also stops on a task too big for one change. It looks up docs in your project first, then only on the official docs of a dependency your project already declares, or of the language. Ask for it in a session ("Use the software-engineer agent to do Task 3 in tasks/todo.md"), or start one with it: `claude --agent software-engineer`.
- **`code-reviewer`** reviews one finished change, a diff, a commit range or your staged or unstaged changes, against its spec or task and your project's rules: correctness, readability, architecture, security and performance. It weighs its design findings by the same `design-principles` skill, and by default it also loads one plugin skill: `agent-skills:code-review-and-quality`. It grades each finding Critical, Required, Optional or Nit, and ends with a verdict: request changes while a Critical or Required finding is open, no verdict when it couldn't review, else approve. It writes nothing: a fix, a test run or a mutation test comes back as a suggestion with the exact command, for you or the lead session to run. It hands a structural redesign to `software-architect` and a deeper security check to `security-auditor`. Ask for it in a session ("Use the code-reviewer agent to review the staged changes against Task 3 in tasks/todo.md"), or start one with it: `claude --agent code-reviewer`.
- **`security-auditor`** audits one change where a miss is costly: secrets, security (injection, path traversal, authentication and authorization, untrusted input reaching a command, a query, a path or a URL), permission and deny rules, approval rules and data loss. It follows each input to where it is used, reports only what it can show, and gives each Critical and Required finding a failure scenario; a secret it finds is named by its `path:line` (a commit message's by its hash) and kind, never its value. That is a rule the model follows, not a check, and the diff it reads puts the secret in the session's transcript all the same. By default it also loads one plugin skill: `agent-skills:security-and-hardening`. It grades findings and ends with a verdict as `code-reviewer` does, and adds a line of what it checked and found clean. It writes nothing: a fix, a hardening change or a test comes back as a suggestion with the exact command, which you or the lead session run only after reading it (see below). It hands a bug outside its five areas to `code-reviewer` and a structural redesign to `software-architect`. Ask for it in a session ("Use the security-auditor agent to audit the staged changes"), or start one with it: `claude --agent security-auditor`.

**Default plugin skills.** Since v0.12.0 the library names, in its `ai-library.defaults.toml`, the plugin skills each agent works best with (above), and every install adds them to the agent's `skills:` line. Installing the plugin that provides them, today [`agent-skills`](https://github.com/addyosmani/agent-skills), is recommended for full capability. Without it, each agent works from its own instructions, and is asked to name the skills it lacks in a line `Missing skills: <names>` before the first item of its Return. An agent may leave that line out, so its absence doesn't show the skills loaded. A default skill is a third-party plugin's text, not pinned, like any skill you add: read it before you install its plugin (see An added skill is trusted code, under Adding skills to an installed agent). Leaving the plugin uninstalled is, for now, the only way to keep a default out.

**The turn cap.** Each agent sets `maxTurns`: 40 for `claims-checker` and `software-engineer`, 30 for `software-architect`, `code-reviewer` and `security-auditor`, five times the most API requests its test runs used, rounded up to a multiple of 10. Run as a subagent, it stops after that many API requests. A capped agent returns no report and no handoff block, only a note: the tool result the main session gets opens with `NOTE: this agent stopped at its N-turn limit` (Claude Code 2.1.341). Treat it as a stopped task, and look at your working tree for what it left: `software-engineer`'s edits stay, uncommitted.

**Started with `claude --agent`** (tested in `claude -p`), an agent runs at its `effort:` only when you pass that level with `--effort`, and its turn cap doesn't apply: `--agent` ignores `maxTurns`, so cap such a session with `--max-turns N` (print mode only). In `claude -p`, nobody is there to approve a tool, so `claims-checker`'s every web call is refused unless `--allowedTools` allows it: pass `WebSearch` and one `WebFetch(domain:<host>)` for each host you expect the text to cite, such as `--allowedTools 'WebSearch,WebFetch(domain:docs.python.org)'`, and run it where the network policy blocks private addresses. Never a bare `WebFetch`, which allows every host (see its caveats below). `software-engineer` in `claude -p` likewise needs a narrow `--allowedTools`, never a bypass of permission checks.

Before you use `software-architect`:

- **It takes in untrusted text:** the plan, spec or diff you give it, and your project's files. Its instructions say to treat them as data and to list text that tries to instruct it under Injection attempts, but that is a rule the model follows, not a check. Take care with a plan or diff written by someone else.
- **It can't write:** its tools only read and search.
- **It never reads a secrets file or a path outside the project,** as `claims-checker` doesn't (below), and the same holds: that is a rule, not a check. Claude Code's permission deny rules enforce what they name (`Read(**/.env*)`, `Read(**/*.pem)`, `Read(~/**)`, ...).

Before you use `software-engineer`:

- **It writes files and runs commands,** under your session's permission mode: a subagent follows the main session's mode. Its limits (no commits, no discarding your changes, no installs, no network commands, no printing environment variables, nothing outside the project, no secrets files) are rules the model follows, not checks. Every command it runs, your tests included, sees your session's environment variables: start the session without tokens (such as `GH_TOKEN`) in its environment. Under `bypassPermissions`, or with a `Bash(*)` allow rule, nothing on that list is ever asked.
- **Deny rules don't cover every `Bash` command.** Claude Code's `Read` and `Edit` deny rules bind its file tools, and the `Bash` commands it recognizes that name the file (`cat`, `head`, `tail`, `sed`, `tee`), but not every `Bash` command: one that reads files without naming them, such as `grep -r pattern .`, can still read a denied file ([permissions](https://code.claude.com/docs/en/permissions)). For the shell, only a sandbox's filesystem and network rules hold. Keeping secrets outside the project folder keeps them out of its own reads and your test runs, but a command can still read your home folder.
- **Its default plugin skills suggest steps its rules forbid:** `agent-skills:incremental-implementation` says to commit after each increment, and `agent-skills:debugging-and-error-recovery` suggests `git bisect`, which moves the checkout. Its own rules win, by the paragraph its file opens with, but that too is a rule the model follows, not a check (in the two smoke runs with the plugin loaded it did neither).
- **Run it with permission prompts on, or in a sandbox; commit or stash your own work first; review its diff before you commit,** as you would any change.
- **Its web use is limited to official docs** of declared dependencies and of the language, by its rules alone: injected text can still talk it past them, and then project text could leave in a URL or a search query. Keep `WebFetch` on ask, or allow only your package registries and the language's docs.

Before you use `code-reviewer` or `security-auditor`:

- **They take in untrusted text:** the diff, its commit messages and your project's files. Their instructions say to treat them as data, never to run a command a file asks for, and to list text that tries to instruct them under Injection attempts, but that is a rule the model follows, not a check. Take care with a change written by someone else.
- **They run shell commands under your session's permission mode,** to read the change: `git` commands that only read, and code run so that it writes nothing. Their read-only rule is a rule the model follows, not a check: no file written, no change to the repository, no tests run, no installs, no network commands, nothing outside the project, no secrets files. A `python3 -B -c` line can import your project's code, which runs whatever that code runs at import. Every command they run sees your session's environment variables: start the session without tokens (such as `GH_TOKEN`) in its environment. Under `bypassPermissions`, or with a `Bash(*)` allow rule, no command they run is ever asked.
- **Read each check they suggest before you or the lead session run it:** it is the agent's output, not a checked instruction. Don't run one that names a secrets file or a path outside your project, or one that searches the whole project, which can read a secrets file without naming it. This holds even if it says it prints nothing. Their rule against suggesting one is a rule the model follows, not a check, and `code-reviewer` broke it in testing. The `team-lead` skill (see Skills) holds a refusal of its own from the lead's side: it never runs one that names a secrets file or a path outside the project, or one that installs or runs a package, uses the network or writes a tracked file, and hands it to you instead. That too is a rule the model follows, not a check.
- **Run them with permission prompts on, or in a sandbox.**

Before you use `claims-checker`:

- **It takes in untrusted text:** your project's files, and every page it opens. Its instructions say to treat them as data and to report text that tries to instruct it, but that is a rule the model follows, not a check. Keep `WebFetch` on ask, or on a domain allowlist that holds only the hosts the text should cite, and never run it with permission checks bypassed (`--dangerously-skip-permissions`, the `bypassPermissions` mode, or a bare `WebFetch` allow rule).
- **Its instructions tell it to open only public host names,** never an IP address or a local name. That too is a rule, not a check: injected text can talk it past the rule, and a public name that resolves to a private address always gets past it, since it reads only the URL's text. Only `WebFetch` on ask and the network policy of the machine it runs on stop either.
- **It never reads or quotes a secrets file** (`.env*`, private keys, and any file that holds tokens, passwords or credentials, such as `.npmrc`, `.aws/credentials` or a kubeconfig, in any folder) **or a path outside the project** (absolute, `~`, or `..` out of it), whatever names it: a link gets `couldn't open (outside the project)`, a claim resting on one `couldn't check (secrets file)` or `couldn't check (outside the project)`, unread (since v0.5.0). That is a rule as well, not a check, and it judges a link by its text: a symlink inside the project that points at a secret gets past it. A search of file contents leaves out only the secrets files the agent recognised by name, so a line from one it didn't can still show up in a search result: keep secrets files gitignored, since in a git repository Claude Code's search skips gitignored files. Claude Code's permission deny rules enforce what they name, and only that: `Read(**/.env*)` covers files named `.env*`, so private keys, credentials files and the folders outside the project each need their own (`Read(**/*.pem)`, `Read(**/id_*)`, `Read(~/**)`, ...).
- **The text leaves your machine:** claims from it go to the search tool, and its links are opened from your machine. Don't run it on a confidential text, or on a stranger's, unless that's fine.
- **It may skip the search for an uncited figure** (3 of 6 Claude Code test runs), so its `no source found` there may mean it didn't look. Search such a claim yourself when it matters.

## Skills

An install puts every skill into the project. An agent that lists a skill gets it preloaded when it runs as a subagent in Claude Code; started as the main agent (`claude --agent …`), it reads the skill from the project itself. Any session can use a skill too.

- **`design-principles`** holds nine software design principles, KISS, YAGNI, DRY, Locality of Behaviour, Reversibility, Information hiding, Coupling, Contracts and Boring technology, with one reference file each, and the rules for weighing them against each other. `software-architect`, `software-engineer` and `code-reviewer` load it; a session that designs or reviews the structure of a change can use it as well.
- **`team-working-agreement`** holds the rules every library agent shares in a project, who decides, reading the project's rules first, staying in scope, stopping instead of guessing and handing off, and the handoff block that ends each report. Every library agent preloads it, as above, and ends its report with that block, exactly once, after every other section. The common keys come first, then the agent's own, such as `software-engineer`'s `tests` and `checks`:

  ````text
  ```handoff
  agent: software-engineer
  task: T101
  status: done
  decisions: 0
  handoffs: 1
  injections: 0
  tests: passed
  checks: passed
  ```
  ````

  `status` says who acts next: `done` when nothing the brief asked for is left, `stopped` when one of the agent's own rules ended the run early with no decision of yours pending, and `blocked` when a part waits on your decision or on an input the agent can't get. By the agent's rules, each value is a fixed word, an id or a count, never free text. The block repeats what the report says and adds nothing. It is data for a reader, a person or a session reading the report, not a check: nothing verifies it, so compare it with the report and your working tree before you act on it.
- **`team-lead`** is for the main session, no agent: it runs an approved todo (such as `tasks/todo.md`) task by task with the library's agents, as a team lead does. For each task it briefs `software-engineer`, runs the project's tests and checks itself, starts `code-reviewer` and `security-auditor` on the diff and sends their Critical and Required findings back for at most two fix rounds, then shows you one summary and waits. It is attended mode only: you approve each task before the lead commits it, one commit per task with its files staged by name, and it never pushes, tags or merges. It stops and asks you on a decision of yours, a blocked or malformed report, a failing check, a moved `HEAD` and the other stops its file lists. Say "build the next task with the team", or `/team-lead`. Your project's rules win over it, but never lift your approval of each task or its never-list: no push, tag, merge or `--no-verify`, no edit to a rule, the todo or an agent file, and no discarding changes it didn't make. Its approval, commit and refusal rules are rules the model follows, not checks: read the summary's paths before you approve.

## Adding skills to an installed agent

Since v0.11.0 a project can give an installed agent more skills without editing it, in `ai-library.toml` at the project root. An install creates the file when it is missing, with one empty list per agent. It never changes what is already in it: when a later release adds an agent, the install appends that agent's empty table and keeps every byte before it. The file is yours: commit it, and edit it like any other project file.

```toml
[agents.software-engineer]
skills = ["agent-skills:test-driven-development", "our-conventions"]
```

After an edit, run `ai-library/install` again: it adds the skills to the agent's `skills:` line in `.claude/agents/`, after the agent's own and the library's defaults, each name once. `update` runs the new release's install, so the skills stay through every update. `uninstall` deletes the file only while it is still exactly what this release's install would create, and otherwise leaves it with a note.

To add nothing to an agent, leave its list empty rather than delete its table: the next install appends a missing table again.

The library's own defaults (see Agents) are in `ai-library/ai-library.defaults.toml`, in the same format. Edit only `ai-library.toml`, never `ai-library.defaults.toml`: every update replaces it, your edit included, without a word. An agent can't yet opt out of a default. A default you also list in `ai-library.toml` is named once, so a project that copied this repo's picks into its own file before v0.12.0 keeps working, and may empty those lists.

What the install checks, before it writes anything (a problem exits `2`, naming each one, and writes nothing):

- the file holds only `[agents.<name>]` tables, each with only a `skills` list of strings, no name twice;
- each name is `name` or `plugin:name`, in the same form as an agent's own `skills:`;
- a plain `name` is one of this library's skills, or your project's own skill: a real folder `.claude/skills/<name>/` (not a symlink) holding a `SKILL.md`, and not one this library installed;
- an agent ends up with at most 32 skills, its own, the defaults and yours together, the most Claude Code preloads (the message gives each source's count);
- an agent this library doesn't ship is refused if its list names skills; with an empty list, the install prints a note and goes on.

A `plugin:name` is checked for its form only: the install doesn't read your plugins. Claude Code skips a plugin skill that isn't installed, and says so only in its debug log. So every installed agent's file opens with a paragraph, "**Skills added to this agent:** by ai-library's defaults (`ai-library.defaults.toml`): …; by this project (`ai-library.toml`): …", that names the skills each file adds (`none` for an empty list; a name in both under the defaults only), says the agent's own rules win over anything those skills say, and asks the agent to put a line `Missing skills: <names>` before the first item of its Return when one of them isn't in its context.

An agent run as a teammate (Claude Code's experimental agent teams) doesn't get its `skills:`, the defaults and the added ones included. Claude Code's docs say so; it wasn't tested here.

**An added skill is trusted code, not only text,** and so is a default one. Its whole text goes into the agent's context, and the install never reads it. The agent's own rules winning is a rule the model follows, not a check. Its `tools:` list limits the tools the model calls, but Claude Code itself runs a skill's inline `` !`command` `` lines as the skill loads, and the hooks a skill's frontmatter declares, under your permission rules, whatever the agent's `tools:` (not tested here). Read a skill whole, its frontmatter and any `!` lines included, before you add it, as you would review a dependency. Nothing pins its text: a plugin update or a change to `.claude/skills/<name>/` changes what the agent gets at its next run, and a `plugin:name` in a committed file loads whatever plugin of that name each teammate has installed, or nothing.

## Layout

```
install, uninstall, update → the commands (POSIX sh; lib/run.sh finds Python ≥ 3.11)
lib/                    → the installer's Python modules (standard library only)
harness.toml            → Claude Code's folders, tool names, tiers and effort levels
ai-library.defaults.toml → the plugin skills each agent loads by default
skills/<name>/SKILL.md  → one folder per skill
agents/<name>.md        → one file per subagent, neutral format
templates/              → skeletons to copy when adding a skill or an agent
```

A release ships only these, plus this README and the LICENSE. Everything else in the repo is for developing it.

## Adding a skill or an agent

Add items in a clone of this repo, not in a project's installed `ai-library/`: `ai-library/update` replaces that whole folder, and the next install then removes the items it no longer has from the project.

Copy a template, rename it, fill it in, and delete its comment lines. Each comment explains the field below it.

- **Skill:** copy `templates/skill/SKILL.md` into a new folder `skills/<area>-<role>/`, and set `name:` to the folder's name. Files the skill links to go in the same folder.
- **Agent:** copy `templates/agent.md` to `agents/<area>-<role>.md` and set `name:` to the file's name without `.md`. List tool categories (`read`, `search`, `shell`, `web`, `edit`), not tool names; the installer maps them to Claude Code's (`harness.toml`). An agent may also set a `tier`, an `effort`, one of Claude Code's effort levels (`low`, `medium`, `high`, `xhigh`, `max`), and a `max-turns`, a positive whole number that caps its API requests as a subagent (rendered as `maxTurns`); leave any of them out to get Claude Code's default.

Name every item `<area>-<role>` (`code-reviewer`, `docs-reviewer`): skills and agents installed in a project share one flat namespace, so a bare `reviewer` would clash. The installer checks every item before it writes anything, and stops naming each file and rule that fails.

## Development

To work on this repo, clone it (a release has none of the dev files). You need:

- [uv](https://docs.astral.sh/uv/), which installs Python and the dev tools;
- [shellcheck](https://www.shellcheck.net/) 0.11 or newer;
- [gitleaks](https://github.com/gitleaks/gitleaks) 8.30 or newer;
- Node.js on `PATH`, so pyright uses it instead of downloading its own.

On macOS: `brew install uv shellcheck gitleaks node`. On Linux, use your package manager, or each tool's release page where its package is too old.

```sh
make setup                            # uv sync: the locked dev tools, in this platform's venv
git config core.hooksPath .githooks   # once per clone: turns on the pre-commit hook
make doctor                           # reports missing tools and whether the hook is on
make                                  # lists every target
```

The pre-commit hook runs `make check`: secrets, the floor guard, shellcheck, ruff, pyright, and the tests with coverage on changed lines. `make test` runs the full suite. On every push to `main`, CI (`.github/workflows/check.yml`) runs `make ci` on Python 3.11 and the newest: the same checks, the full suite, binary diffs, secrets and the floor guard over every commit after `CI_BASE` (where CI checking began), and coverage of the pushed lines. `CONSTRAINTS.md` lists every check and its threshold; `SPEC.md` holds the design.

To use the library's own skills and agents while you work on it, install the newest release into your clone. Run this from the repo root, with the newest tag (`git tag --sort=-v:refname | head -n 1`) in place of `vX.Y.Z`:

```sh
tools/self-install.sh vX.Y.Z
```

It unpacks that tag into a temporary folder and installs from there. The copies in `.claude/` and `.ai-library-manifest` are gitignored, and the block it writes in `AGENTS.md` is already committed. Run it again after each new release: between releases the copies stay the last release's on purpose, so an agent never runs from its own unreleased edit. Don't edit the copies: change `agents/` or `skills/`, and the next release installs the change. To remove the copies, run it with `--uninstall`. That also removes the committed block from `AGENTS.md`, so git then shows `AGENTS.md` as modified:

```sh
tools/self-install.sh --uninstall vX.Y.Z
```
