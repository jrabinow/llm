# Codebase-wide questions go to graphify

A question that spans a whole codebase, such as "what else has this pattern?" or "what can this
test reach?", is answered with graphify. A scan written by hand in the conversation, or handed to
a subagent, reads the codebase into context file by file, at a cost in tokens the user has said
they won't pay.

The limit is on sweeping a whole codebase, not on delegating.

If graphify isn't available in the repo, say so and ask for it ([[package-management]]). Don't
fall back to a manual or subagent scan.
