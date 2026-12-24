# Spec Delta: one test worker per CPU, so the hook is faster on a busy machine (backlog B11)

Status: implemented 2026-12-24 (folded into `SPEC.md`). Approved by the owner 2026-12-24; the busy target relaxed by the owner the same day, after Task 38's first timings (Success criteria, 1)

A change to how this repo is developed: it ships no release and adds no `CHANGELOG.md` line. Size M (`tasks/backlog.md`): it needs an owner commit for the checks' own files.

## Objective

The pre-commit hook must stay within the 30 s that `CONSTRAINTS.md` allows, and lose less time when the machine is busy with something else. The owner accepts that a run on a busy machine can still pass 30 s (Open questions). On 2026-12-24 the tests alone took 14 to 38 s in the VM. A slow hook tempts people to skip it.

B11's proposed fix was to share or drop repeated setup in the slowest tests. The measurements point elsewhere: the suite is fast on a quiet machine, and slow when it competes for CPU. The fix is to use the CPUs that are there.

## What was measured (2026-12-24, VM with 8 CPUs, 389 tests, all passing in every run)

The whole test command, with coverage, wall time:

| Machine | 4 workers (today) | 8 workers |
|---|---|---|
| Quiet | 8.2 to 12.0 s (5 runs) | 8.4 s, 8.4 s |
| 8 busy loops, one per CPU | 23.0 s, 24.9 s | 15.3 s, 14.9 s |

- **Load is what makes it slow.** The same tests took two to three times as long with the CPUs busy. That the 38 s run had the same cause is likely, not proven: nobody recorded the load that day. The host's own load, which the VM can't see, would act the same way.
- **On a quiet machine, 8 workers gain little.** The gain is under load, about 9 s.
- **The other checks are small.** Quiet, they take about 2.3 s together, of which `pyright` is 1.9 s.
- **Sharing setup would gain little.** The tests use about 29 s of worker time, summed over all workers:

  | Part | Tests | Worker time |
  |---|---|---|
  | gitleaks tests | 40 | 9.8 s |
  | `test_install.py`, the tests | 99 | 5.2 s |
  | `test_install.py`, their setup | | 4.9 s |
  | `make e2e` tests, on the fake Docker | 7 | 4.0 s |
  | everything else | | about 5.5 s |

  The installer's setup is the only large setup. Removing all of it would save at most about 1.2 s of wall time on 4 workers. One gitleaks run on a one-line file takes 0.25 s, so most of the gitleaks tests' time is gitleaks itself, and saving it would mean dropping checks.

## Current behavior

`make test` runs `pytest -n 4 --cov --cov-report=xml:coverage.xml` on every machine (`Makefile`; `CONSTRAINTS.md`, Tests; `SPEC.md`, Tech Stack).

## New behavior

`make test` runs `pytest -n auto --cov --cov-report=xml:coverage.xml`: pytest-xdist starts one worker per CPU it finds. That is 8 in the VM. Nothing else about the run changes: the same tests, the same coverage report, the same checks after it.

`auto` rather than `8`, because the same `Makefile` also runs in CI and on the owner's Mac, whose CPU counts differ. The hook and CI start `make` with a clean environment, so `PYTEST_XDIST_AUTO_NUM_WORKERS` can't change the count there.

## Documents and files to change

- **Owner commit** (the checks' own files, `CONSTRAINTS.md`, Floor): in the `Makefile`, the `test` recipe and its help text; in `CONSTRAINTS.md`, the command and worker count in the Tests row. The agent prepares the exact change, and the owner commits it alone.
- **Agent commit, once the owner commit is pushed and criterion 3 holds:** `SPEC.md`, Tech Stack ("`make test` runs 4 workers") and Out of Scope (the installer tests' setup, with its trigger); this file's `Status:`; `tasks/backlog.md` (row B11 goes).

## Testing

No new test, an exception to `SPEC.md`'s "write a failing test first": the change is one flag, and a test for it would only repeat the `Makefile`'s text. The timings take the failing test's place. They run before the change as well as after, and both are recorded, so the gain is shown on the whole `make check`, not only on the tests.

Timings use the hook's form, `env -i PATH="$PATH" HOME="$HOME" make -f Makefile --no-print-directory check`, three runs quiet, before the change and after it, and three pairs with 8 busy loops (`sh -c 'while :; do :; done'`, one per CPU, stopped after the runs). A pair is one run with 4 workers and then one with the change, back to back, because the VM's speed changes with the host's load. Timed runs go one after another, never side by side, since each would slow the other.

## Success criteria

1. After the change, `make check` in the VM takes ≤ 15 s in each of three quiet runs. With 8 busy loops, the three runs with the change take at least 25% less time in total than the three with 4 workers they are paired with. Every run passes.
2. The number of tests collected and `lib/`'s total coverage are the same before and after.
3. CI's `check` job passes on the pushed commit, and `make check` passes on the owner's Mac.
4. What must not change: every test and assertion, every check in `make check`, `uv.lock`, `pyproject.toml`, the hook, and the 30 s limit itself.

## Boundaries

`SPEC.md`'s and `CONSTRAINTS.md`'s apply. In addition:

- **Ask first:** if criterion 1 fails, stop and show the timings before trying anything else.
- **Never:** drop, skip or weaken a test, or move one out of the hook, to save time.

## Risks

- **More workers use more memory and can expose tests that share state.** Four full runs on 8 workers passed in the VM (11 GB of memory). On the Mac and in CI it is untested, hence criterion 3.
- **It lowers the time under load, it doesn't bound it.** On a busy machine the hook can still pass 30 s: in Task 38's first pair it took 87.0 s with 4 workers and 56.3 s with the change.

## Out of scope

- Sharing the installer tests' setup: at most about 1.2 s, for tests that depend on each other's files. Worth another look if the quiet `make check` passes 20 s.
- Moving slow tests to `/agent-skills:test`, the remedy `CONSTRAINTS.md` gives: the owner declined it on 2026-12-24 for runs that pass 30 s only because the machine is busy. It comes back if quiet runs pass 30 s.
- Making `pyright` faster: 1.9 s quiet.

## Open questions

None. On 2026-12-24 the owner first decided that the 30 s limit must hold on a busy VM (8 busy loops). Task 38's timings then showed that no worker count can promise that: the time depends on the host's load, which the VM can't see. The owner chose the relative target in criterion 1 instead, over moving slow tests out of the hook. The 30 s limit in `CONSTRAINTS.md` stays as it is.
