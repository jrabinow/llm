---
name: weekly-review
description: >
  Archive a report's weekly review from Slack and append a private manager assessment:
  verbatim copy into ~/Documents/management/weekly/<person>/, that week's evidence
  from GitHub, Jira, Confluence and the DM, weighed against last week's goals, the last
  perfreview, and the per-person evaluation instructions in their own file. For the
  week just ended, writes the team entry and drafts the weekly tracker entry, posting
  it to Confluence on the manager's go. Also backfills every week missing since a
  person's newest archived file.
argument-hint: "<person|all> [week-ending YYYY-MM-DD | backfill]"
disable-model-invocation: true
---

# Weekly review

Archive one person's weekly review verbatim, then assess it against what actually
happened that week.

greenie's `bin/week` collects the week's evidence, and
`~/Documents/management/tools/bin/weekly-evidence` reads the DM and the baselines and
saves the review. You pick the review and write the assessment:

1. **Gather**: run the digest and `bin/week` for the person and week
2. **Pick** the review from the digest's candidates
3. **Save** it verbatim with `weekly-evidence save`
4. **Read** the baselines the digest carries
5. **Write** a freeform assessment into the same file
6. **Team**: for the week just ended, write the team entry and draft the tracker entry

**Person** is a slug in `people.json` (`bruno`, `diego`, `sergio`), or `all`, which runs
steps 1-5 once per slug, then step 6 once. **Week-ending** defaults to the most recent
Friday with a review: check the most recent Friday, then each earlier one, four Fridays
at most, looking in each one's digest candidates and in step 2's search outside the
digest for a review of that week. When none of the four has one, ask the manager. Pass a
date to redo an earlier week, or `backfill` to fill every missing week (see Backfill
below).

**Before starting**, check the person is in `~/Documents/management/people.json` with
every field the script reads: `display_name`, `slack_user_id`, `slack_dm_channel` (the
id of their DM with the manager), `github_handle`, `atlassian_account_id`, and
`pronouns`. Resolve a missing one with `slack_search_users` and the DM's channel id from
`slack_search_channels` or a message link, the GitHub author of one of their PRs, and an
Atlassian user search by email; ask the manager for their pronouns; then write them in.

---

## 1. Gather the evidence

```bash
~/Documents/management/tools/bin/weekly-evidence <person> <week-ending Friday>
```

It prints one digest. From it take the window, the baselines, the Slack DM with its
threads and review candidates, and the comments others left on the person's Confluence
pages. It also prints GitHub, Jira, Confluence and Shipped from its own collection;
`bin/week` below gives those, so work from `bin/week`'s. The digest's contract, exit
codes included, is `~/Documents/management/tools/docs/requirements.md`. Each item
carries its id and date, so cite it from there.

- **Exit 3**: the digest printed with a source unavailable. When Slack is the one, there
  is no review to pick: stop this person at this week, since their later weeks chain from
  it, and tell the manager; go on with any other people the run covers. A stretch agent in
  a parallel backfill reports it to whoever dispatched it, who stops the later stretches
  and tells the manager, naming the failed week and any files later stretches already
  saved past it, since those files' goals chained through the missing week. Otherwise go
  on. When the evidence missing is evidence you take from the digest, say in the
  assessment which and why, as its Unavailable section gives it.
- **Exit 1**: something the script needs is missing or unreadable, such as credentials
  or `people.json`, or `save` couldn't fetch the review; the message says which. Tell
  the manager.
- **Exit 2**: bad input, such as an unknown person or a week-ending that isn't a Friday:
  fix the input, or add the person as above, and rerun. A `save` whose file already
  exists also exits 2; that file is the archived case in step 3.

Then collect the week from greenie, run from its repo, `~/src/playground/greenie`, with
the handle from `people.json`:

```bash
bin/week <github_handle> <week-ending Friday> --collect --include-private --include-dms
```

It prints the week as JSON: `activity`, each source's events, and `shipped`, the
Shipped sections step 5 checks. Cite an event by its `url` and `occurred_at`. When a
flag or key here is unclear, its meaning is under "Decisions" in greenie's
`issues/0188-week-command-for-weekly-review.md`.

`--include-private` and `--include-dms` add the person's messages in private Slack
channels, group DMs and DMs. Those are the manager's own conversations, and their
messages stay readable by the manager alone. So pass them only for an assessment the
manager alone reads, as step 5's is. A fact from them reaches the tracker entry only as
step 6's sub-step 5 allows.

