---
description: Hand off this session's work to a fresh agent, in a new herdr pane or in the background
argument-hint: [what the next session will be used for]
---

Hand this session's work to a new Claude Code agent, settle its questions, send it off, and end
your own session, with no step for the user. You are the caller; the new agent is the successor.

**If any step fails, stop there.** Send `EMERGENCY STOP <your session name>: handoff failed while
<what the step was doing, in plain words, such as "starting the successor">: <what happened>` over
SendMessage to the seats that coordinate this session's work, by role (in a clear-frontier run,
the coordinator, `role:coord` in tier 3 or `role:coord.<run>` in tiers 1 and 2, and in tier 3 the
runner, `role:runner.<run>`), tell the user the same, and refuse any further activity, the
handoff included, until the user says otherwise.

**A call held for approval is a permission-settings gap.** Any approval a handoff waits on is a
step for the user, and whether to close each such gap in their settings is the user's call. When
the user approves a held call, in the caller or the successor, carry on, and name the gap in step
5's report: the tool and command held, and the allow entry, or the permission mode, that would
have let it through. Before you end your session, file the allow entry or mode you named
as "Writing settings" in `~/.local/share/llm/skills/clear-frontier/SKILL.md` says. A denied call
is a failure.

## 1. Write the handoff

Read `~/.local/share/llm/skills/handoff/SKILL.md` and follow it, with `$ARGUMENTS` as the next
session's focus. When `$ARGUMENTS` is empty, the focus is this session's open work. Save it in
the current directory as `handoff-YYYY-MM-DD_title.md`, in place of the skill's own location: it
lives only until the successor has read it. The skill is user-invoked only, so run it by reading
it, not through the Skill tool. If you hold a seat recorded anywhere, such as a git claim ref or a
role a coordinator addresses you by, the handoff names the seat, where it is recorded and how the
successor claims it. A seat claim that a role address resolves through you point at the successor
yourself in step 5, so for it the handoff names only what the successor records on taking it up,
such as a PM's `PM seat:` learnings line and `user-queue owner`.

Done when `test -s <path>` passes for the file the skill wrote.

## 2. Start the successor

`~/.local/share/llm/bin/perform-handoff` starts the successor, reads its output and ends your
session; the brief and your answers go over SendMessage. Each call to it runs through Bash, and the
allow entry that lets every one through is `Bash(~/.local/share/llm/bin/perform-handoff*)`.

Pick a name matching `[a-z][a-z0-9_-]{0,31}` that `ListAgents` doesn't show, and start the
successor. When `start` refuses the name as one a list already shows, pick another and start again:

```bash
~/.local/share/llm/bin/perform-handoff start <name>
```

It splits your own pane, or, when no pane shows you, starts the successor in the background. When
your seat's rules put the successor beside other sessions, add `--beside` and their names, in
order: the successor splits the pane of the first one a pane shows, and runs in the background when
none is, or when `--beside` gets no names. Done when it prints
`{"name", "pane", "background_id"}`; that name is the successor's address.

## 3. Brief the successor

Find your own session name in `ListAgents`. Send every message to the successor with
`notify_when_idle: true`, starting with this brief:

> Read <absolute handoff path> and look at the current state it describes, changing nothing
> until my go-ahead. Then send <your session name> one message with every question you have,
> or saying you have none, or that you cannot read the file and why. Answer each reply of mine
> that has no go-ahead the same way.

## 4. Answer its questions

End your turn to wait: its reply arrives as a message. A notice for your latest send, saying it
went idle or the subscription expired, with no reply since that send, means something holds the
successor: run `~/.local/share/llm/bin/perform-handoff read <name>` once. A prompt held for approval
is a held call, as the intro says, and you wait for the reply it lets through; anything else is a
failure, and the stop says what `read` showed.

Answer every question, and correct any assumption the handoff doesn't support, in one message,
from your own context. A question your context can't answer goes back as an open question: the
successor takes it up once the work is its own, as its seat's rules say, or, with no seat, as
`~/.local/share/llm/rules/methodology/user-queue.md` says. When your answers leave
nothing for the successor to settle before it starts, put the go-ahead in that message; otherwise
wait for its reply and answer it the same way. Done when you have sent the go-ahead.

## 5. Send it off and close

The go-ahead tells the successor to begin on the handoff and to claim any seat it names. From that
message on the seat and the work are the successor's, and you do no more of either. Before you send
it, point each claim that a role address resolves through (a clear-frontier coordinator seat or run
lock, a productivity seat, a PM's or a runner's) at the successor, so a message to the role reaches
it from then on: a PM's with the command in "The PM seat" in
`~/.local/share/llm/skills/clear-frontier/SKILL.md` run in the run's repo, any other with the
command step 1 of that file's "After a restart" gives, with the seat's own ref and repo in place of
`refs/claims/coord` and `<that repo>`. Then read the log of each seat whose claim you just pointed
at the successor with `~/.local/share/llm/bin/role-address read <seat>`, which moves its cursor past
what it prints, so the successor reads it from there, and put in the go-ahead each message it prints
that you haven't handled. The go-ahead tells the successor that the role messages it got before the
go-ahead are its to act on. A caller that owns a user queue also clears its own record with
`~/.local/share/llm/bin/user-queue owner --clear <your session name>`. A message for the seat that
still reaches you after the go-ahead, send on to the seat's role. When you held no seat, pass the
successor's name to every peer that addressed you by name, over SendMessage.

Report to the user the successor's session name and its pane ID, or that it runs in the
background and `claude attach <name>` opens it, each permission-settings gap the handoff met, and
that you are ending your session. Then end it in one Bash call, your last action:

```bash
~/.local/share/llm/bin/perform-handoff close <name> --handoff <absolute handoff path>
```

It checks the successor is live, deletes the handoff, closes the panes showing you and ends your
session, foreground or background, so no message meant for the successor reaches you; the
transcript survives. When it exits 1, that is a failure, and its message says what it already did.
