# Contracts — Observable Behaviour Gets Depended On

> **With a sufficient number of users of an API, it does not matter what you promise in the contract: all observable behaviors of your system will be depended on by somebody.**
> — Hyrum Wright, "Hyrum's Law", hyrumslaw.com

## Origin

Hyrum Wright made the observation as a software engineer at Google: "Over the past couple years of doing low-level infrastructure migrations in one of the most complex software systems on the planet, I've made some observations about the differences between an interface and its implementations." He credits Titus Winters with naming it "Hyrum's Law". His page explains how the gap between interface and implementation closes:

> "Given enough use, there is no such thing as a private implementation. That is, if an interface has enough consumers, they will collectively depend on every aspect of the implementation, intentionally or not."

> "Not all consumers depend upon the same implicit interface, but given enough consumers, the implicit interface will eventually exactly match the implementation. At this point, the interface has evaporated: the implementation has become the interface, and any changes to it will violate consumer expectations."

His example: an interface that promises nothing about performance still gets callers who rely on its current speed.

## Why it matters over time

*Software Engineering at Google* (Winters, Manshreck, Wright, 2020) puts Hyrum's Law at the centre of change over time. Chapter 1 opens: "Within Google, we sometimes say, 'Software engineering is programming integrated over time.'" On the law itself:

> "In our experience, this axiom is a dominant factor in any discussion of changing software over time. It is conceptually akin to entropy […] We can mitigate it, but we know that it can never be eradicated."

Its example is hash ordering: "programmers will write programs that depend on the order in which a hash table is traversed, if they have the ability to do so." Even randomising the order doesn't fully help, because "there is code that uses hash iteration ordering as an inefficient random-number generator."

## Changing a contract safely

**Parallel change** (Danilo Sato, martinfowler.com, 2014; first documented by Joshua Kerievsky in 2006):

> "Parallel change, also known as expand and contract, is a pattern to implement backward-incompatible changes to an interface in a safe manner, by breaking the change into three distinct phases: expand, migrate, and contract."

First, expand the interface to support both the old and new versions. Then migrate every client, which for external clients "will be the longest phase". Finally, contract by removing the old version. Sato notes that database refactorings and remote API changes follow the same pattern.

**Semantic Versioning 2.0.0** (Tom Preston-Werner) makes the contract explicit:

> "Software using Semantic Versioning MUST declare a public API. This API could be declared in the code itself or exist strictly in documentation."

> "Major version X (X.y.z | X > 0) MUST be incremented if any backward incompatible changes are introduced to the public API."

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Treat everything observable as part of the contract: output format and ordering, error messages and codes, timing, defaults, file layouts, persisted data. Publishing it, or storing it, is when the clock starts.
- Keep the observable surface small. Don't expose what callers don't need ([Information hiding](InformationHiding.md)).
- Make an incompatible change to a published contract in steps (expand, migrate, contract), not in place. For a persisted format, keep reading the old version until no old data is left. Whether to add a version marker before you need one follows the hook rule in [Reversibility](Reversibility.md).
- Declare what is public, and signal a breaking change: a major version, a changelog entry, a deprecation period.
- Before calling a change "internal", check who can observe it: other teams, stored files, logs other tools parse, scripts built on CLI output.

## What it is **not**

- Not "never change anything". The cost of a change grows with how many people can observe it, so plan the migration.
- Not a reason to treat a prototype like a platform. What is sustainable depends on "the expected life span of your software" (*Software Engineering at Google*), and SemVer says of initial development: "Major version zero (0.y.z) is for initial development. Anything MAY change at any time."
- Not a reason to freeze private code that nothing outside can observe. Hyrum's Law applies to what callers can observe.

## Tensions

- [Information hiding](InformationHiding.md): a small interface hides decisions, but Hyrum's Law says callers will find the rest. Hide what you can, and assume that what callers can observe is promised.
- [Reversibility](Reversibility.md): a published contract is a one-way door. Design it with care, and keep a way to evolve it, such as a version field or an expand phase.
- [YAGNI](YAGNI.md): don't version or abstract an interface nobody else uses yet. Do keep the published surface minimal, because shrinking it later is a breaking change.
- [KISS](KISS.md): running old and new versions side by side adds complexity for a while. Contract as soon as the migration is done.

## Sources

- Hyrum Wright, "Hyrum's Law": https://www.hyrumslaw.com/
- Titus Winters, Tom Manshreck, Hyrum Wright, *Software Engineering at Google*, O'Reilly, March 2020 (book page: https://abseil.io/resources/swe-book), ch. 1 "What Is Software Engineering?" (written by Titus Winters, edited by Tom Manshreck): https://abseil.io/resources/swe-book/html/ch01.html
- Danilo Sato, "Parallel Change", 13 May 2014: https://martinfowler.com/bliki/ParallelChange.html
- Tom Preston-Werner, *Semantic Versioning 2.0.0* (CC BY 3.0), spec source: https://raw.githubusercontent.com/semver/semver/master/semver.md (published at https://semver.org/)
