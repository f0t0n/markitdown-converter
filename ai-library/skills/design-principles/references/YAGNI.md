# YAGNI — You Aren't Gonna Need It

> **Always implement things when you *actually* need them, never when you just *foresee* that you need them.**
> — Ron Jeffries, "You're NOT gonna need it!", 1998 (Extreme Programming)

## Origin

YAGNI is one of the practices of Extreme Programming (XP). According to Martin Fowler, the phrase came from an early conversation between Kent Beck and Chet Hendrickson on the Chrysler C3 project in the late 1990s. Ron Jeffries wrote the classic statement of it. His reasons:

- **Your thinking goes off track.** "You're thinking about what the class might be, rather than what it must be."
- **Your time is precious.** Spend it on the real task in front of you.
- **You might not need it after all.** Then everything is wasted: the time spent building it, the time others spend reading it, and the space it takes up.

His example: you need a getter, so you write the getter, and *not* the setter "because 'we're going to need it'."

> "The best way to implement code quickly is to implement less of it."

## The economics (Martin Fowler, 2015)

Fowler explains *why* YAGNI pays off. YAGNI targets **presumptive features**: "any code that supports a feature that isn't yet being made available for use." Building one has four costs:

1. **Cost of build:** "all the effort spent on analyzing, programming, and testing" a feature that may turn out useless.
2. **Cost of delay:** the value lost because the effort did not go into a feature that is needed now.
3. **Cost of carry:** "The code for the presumptive feature adds some complexity to the software … this complexity makes it harder to modify and debug that software, thus increasing the cost of other features." You pay this even when the guess was *right*.
4. **Cost of repair:** if the feature was built on today's (wrong) understanding, you later pay to fix it or to work around it.

Even when the future need turns out to be real, building it early usually costs more than building it when needed, with better knowledge.

## Scope: what YAGNI does **not** forbid

> "Yagni only applies to capabilities built into the software to support a presumptive feature, it does not apply to effort to make the software easier to modify."

> "Yagni is not a justification for neglecting the health of your code base."

Refactoring, self-testing code (good tests) and continuous delivery are *what makes YAGNI safe*. They keep later change cheap, so you can afford to wait. Fowler also notes that YAGNI applies only "when you introduce extra complexity now that you won't take advantage of until later".

Fowler admits that YAGNI sometimes backfires: a deferred feature occasionally turns out expensive to add later. His judgment is that "yagni-failures are relatively rare and their costs are easily outweighed by when yagni succeeds."

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Implement exactly what the current task requires. No speculative parameters, options, plugin points, config flags, generic layers or "just in case" branches.
- Something the user explicitly asked for is a current need, not a speculative one.
- Don't add abstractions, interfaces or extension points for a second use case that doesn't exist yet.
- Don't handle scenarios that can't happen under the current requirements. This does not cover real failure modes (I/O, network, concurrency) or external input at trust boundaries: those are current needs and always get handled.
- Don't add unrequested features, endpoints, fields or methods (Jeffries's setter).
- **Do** keep the code clean, tested and easy to change. That is what lets you add the feature cheaply *when* it is actually needed. "Easy to change" means simple and well tested, not extension points.
- If a likely future need would be costly to add later (schema, public API, security), mention it to the user in a sentence instead of building it. This covers the rare YAGNI failure Fowler describes.

## Tensions

- [DRY](DRY.md): don't create a premature abstraction for duplication that doesn't exist yet.
- [KISS](KISS.md): YAGNI is the main defense against needless complexity, since unused code is pure carrying cost.

## Sources

- Ron Jeffries, "You're NOT gonna need it!", 1998: https://ronjeffries.com/xprog/articles/practices/pracnotneed/
- Martin Fowler, "Yagni", 26 May 2015: https://martinfowler.com/bliki/Yagni.html
