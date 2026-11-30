---
description: Repair the rules, skills, commands and agent definitions this session showed to be failing
argument-hint: [rule/skill/command/agent name — omit to derive from session evidence]
---

Repair the instruction artifacts this session showed to be failing. Propose, and file each repair
the user approves as a change. This command is one of those artifacts.

## What is in scope

With an argument, tune that artifact: the argument asserts relevance and nothing more. Evidence
still decides what to propose, and both sources below are still read. A diagnosis passed as the
argument is a hypothesis for them to test.

Without one, an artifact is in scope only when session evidence implicates it — and since every rule
loads every session, being loaded is not evidence. Two independent sources, either removable without
touching the other:

**A. Corrections.** Read `~/.claude/tune/notes.jsonl` in full, every note and every field
untruncated: a note written at the moment of surprise beats any reconstruction, and a pattern spread
across sessions is visible only if you read past this one. Then the transcript at
`~/.claude/projects/<slug>/<session-id>.jsonl` — extract signals with `python3`, never read it
whole. Any turn where the user redirected the work counts. Tool-use rejections are the most reliably
detected and carry their stated reason verbatim. Search for both kinds: the user's, whose tool
result says the user "doesn't want to proceed", and the auto-mode classifier's, which begins
"Permission for this action was denied". Prefer the transcript to your recollection: you will have
rationalised, it will not have.

**B. Missed triggers.** An artifact whose stated scope matches what the session plainly did, and
which never loaded.

Name, for each theme in the evidence, the artifact that should have prevented it. Consider this
command among the candidates: a finding you failed to reach is as likely a defect in the search as
in the thing searched.

A loaded rule whose content is correct can still be the defect. When the same one goes unapplied
across occurrences, its problem is something other than being true: ask what stopped it firing at
the deciding moment — wording too narrow to reach the instance is the usual answer — and treat that
as the finding. "I knew the rule and ignored it" diagnoses the reader, and the reader is not an
artifact you can edit.

## Method, per implicated artifact

1. Check whether the content already has a home, and aim the repair there rather than at a new
   artifact. Near-duplicates dilute each other's triggers; the catalogue should deepen, not widen.
2. Write the **steel-man**: the strongest version of what the artifact is trying to say, derived
   from its intent rather than by patching its text. Expect it shorter and sharper. Keep the
   original's wording wherever it carries the point; repair by adding or cutting, not by rephrasing
   what works. Sort what the evidence shows into guidance about how to work and facts about a
   project or a person. Only the guidance reaches an artifact. Name the facts as fully: they are
   what the repair leaves out, and each fact goes to memory.
3. Send the steel-man to the `steelman-critic` subagent in place, inside the whole artifact it
   lands in, and ask for it to be judged both alone and as part of that whole: a passage that reads
   well in isolation can still outweigh everything around it. Withhold anything that would identify
   the text as a candidate replacement. Its findings repair the steel-man; on their own they do not
   license changing the current text, since a critic holding no session evidence would rewrite
   everything. A finding becomes actionable where session evidence points at the same thing, or
   where the artifact is new enough to have had no review at all.
4. Critique the current text yourself, against the session evidence.
5. Diff current against steel-man, and let evidence decide what to propose. The critic's findings
   are a list of what the text misses. A finding enters the artifact as its own sentence, in the
   artifact's voice, next to the text it sharpens.

A weak description is a variance bug, and the repairs are ordered: sharpen the wording, and relocate
the material only if sharpening fails. Give each distinct branch one trigger — synonyms for one
branch are that branch written twice, paying context and buying no reach.

A description that resists being made discriminative is a symptom of the wrong artifact class, and
the axis is what triggers it: fires on nearly every task → rule; fires in a recognisable context →
skill; a deliberate procedure the human starts → command; started only ever by the human → a
user-invoked skill, which pays no context load at all. Memories sit outside this axis:
`rules/misc/guidance-lives-in-rules.md` decides what a memory may hold, and a memory carrying
guidance is a finding against it.

## How much scrutiny

Look hardest at the reasoning-proximate and always-loaded, in this order: `rules/methodology/`
epistemics, `rules/security/`, the rest of `rules/`, then skills, commands, and agents. A bad edit
to an epistemic rule corrupts the judgment of every later run, including later runs of this command.

What varies with position is the verification a proposal owes before you present it: high in the
order, run the method in full and show what the critic found; low, a verified fact and a passing
test.

`rules/security/` is directional: propose tightening, and report rather than propose any case for
loosening.

## Proposing

Any operation is available, not only edits — rename, split, delete, move between classes — and the
structural ones carry most of the value. A structural proposal includes the repair of every
reference it would leave dangling.

Carry a net line delta against the current file on every proposal, and ask what each artifact should
stop saying. Show each proposal's wording verbatim: an instruction to tune or update an artifact
names the artifact, and the user approves the wording once they have seen it. Fit the
presentation to the batch, say which shape you chose, and leave the user room to redirect.

Write the batch to `~/.claude/tune/proposals/$(date -u +%F)-<session-id>.md` as you present it.
Mark each proposal there as approved, redirected or rejected when the user answers. The notes log
holds what happened; this file holds what was proposed about it. Read the open proposals there only
once this run's findings are formed from the evidence: each goes back to the user beside this batch,
revised where those findings bear on it.

File each approved proposal as a change, in the message that step 1 of "A yak in our own tooling"
in `rules/methodology/yak-shaving.md` gives. Its request names the target artifact and the
operation, with the session evidence behind it. It quotes the approved proposal and the user's
approval verbatim. Write an approved fact for one project's memory to that memory yourself.

When there is nothing to propose and nothing to report, emit exactly:

```
No tuning indicated.
```

and stop. Any other output means the method was not followed — manufacturing findings is this
command's most likely failure, and the escape hatch is what keeps it cheap to run often.
