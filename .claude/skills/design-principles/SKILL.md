---
name: design-principles
description: Nine software design principles (KISS, YAGNI, DRY, LoB, Reversibility, Information hiding, Coupling, Contracts, Boring technology) and how to weigh them against each other. Use when designing or reviewing the structure of a change, or writing code that adds a boundary, a dependency, a public interface or a data format.
---

# Design principles

These are judgments to weigh, not absolutes. Explicit instructions, the project's own rules and its established conventions come first; don't restructure existing code to fit these unless asked. Each principle has a full text with sources in `references/`: read it when a call turns on its finer points.

## The principles

- **KISS**: Choose the most straightforward design that fully solves the problem; boring and well-known over clever. Fewer moving parts: layers, dependencies, indirection, special cases. Write for whoever debugs this next, under pressure, with ordinary tools. Simple never means incomplete. [references/KISS.md](references/KISS.md)
- **YAGNI**: Build what the current task needs, nothing for imagined futures: no speculative parameters, flags, config options, extension points, abstraction layers, or unrequested features. Something the user asked for is a current need. YAGNI limits features, not quality: tests, handling of real failure cases, and clean, easy-to-change code are always needed. [references/YAGNI.md](references/YAGNI.md)
- **DRY**: It is about knowledge, not text. Each rule, constant, schema, or format has one authoritative home; before adding one, check whether the codebase already has it and reuse it. Unify when the copies must always change together for the same reason, even at two occurrences; leave code that merely looks alike. [references/DRY.md](references/DRY.md)
- **LoB**: Make behaviour visible where it takes effect: an explicit call, parameter, or declaration at the point of use over hidden hooks, implicit registration, or distant config. A well-named call is local enough; its implementation can live elsewhere. [references/LoB.md](references/LoB.md)
- **Reversibility**: Sort each decision into a one-way or a two-way door by what it would cost to undo. Decide two-way doors quickly; spend deliberation on one-way doors (persisted formats, public interfaces, the trust model, a dependency that is costly to remove), at the last responsible moment. [references/Reversibility.md](references/Reversibility.md)
- **Information hiding**: Draw module boundaries around decisions that are hard or likely to change, not around processing steps. Prefer deep modules: a small interface over a lot of hidden knowledge. A boundary that hides no nameable decision is ceremony. [references/InformationHiding.md](references/InformationHiding.md)
- **Coupling**: Put together what changes together for the same reason. Allow no dependency cycles. Code that changes often may depend on code that is hard to change, never the reverse. [references/Coupling.md](references/Coupling.md)
- **Contracts**: Everything callers can observe becomes the contract, promised or not. Keep the observable surface small, declare what is public, and make an incompatible change by expand, migrate, contract. [references/Contracts.md](references/Contracts.md)
- **Boring technology**: Each new technology spends a scarce innovation token and adds a running cost for as long as it stays. First write down how you would solve the problem with what you already run; when new replaces old, commit to migrating fully. [references/BoringTechnology.md](references/BoringTechnology.md)

## Weighing them

- When abstracting would be speculative, YAGNI and KISS win over DRY.
- Weigh DRY against LoB by distance: the farther a shared definition sits from its uses, the more real duplicated knowledge it must remove to be worth it.
- For a one-way door, or a likely future need that would be costly to retrofit (schema, public API, security), name the cheapest hook that keeps the known next step possible (a version field, a migration path) in a sentence to the person, before the door closes. Add it only on their yes, however small; in a design, list it as a separate item to accept or drop. Never build the next step itself.
- When you trade one principle against another, say which and why.
