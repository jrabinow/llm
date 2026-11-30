---
description: Catch the user up since their last prompt - product changes, risks, trade-offs and questions for them
argument-hint: [project or run to cover, or blank for this session's work]
---

Catch the user up on what happened since the last message they typed in this session before this
command, so one read tells them what changed and what needs them. $ARGUMENTS, when given, narrows
it to one project or run.

The window runs from that message to now: your own work, tool results, and every report from
subagents, workflows and other sessions that arrived since. Task notifications and messages from
other sessions arrive in the user's turn too, but only the user's own typed message starts the
window; with no earlier typed message, it runs from the session's start. After a compaction, this
session's transcript (`~/.claude/projects/<project dir>/<session id>.jsonl`) still holds every turn
and its time.

Where a record holds the state, take the items from it rather than from memory or an agent's
report. What waits on the user is in this workspace's user queue, which
`~/.local/share/llm/bin/user-queue` prints; confirm its open items with the queue's owner, as
`rules/methodology/user-queue.md` says. In `hq`, each other workspace appears as its counts and
owner, one line per workspace before the closing line, since their items are put to the user in
their own workspace. In a
clear-frontier run, the decisions log's "For the user's review" section and what
`~/.local/share/llm/bin/frontier-plan` reports hold the rest, the same sources the coordinator's
status comes from. Everything this session or a run in this workspace has put to the user that
still waits on them goes in, however long ago it was raised, under whichever section below fits
it.

Give the sections in this order, each item a sentence or two with its evidence (an issue, commit,
file:line or the report that raised it), marked observed or inferred:

1. **Questions for you**: what only the user can answer, other than a choice between options. A
   question that asks for a fact only they hold, such as a commitment or a plan, gives what each
   answer would lead to; every other question gives your recommended answer.
2. **Trade-offs that need your call**: each choice between options that waits on the user, with
   the options, what each costs, and your recommendation, worked out as the product-judgment rule
   describes.
3. **Risks and dangers to examine**: what could do harm that can't be confidently undone, fixed
   ones included so the user can check the fix.
4. **Major product changes**: what the product now does differently, as behaviour rather than
   the work done to get there.

Put each item's id beside its name when it has one. A section with nothing in it says "None."
End with one line on what is in flight and what happens next without the user.