A source's `not_collected_days` and `missing` name the parts of the week greenie didn't
collect, and its `reason` says why a whole week is not collected: `no_account` or
`source_disabled`.
Each `shipped` section carries its own `not_collected` and `missing`. A gap is missing
evidence, never a week with nothing done: say in the assessment which source and days
it covers. `bin/week` exits 0 with gaps, so read them from the JSON.

- **Exit 2**: greenie doesn't know the person, since the digest has already accepted the
  Friday. Go on as for any other non-zero exit.
- **Any other non-zero exit**: tell the manager. Work from the digest's own GitHub, Jira,
  Confluence and Shipped, and say so in the assessment. Also name any of them the
  digest's Unavailable section lists, with its reason. The digest's Jira holds only
  issues assigned to or reported by the person, so read the DM for those they only
  commented on.

## 2. Pick the review

The review is posted **by the person, in their DM with the manager**, and the digest
lists each candidate it recognises with its review-id, post time, first line, and the
week it infers: the week the review names, else one from the post day. The script never
picks one; you do: pick the review that covers the requested week, dating it by content
as below, and of two posts covering the same week by content, the later. The digest's
"supersedes" mark only hints at that, since it groups posts by the week it infers. Each
person has their own shape: inline text led by a heading such as
`Weekly accomplishments`, or an attached file with a one-line cover message, where the
file is the review.

Recognise it by content: a list of what got done and what comes next, posted for the
week. It can arrive days late, or several weeks at once after a gap ("Here they are").
A review dates to the **Friday of the week it covers**, not the day it was posted;
when the review names its week, that wins.

The digest's Slack window ends the Monday after the Friday, and it recognises a review
by its heading or a text attachment. A review outside that, such as one posted later in
a batch or under another heading, isn't a candidate. Find it with
`slack_search_public_and_private`, `from:<@user> in:<#dm> after:YYYY-MM-DD` with the
Friday a week before the week-ending (`after:` excludes the day it names), read it with
`slack_read_channel` or `slack_read_file` and its thread with `slack_read_thread`, and
give its ts or file id to `save` as the review-id; `save` takes any message, thread
reply or text file the person posted in the DM, from any time. A review that exists only
as a non-text file, such as a PDF, goes to the manager, since the archive keeps text.

Read its thread, in the digest or as above: the substance is often in the replies,
including the person's own explanation of what slipped and why. Read the DM's top level
for the whole week too. That is where corrections, redirections, priority changes and
unanswered questions live, and it is the richest single source for the assessment.

## 3. Save it verbatim

```bash
~/Documents/management/tools/bin/weekly-evidence save <person> <week-ending> <review-id>
```

It writes `~/Documents/management/weekly/<person>/<week-ending>.txt`: the review, and
nothing else, in the person's own words, typos kept, a message's links rendered as
`label (url)` and an attached file's content as is. Thread replies and cover lines stay
out of the file. Where a reply changes what the review means, such as a "None" with a
reason behind it or a goal the person qualified, carry that into the assessment in a
clause.

`save` refuses to overwrite. When the digest's Window says the week is already archived,
the file's verbatim block stays, unless a later post covers the same week by content:
put that post in its place by hand, in `save`'s format. Then replace the assessment
section, or append one when the Window says it is absent. When the Window says the file
is unreadable, leave it and tell the manager.

## 4. Read the baselines

The digest's Baselines section carries all three:

- **Previous review**: the newest dated file before this week's, with how many weeks
  back it is. Its next-week goals are what this week is measured against. When it is
  not the previous calendar week, measure against those goals anyway, and say in the
  assessment how many weeks old they are and what the manager redirected in between.
- **Last perfreview**: the manager section of the newest perfreview, the summary, the
  named examples and the numbered goals for the quarter. When the newest has no manager
  section, the digest says so and gives the newest one that has, whose goals stand until
  the next is written; name both in the assessment. Those goals are the standing bar; a
  weekly assessment that never references them is not doing its job. When the person
  has none, say so in the assessment.
- **Their own file**: the undated files in the person's folder, which hold instructions
  for evaluating this person specifically, either directly or by pointing at the
  documents that do. The digest prints each text file in full and names the rest. Read
  from disk a file it names without its text, other than a `~` backup or a name that
  starts with a date, and any document one points at. Follow what they say, in the
  terms they set. These files take precedence over the generic guidance in step 5. Not
  everyone has them; step 5's third question says what stands in.

## 5. Write the assessment

