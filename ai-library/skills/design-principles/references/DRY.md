# DRY — Don't Repeat Yourself

> **Every piece of knowledge must have a single, unambiguous, authoritative representation within a system.**
> — Andy Hunt & Dave Thomas, *The Pragmatic Programmer* (1999; 20th Anniversary Edition, 2019, Topic 9 "DRY—The Evils of Duplication", Tip 15)

## Why it matters

> "The alternative is to have the same thing expressed in two or more places. If you change one, you have to remember to change the others, or, like the alien computers, your program will be brought to its knees by a contradiction. It isn't a question of whether you'll remember: it's a question of when you'll forget."

Knowledge is not stable: requirements, regulations and understanding change all the time. The authors say "Programmers are constantly in maintenance mode", so every duplicated piece of knowledge is a future inconsistency.

## DRY is about knowledge, not code

The authors corrected the common misreading in the 20th Anniversary Edition:

> "In the first edition of this book we did a poor job of explaining just what we meant by Don't Repeat Yourself. Many people took it to refer to code only: they thought that DRY means 'don't copy-and-paste lines of source.' That is part of DRY, but it's a tiny and fairly trivial part. **DRY is about the duplication of knowledge, of intent.** It's about expressing the same thing in two different places, possibly in two totally different ways."

**The acid test:**

> "When some single facet of the code has to change, do you find yourself making that change in multiple places, and in multiple different formats? Do you have to change code and documentation, or a database schema and a structure that holds it, or…? If so, your code isn't DRY."

### Not all code duplication is knowledge duplication

The book's example: `validate_age` and `validate_quantity` have identical bodies (an integer greater than zero). A reviewer calls it a DRY violation:

> "They are wrong. The code is the same, but the knowledge they represent is different. The two functions validate two separate things that just happen to have the same rules. **That's a coincidence, not a duplication.**"

Do **not** merge code that only looks the same. Merge it only when it represents the *same fact*, meaning it must always change together.

## Kinds of duplication (from the book)

- **In code.** Copy-pasted logic, repeated literals and repeated formats. Pull out the shared *intent* so a single change lives in a single place.
- **In documentation.** A comment that restates what the code does gives the intent twice, and "the comment and the code will get out of step." Prefer good names and a clear layout, and let comments explain *why*.
- **In data.** A `Line` with `start`, `end` *and* a stored `length` duplicates knowledge. Derive `length` instead. If you must cache it for performance, "the trick is to localize the impact": keep the violation private to the module.
- **Representational.** Your code and an external API, schema or service both know the interface. This can't be avoided, but you can reduce it: specify the interface once in a neutral format (e.g. OpenAPI), or generate code from the schema.
- **Between developers.** Different people build the same functionality twice. The cure is communication and discoverability. Tip 16: **"Make It Easy to Reuse."** "If it isn't easy, people won't do it. And if you fail to reuse, you risk duplicating knowledge."

DRY covers far more than source code. Dave Thomas:

> "A system's knowledge is far broader than just its code. It refers to database schemas, test plans, the build system, even documentation."

The remedy is often to keep one authoritative source and *generate* the rest from it: "single, authoritative representations that then generate non-authoritative work products, like code or DDLs." (Artima interview, 2003)

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Before writing something, check whether the knowledge already exists in the codebase, and reuse it.
- Give each business rule, constant, schema, config value and format exactly one authoritative home. Everything else references it or is generated from it.
- Use the acid test: if one conceptual change would touch several places or formats, consolidate. The count doesn't matter: the same knowledge in two places is already a violation.
- Leave coincidentally similar code alone. A wrong abstraction couples unrelated concepts, and "duplication is far cheaper than the wrong abstraction" (Sandi Metz, "The Wrong Abstraction", 2016).
- When you deliberately duplicate for performance or decoupling, keep it hidden inside one module.

## Tensions

- [LoB](LoB.md): pulling shared behaviour into a distant place hurts locality. Judge case by case. The farther away the shared definition sits, the higher the cost.
- [KISS](KISS.md) / [YAGNI](YAGNI.md): don't build speculative abstractions to "stay DRY". When it's unclear whether similar code shares knowledge or only shape, the Rule of Three (Don Roberts, via Fowler's *Refactoring*) is a useful heuristic: wait for a third occurrence before abstracting. It applies only to that uncertain case. Knowledge you *know* is shared gets unified at two occurrences.

## Sources

- Hunt & Thomas, *The Pragmatic Programmer, 20th Anniversary Edition*, Topic 9, official excerpt: https://media.pragprog.com/titles/tpp20/dry.pdf
- Bill Venners, "Orthogonality and the DRY Principle: A Conversation with Andy Hunt and Dave Thomas", Artima, 2003: https://www.artima.com/articles/orthogonality-and-the-dry-principle
