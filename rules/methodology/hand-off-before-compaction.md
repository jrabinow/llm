# Hand off before compaction

Hand the work to a fresh session while this one still holds all of it. Automatic compaction
replaces the context with a summary, and the summary keeps conclusions while it drops what they
rest on: why a decision went one way, which step is half done, what was already ruled out. The
session then carries on as if it still knew. A compaction means the handoff came too late.

The `context-guard` hook warns when the context has grown large, and again when the handoff is
overdue. At the first warning, finish the step in hand if it ends within a few tool calls, park it
otherwise, and hand off: with `/perform-handoff`, or through the handoff path of the skill whose
seat you hold. At "overdue", park at once and hand off. After the warning, this session starts no
new work: a request the user sends then goes into the handoff as the successor's first task, and
you tell the user so.

Act on a correction the user gave this session before any handoff, warned or not, and write
it into the handoff. At "overdue", it goes in as the successor's first task instead.

A session holding a run's PM seat, or a tier 1 or 2 run's lock, gets its first warning far below
compaction. Such a session runs long and re-reads its whole context on every call. Its successor
starts near a fresh session's size, so every call made after the handoff costs less. That early
mark belongs to those two claims alone: only those claims show the guard a long run, and elsewhere
an extra handoff costs about 0.5M tokens, weighted by price (3.7–10.6M raw, mostly cache reads).
Treat that mark as the first warning above.

Without the guard, hand off at the first natural boundary after a long stretch of work, while you
can still restate every open decision and half-done step.

The guard records a compaction that happens anyway in the tune notes itself.
