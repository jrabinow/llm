# The script copy and the run notes

The runner keeps these: tier 3's runner, or a tier-2 run's one session, with or without the Workflow tool. Three tools read them: `~/.local/share/llm/bin/frontier-args` reads the standing args, and `~/.local/share/llm/bin/frontier-plan` and `~/.local/share/llm/bin/frontier-recover` read the notes.

## One script copy

Every run uses `<run-state dir>/workflow.js` as its scriptPath. It is copied from the skill's `workflow.js` once per session, before the first dispatch, and its sha256 is recorded in the notes' `Script:` line. A session that finds the notes already naming the copy (a fresh runner after a handoff) keeps it, so the hashes the rows recorded stay comparable.

The copy is never edited. A rule change goes into the skill's `workflow.js`; repo-specific instructions travel in the args (`rules`, `environment`, a node's `note`). On the coordinator's `RECOPY`, the runner refreshes the copy before any further dispatch, whatever is in flight. It records the refresh with a new `Script:` line. The Workflow tool reads the script at each launch and each resume, never during a run. So a run in flight carries on with the copy it launched on. Both `~/.local/share/llm/bin/frontier-plan` and `~/.local/share/llm/bin/frontier-recover` print a line naming `RECOPY` when the copy and the skill's file differ. That line is for the coordinator, which puts the drift to the user. The coordinator sends the runner `RECOPY` when the user wants it. Once a run launched under an older hash is judged dead, "Recovering a run" re-dispatches it, since a resume would read the new copy.

## The standing args

`<run-state dir>/args-base.json` holds every arg in `workflow.js`'s header except `nodes` and `environment`, written once when the rules are settled. `~/.local/share/llm/bin/frontier-args` adds the Environment section, generated at each dispatch into `<run-state dir>/environment.md` (or the file `--environment-file` names), and the nodes from main's frontmatter.

