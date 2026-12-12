# Information Hiding — Hide What Is Likely to Change

> **We propose instead that one begins with a list of difficult design decisions or design decisions which are likely to change. Each module is then designed to hide such a decision from the others.**
> — David L. Parnas, "On the Criteria To Be Used in Decomposing Systems into Modules", *Communications of the ACM* 15(12), December 1972, Conclusion

## Origin

Parnas decomposed the same small program (KWIC, a keyword-in-context index) in two ways and compared them.

- **The first** made "each major step in the processing a module". This is the familiar flowchart split.
- **The second** used information hiding as its criterion: "Every module in the second decomposition is characterized by its knowledge of a design decision which it hides from all others. Its interface or definition was chosen to reveal as little as possible about its inner workings."

He then listed design decisions "which are questionable and likely to change under many circumstances", such as the input format and whether all lines are kept in memory. He showed that in the second split each such change stays inside one module, while in the first it spreads across several.

His conclusion: "it is almost always incorrect to begin the decomposition of a system into modules on the basis of a flowchart."

## Deep modules

John Ousterhout (Stanford CS 190, and his book *A Philosophy of Software Design*) builds on Parnas and calls information hiding "the single most important idea in software design". From his course notes:

- "Goal: interface should be much simpler than the implementation"
- "If a change affects only a module's implementation, but not its interface, then it will not affect any other module"
- "Deep class: small interface, lots of functionality"; a shallow class has a "Complex interface and/or not much functionality", and "Shallow classes don't hide much information"
- "It's more important for a class to have a simple interface than a simple implementation"

He names the opposite **information leakage**: "Implementation details exposed, other classes depend on them". A common cause is "Temporal decomposition", where "Code structure reflects the order in which operations execute". In effect, that is Parnas's flowchart split. His remedy: "When you see information leakage, look for a way to bring all the information together in one place".

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Draw module boundaries around decisions likely to change (a file format, a storage engine, a vendor API, a business rule), not around the steps of a process.
- For each boundary, name the decision it hides. If you can't name one, the boundary may be ceremony.
- Prefer a few deep modules over many shallow ones. A wrapper that only renames or forwards its calls adds an interface without hiding anything.
- Keep the interface smaller than the knowledge behind it. Everything in the interface, including behaviour callers can observe, is something callers will come to depend on (see [Contracts](Contracts.md)).
- When one change keeps touching several modules, look for leaked knowledge and bring it together in one place. The same symptom is a coupling signal: see [Coupling](Coupling.md).

## What it is **not**

- Not "make everything private". Ousterhout: "Using classes does not necessarily guarantee information hiding!" His notes add that "private variables can still be leaked".
- Not "small classes". Ousterhout: "Size doesn't really matter that much"; "The most important thing is depth".

## Tensions

- [YAGNI](YAGNI.md): "likely to change" is a forecast. Hide decisions that exist today and that you have a reason to expect to change, not imagined ones. Ousterhout's own advice for general-purpose modules keeps the same line: "Overall capabilities reflect current needs".
- [Contracts](Contracts.md): hiding is never complete. Given enough callers, "there is no such thing as a private implementation" (Hyrum Wright), so keep what callers can observe small, too.
- [LoB](LoB.md): hiding a decision behind an interface moves its implementation away from the reader. LoB is kept when the call at the point of use says clearly what happens. The *how* can stay hidden.
- [DRY](DRY.md): a module that hides a decision gives that knowledge one authoritative home, so the two usually reinforce each other.
- [KISS](KISS.md): a deep module simplifies its callers. A shallow one only adds a layer.

## Sources

- D. L. Parnas, "On the Criteria To Be Used in Decomposing Systems into Modules", *Communications of the ACM* 15(12), Dec. 1972, pp. 1053–1058 (course copy): https://www.cse.sc.edu/~mgv/csce590f20/ParnasCriteria.pdf
- John Ousterhout, CS 190 lecture notes "Modular Design", Stanford, Winter 2018: https://web.stanford.edu/~ouster/cgi-bin/cs190-winter18/lecture.php?topic=modularDesign
- John Ousterhout, *A Philosophy of Software Design*, 2nd ed., 2021 (author's book page): https://web.stanford.edu/~ouster/cgi-bin/aposd.php
