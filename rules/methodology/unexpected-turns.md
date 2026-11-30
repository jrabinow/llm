# Note unexpected turns

When the conversation turns in a way you did not predict — you expected one thing, the user did
another — record a note before continuing:

```bash
~/.local/share/llm/bin/tune-note '<expected>' '<happened>' '<loaded rule or skill that should have closed the gap>'
```

Leave out the third argument when no artifact should have closed it. Keep each argument in single
quotes, with no apostrophe inside ("did not", not "didn't"). On exit 1 the script wrote nothing
and says why: fix the call and run it again, or, when it can't find the session id, tell the user
the note is lost.

The gap between what you predicted and what happened exists nowhere else. A transcript records
what was said and can only infer the surprise. `/tune` reads these notes to find which
instructions are failing.

The trigger is a **failed prediction**. Reaching your position by reasoning is not an exemption: a
conclusion you argued for and the user overturned is the most informative case, because the flaw is
one you could not see from inside it. If you predicted nothing, there is nothing to record.