**Run the `communicating-effectively` checklist on the draft before it goes into the
file.**

Append the assessment to the same file, after the verbatim block:

```

================================================================
MANAGER ASSESSMENT — generated YYYY-MM-DD
================================================================

<prose>
```

**Freeform prose, no headings, no bullet inventory** — except where the person's own
file calls for a specific form, which wins. Short: a handful of sentences, shorter
still when the week was quiet. Length is not a proxy for rigour; the reading happens
in the evidence-gathering, and the file holds only what survived it.

It answers three questions, in this order:

**Did last week's goals get delivered?** Goal by goal, one clause each. Delivered,
not delivered, or deprioritized by the manager — which is not a miss. Check every item
the review reports as done against `bin/week`'s `shipped`, which lists what is done
under "Pages finalized" (`confluence.finalized`), "PRs deployed" (`prs.deployed`) and
"Done and deployed" (`jira.deployed`). An item under "Merged, not deployed by week end"
(`prs.not_deployed`) or "Done, not in production" (`jira.not_in_production`) is
incorrect, and the assessment says so. Name as unsettled an item under "Not settled yet"
(`confluence.not_settled`, `confluence.unknown`), "Merged, no production deploy record"
(`prs.no_record`, `prs.state_not_collected`), "Done, no PR found" (`jira.no_pr`) or
"Done, PR status unknown" (`jira.unknown`), and one `shipped` doesn't list; cite whatever
else in the evidence shows its state. Something honestly reported as
"merged, in prod Monday" is noted, not faulted.

**Where did the project actually get to?** The state of the world at week's end
against the deadline it is running at. Cite the PR, issue or page. Absence of code
over the days collected is a result; say so, citing the source and the days that
establish it. Group the answer as the roadmaps do, theme, then item,
then the activity under it, naming each theme in the prose and closing with any work not
on the roadmap, each placement with its mark from Roadmap placement below. The grouping
orders the sentences; it adds none. Name any change of priority that week, and any
project started or cancelled. Say where each shows: the review, a public source, a
private channel, a group DM or a DM. Step 6 decides by that whether it may reach the
tracker entry. An event's `channel_type` gives its kind: `private`, `mpim` for a group
DM, or `im` for a DM.

**What does their own file ask of this week?** Whatever it specifies, in its terms —
a score, a tally, a named pattern to watch. Where it defines a measure, produce the
measure. With no own file, ask it of the perfreview's numbered goals instead, and with
neither, say so and go on. Where the person is meant to be tracking something
themselves and isn't yet, reconstruct it from the evidence and say that is what you did.

Then the one or two things to raise, and why now.

Judge every result by its **impact**: the business value it created or the business risk
it reduced, attributable to the person. The manager's Guide to Perf Reviews, TEAM page
1336803329, sets out why; read it once per run through the talus-atlassian skill.
Repeated work and toil, such as review comments, dependency bumps, on-call and routine
patching, are busywork: the assessment credits them only where they created impact. An
item the review reports as a result that changed nothing, busywork included, is result
padding, such as an analysis no decision or fix came from, and the assessment calls it
that. A result whose effect is due after the week, such as a design doc finished that
Friday, is named with the effect it waits on and judged in the week that effect is due.
The perfreview goals get referenced where the week moved them — usually through
the third question, since the person's file is what makes those goals concrete.

Mark every claim as observed or inferred. "Zero PRs authored this week" is
observed. "They were blocked on review" is inferred unless the DM says so. Do not
smooth an inference into a fact — this file gets read months later as if it were
a record.

Refer to the person by name or by the `pronouns` in `people.json`.

Write it for the manager. It is private, it is not shared with the person, and it
does not get posted back to Slack.

## 6. Team entry and tracker draft

Step 6 runs only for the week just ended, once everyone who posted a review that week
has it archived, after the last person's step 5. On a run for one person, check each
other person's archive and step 2's search for that week first, so no one who posted is
named as having none. The team entry names who had no review, and you tell the manager.
For that person, sub-steps 4 and 5 take from other evidence what they take from a step-5
assessment. Impact comes from their `shipped`, judged as step 5 judges results.
Priority changes and projects started or cancelled come from sub-step 1's activity log and
the Status column of the roadmap items step 2 places their work under. The tracker entry
fills that person's row from their roadmap and recent shipped work, flagged to the
manager beside the draft. "The week" ends on that Friday, `<week-ending>`; "next week" is
the tracker week starting the following Monday. Run these in order:

