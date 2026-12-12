# Coupling — What Changes Together Lives Together; Depend Toward Stability

> **The dependencies between packages in a design should be in the direction of the stability of the packages. A package should only depend upon packages that are more stable that it is.**
> — Robert C. Martin, the Stable Dependencies Principle, "Stability", *The C++ Report* (his "Engineering Notebook" column; set in small capitals in the original, "that" [sic])

## Origin

**Coupling and cohesion** come from Larry Constantine's structured design. The IEEE Computer Society's pioneer profile of him says: "The concept of coupling and cohesion developed by Constantine in the mid-1960s was first published in 1968 and repeated in the 1974 publication." That publication is W. P. Stevens, G. J. Myers and L. L. Constantine, "Structured Design", *IBM Systems Journal* 13(2), 1974. The profile adds that the two measures "have been the subject of more than 100 studies".

- **Coupling** measures how much one module depends on another.
- **Cohesion** measures how well the parts inside one module belong together.

Good structure aims for low coupling between modules and high cohesion within each.

**Dependency direction** was made explicit by Robert C. Martin in his *C++ Report* columns on package design ("Granularity", Nov/Dec 1996, and "Stability"):

- **Common Closure Principle (CCP):** "The classes in a package should be closed together against the same kinds of changes. A change that affects a package affects all the classes in that package." In his words, it gathers "together in one place all the classes that are likely to change for the same reasons. If two classes are so tightly bound, either physically or conceptually, such that they almost always change together; then they belong in the same package."
- **Acyclic Dependencies Principle (ADP):** "The dependency structure between packages must be a Directed Acyclic Graph (DAG). That is, there must be no cycles in the dependency structure." He ties it to "the morning after syndrome": when many developers change the same source files, work that ran yesterday is broken the next morning. His cure is packages released separately, so each team adopts new releases when it chooses, and a cycle defeats it: "If there are cycles in the dependency structure then the “morning after syndrome” cannot be avoided."
- **Stable Dependencies Principle (SDP):** the quote above. "Stable" here has a specific meaning: "stability is not a measure of the likelihood that a module will change; rather it is a measure of the difficulty in changing a module." His reasoning: "Any package that we expect to be volatile should not be depended upon by a package that is difficult to change! Otherwise the volatile package will also be difficult to change."

Martin wrote these for large systems, "most appropriate for applications that exceed 50,000 lines of C++ and require a team of engineers to write", and he did not expect the package structure to be planned up front: "This is why they aren’t designed at the start of the project."

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Group code by reason to change. If two parts almost always change together, put them together. If they change for different reasons, separate them, even when they look alike (see [DRY](DRY.md)).
- Point dependencies toward what is hard to change. In Martin's sense "stable" means hard to change (much depends on it), not unlikely to change. Code you expect to change often (UI, adapters, integrations, experiments) may depend on hard-to-change code (domain rules, core data types); hard-to-change code must not depend on it.
- Allow no cycles between modules or packages. When one appears, break it: move the shared piece into a module both can depend on, or invert one dependency with an interface owned by the stable side.
- Watch for hidden coupling: a shared mutable global, an import-time registry, or a database table written by two modules couples them without any visible import (see [LoB](LoB.md)).
- When a change keeps touching several modules at once, treat it as a coupling signal: merge them or move the boundary. It may also be leaked knowledge: see [Information hiding](InformationHiding.md).

## What it is **not**

- Not "zero coupling". Modules must talk to each other. The aim is few, explicit, stable connections.
- Not a rulebook. Martin offered his package metrics as something to experiment with: he "would deeply regret it if anybody suddenly decided that all their designs must unconditionally be conformant" to them.
- Not structure designed up front. Package boundaries grow with the code; a small program doesn't need them.

## Tensions

- [DRY](DRY.md): pulling look-alike code into one shared module couples everything that uses it. That is right when they change together for the same reason, and wrong when the likeness is a coincidence.
- [Information hiding](InformationHiding.md): a stable interface that hides a volatile decision is what lets dependencies point toward stability.
- [KISS](KISS.md): inverting a dependency adds an interface. Do it to remove a cycle or protect a stable core, not by default.

## Sources

- IEEE Computer Society, "Larry L. Constantine", Computer Pioneers profile: https://history.computer.org/pioneers/pdfs/C/Constantine.pdf
- W. P. Stevens, G. J. Myers, L. L. Constantine, "Structured Design", *IBM Systems Journal* 13(2), 1974, pp. 115–139, doi:10.1147/sj.132.0115 (citation via Wikipedia, "Coupling (computer programming)": https://en.wikipedia.org/wiki/Coupling_(computer_programming))
- Robert C. Martin, "Granularity", *The C++ Report*, Nov/Dec 1996 (copy): https://staff.cs.utu.fi/~jounsmed/doos_06/material/Granularity.pdf
- Robert C. Martin, "Stability", *The C++ Report* (the sixth "Engineering Notebook" column) (copy): https://staff.cs.utu.fi/~jounsmed/doos_06/material/Stability.pdf
