# Subagent jobs and node steps in tiers 2 and 3

An agent doing the same job starts with the same context and follows the same steps in tier 2 and tier 3.

## Jobs

Every subagent a run starts takes the type its job's row gives, in either tier. A typed agent starts without the global rules and the skill listing, so its context starts at a small fraction of `general-purpose`'s. A type not loaded in the session falls back as SKILL.md's worker note says.

| Job | `subagent_type` | Starts from |
|---|---|---|
| A node's workers: preflight, prep, takeover, implementer, stage, baseline, reviewer, straw-man, fixer, sweep | `frontier-worker` | its prompt in the run's script copy of workflow.js, rendered from the run's args |
| Preparing work: reconciling, the Environment section, credential probes, the graph | `frontier-worker` | "Preparing work" in [SKILL.md](SKILL.md) |
| Other work that writes, such as a prototype, an install or a cleanup | `frontier-worker` | a brief stating the task, the rule to apply and what must never be touched |
| An investigation: a question about the code, the data, a system or the web | `investigator` | the question and where to look |
| A review of tooling the run installs ("Where any of these is missing" in SKILL.md) | `reviewer` | what to review and the sources to judge it against |
| A check that needs a browser | `general-purpose`, the only type with the browser tools | the question and the pages to check |
| The productivity reviewer | `frontier-worker` | [reviewer.md](reviewer.md), as runner.md's "The productivity reviewer" says |

A relay is a SendMessage you send yourself, never an agent.

## The node steps

Every node goes through the steps in the run's script copy of workflow.js ("One script copy" in [run-notes.md](run-notes.md)), whose header and prompts state each one. Tier 3's runner runs them with the Workflow tool, as tier-3.md's step 6 says, and so does a tier-2 session that has the tool. A tier-2 session without it runs the same steps by hand:

1. Build the batch's args with `frontier-args`, as tier-3.md's step 6 says. Read every step from that copy. Each worker's prompt is its step's prompt function there, rendered with every argument the copy's call passes it, from that args file and the node's progress.
2. Start each worker with the Agent tool in the background, with every option the copy's `agent` call gives it through `OPT`, such as `subagent_type`, `model` and `isolation`.
3. Take the steps in the order the copy's `run`, `reviewCycle` and closing lines take them, from the preflight to the sweep. Act on each report as the copy does.
4. Run the merge queue ("The merge queue" in SKILL.md) each time a node ends `queued`, since no follow reads a run made by hand.

Done when every node has the status `run` would give it and the batch's sweep has run. Act on each status as tier-3.md's step 8 says.
