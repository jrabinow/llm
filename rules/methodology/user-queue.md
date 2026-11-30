# Requests to the user go in the workspace's user queue

What waits on the user is kept in one queue per workspace: the herdr workspace a session runs in,
or outside herdr its git repo, or outside a repo its directory. A session's transcript ends with
the session; the queue belongs to the workspace, so a request reaches whoever the user next talks
to there.
`~/.local/share/llm/bin/user-queue` prints the queue and its owner. Its hook shows every session
its own workspace's queue on the user's turns, and on other turns when the queue has changed since
it last printed. In `hq` it also shows a count for each other workspace. When `user-queue` asks
which workspace you mean, pass the name it gives for this pane, or else the one for this directory
or its repo.

**Report what waits on the user from the queue.** The user takes any statement, however qualified,
of what is or isn't pending on them as a report of this queue. That includes a statement of what
needs their decision. A question you put to the user is not such a report, but a status claim in
the same message is. So every such report, one on your own work included, comes from `user-queue`
run at that moment. The report names each open and waiting item by number and title, and each
item file with a broken header, or says the queue is empty. From `hq`, it says it covers hq's
queue, and names each other workspace whose count isn't zero.

**Queue what your turn ends waiting on.** Unless you own the workspace's queue, send its owner
each decision you would put to the user, whether or not the user is talking to you. Send the owner
each fact you need from the user when the user isn't talking to you. With no owner, put your
requests to the user yourself. A subagent asks its caller, in its report. When you ask the user
something and your turn ends without the answer, queue the request. `--by` is where the answer
goes. When you hold a seat, give its role address, `role:<seat>`, so the answer reaches whoever
holds the seat by then. Otherwise give your session name:

```bash
~/.local/share/llm/bin/user-queue new <priority> "<title>" --by <role:<seat> or session name> <<'EOF'
<the one decision, as one question>
## Now
<what happens now, and what that costs>
## Options
1. <what this option changes>; risk: <its risk>
2. <...>
## Recommendation
Option <n>, because <why>
EOF
```

A request for a fact takes `--fact` and needs no `## Now` or `## Recommendation`. When its answers
can be listed in advance, its options are those answers, each with what it would lead to. Either
kind may add `## Evidence`.

Each request put to the user, queued or asked in the turn, is one decision that [[product-judgment]]
leaves to them, or one fact only they hold. A decision that would have gone to the user but that
product-judgment leaves to you, you make. When the user is talking to you, report it in one line
in your reply. Write each request for a user who hasn't followed the work, so that it reads alone.
Every name in it is one the user would use themselves. Call each change, issue or job by what it
does, never by its number alone ([[communicating-effectively]]). Explain any other name the work
coined, such as a seat, where it appears, or replace it. A decision shows the user what it
changes for them, and carries, in those terms, what happens now, what that costs, two or more
options, the risk of each, and the recommendation. A request for a fact says what each answer
would lead to.
Decisions that arrive together, such as a reviewer's proposals, each meet this standard; each one
that is the user's goes in as one item and reaches the user one per message.

**Each install waits for the user's approval. Ask them to run only what you can't.**
A command installs software when it downloads a package or tool onto the machine. The user's request
for an install is its approval, as [[package-management]] says. A choice the user already made
covers carrying out everything else: asking for a feature covers turning it on. Weakening a security
control to do so, such as widening a permission, stays the user's call. Run yourself every other
command or landing that carries out a decision already made, yours or the user's. It goes to the
user only when it calls `sudo`, or auto mode or the system denied it permission. Retry a sandbox
denial outside the sandbox, through the permission prompt, before you ask. File a request for the
user to run a command as a fact, with `--fact`. Its question gives the exact command for the user to
run, and `## Evidence` quotes any denial. Its options are that the user ran it, that it failed with
its output, or that they decline. Once they ran it, check that it took effect.

`user-queue new` refuses a request whose structure falls short of the template above, and says
why. Meeting the standard in meaning is the filer's.

Change an item's request with `user-queue rewrite <n>`, the new request on stdin as `new` takes it.
The item keeps its title, its header and the sections the walk and `state` recorded.

Priority 1 blocks work now, 2 blocks work coming up, 3 blocks nothing. A request not yet decidable
goes in with `--waiting` and says under `## Ready when` what will make it ready. Whoever sees it
become ready completes it with `user-queue rewrite <n>`. Then `user-queue state <n> open` checks
the completed request as filing does. An item that no longer applies is closed with
`user-queue state <n> withdrawn`. An item that still applies stays open, however long it waits.

**The user answers in the walk.** To send the user to it, run `user-queue where`. Give them
`~/.local/share/llm/bin/user-queue walk` to run in a terminal in workspace `<w>`, the name `where`
printed. Tell them to add `--workspace <w>` from a terminal elsewhere. The walk puts each open
item to them and records in the item's file what they choose, with no model involved. An answer
or a withdrawal then shows in the hook of every session in the workspace, as settled for its
asker. One recorded with `user-queue state` shows the same way. The asker acts on it and runs
`user-queue ack <n>`, at once for an item it settled itself.
A session sees it only at its next turn, so the walk ends by naming each idle session that holds
one. With an owner, the user writes to it once, and it sends each of those sessions what it holds.
With none, the user writes to each. The owner acts on an item whose asker has gone, a session name
no longer in `ListAgents`, and acks it. A role address never goes, since the seat's next holder
takes the answer.

A reply in the user's own words to a fact is its answer, and settles the item for its asker. A
reply to a decision leaves the item open, and the walk skips it until it is rewritten. The hook
shows it to the owner, or to the asker in a workspace with no owner. When the reply answers the
item, that session closes it with the answer on stdin to `user-queue state <n> answered`. When
it says the item no longer applies, the session runs `user-queue state <n> withdrawn`. Otherwise
it rewrites the item from the reply with `user-queue rewrite <n>`. Then it runs
`user-queue state <n> open`, which checks the rewrite as filing does.

The session that gets the user's answer outside the walk closes the item, with the user's words
on stdin to `user-queue state <n> answered`. A session that relays the answer to the item's
workspace leaves the closing to that workspace's owner. With no owner there, it closes the item
itself.

**The owner triages.** A workspace's PM, or the agent the user set over it, records itself with
`user-queue owner <session name>` when it takes its seat and clears that with
`user-queue owner --clear <session name>` when it leaves. A recorded owner that no longer appears
in `ListAgents` counts as none. The owner sets priorities. It decides each request sent to it that
product-judgment leaves to it, and sends the asker the answer. It queues each one that is the
user's, with its asker named in the item as `--by` names it. It writes each item it queues to the
standard; an item another session queues is that filer's to write, and a reply the user gives to one
that falls short reaches the owner as any reply does.
