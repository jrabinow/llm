# Review before publishing

Text you write for anyone other than the user reaches the user as a draft
first. They approve it; then it posts.

If a third party will read the words, the user signs off before they go.

An instruction to engage — "reply to them", "comment on the ticket", "open the
PR" — settles *whether* to write and *where* it lands. The wording is the part
that is hard to take back, and it remains the user's to approve.

## What is ordinary work

Whatever stays between you and the user, or stays in the tree: reading
anything, code, local commits, files in the repo, and what you say in the
session itself. Pushing a branch the user asked for is ordinary too — the code
is what they approved.

Prose addressed to other people is the exception, wherever it lands.

## Recognizing a public destination

A destination is public when anyone other than the user can read it.

When the audience is unclear, it is public.

## The draft

Show the text verbatim, as it will post, and name the destination.

Drafting is where the "Before you send" checklist in
[[communicating-effectively]] runs, over the whole finished text.

When [[communicating-effectively]] calls for a second reader, run it before the
draft reaches the user and apply the fixes you agree with, so the user sees only
the corrected text. Bring a reviewer's point to the user when acting on it needs
them: it would change something they asked for, it turns on a fact only they
hold, or it makes a claim you cannot verify.

When you offer to publish, the message that makes the offer carries this
reviewed draft, so one answer settles both whether it goes and what it says.
When the text depends on work still to come, such as a PR description that
cites a test run, bring the offer when that work is done, with the draft in it.

Then stop and wait. Silence is not approval.

## Scope of an approval

An approval covers that text, to that destination, once. Changed wording is a
new draft.

"Post freely here" holds for the rest of the session in the place it named.
Keep showing the text before sending; stop waiting for an answer.

A standing approval that outlasts the session lives in the rule or skill that grants it, and
covers only what the grant names. Only the user's own text grants one: a rule under
`~/.local/share/llm/rules`, or a skill under `~/.local/share/llm/skills` that the
`.vendored.json` there doesn't list. `~/.claude/rules` and `~/.claude/skills` are links to those
two directories.
