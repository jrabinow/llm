---
name: research
description: Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

Spin up a **background agent** to do the research, so you keep working while it reads.

Its job:

1. Investigate the question against **primary sources** — official docs, source code, specs, first-party APIs — not a secondary write-up of them. Follow every claim back to the source that owns it.
2. Write the findings to a single Markdown file. Cite the source of each sourced claim, give each inference beside the cited claims it rests on, and where sources conflict, give each version beside its source. A claim that neither a source nor a stated inference supports goes only under a closing **open questions** section, with every part of the question no source answered, each with the evidence that would settle it.
3. Save it where the repo already keeps such notes; match the existing convention, and if there is none, put it in ~/data/llm/research/YYYY-MM-DD_title.md
4. When the question asks for a subject's history, rivals or future, also work through the parts of **A subject's history, rivals and future** below that it asks for. The brief carries that section.

## A subject's history, rivals and future

These parts serve a question about a subject's arc or position: how it came to be where it is, how it stands against its rivals, or which futures it faces. A lookup of a fact, such as a roadmap item, a deprecation date or an API's behaviour, stays ordinary research. Work through each part the question asks for. Where a part needs another the question didn't ask for, add only what it needs, such as the forks a comparison refers to. Where a part builds on a skipped part, say what it rests on instead. A part that doesn't fit the subject, such as rivals for an event, is skipped with the reason stated. A secondary source counts wherever no primary source holds the fact; cite each as what it is.

1. **History.** Give the context and need the subject was born into, and the named people, institutions or forces that drove it, with what each pushed and why. Give its turning points, successes and failures, each with a date. A turning point is a fork: record what was chosen, what was declined, and what each road cost. Then trace each turning point's choice forward to a present-day feature: a capability, path dependence, or baggage. One choice is often two of these.
2. **Comparison.** Choose the alternatives that reveal most, and say why each earns its place. These are usually the direct substitute, the one that took the other branch at one of the subject's forks, and the one strongest where the subject is weakest. Assess the subject and every alternative on one set of dimensions, chosen so the subject's uniqueness has somewhere to show. For each, record strengths, weaknesses and what is unique to it. Say why people adopt the subject and why they abandon it. Search for abandonment as hard as for adoption.
3. **Futures.** Give each capability, path dependence and piece of baggage from the history its consequence for the future, tested against the position the comparison found. State a time horizon. Over it, lay out up to three credible paths, ranked by probability rather than spread as optimistic, base and pessimistic. Each path is an inference from a named feature of the history. Give each its preconditions and its early warning signals: events a reader can check for after the file is written. When fewer than three paths are credible, the open questions say what evidence would make another one credible.

Adapted and condensed from `skills/two-axis-research/SKILL.md` in github.com/coolTheWorld/evolution-skills (commit 78058374), under the Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0