1. **Gather per engineer**:
   - The archived review.
   - The `shipped` part of their step-1 `bin/week` output, saved to
     `~/Documents/management/weekly/<person>/shipped/<week-ending>.json`. For someone
     whose step-1 `bin/week` didn't run or failed for this week, run it as step 1 does,
     without `--include-private` and `--include-dms`, which `shipped` doesn't use.
     When that run fails, save the digest's Shipped with
     `~/Documents/management/tools/bin/weekly-evidence shipped <person> <week-ending> --save`
     and tell the manager beside the draft. Keep only the file you just saved, and delete
     that week's file in the other form: a later run sees more settled, and two copies
     would disagree.
   - greenie's full activity log from the Saturday after `<week-ending>` through today:
     `bin/ingest --print-activity <github_handle> <that Saturday>T00:00:00<offset> <the day after tomorrow> --refresh`,
     run from greenie's repo with the handle from `people.json`. greenie reads a bare
     date as UTC midnight, so `<offset>` is Pacific time's on that Saturday: `-07:00` in
     daylight time, `-08:00` otherwise. The later bound only has to be past the present,
     where greenie stops. `--refresh` collects the range first. A run before that
     Saturday prints `[]`, since nothing has happened yet. Exit 3 prints the log and
     names on stderr each source it couldn't cover. Exit 2 (an unknown handle or a bad
     bound) and exit 1 (a failed collection) print nothing. On any of the three, tell the
     manager beside the draft what the log lacks, and go on with what it printed and the
     rest of the evidence. Leave the log's Slack events out of the tracker entry: they
     carry no channel kind, so a private-channel or DM one reads like a public one.
   - The roadmaps they own: the pages in Roadmap placement below that they created
     (Confluence's page author). Someone who owns none takes their themes from wherever
     step 2 places their work.
2. **Cross-reference against the roadmap.** Place each reported activity and next-week
   goal under a theme and item, with its mark from Roadmap placement. List the
   milestones the roadmap dates that fell due with no reported progress, items with no
   activity, and facts on which the review, their `shipped` and the roadmap
   disagree.
3. **Reported done vs Shipped.** Take each engineer's done-vs-shipped mismatches from
   their step-5 assessment: the items it names as incorrect and those it names as
   unsettled, each with its label.
4. **Team entry.** Write `~/Documents/management/weekly/team/<week-ending>.txt` from
   steps 1-3 and each engineer's step-5 assessment: per engineer, what shipped and its
   impact, roadmap progress and gaps, priority changes and projects started or
   cancelled, done-vs-shipped mismatches; then team-wide risks and blockers. Entries
   dated before November 2026 follow no format. Follow the newest entry since then,
   adding any part this list names that it lacks, or set the format when there is none.
5. **Draft the tracker entry** for the page "Engineering Weekly Task Tracker - Week of
   <next Monday>", which someone else creates from the template. Find it by searching
   TEAM for that title prefix and matching next Monday in whatever date form the title
   uses. Under a bold "Julien's Team" label, use the page's three-column table
   (Engineer Name | Primary Weekly Target | Jira Tickets / Updates), with the Jira
   column left empty. Each row holds one bullet per next-week target, written "Theme:
   target", and each target reads as an **OKR** in one short sentence: why first, the
   objective and the outcome it serves; then how, the key result that shows it was
   reached, with its measure where one exists ("all Aoraki HTTP calls handled in 200 ms
   or less"). Start each target from where sub-step 1's activity log shows the work stands
   today, so it carries on from what the engineer finished or began since that Friday.
   Draw the targets from that engineer's roadmap for the most part, and fill what it
   lacks from their own next-week goals. Carry the priority changes and projects started
   that their step-5 assessment names, as Discretion-advised projects below allows, and
   drop a target whose project the assessment names as cancelled. What only a private
   channel, a group DM or a DM shows stays out of the entry, with one exception. Such a
   fact may go in when a DM shows it, as a "Theme: target" bullet like the others. A
   priority change set in the DM is a common case. In the draft that bullet ends
   "(from a DM)", so the manager sees its source before approving. A DM holds only the
   manager and the person, and the other two have more people in them. The archived
   review is a source of its own, apart from the DM, so a target drawn from it takes no
   mark. Take the theme from the roadmap, in its own words except for the two labels the
   manager set ("CI/CD" for Infrastructure's "Fast and trustworthy CI", "Cost control"
   for tracing cost). A theme you had to make up because none fits gets flagged to the
   manager beside the draft.
   List strategic targets only, judged by impact as the step-5 assessment judges results:
   tactical chores such as "file a Jira for Hood", and toil that creates no impact, stay
   out, as does any mention of a missing review. When a row looks light, often because
   discretion-advised work was left out, credit that engineer's recent shipped work that
   isn't discretion-advised and had impact, without a "recently delivered" qualifier.
   Keep items short enough for other teams to read.
6. **Review and publish.** A no-context second reader checks the draft first; apply the
   cuts you agree with, and tell the manager which you set aside. Show the manager the
   draft verbatim with the page named, and publish only on the manager's go. On
   approval, drop each "(from a DM)" mark, keeping its line. Fetch the page fresh,
   append the section with the REST API, and verify every API layer of the page before
   reporting it published, all as the talus-atlassian skill describes.

When the page doesn't exist yet, tell the manager and leave creating it to its owner.
Still write the draft, run it past the second reader, and save it as
`~/weekly-tracker-<next Monday>.md`; the manager approved the home directory for these
drafts. Each run checks that exact path for a saved draft: when its page now exists,
take it through sub-step 6 from showing it to the manager, since publishing still
waits on the manager's go. Delete it once published or declined, and delete the drafts for the four Mondays
before it, each by its exact path, since their weeks have gone by.

## Roadmap placement

The roadmaps are four TEAM pages, read through the talus-atlassian skill: 1336049665
(Aoraki), 1486192647 (Infrastructure), 1487798273 (Security) and 1527349252 (ReadyPoint
Checkout). Each has themes as headings and items as rows (Outcome | Success metric | Key
initiatives | Status).

Each placement carries one of three marks, so the reader can tell a fact from a guess:

- **on the roadmap**: greenie places the work item by a link the roadmap item holds.
- **inferred**: any other placement under a theme and item, judged from the pages'
  text (the theme, the outcome and the key initiatives).
- **not on the roadmap**: no item fits.

greenie, in `~/src/playground/greenie`, keeps link and inferred placements, and each
work item's inference is made once and recorded there; its `docs/spec.md` describes the
import's line shape. Run its commands from that repo:

1. Reuse the placements greenie holds for the week's work items.
   `bin/ingest --print-roadmap-mappings` prints every one, link and inferred, as
   `issues/0153-print-roadmap-mappings.md` describes. A link placement is "on the
   roadmap", and wins over an inference for the same work item, since a link is a
   recorded fact and an inference a guess.
2. Infer only the week's work items with no placement, plus the week's work items
   `bin/ingest --stale-roadmap-mappings` names.
3. Write the new inferences with `bin/ingest --import-roadmap-mappings FILE`. The
   import refuses the whole file over one line naming a work item or roadmap item greenie
   doesn't hold, so take item ids from greenie and leave out work items it doesn't hold;
   those are placed for this review only.

## Discretion-advised projects

The projects titled in `~/Documents/management/discretion-advised.md` are
discretion-advised: they resolve an active business risk, so they are handled quietly
and quickly, and while a project is on the list, nothing others read draws attention to
it. Read the titles from that file each run. The assessment and the team entry are
private and name them openly; they stay out of every part of the tracker entry, and work
you can't tell is outside them stays out too: ask the manager about it beside the draft.

---

## Backfill

`backfill` fills every week from the person's newest dated file up to the most recent
Friday. When the person has no dated file, ask the manager which week to start from.
Each week is assessed **as of its own Friday**: the evidence window, the DM and the
goals are that week's. Something learned later may appear in one clause marked as
hindsight, never as the week's verdict.

A week with no review, after step 2's search outside the digest finds none either,
gets no file. The next week measures against the older goals, as step 4 says.

Weeks chain — each one's goals come from the one before — so run a person's weeks
oldest first. To parallelise, split the run into consecutive stretches, one agent per
stretch, each also given the review just before its stretch. For its first week that
review is the previous one, in place of the older file the digest's Previous review
finds on disk.

---

## Gotchas

- **The archive has gaps.** Files stop and restart: the habit lapses, people take PTO.
  "Previous review" means the previous *file*, which may be months old. The digest
  gives its date; check it before treating it as last week.
- **"None" in weekly accomplishments is not always zero output.** People filter
  their own list on value: shipped work gets excluded deliberately, with the
  reason in the thread. Read the thread before reading `None` as nothing happened.
- **A weekly file labelled "perfreview" is still the weekly.** Some people call the
  weekly a perf review; the quarterly perfreview is a separate document.
