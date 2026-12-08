# Tier 2: a few subagents

You alone hold the coordinator's, the PM's and the runner's roles. Read [SKILL.md](SKILL.md) first, then [roles-and-steps.md](roles-and-steps.md): each subagent's type and every node's steps are the same as in tier 3.

Name the role you act in, as "Roles" in [protocol.md](protocol.md) says. Follow [pm.md](pm.md) and [runner.md](runner.md) as your own briefs, apart from their seat claims: your one claim is the run lock. Where a brief or a step sends a message to the PM or the runner, act on it yourself, and go on at once: no reply will wake you. Tell the user what it sends the coordinator, except `PROPOSALS <path>`, which goes to the productivity agent. When you take the run lock, record the PM seat and take the user queue's ownership. "The PM seat" in SKILL.md says how, for the PM. Hand off at the runner's mark, the lowest your roles carry, which runner.md's "Keep yourself small" gives. A batch run by hand is in flight until its sweep has run. Your handoff names this file as your successor's brief.

## Steps

1. **Settle the rules.** Register the run: add its line, `<run><TAB><main working tree path>`, to the hq repo's `runs.tsv` with a run name not already there, record `Run name: <run>` in the learnings log, and remove the line when the run is over, so peers reach you at `role:coord.<run>` ("The coordinator seat" in SKILL.md). A run already in `runs.tsv` keeps its line and name across a handoff or a tier switch, so skip this then. Record the purpose in the user's words and fill in protocol.md. Write the standing args, `setup.sh` and `full-tests.sh`, and generate `queue.env` from them, as "The standing args" in [run-notes.md](run-notes.md) says.
2. **Run the runner's loop**, steps 1 to 8 of "The runner's steps" in tier-3.md. Three parts differ:
   - **Dispatch** at most five nodes at a time. With the Workflow tool, dispatch as step 6 says. Without it, run each node's steps by hand, as "The node steps" in roles-and-steps.md says.
   - **A human-side issue** gets its tab as step 4 says. Without herdr, or for a tab you can't open, grill the issue in-session as "Roles" in protocol.md says. Tabs reach you at `role:pm.<run>`, as [tab.md](tab.md) says.
   - **The run's end**, in step 8, tells the user which of its sessions are still open. A tier-2 run opens no workspace of its own, so there is none to tear down.

Done when the frontier is empty or holds only issues waiting on the user, and no `frontier/*` branch belongs to a closed issue. Each tab you opened has also sent `DONE`. Once step 8's productivity reviewer has reported, release the run lock as "The coordinator seat" in SKILL.md says.
