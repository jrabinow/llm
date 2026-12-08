# Tier 3: full system

The full system: a coordinator that talks to the user and serves every project, a PM tab, a runner tab that moves all the work, interactive tabs for the human side, and workflows that run every background issue as a node. Read [SKILL.md](SKILL.md) first; "Preparing work" there defines what steps 3 and 5 produce. [roles-and-steps.md](roles-and-steps.md) gives each subagent's type and every node's steps, the same in tier 2. Each role's area is its row of "Roles" in [protocol.md](protocol.md), and `~/.local/share/llm/bin/frontier-role-guard` holds the coordinator to its row (SKILL.md, "Enforcement").

## The coordinator

You talk to the user, for every tier-3 run at once (SKILL.md, "The coordinator seat"). The messages you send other sessions are listed in your row of "Roles" in protocol.md, and each names its run. Everything else is delegated: an investigation or session tooling to a background agent (the Agent tool) of the type its job has in roles-and-steps.md, the work itself to the runner.

1. **Settle the rules with the user** before any brief goes out: the project's purpose in the user's words (the PM records it first under standing answers), the filled-in [protocol.md](protocol.md), and every rule an agent must follow in this repo (commit signing, attribution and files never to print are typical), written once into each brief and `args-base.json`'s `rules`, as [run-notes.md](run-notes.md) says. Workers see no global rules, so `rules` and the worker type's system prompt are their only source of commit, signing and secrets rules: keep the two in step. A protocol changed mid-run costs the user's time, because tabs briefed under the old rules ask under them.
2. **Name the run and open its tabs.** A successor coordinator skips this step for a run already in `runs.tsv`. Set `<run>`, a short name for the repo not already in `runs.tsv`, once per run, record `Run name: <run>` in the learnings log, and add the run's line to the hq repo's `runs.tsv`. Then create the run's workspace, labelled `<run>`, and its user-queue directory with `~/.local/share/llm/bin/workspace-ctl create <run> <its repo>`. `<its repo>` is the run's main working tree, which already exists: `create` makes a repo only at a new path, for a new project. It finds each one that exists. When it refuses, because the label is paused or its workspace runs on another repo, stop here, take the run's line back out of `runs.tsv`, and put the choice to the user: resume that workspace, take another run name, or use that workspace's repo. Then claim `refs/claims/pm` in the run's repo for `<run>-pm` with the create-only claim in SKILL.md's "What the repo needs" (`$id` `pm`, `$who` `<run>-pm`), which fails if the ref exists; a claim already there is replaced with the command in "The PM seat", as that section says. Then open the PM's tab as `<run>-pm` with a brief made from [pm.md](pm.md), and the runner's tab as `<run>-runner` with a brief made from [runner.md](runner.md), as [Human side with herdr](#human-side-with-herdr) says.
3. **Then serve the user**:
   - **Status** comes from each run's decisions log and `~/.local/share/llm/bin/frontier-plan` run in its repo, and what waits on the user from what `~/.local/share/llm/bin/user-queue` prints in `hq`: hq's own items, the productivity reviewer's proposals among them, and the counts for each run's workspace, never from memory; "What waits on the user" in protocol.md says how.
   - **`EMERGENCY STOP` from any peer** goes to the user at once, verbatim: that peer's handoff failed and it has stopped. When the user says to go on, pass their words to the runner.
   - **A `LIMIT:` line from the runner** goes to the user at once. When the user says it's solved, send the runner `LIMIT CLEARED`.
   - **A tab the runner can't bring to one reachable, briefed session** ("Human side with herdr"), with its reason, goes to the user.
   - **The user's answers** go verbatim to whoever owns their subject: answers that set direction (what the product does, any new work) to the PM, which files the issues; answers about keeping the current work moving (its runs, scripts and setup) to the runner.
   - **`PROPOSALS <path>` from the runner**: forward the `PROPOSALS <path>` line, verbatim, to the productivity agent, which decides the productivity reviewer's proposals in that run record, as [reviewer.md](reviewer.md)'s "Output" says.
   - **`[<run>] PROPOSAL ...` from the productivity agent**: forward it verbatim to that run's runner.
   - **The user asking for a new project**: run `~/.local/share/llm/bin/workspace-ctl create <label> <repo> --session <name>`, then send the session its first task, `/clear-frontier` with the user's request verbatim, by SendMessage.
   - **The user asking to pause, resume, stop, restore or terminate a run's workspace**: run `~/.local/share/llm/bin/workspace-ctl pause|resume|stop|restore|terminate <run>` from hq. Pause freezes the workspace's sessions, and resume continues them. Stop ends them and closes the workspace, keeping the run's claims, records and runs.tsv line. Restore reopens it with each session back in its own conversation. Terminate ends the run's workspace for good. A user's "tear down" means stop when they plan to restore, and terminate only when they say the run is over; ask when they say neither. After a resume, tell the run's runner, so it restarts any turn the freeze cut off. After each restore run, whatever its exit, find the run's PM and runner among the sessions it printed as `Restored` or `Woke`, since they are the seats that start workflows and background agents. Tell each of them that their workspace is back, and that the workflows and background agents they ran ended at stop, with their issue claims still held. Resume a paused workspace before stop or terminate, and restore a stopped one before terminate. Exit 0 means it is done. Exit 1 is a refusal or a failed call. When stop refuses because a session is in a turn, run it again at your next wake. After three such refusals, tell the user which session keeps the workspace running. When terminate refuses because sessions still run, ask each one it names to hand off and end, and run it again at your next wake once they have ended. Otherwise tell the user what it printed.
   - **A change to a skill, a rule, a command or an agent definition that the user asks for**: file it by the route that "Changes to skills, rules and commands" in [SKILL.md](SKILL.md) gives. The user answers it in its settling seat's tab, or tells you and you relay the answer verbatim to that seat. A change's status comes from its file in the queue, whoever filed it.

## The runner's steps

The runner runs steps 1 to 8 below, in a loop, with background agents for the preparation work. Its messages in and out are in [runner.md](runner.md).

### 1. List the frontier

`~/.local/share/llm/bin/frontier-plan` reads main's issue files, the claims and the run notes, and prints what is dispatchable, in flight, held outside the workflow, waiting and stale; the graph lives in the issue files alone.

### 2. Triage the ready set

Sort each dispatchable issue by who can settle it, using "Who settles what" in protocol.md:

- **Human side**: the issue needs what protocol.md gives the user. It goes to a tab (step 4).
- **PM**: the issue has an open question the purpose can settle, or no objective done-when ("polish the views so they answer real questions"). Send the PM `ASK <issue> from runner: <the open question as the issue states it, or "no objective done-when">`. When the PM has settled it, the issue holds its decision, a done-when and a gate, and the PM sends `SETTLED <issue>`.
- **Background side**: everything else.

Leave out issues still waiting on the PM or the user. Prepare the human-side issues first in step 3, so their tabs open next: they gate much of what follows, and their answers arrive while background work runs.

Done when every ready issue is sorted.

### 3. Prepare the batch

Have one background agent reconcile the whole batch and generate the Environment section into `<run-state dir>/environment.md`, and have another write the credential probes, as "Preparing work" in SKILL.md describes. Send each new Environment section to the PM.

Done when every issue in the batch is reconciled, the Environment section is generated, and every credential-touching issue has its probe or, when it needs a new credential, is set aside, its request sent to the PM.

### 4. Start the human side

Open a tab per human-side issue, with a brief made from [tab.md](tab.md). An issue that needs only one decision from the user before mechanical work stays one issue; tab.md says how the tab hands it back.

Done when every human-side issue has the one briefed session "Human side with herdr" describes, or has been set aside and reported.

### 5. Make the graph accurate

Hand the batch's graph to a background agent, as "Preparing work" in SKILL.md describes. Then send the batch's done-whens and gates to the PM for review (`ASK done-when <ids> from runner`), and end your turn; its `REVIEWED <ids>` wakes you. A correction made now lands before the build instead of stopping a node in flight.

Done when every node has its files, a gate and its edges, and the PM has answered the done-when review.

### 6. Dispatch the background side

Every run uses one copy of the skill's [workflow.js](workflow.js), kept with the run notes as [run-notes.md](run-notes.md) says. Build each run's args with `~/.local/share/llm/bin/frontier-args <id>... -o <run-state dir>/runner-args/<name>.json`: it takes the standing args from `args-base.json` and builds each node from main's frontmatter, so the same inputs give a byte-identical file a resume can reuse. Its `--help` gives the per-node options (`note`, `alsoClose`, `reviewOnly`, `branch`, `bugEntry`, `reviewBase`). Give a node a note only when it carries new work for that node, such as a settled decision or a queue outcome, since a note changes how the node is built ([workflow.js](workflow.js)'s header, `nodes`). Standing text for every node belongs in `rules`. Pass as nodes the background issues whose every blocker is closed on main; a dependant joins a later batch, once the merge queue has landed its blockers. Then run the Workflow tool with the copy as its scriptPath and that args file (load the workflow-authoring skill for the script API), and add the run's row to the notes.

