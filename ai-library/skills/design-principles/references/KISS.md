# KISS — Keep It Simple, Stupid

> **Keep it simple stupid**
> — Kelly Johnson, lead engineer of the Lockheed Skunk Works (he wrote it without the comma)

## Origin

The phrase was first noted by the U.S. Navy in 1960: Dalzell's slang dictionary records a "Project KISS" headed by Rear Admiral Paul D. Stroop, citing the *Chicago Daily Tribune*, 4 Dec 1960, p. 43. It is associated with aircraft engineer **Clarence "Kelly" Johnson** of the Lockheed Skunk Works (U-2, SR-71), who *reportedly* coined it. That attribution comes from Ben R. Rich, *Clarence Leonard (Kelly) Johnson 1910–1990: A Biographical Memoir*, National Academies Press, 1995, p. 13.

The defining story, as Wikipedia retells it (in its own words, not Johnson's): Johnson handed a team of design engineers a handful of tools, with the challenge that the jet aircraft they were designing must be repairable by an average mechanic in the field under combat conditions with only these tools.

On that reading, the word **"stupid" is not an insult to the designer.** Wikipedia says it refers to the relationship between the way things break and the sophistication available to repair them.

## What it means for software

The "average mechanic in the field under combat conditions" is the person who will next read, debug or change the code: a teammate, a future maintainer, or you at 3 a.m. during an incident, with ordinary tools and no time to reconstruct your clever idea. Design for that person.

Two classic statements of the same idea in software:

> "[…] there are two ways of constructing a software design: One way is to make it so simple that there are *obviously* no deficiencies and the other way is to make it so complicated that there are no *obvious* deficiencies. The first method is far more difficult."
> — C. A. R. Hoare, "The Emperor's Old Clothes", 1980 ACM Turing Award Lecture (*Communications of the ACM* 24(2), Feb 1981, p. 81)

> "Everyone knows that debugging is twice as hard as writing a program in the first place. So if you're as clever as you can be when you write it, how will you ever debug it?"
> — Brian Kernighan & P. J. Plauger, *The Elements of Programming Style* (2nd ed., 1978), ch. 2

Simplicity is the *harder* path. It takes deliberate effort to find the simplest design that fully solves the problem.

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Choose the most straightforward solution that fully solves the **actual** problem. Prefer boring, well-known constructs to clever ones.
- Prefer plain functions and data to class hierarchies, frameworks, metaprogramming, or indirection, unless the problem really needs them.
- Write code a newcomer can understand without a guided tour. If it needs a long comment to explain *how* it works, simplify it first.
- Minimize moving parts: fewer layers, fewer dependencies, fewer configuration knobs, fewer special cases.
- Make failures easy to diagnose. Errors should be obvious and local, and fixable with standard tools.
- When two solutions are equally correct, pick the one with fewer concepts and moving parts (not merely fewer characters: terse cleverness is not simplicity).

## What KISS is **not**

- Not "simplistic": the solution must still be correct and complete for the real requirements. Simple ≠ easy ≠ incomplete.
- Not a ban on abstraction: a good abstraction that *removes* complexity for its callers is KISS. One that only moves complexity elsewhere is not.

## Related

- [YAGNI](YAGNI.md): the most common source of needless complexity is building for imagined future needs.
- [DRY](DRY.md): removing duplicated knowledge simplifies change, but abstracting away *coincidental* code similarity adds complexity.
- [LoB](LoB.md): code you can understand by looking at it is simpler to maintain.

## Sources

- Wikipedia, "KISS principle": https://en.wikipedia.org/wiki/KISS_principle (citing Rich 1995; Dalzell, *Routledge Dictionary of Modern American Slang*, 2009, p. 595)
- C. A. R. Hoare, "The Emperor's Old Clothes", *Communications of the ACM* 24(2), 1981, pp. 75–83
- B. Kernighan & P. J. Plauger, *The Elements of Programming Style*, 2nd ed., McGraw-Hill, 1978, ch. 2
