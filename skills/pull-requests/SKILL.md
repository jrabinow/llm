---
name: pull-requests
description: Opening a PR, its test plan and its description. Use before `gh pr create`, before any push to an open PR's branch, and before writing or revising a PR description.
---

# Pull requests

## Opening a PR

A PR to one of the company's repos opens ready for review, with the work's ticket linked unless the
repo is public, and two reviewers requested. The company's repos are every repo its GitHub
organizations own, public ones included (`gh repo view --json owner,visibility`); when you can't
tell whether an owner is the company's, ask the user.

**Ready for review.** Open it with `gh pr create`, never with `--draft`, a dependent PR in a stack
included. The branch becomes a PR once someone else can review it: the full suite passes on its tip
("Test plans" below) and the description is written ("PR descriptions" below).

**Ticket.** On a company repo that isn't public, the description links the work's ticket, so the
reviewer sees what was asked. If that work has no ticket, ask the user for one before opening the
PR. The ticket is company data, which stays off a public repo ([[data-governance]]).

**Two reviewers.** Request them on `gh pr create` with `--reviewer <login>,<login>`. One is the
floor, for a repo where only one other person knows the code. When the method below finds no one,
ask the user who should review. The user has approved the reviewers in advance: request them
without asking, an exception to [[review-before-publishing]] that covers a PR's reviewers and
nothing else.

The reviewers are the people who know the code the PR changes. From the repo root, run
`~/bin/git-filestats` on the changed files (`git diff --name-only origin/<base>...HEAD`): it lists
the top authors by blamed lines and the top commits with their authors' emails. A file the PR
creates has no blame yet, so run it on the nearest directory the base already has. Pass over the
PR's own author and bots.

`--reviewer` takes GitHub logins, and git-filestats prints emails, which often look nothing like
the login. An `<id>+<login>@users.noreply.github.com` email carries the login. For any other,
read the login GitHub linked to that author's latest commit:
`gh api repos/<owner>/<repo>/commits/$(git log -n1 --format=%H --author=<email>) --jq .author.login`.
When it prints `null`, take the next author.
If `gh` refuses a reviewer, add the next author with `gh pr edit --add-reviewer <login>`.

## Test plans

Before a PR is opened, and again before its final push, the full test suite has passed on the
branch tip. Targeted runs of the touched test classes come first, because they are fast, but
they cannot see a test the change breaks elsewhere, such as one that depends on what ran earlier
in the same JVM.

The PR's test plan is the command that runs the full suite, so the reviewer can repeat it. The
targeted runs are how the author worked and stay out of the PR.

A full local pass still differs from CI, which can split test classes across forks differently
and lacks local services such as a database. CI's result decides whether the PR is ready.

## PR descriptions

A PR description carries what the diff can't show. Its reader is the reviewer: they have the diff
open, they know the codebase, and they have never seen this change. Whatever they can read off the
diff, the description repeats at the cost of their attention.

### Revise by rewriting

The way a description goes wrong is by growing. Each correction or reviewer's point gets answered
with a new sentence or a new section, nothing gets removed, and after a few passes the text holds
two sections saying the same thing and the point is buried under its own history. When a
description needs more than a typo fixed, write the new version from scratch from what you now
know, and keep nothing because it was there before. An answer to a reviewer goes on their thread.

### What earns its place

The diff shows what the code does. It can't show why the change exists, the rule the change now
enforces, or what it will do to production. Lead with what changes, in one sentence, then give
whichever of those this change has, and the command that runs the full suite as the test plan
("Test plans" above). Headings are there when they help the reader find a part; the example's
layout is one instance, not a template.

Stating the change as the contract it enforces, with its condition, input and outcome, often
replaces several sections at once, because the rule is what those sections were each describing
in part. When the interface's callers ship separately, load the `contracts` skill first.

A name the reader needs in order to follow the why or the contract, such as an endpoint or a flag,
stays even though the diff contains it. What the diff already explains, such as which method does
what and in what order, goes.

### What doesn't

**Your route.** How you got to the change, as opposed to what the change is: the tests you ran
first, the proof that the tests fail without the fix, how the bug was found, the review rounds.
Having just done the work makes the method feel like substance, and the reviewer needs none of it
to decide.

**Other subjects.** Anything the reviewer has to learn before they can follow this change, such as
another PR, merge order or a client's behaviour, makes them review two things. If approving
genuinely depends on one of them, raise it with the person you are working for instead.

**A fact because it is true.** Verification makes a sentence correct; the cut test decides whether
it belongs ([[communicating-effectively]]).

### Example

```
Only a bank account's owner, or the system user, can now add it through `POST /bankinfo` or
`POST /bankaccount`.

**Why**
Both endpoints let the caller set `for_user_id`, the owner of the new bank account, to any user.
User A could register A's bank details as user B's account, and `POST /bankaccount` would make
it the payout account on B's Stripe Connect account, if B has one.

**Contract**
While `DEMAND_CASHOUT_RESTRICTION_ENABLED` is on, a request whose `for_user_id` isn't the
`User-Id` header gets 403 "You can only add a bank account in your own name." and saves nothing,
unless the caller is the system user. With the flag off, nothing changes.

No bank account has been added for another user on prod since 2024-06-18.

**Test plan**
./gradlew verGJF test
```

The PR descriptions section pairs with [[encode-intent]] facets 2 and 5.