A `frontier/<id>` branch with no stage record (`~/.local/share/llm/bin/frontier-record show stage <id>` prints nothing) is never taken by the merge queue, which reads that record: re-dispatch it as a node, and its implementer continues the branch and writes the stage record.

The script's header and prompts describe each step. These properties matter to the runner:

- **A preflight comes first**: one worker checks the signing key, runs a gate and makes a signed commit, and the rest start only if it succeeds, because a locked key or a blocked command otherwise surfaces once per agent. A run of one node skips it, since its first worker meets the same failure at the same cost.
- **A run's sweep, and its preflight when it has more than one node, are a fixed cost** on top of its nodes, so every dispatch, step 7's re-dispatches included, puts all the nodes it can at that moment into one run.
- **Review reads the fix, not the whole branch again.** The reviewer writes its findings into the review note; later rounds check those findings against the fix's diff, with a full review every third round or when the branch has drifted far. A re-dispatch after a settlement, a merge queue record or a failed review is a fix round and starts the same way: its first round checks the findings in the review note on its `reviewBase` commit against the fix since it. `--fix-round <id>=<sha>` sets that commit, the node's last reviewed commit, and `--fix-round <id>=last` looks it up: the commit whose review of `<id>` was written last, which after a rebase can be off the branch; `--note-id` sets it to the record's head unless `--fix-round` names another. A node with no reviewed commit to start from gets a full first round. A fresh straw-man reads the whole branch before every merge.
- **A finding about a decision goes where the record sends it**, as "The record settles first" in protocol.md says.
- **A node ends `queued`** once its branch is approved: an approving review note and a clear straw-man note on its HEAD, and no user. The workflow merges nothing; the merge queue lands it as soon as it clears, while the run goes on ("The merge queue" in runner.md), with its close in the same fast-forward.
- **A decision that isn't settled holds the merge** (`held-for-ratification`): a provisional choice, or a trade-off between the goal and risk that the user hasn't answered.
- **Progress is recorded**: each node's stage record and notes say how far it got, so a re-dispatched node skips the stages already done, and every step checks first whether its issue has already landed.

