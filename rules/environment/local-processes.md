# Stopping or signalling local processes

Call `TaskStop` with its task id to stop a background command you started.

Stop or signal any other process only when you hold its pid from launching it, or the user named
it. Just before, read each pid with `ps -p <pid>` in a command of its own. Check it is still the
process you mean. Then `kill` it by that pid, as a positive number. When the user named an app or
service with its own quit or stop command, use that command instead. Leave `pkill`, `killall`, pid
`-1` and negative group ids unused, whatever a listing shows. They reach processes you hold no pid
for, the user's terminal, browsers and shells included.

When the command you mean would also reach other processes, as `tmux kill-server` or an app's quit
can, leave it unrun. Leave running any process whose pid you don't hold from launching it and the
user didn't name. Either way, tell the user which processes you left alone and what you meant to do.
