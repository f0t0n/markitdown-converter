# Reversibility — Spend Deliberation on One-Way Doors

> **Some decisions are consequential and irreversible or nearly irreversible – one-way doors – and these decisions must be made methodically, carefully, slowly, with great deliberation and consultation. […] But most decisions aren't like that – they are changeable, reversible – they're two-way doors.**
> — Jeff Bezos, 2015 Letter to Amazon Shareholders (published April 2016, SEC Form 8-K Exhibit 99.1)

## Origin

Bezos called the two kinds Type 1 and Type 2 decisions, and named the failure mode that comes with growth:

> "As organizations get larger, there seems to be a tendency to use the heavy-weight Type 1 decision-making process on most decisions, including many Type 2 decisions. The end result of this is slowness, unthoughtful risk aversion, failure to experiment sufficiently, and consequently diminished invention."

The opposite mistake is rarer but fatal. His footnote: "Any companies that habitually use the light-weight Type 2 decision-making process to make Type 1 decisions go extinct before they get large."

A year later he summarised it: "Many decisions are reversible, two-way doors. Those decisions can use a light-weight process. For those, so what if you're wrong?" (2016 Letter to Shareholders).

## Irreversibility drives complexity

In software the idea is older, and came by way of lean manufacturing. Martin Fowler reports a talk by the economist Enrico Zaninotto at XP 2002:

> "One aspect I found particularly interesting was his comment that irreversibility was one of the prime drivers of complexity. […] I think that one of an architect's most important tasks is to remove architecture by finding ways to eliminate irreversibility in software designs."
> — Martin Fowler, "Who Needs an Architect?", *IEEE Software*, July/August 2003

In the same column Fowler defines architecture, half seriously, as "things that people perceive as hard to change." His example is a database schema that stopped being architectural once a colleague made schema changes and data migrations easy.

In "Is Design Dead?" he draws the consequence for design:

> "If you can easily change your decisions, this means it's less important to get them right - which makes your life much simpler. The consequence for evolutionary design is that designers need to think about how they can avoid irreversibility in their decisions. Rather than trying to get the right decision now, look for a way to either put off the decision until later (when you'll have more information) or make the decision in such a way that you'll be able to reverse it later on without too much difficulty."

## The last responsible moment

Mary and Tom Poppendieck give the timing rule, in *Lean Software Development: An Agile Toolkit* (2003), Chapter 3 "Decide as Late as Possible", Tool 8:

> "Concurrent development makes it possible to delay commitment until the last responsible moment, that is, the moment at which failing to make a decision eliminates an important alternative. If commitments are delayed beyond the last responsible moment, then decisions are made by default, which is generally not a good approach to making decisions."

They credit the term to the Lean Construction Institute. Waiting is not free, and it is not procrastination: "Procrastinating is not the same as making decisions at the last responsible moment; in fact, delaying decisions is hard work." Its payoff: "Delaying irreversible decisions until uncertainty is reduced has economic value."

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Sort each decision first: one-way door or two-way door. The answer decides how much analysis it deserves.
- Usual one-way doors in software: persisted data formats and schemas, public interfaces other teams or customers call, the security and trust model, anything published that can't be recalled, and a dependency or vendor that would be costly to remove (many call sites, data stored in its format, a service to run). Classify by removal cost, not by category: treating every dependency as a one-way door is the heavy-process mistake Bezos warns about.
- Two-way doors (internal structure, private names, a library behind your own interface) get a quick decision; Bezos: "by high judgment individuals or small groups". Don't hold them to the one-way-door process.
- For a one-way door, name the cheapest hook that keeps the known next step possible (a version field in a persisted format, a migration path). Propose it to the person in a sentence, before the door closes, and add it only on their yes, however small. Never build the next step itself: that is [YAGNI](YAGNI.md). The other principle files point here for this rule.
- Where it is cheap, turn a one-way door into a two-way door: make the schema migratable, ship behind a flag.
- Decide at the last responsible moment: late enough to know more, never so late that an important option disappears or the decision gets made by default.

## What it is **not**

- Not a licence to delay everything. Past the last responsible moment, a decision gets made by default.
- Not a reason to make every part of a system easy to change. Fowler quotes Ralph Johnson in the same column: "Making something easy to change makes the overall system a little more complex, and making everything easy to change makes the entire system very complex."

## Tensions

- [YAGNI](YAGNI.md): YAGNI says don't build for the future; Reversibility says keep the future reachable where undoing is costly. They meet at the hook rule above. The Poppendiecks hold both: among their tactics for deciding late is "Defer implementation of future capabilities: Implement only the simplest code that will satisfy immediate needs rather than putting in capabilities you “know” you will need in the future", and they warn that "options are not free". YAGNI's own guidance is the same: mention a costly-to-retrofit need in a sentence rather than build it.
- [KISS](KISS.md): a migration path or a version field adds a little complexity now. Spend it only on one-way doors.

## Sources

- Jeff Bezos, 2015 Letter to Shareholders, SEC Form 8-K Exhibit 99.1, April 2016: https://www.sec.gov/Archives/edgar/data/1018724/000119312516530910/d168744dex991.htm
- Jeff Bezos, 2016 Letter to Shareholders: https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders
- Martin Fowler, "Who Needs an Architect?", *IEEE Software*, July/August 2003: https://martinfowler.com/ieeeSoftware/whoNeedsArchitect.pdf
- Martin Fowler, "Is Design Dead?", May 2004 (first given as an XP 2000 keynote), section "Reversibility": https://martinfowler.com/articles/designDead.html
- Mary Poppendieck & Tom Poppendieck, *Lean Software Development: An Agile Toolkit*, Addison-Wesley, 2003, ch. 3, Tool 8 (publisher's sample chapter): https://ptgmedia.pearsoncmg.com/images/9780321150783/samplepages/0321150783.pdf
