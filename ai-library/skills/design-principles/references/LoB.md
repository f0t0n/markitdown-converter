# LoB — Locality of Behaviour

> **The behaviour of a unit of code should be as obvious as possible by looking only at that unit of code.**
> — Carson Gross, "Locality of Behaviour (LoB)", htmx essays, 29 May 2020

## Origin

Carson Gross (creator of htmx) named and stated the principle, building on Richard Gabriel:

> "The primary feature for easy maintenance is locality: Locality is that characteristic of source code that enables a programmer to understand that source by looking at only a small portion of it."
> — Richard P. Gabriel, *Patterns of Software: Tales from the Software Community* (1996)

Gross calls LoB a simpler, prescriptive form of Gabriel's statement. Where practical, and balanced against other concerns, a reader should be able to see *what a piece of code does* by inspecting it.

## The canonical example

In htmx, a button that issues a GET request carries that behaviour as an attribute on the button itself (`<button hx-get="/clicked">`). In the jQuery version, a click handler is attached to the button by ID from a separate script file. The first has good locality. In the second, the behaviour is spread across files and you get "spooky action at a distance", which makes maintenance harder.

## Surfacing behaviour ≠ inlining implementation

The usual objection is that LoB means inlining implementation details. Gross separates the two:

- **Bad:** inlining the *implementation* everywhere. That gives brittle, low-abstraction code.
- **Good:** making the *invocation or declaration* of a behaviour visible where it takes effect, while the implementation stays behind a clean abstraction.

A well-named function call is the model: you can see *that* it happens and roughly *what* happens, without seeing *how*.

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Keep the code that defines what something does close to that thing: in the same function, the same file, or the same component.
- Prefer explicit calls, parameters and declarations at the point of use over hidden mechanisms: global hooks, monkey-patching, implicit registration, distant config, decorators with non-obvious global effects, event buses, deep inheritance chains.
- When behaviour must live elsewhere, leave a visible reference at the point of use (a call, an attribute, a clearly named decorator) so a reader can follow it. A declaration at the point of use is local in Gross's sense, even when its implementation lives elsewhere.
- Measure the cost of a locality violation by distance: a few lines away is minor, a page away is worse, a separate file (or service) is serious.
- In new code, and where project conventions allow, colocate related code (handler, template, style, test) by feature rather than by file type. This goes beyond the essay itself; the project's established layout wins.

## Tensions (named explicitly in the essay)

- **[DRY](DRY.md).** Removing redundancy is good, but moving shared behaviour to a common place (e.g. putting an htmx attribute on a parent element instead of on each child) trades locality for DRY. Judge it case by case.
- **Separation of Concerns.** Splitting HTML, CSS and JS into separate files means a CSS change somewhere else can change how an element looks and behaves, with no visible cause at the element. Gross doesn't reject SoC, but notes that the growing use of inline styles (e.g. Tailwind CSS) suggests it is losing some favor with developers.

Gross calls LoB a subjective principle to *weigh*, not an absolute rule. Where practical, following it makes a codebase more humane, maintainable and sustainable.

## Sources

- Carson Gross, "Locality of Behaviour (LoB)", 2020: https://htmx.org/essays/locality-of-behaviour/
- Richard P. Gabriel, *Patterns of Software*, Oxford University Press, 1996: https://www.dreamsongs.com/Files/PatternsOfSoftware.pdf