Done when the workflow is running with every node.

### 7. While it runs

When a run returns, send the PM every question and finding its nodes reported, as runner.md's "Questions and findings go to the PM" says. Its follow then makes the merge queue's last pass (runner.md); handle its exit code as "The merge queue" in SKILL.md says: re-dispatch each recorded node with its outcome as the `note` (`--note-id`). Handle each message as it arrives:

| Message | From | Action |
|---|---|---|
| `DONE <id>` | tab | List the frontier; add what the tab unblocked or released to the next batch. |
| `REVIEW <id>` | tab | Dispatch a node with `--review-only`: it takes over the tab's branch and claim, then reviews and merges as usual. |
| `SETTLED <id>` | PM | The PM has settled `<id>`'s open question or held finding in its issue file and committed it. If `<id>` hasn't merged, re-dispatch it with a note naming that commit and its "Decisions" entry, plus `--fix-round <id>=last`. If its node is in flight, the redo waits for the run, as "A settlement for a node in flight" below says. If it has merged, the PM files the follow-up as new work. |
| `SETTLED <id> as built <head>` | PM | The settlement keeps `<id>`'s branch as built at `<head>`, so that head goes to the merge queue with no run: `bash <skill dir>/merge-lane.sh --ratify <id> <the PM's commit> <head>` from `<repo>`, which refuses a branch that has moved past `<head>`, then the merge queue (runner.md); a run's follow takes it at its next check. When `--ratify` exits 2, act as for `SETTLED <id>`. When it exits 1, it names what it couldn't read: send a commit or head it couldn't resolve back to the PM, and set up a missing `queue.env` as "The merge queue" in SKILL.md says. |
| `REVIEWED <ids>` | PM | The reply within step 5: continue the batch. |
| `NEW WORK <id>` | anyone | Its filer committed it: add it to the next batch. |
| `NEW WORK <fix> on <id>` | PM | If `<id>` hasn't merged, re-dispatch `<id>` with `--also-close <id>=<fix>`, so the fix is built on its branch, claimed with it, and closed just before it. The fix names the change in its body, not in `blocked-by`, or its close would be refused. If `<id>` has merged, the fix joins the next batch as an ordinary issue. |

A batch goes through steps 3 and 5 as one pass, then step 6 dispatches it. **Re-dispatching** skips the batch: the node and its dependants that were skipped go into one new workflow run with every other node dispatched or re-dispatched at that moment, with args from `~/.local/share/llm/bin/frontier-args` under a new file name. If an old run still has the node in flight and the next paragraph doesn't let it finish, `TaskStop` that run first, mark its row `stopped`, and include its other unfinished nodes in the new run. Each node's prep step reads how far it got, its implementer continues its branch, and review runs again. A node first dispatched `reviewOnly` goes without that flag, keeping its `branch`. A restricting fix travels as `alsoClose` rather than as a follow-up issue blocked by the change, because a follow-up leaves the unfixed change on main in between.

**A settlement for a node in flight** lets the run finish and redoes only that node. Hold its branch at once, so no merge queue run lands it before the redo: `printf 'held <id>: settled in %s\n' "$(git rev-parse <commit>)" | ~/.local/share/llm/bin/frontier-record write hold <id>`; the queue skips a branch with a hold. When the run returns, re-dispatch the node with the settled answer as its `SETTLED` row says, in the next run you start. A settlement that makes the node's work wrong outright, so that the rest of its run would build on the wrong answer, stops it instead: `TaskStop` its run and re-dispatch as the paragraph above says. Either way, the redo's note names the commit as the hold spells it, and you delete the hold (`~/.local/share/llm/bin/frontier-record rm hold <id>`) whenever a run whose args file gives the node that note returns it `queued`, then run the merge queue (runner.md), since the follow's last pass skipped the held branch.

**Stalls**: run [stalled.sh](stalled.sh) whenever a run has gone quiet longer than its threshold; stop a stalled node's run and re-dispatch its unfinished nodes.

**Limits and interruptions**: on a usage or credit limit, send the coordinator one line, `LIMIT: <what hit>; runs stopped: <task ids>`, and end your turn. On `LIMIT CLEARED`, and after any restart of your own session, recover every run as "Recovering a run" in [run-notes.md](run-notes.md) says, and send each tab other than the PM's its "continue" from `herdr agent list`, since the notes don't record tabs, and the PM its one "continue" at `role:pm.<run>`. Why a correction never goes by resume: when one node's args changed on a resumed multi-node run, the cache broke, merged nodes' review and fix steps re-ran, some read the correction meant for another node, and the statuses came back wrong.

### 8. Close out

Start when no run is in flight and the next batch is empty. Read the outcome from the repo and the run-state directory: `state:` on main, `git branch --list 'frontier/*'`, the review notes, and the merge queue's records (`~/.local/share/llm/bin/frontier-record ids queue` lists them). After a resume the workflow's statuses go stale (a node reported `review-failed` had in fact merged), so where they disagree, the repo decides. Each run's sweep releases the claims of the nodes it left open, their also-close issues' included, so they reappear on the frontier with their branches intact. Handle each node that didn't close:

| Status | Next |
|---|---|
| `queued` | Nothing, once the merge queue has run: it landed, or it has a record and was re-dispatched in step 7. A held one (`~/.local/share/llm/bin/frontier-record ids hold` lists it) whose run's args file gives it a note naming the commit its hold names is the redo: delete its hold and run the merge queue again, handling its exit code as step 7 says. Otherwise it is the original, and gets its redo (step 7, "A settlement for a node in flight"). |
| `deferred` | Re-dispatch when its precondition lands. |
| `needs-user`, `needs-decision`, `held-for-ratification` | The PM has its `ASK`, `DECISION` or `HOLD` lines from step 7; act on its `SETTLED` as step 7 says. |
| `review-failed` | Read the run's note for the node (it carries the straw-man's blocking objections) and the reviewer's verdict (`~/.local/share/llm/bin/frontier-record show review <id> "$(~/.local/share/llm/bin/frontier-record last review <id>)"`). Re-dispatch the purely technical findings (a failing test or gate, a merge conflict, a crash, against what the done-when already requires) as its `note`, with `--fix-round <id>=last`; send every other finding to the PM verbatim, and re-dispatch on its `SETTLED`. |
| `blocked`, `died` | Clear the cause the note names, then re-dispatch. |
| `skipped` | Re-dispatch once its blocker has landed. |

Feed run evidence into the graph: two nodes that conflicted at merge get an edge, and a node that failed review twice goes to the PM to be split. Then commit the run's state with `~/.local/share/llm/bin/frontier-record commit`, and repeat from step 1.

Done when every issue on the frontier is human-side or waiting on the PM or the user, and `~/.local/share/llm/bin/frontier-plan` lists no stale branch. Once the whole run is over (that holds and the next batch is empty, or the user stops the run), start the productivity reviewer for the last run record (runner.md). Its report ends the run's work: close the tabs you started whose work is done, and tell the user the run is over and which of its sessions are still open, yours included, since ending those is theirs, as `~/.local/share/llm/rules/methodology/session-lifetime.md` says, and that the coordinator tears down the run's workspace when they ask it to.

## Human side with herdr

Each tab ends up with exactly one session under its name that SendMessage can reach, that has been sent the line `Read <brief path> and follow it.`, and that has taken up the brief. A session in a different permission mode can hold a cross-session message for its user's approval, so a sent line isn't yet a taken-up brief. Here `<brief path>` is `<run-state dir>/briefs/<name>.md`. Name it `<run>-pm`, `<run>-runner` or `<run>-i<id>`, matching `[a-z][a-z0-9_-]{0,31}`, and write its brief to `<brief path>`. Without `-- -n <name>`, claude opens its home screen and registers no name. Open it in the workspace named in SKILL.md's paragraph beginning "Sessions message each other with SendMessage": the run's workspace for a run's tab, `hq` for a shared seat's. Create the tab and start the session in one Bash call, since the IDs are gone in the next shell; the echoed `tab=... pane=...` line is their record:

```bash
out=$(herdr tab create --workspace <workspace id> --cwd <repo> --label <name> --no-focus)
tab=$(jq -r .result.tab.tab_id <<<"$out"); pane=$(jq -r .result.root_pane.pane_id <<<"$out"); echo "tab=$tab pane=$pane"
if [ -z "$pane" ] || [ "$pane" = null ]; then echo "tab not created"; exit 1; fi
herdr agent start <name> --kind claude --pane "$pane" --timeout 60000 -- -n <name>
```

SendMessage resolves names through `ListAgents`, which can disagree with `herdr agent list`, so `ListAgents` is the check that exactly one session holds the name and can be reached. Every message between sessions goes by SendMessage, the brief line included; herdr carries no messages, and a hook refuses herdr's prompt command, which its help suggests. With a tab you can't bring to that outcome, whether to retry or report is your judgement, from the failure in front of you. For the runner, giving up on one sets its issue aside: it records the issue and the reason in its notes, keeps the issue out of later batches until the user answers, and tells the coordinator why.

An agent that asks the user a question settles as done, which `herdr agent list` can't tell apart from finished; read the pane's last lines (`herdr agent read`) to tell.

## Habits in this tier

- **No task goes to the PM.** Send it decisions and questions, plus answers to questions it asked.
- **Let the workflow audit agents**: its review and gates are the check, so nobody reads agents' transcripts.
