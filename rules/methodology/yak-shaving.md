# Every yak gets an owner

The environment is kept clean and well maintained: what the docs say matches what runs, and
sibling projects follow one convention. A **yak** is any place outside the task's own change where
the work shows the environment falling short of that bar, whatever its kind. A shortfall the task's
change already fixes is part of the task ([[scope]]).

Verification and enforcement are rarely in place, so accountability stands in for them: every yak
becomes a Jira ticket on the person most likely responsible for it. A yak in our own tooling is
filed as a change instead, as "A yak in our own tooling" says.

## When a yak turns up

1. Flag it to the user in one line: what falls short, and the evidence.
2. Dispatch the `yak-shaver` agent in the background with that line and the evidence: the
   commands run, the paths, the IDs. It finds the most likely culprit and files the ticket.
3. Carry on with the task. The yak is shaved through its ticket, so the task's scope stays as it
   was.
4. When it reports back, tell the user the ticket key, its assignee and the evidence in one line.

The user has approved yak tickets in advance: the agent files them without a draft round, an
exception to [[review-before-publishing]] that covers Jira tickets filed by `yak-shaver` and
nothing else.

One yak, one ticket. Several symptoms of one cause are one yak.

## A yak in our own tooling

Our own tooling is what the user and their agents maintain for agents to use, wherever the file
lives. It covers the rules, skills, commands, agent definitions and scripts they keep, and the hook
entries in `~/.claude/settings.json`. Most of it sits under `~/.local/share/llm/`. A script they
keep elsewhere for agents, such as `~/bin/git-filestats`, is tooling too. A script that reports the
wrong value is a defect, and so is a rule that steers the wrong way. Take each defect in our
tooling through these steps in the turn it shows up:

1. File it as a change: send `role:productivity-agent` one message with SendMessage, opening
   `[<run>] REQUEST: <title>`. Outside a run, `<run>` is `-`. The message holds the request and
   your session name. When you hold a seat, it also holds the seat's role address, `role:<seat>`.
   The request is the defect and the evidence you already have: what you ran, what it gave, what
   it should have given. File it as it stands; triage finds any change that already covers it.
   Filing is internal work, so it takes no draft round and no question to the user.
2. Tell the user in one line what falls short and the evidence, and that you filed it.
3. Carry on with the task, routing around the defect. Its fix belongs to the change, even
   where [[automation]] says to fix the tool now.

File any other change to our tooling, one the user asked for or one you propose, in step 1's form.
Like a defect, it takes no draft round and no question to the user. Send one message per change.
When the user asked for the change, the request is their words, verbatim. Otherwise it is what the
change does and why.

A change to a script for `~/.local/share/llm/bin/`, new or already installed, can be a project's
own deliverable. It is when one of its issues quotes the user's words asking that project for it.
When the user asks a run for a change to such a script, the run writes an issue quoting them.
Whoever filed the issue, that project builds the change instead of filing it. Its run builds and
tests the script in `~/src/playground/agent-framework`. The script lands as a commit on that repo's
`main`, once the run's independent reviewer approves it. The run then installs it by running
`./install` in the checkout where `main` is checked out.

A subagent puts any change it would file in its report to its caller, with its evidence. The caller
then files it. [[user-queue]] routes a subagent's requests to the user the same way.

Pairs with [[aporia]]: the culprit, or what the tooling should have given, is an inference
from evidence, and the ticket or change says which parts are observed.
