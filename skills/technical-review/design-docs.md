# Design documents

A design review checks the claims an ERD makes against their sources of truth and tests each part of the design for a simpler way to its result, then hands the author the problems that survive. The author owns the design: the review ends at the problem, and the fix stays theirs.

## Steps

1. **Read the whole artifact.** The page body; every inline and footer comment with its replies, following pagination to the last page; and any companion page the ERD says ships with it. Done when every open thread has been read, so you know which earlier review points the page already answers.

2. **Take the user's exclusions.** The user may set topics aside ("don't worry about the logs"). Those topics leave the review entirely: no findings, no comments, and no mention of them, even where you found something.

3. **Verify each load-bearing claim** against where the truth lives:
   - Code: read it and cite `file:line`. Delegate a wide sweep to a subagent, and spot-check its load-bearing answers before relying on them.
   - Data: query a read replica. Read a store that holds protected data, such as a service database with customer tables, only after the user approves; [[data-governance]] says how to class one you haven't opened. A production credential you read to connect needs its own grant ([[production-authorization]]). Sensitive values stay in the database. Compare them inside SQL and return only counts, ids and column names. Read the schema and key names before writing the comparison.
   - Infrastructure: read-only control-plane calls.

   **Prove an absence with a positive control.** Before reporting that something is missing, show that the same search finds a known instance of it. A filter that matches the wrong line returns zero and proves nothing.

   Label each claim observed, inferred, unknown, value or goal ([[aporia]]). Done when every finding cites its evidence.

4. **Pressure-test every component and decision for simplicity.** A component is each part the design adds or changes; a decision is each choice it makes between ways of doing something. For each, ask whether a simpler approach reaches the same result: fewer parts, something that already exists, or nothing at all. An alternative counts only if it meets every goal and constraint the page states; one that drops a goal or breaks a constraint is a trade-off, and a finding only when the page never weighs it. Verify each alternative's claims as step 3 does, with evidence and a label. Done when every component and decision has a simpler alternative, with what it removes and what it would cost; an unweighed trade-off, with what it drops; or a verdict that none was found.

5. **Walk the experience.** Follow [`ui-ux.md`](ui-ux.md) for what the design gives a person on a screen or at a command line. Rank each finding from `ui-ux.md` in step 6 beside the entry of equal consequence. One that can lose people's work ranks beside steps that break production. Done when its three steps are done, or nothing in the design reaches a person.

6. **Rank the findings** by consequence:
   1. Steps that fail or break production when executed as written.
   2. A problem the page states, left open by the design.
   3. A stated goal the design misses.
   4. Reasoning that doesn't hold, such as an argument against an alternative that applies equally to the chosen design.
   5. A simpler approach that reaches the same result, or an unweighed trade-off.
   6. Small fixes.

   Check the seams too: contradictions between sections, ordering between the ERD's steps and a companion page's, and earlier review comments the page leaves unaddressed.

7. **Report to the user first**, ranked, in the session. The user decides which findings become comments.

8. **Draft comments** for the findings the user picks, following the rules below. The `talus-atlassian` skill covers posting.

## Comment rules

- **Describe the problem: what the page says, what the code or data shows, and the consequence.** Stop there. The prescription belongs to the author, who knows constraints the reviewer can't see. A prescribed fix also turns the thread into a debate about the fix while the problem goes unexamined. A simplicity finding states the fact that shows a part carries more than the result needs, such as "`X` already does this (`file:line`)" or "no goal the page states needs `Y`"; for a trade-off, the goal it drops and that the page never weighs it.
- One problem per comment, anchored to the exact page text it concerns. Refetch the page and count the anchor's occurrences before posting.
- Carry the evidence in the comment, such as a `file:line` or a count from prod with its date, so the author can check it without asking.
