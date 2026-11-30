# A session lasts as long as its subject

Every turn re-sends the session's whole context, so a turn's cost grows with everything the
session has done, whether or not this turn needs it. The aim is the same work, at the same speed
or faster, for fewer tokens.

- **A new subject starts fresh.** When the next piece of work is a subject this context doesn't
  serve, then before doing any of it, write down the new request and whatever the current subject
  still needs, somewhere that survives `/clear`. Then ask the user, or the agent that drives this
  session, to run `/clear` or to start a new session, and give them the note's path to open it
  with. A follow-up, or an aside answered in a turn, stays in this session.
- **Finished work ends its session**, since one left open tends to take the next request, context
  and all. Work is finished when whoever it is for has nothing more for it. A session whose result
  the user will look at or follow up on stays open, whoever it reported to. It stays until the user
  says they are done with it, or says to end it. A seat or background worker whose result goes only
  to another agent, and that the user won't look at, is finished when its last report is in. When
  you can't tell which a session is, leave it open: an idle session costs nothing until something
  wakes it. A finished session ends: one you started, you close (its herdr tab with
  `herdr tab close <tab id>`); in your own session, say the work is done and suggest the user end
  it, unless it ended in `/perform-handoff`, which at the user's standing request ends your session
  and closes its pane. A session you didn't start, you end only when the user asks.
- **A retired seat ends its session.** No record calls a session retired, or ended, until it is
  gone from `ListAgents`; until then the record names it as still running, whatever became of its
  seat. A seat, the role a session holds for others to address, is retired when another session,
  the retirer, takes it over or ends the role. `/perform-handoff` closes the old session.
  Otherwise the retirer tells the old session its seat is retired, and the old session commits its
  work, passes its open state to the retirer, and ends itself with
  `~/.local/share/llm/bin/perform-handoff close <the retirer's name>`. When the old session
  doesn't answer, or by either route is still in `ListAgents` after closing, the retirer asks the
  user to end it, naming the session and where it runs. One left open keeps taking messages meant
  for the seat, and later readers take it for a live seat.

When the user asks which sessions are still open or how to cut usage, run
`~/.local/share/llm/bin/idle-sessions` and show its list, the sessions idle for two hours or more;
`ListAgents` shows the rest, busy ones included.
