---
name: engineer-assessment
description: Assess an engineer's capabilities from review findings against their work. Classify each finding by whether their level should catch it, its danger, and its measured blast radius, then name the patterns in what they miss. Use when asked to evaluate, benchmark, or coach an engineer from their ERD, design doc, or code.
---

The assessment (the bar, the ratings, the patterns) is about a person, so it stays in the user's management notes. Feedback to the engineer is a separate text the user approves, covered at the end.

## Steps

1. **Gather the findings and the catches.** A finding is a problem in the engineer's work, with a one-line statement and its evidence (`file:line`, a dated prod count, a quote from the artifact). A catch is a problem the engineer found or fixed themselves, for example one an earlier review raised privately that a later revision fixes. If no review exists, run [[technical-review]] first. Done when every finding has evidence.

2. **Set the bar** before rating anything. The user gives the engineer's level; if they haven't, ask. Describe in a few sentences what a capable engineer at that level, with the tools they actually use (AI assistance included), would do on this artifact: what they'd check, how far they'd follow the code, what they'd query. Then say what lies beyond the bar. One bar covers the whole assessment, even across several artifacts by the same engineer.

   Measure against the bar. The engineer's own past catches describe them; the bar describes what anyone at the level should do.

3. **Rate each finding** on three axes, kept separate. A finding can be expected at the level and harmless, or beyond the bar and dangerous.
   - **Expected at level:**
     - *should find*: every step it takes is within the bar;
     - *partly*: the core is within the bar, part of the evidence isn't;
     - *stretch*: it takes one step beyond the bar;
     - *beyond the bar*: it takes several steps beyond, chained reasoning across layers, or knowledge nobody wrote down.

     Give the reason as what finding it takes: which sources it crosses, for example the artifact itself, the code it names, another repo, live config or prod data, and whether steps must be chained.
   - **Danger:** the harm if it ships, and who bears it (users, money, data, the company). Grade it high, medium or low by how bad the harm is and how hard it is to undo.
   - **Blast radius:** how much it touches, from counts on a read replica: users, rows, transactions. Say whether it's live today or latent, and whether the engineer's work introduces it or leaves an existing one open. When nothing can be counted yet, write "unmeasured", say why, and label any estimate as inferred.

4. **Find the patterns.** The misses are the findings rated *should find* or *partly*. Group them by what it took to find them, and name each group's cause as the place the engineer stops, for example "doesn't look outside the service's own codebase". Then test each pattern:
   - The catches must not contradict it.
   - Its claimed cause must hold for your own process too. If you found the same issues without the help the cause says is needed, the cause is wrong.

   Done when each surviving pattern names the misses it covers. Several patterns are fine. If none survives, say so.

5. **Separate what can't wait.** A dangerous, live issue doesn't wait on coaching. List it apart, in your reply and in the write-up, for the user to take to whoever owns the affected system.

6. **Write it up** as `benchmark.md` in the review's directory. The user keeps reviews under `~/Documents/management/technical_reviews/<kind>/<year>_<project>/`, beside the review comments. If no directory exists for this review, ask the user where it belongs. The file holds:
   - the bar;
   - a table per artifact, with the finding, expected at level, danger, blast radius and the reason;
   - the patterns;
   - what can't wait.

   On a later revision, add a section scoring it against the same bar.

## Feedback to the engineer

The user decides what reaches the engineer. When they want the engineer to find the problems themselves, the feedback names where the remaining problems sit and what finds them, and leaves out the findings. Ask the user whether they've raised the pattern with the engineer before; if they have, end with the question of why it's still happening. It goes to the artifact under review as a general comment. Show it verbatim and post only after the user approves.
