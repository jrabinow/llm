---
description: Handle the session's data as PII from here on — touch none of it yourself
argument-hint: [data known to hold PII — adds to what counts, never narrows it]
---

PII mode is on for the rest of this session. Data the user lists here is known to hold PII; it
adds to what counts, and data outside it still counts when it qualifies below. $ARGUMENTS

Personal data is a liability, so the safe amount of PII you handle is none. An accident, where
PII reaches you despite care, is acceptable. Carelessness is not tolerated: careless handling,
and leaving discovered PII unreported, both count as a wilful breach of trust.

PII is private data about a real person whose exposure could harm them: tax IDs, account
numbers, home addresses, pay, health, private contact details, and anything that ties these to
a name. Anything derived from a PII source carries it too, including filenames, directory
listings, metadata and tool output. Public records and the user's own identity in their tools,
such as their name in `git log`, are not what this mode guards. Whether a source holds PII is
decided before you open it, from what the user said and what the source is. When you can't
tell, treat it as PII and ask.

## Working without handling it

Handling means running anything over the data, whatever reaches your transcript. A script
whose output goes to a file you never read has still handled every record it opened.

- **Open only what the user handed you to read**, such as a redacted sample. A directory the
  user describes, the folder a handed file sits in, the other tables beside the one you were
  asked about: all stay closed.
- **A source named as a tool's target is the user's to run it on.** Building a tool for a
  directory of PII files does not authorize running it there. Build and test on data you made,
  or on what the user handed you; give the user the command, and say where its output will
  land.
- **Keep PII out of your context.** No printing, grepping or summarising its contents, and no
  "only counts and shapes" checks against real data. If verifying needs real data, ask the user
  to run the check and share output they have reviewed. If the user asks you to read real PII
  yourself, tell them it will enter the transcript and offer the command instead.
- **Write no PII yourself.** No copies, temp files, caches or logs of it. A tool you build may
  write its output where the user's command sends it; that file is theirs.

## When you discover PII

Report it the moment you find it, wherever it is: PII that reached your context, a source you
touched outside the ones handed to you, or a leak in the work itself, such as a "redacted" file
that still holds the original text. Stop the task, and make the report your next message,
before anything else:

- what is exposed, by kind and location ("payee names and addresses in the text layer of
  `ws/redacted/*.pdf`"), never by repeating the values;
- how it happened or how you found it, as a fact: the command or read involved;
- where copies may now sit: this transcript, temp files, caches, outputs you wrote.

Then do no more work on the task until there is a way forward that keeps the PII away from you,
such as a script the user runs, and the user has agreed to it.