The setup a fresh checkout needs before its gates and tests lives in one file, `<run-state dir>/setup.sh`, which every caller runs the same way, from the checkout's root.
- `bash <run-state dir>/setup.sh` sets `set -euo pipefail` itself. It creates only symlinks, and only where the checkout lacks the path (a dependency directory linked from main's tree, say). It fails loudly on a dangling link at a target or a missing link source. It prints each path it created to stdout, one absolute path per line, and nothing else there.
- `bash <run-state dir>/setup.sh --clean <list>` removes each path in `<list>` that is still a symlink, reports any other path and leaves it, then deletes `<list>`. It never removes a path setup didn't print, so a checkout with a real dependency directory keeps it.

Three callers use it:
- `full-tests.sh`, which `fullTests` names as `bash <run-state dir>/full-tests.sh`. It starts `set -euo pipefail`, writes setup's output to a temporary list, and cleans that list in a `trap` on `EXIT` (with `trap 'exit 130' INT TERM HUP`, so an interrupted run cleans up too). Each test command goes on its own line: under `set -e`, a failure in `a && b && c` stops the script only when `c` fails. Workers run it from their checkout's root, and the merge queue runs it as `bash -c "$FULL_TESTS"` from each candidate tree's root; either tree ends as clean as it began. Only a SIGKILL escapes the trap.
- The merge queue's `SETUP`, which runs setup in each candidate tree before the gate and the close; that tree is scratch, removed by the queue.
- Workers, before a gate or a test outside `full-tests.sh`, through the standing rule in `rules`: "Before you run a gate or tests, run `bash <run-state dir>/setup.sh >> "$(git rev-parse --git-dir)/setup-created"` from your checkout's root; before you finish, run `bash <run-state dir>/setup.sh --clean "$(git rev-parse --git-dir)/setup-created"`. Never commit what setup creates." The list sits in the worktree's git directory, outside the tree.

The merge queue's `queue.env` has one source: `~/.local/share/llm/bin/frontier-args --queue-env -o <run-state dir>/queue.env` generates it from `args-base.json`, and is rerun whenever `args-base.json` changes. The mapping:

| queue.env | from |
|---|---|
| `REPO` | `repo` |
| `FULL_TESTS` | `fullTests` |
| `CLOSE_CMD`, `RELEASE_CMD` | `cmd.close`, `cmd.release` |
| `BUG_LIST` | `bugList`, when set |
| `MAIN_BRANCH` | `mainBranch`, when set |
| `SETUP` | `bash <run-state dir>/setup.sh` when that file exists, else empty |
| `REQUIRE_STRAW` | `1` |

## The notes file

`<run-state dir>/runner-notes.md`:
```
Script: workflow.js sha256 <full sha256 of the copy, from shasum -a 256>
Runner: <the runner's $CLAUDE_CODE_SESSION_ID> since <UTC time>
| task id | run id | args file | script sha256 | status |
|---|---|---|---|---|
| <task id> | <run id> | runner-args/<name>.json | <sha256 of the script at this run's launch> | running |
```
- Add a run's row as it starts, and update the row in place as its status changes, a resume included: a resumed run keeps its one row, with the new task id written into it. A later row for the same task id replaces an earlier one.
- Each runner session adds its `Runner:` line as it starts, and adds its rows below it: a row belongs to the nearest `Runner:` line above it, the session that launched the run.
- Paths, in the `Script:` line and the args column alike, are relative to the run-state directory, or absolute.
- The status starts with one of `running`, `quota`, `preflight`, `stopped`, `refused` (the Workflow call was denied, so no run exists) or `done`, in any case; free text may follow (`done: 0054 closed; 0059 review-failed`).
- The run id is the Workflow tool's, starting `wf_`; "Recovering a run" says what a row without one allows.
- After a `RECOPY`, add a new `Script:` line below the old one; the last one counts.
- Every line starting with `|` is the header, the separator or a run row. A row the tools can't read stops them with the line number, so fix it there.
- Below the table, record each report sent, with its time, and each productivity reviewer started.

## Recovering a run

Recovery applies after a quota stop, or after the session that ran the workflows ended. A restart of the coordinator alone touches no run the runner holds, and a runner hands off only with no run in flight (runner.md, "Keep yourself small").

A run is judged dead only by the session that launched it, through its own TaskList, or by anyone once that session is gone from ListAgents. Every other reader treats the row as alive; a TaskList shows only its own session's tasks. Run `~/.local/share/llm/bin/frontier-recover`: it names each run's launching session, and each of its lines is acted on only for a run judged dead that way:
- `RESUME <run-id> <args file>`: the script copy still hashes to what the run's row recorded at launch, and the row has a run id starting `wf_`. Resume it with the same scriptPath and the same args file, unchanged.
- `REDISPATCH <args file>`: the hash changed, the copy is missing, or there is no run id. Once the old run is judged dead, or stopped by its launching session (`TaskStop`), mark its row `stopped`; then run the `frontier-args` command printed under it, adding a note file for each node whose old note still applies, and run the Workflow tool with the new file. `frontier-args` refuses nodes of a row still marked `running` or `quota`.
- `DONE <task id>`: every node is closed on main; whoever keeps the notes marks that row `done`.

A correction always goes by re-dispatch, never by resuming with changed args.

## Moving to this layout

A run started under a live script that hard-codes its settings, with args files holding only `nodes`, moves over once, by whoever keeps the notes:
0. Wait until the notes show no `running` or `quota` row: every run has ended and its row says so. Rows with no `Runner:` line above them are judged by the current runner, the session that wrote them; if it is gone, the coordinator asks the user to confirm those runs ended. Migrate only then.
1. Copy the skill's `workflow.js` to `<run-state dir>/workflow.js`, and make the notes' `Script:` line `Script: workflow.js sha256 <its full sha256>`. Add your `Runner:` line.
2. Write `args-base.json`.
   - From the old live script: its main working tree as `repo`, its main branch as `mainBranch` when it isn't `main`, its issues directory, decisions log, bug list and commands.
   - `protocol`: `<run-state dir>/briefs/protocol.md`, a copy regenerated from the skill's `protocol.md` as its header says. The old protocol brief the live script names is discarded: it predates the sections `workflow.js` cites.
   - `rules`: the old script's rules, one string per rule. Drop those the new layout already covers, in `RULES` or the standing args, however the old script words them: searching the record and the digest, what a worker's instructions are, committing only your own paths, a dependency symlink that `setup.sh` now makes. Repeating one gives workers two wordings of it. Keep every other rule. That covers the repo's own, such as signing, attribution, secrets, tool quirks and code style. It also covers those from the user's global rules, which workers never see.
   - `purpose`: the Purpose section of the requirements digest, whole.
   - `digest`: the digest's index.
   - `setup.sh` and `fullTests`: write `<run-state dir>/setup.sh` and `<run-state dir>/full-tests.sh` as "The standing args" says, with each command of the repo's documented test suite on its own line, a `&&` chain split into one command per line, and set `fullTests` to `bash <run-state dir>/full-tests.sh`. Find the setup a fresh checkout needs from the README, from the old per-node notes' boilerplate (a dependency symlink, say), and by running the tests in a fresh `git worktree add --detach` tree and reading what fails.
   - The workers' setup rule, from "The standing args", goes into `rules`, replacing the per-node note that carried it.
   Confirm `purpose`, `rules`, `fullTests` and its setup with the user, through the coordinator, before the first dispatch.
   Then generate `queue.env` with `~/.local/share/llm/bin/frontier-args --queue-env -o <run-state dir>/queue.env`, moving any hand-written one aside first.
3. Read the old args files' notes. A standing rule repeated across nodes (secrets never to print, the stored-data rule and its recovery path, a build symlink) goes into `rules` when it holds repo-wide, or into a note file for the issues it names. Drop the boilerplate the skill's script already says (continue the branch, the prompt is your whole task).
4. Make every run row match the format above: keep the task id, run id, args file and recorded hash, and start each status with an allowed word. Any dispatch that never started, whatever the reason, becomes `refused: ...` with a unique task id (`refused-1`, `refused-2`). Step 0 left no `running` row.
5. Re-dispatch every unfinished node of an old run through `~/.local/share/llm/bin/frontier-args`, under a new args file. An old nodes-only args file is never resumed: it lacks the standing args the skill's script reads, and its hash is the old script's.
