# Boring Technology — New Technology Must Earn Its Place

> **Let's say every company gets about three innovation tokens. You can spend these however you want, but the supply is fixed for a long while.**
> — Dan McKinley, "Choose Boring Technology", 30 March 2015

## Origin

Dan McKinley wrote the essay "in the year since leaving Etsy", drawing on his years there, and calls it "a distillation of the Kellan gestalt", after Kellan, who had been "placed in charge of me" at Etsy. He later turned it into a talk, published at boringtechnology.club. Each new or unproven technology spends one of a few innovation tokens: "If you choose to write your website in NodeJS, you just spent one of your innovation tokens. […] If you choose to write your own database, oh god, you're in trouble."

## Why boring wins

"Boring" doesn't mean bad:

> "'Boring' should not be conflated with 'bad.' […] The nice thing about boringness (so constrained) is that the capabilities of these things are well understood. But more importantly, their failure modes are well understood."

Every technology has unknown unknowns, "even for tech that's existed for decades. But for shiny new technology the magnitude of unknown unknowns is significantly larger, and this is important."

Every addition has a running cost:

> "Adding technology to your company comes with a cost. […] We call the baggage 'operations' and to a lesser extent 'cognitive overhead.' You have to monitor the thing. You have to figure out unit tests. You need to know the first thing about it to hack on it."

> "It is basically always the case that the long-term costs of keeping a system working reliably vastly exceed any inconveniences you encounter while building it. Mature and productive developers understand this."

On "best tool for the job" thinking: "Your job is keeping the company in business, god damn it. And the 'best' tool is the one that occupies the 'least worst' position for as many of your problems as possible."

## Choose new technology, sometimes

McKinley doesn't ban new technology. He makes it a deliberate decision:

> "One of the most worthwhile exercises I recommend here is to consider how you would solve your immediate problem without adding anything new. First, posing this question should detect the situation where the 'problem' is that someone really wants to use the technology. If that is the case, you should immediately abort."

> "It's helpful to write down exactly what it is about the current stack that makes solving the problem prohibitively expensive and difficult."

The process is meant to be light: "This process is not daunting, and it’s not much of a hassle. It’s a handful of questions to fill out as homework, followed by a meeting to talk about it."

When new technology overlaps or replaces something already in use: "you should set clear expectations about migrating old functionality to the new system. The policy should typically be 'we're committed to migrating,' with a proposed timeline."

## How to apply

*Practical guidance derived from the sources above; not source text.*

- Before adding a dependency, language, datastore or service, answer in writing: how would we solve this with what we already run? What exactly makes the current stack too costly here?
- Count the running cost, not just the build cost: monitoring, upgrades, security patches, tests, onboarding, and failure modes nobody on the team knows yet.
- Spend innovation tokens where the product is different from everyone else's, not on infrastructure that only needs to work.
- When new technology replaces old, commit to migrating fully, with a timeline. Two tools for the same job keep both costs.
- *This goes beyond the essay:* judge how hard the new technology would be to remove later (call sites, data stored in its format, a service to run). The harder it is, the more it belongs in the one-way-door process of [Reversibility](Reversibility.md).

## What it is **not**

- Not "never adopt anything new". It is a budget, and the question is what the token buys.
- Not "keep bad technology because it's familiar". McKinley: there is technology that is both boring and bad, and "You should not use any of that."

## Tensions

- [KISS](KISS.md): fewer technologies means fewer moving parts, but a boring stack can make one feature harder to build. McKinley's own example is Etsy's activity feeds: "It was much more complicated to implement the feature on that stack than it might have been with something like Redis (or maybe not)." The trade paid off: "activity feeds scaled up 20x while nobody was watching it at all."
- [YAGNI](YAGNI.md): adopting a technology "for later" is a presumptive feature with a permanent running cost.

## Sources

- Dan McKinley, "Choose Boring Technology", 30 March 2015: https://mcfunley.com/choose-boring-technology
- Dan McKinley, "Choose Boring Technology" (talk version, 2015): https://boringtechnology.club/
