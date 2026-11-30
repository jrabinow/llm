# Reuse the prior art

In an existing codebase the established way of doing a job is the default, and
writing something new needs a reason. Find the prior art before you write: what
do comparable units here already do, where do they live — which class, codebase
and abstraction layer own that kind of code — and what does the platform do if
you say nothing at all?

A convention encodes decisions nobody re-derives at each site — which failure
modes were hit, which tools have to parse the result, what reviewers expect to
see. Inventing forfeits those decisions.

---

## Count, don't sample

One file shows you a spelling; the distribution shows you the convention. When
two spellings exist, count both before choosing:

    grep -rl '<pattern>' --include=<glob> . | wc -l

A single well-regarded example is the most misleading evidence available,
because it arrives looking like the answer. The lead maintainer's own tree, the
file you happen to have open, the first search hit — each is one data point
wearing the authority of a rule. A personal tree is an excellent guide to what
a thing should *do* and a poor guide to house style, because it follows its
owner's conventions rather than this codebase's.

---

## Absence is a deviation too

Prior art tells you what should be *there*, not only how to spell what you
write. Reading the surrounding lines catches the wrong spelling; comparing
against comparable units catches the missing piece — the variant, the test, the
error path that every sibling has and yours lacks.

This is the half that gets missed, because nothing on screen looks wrong. Ask
directly what the neighbours have that this one does not, and why.

---

## Chesterton's fence, in both directions

An explicit opt-out — a disabled default, a suppressed warning, a pinned
version — is a fence. Before stepping over it, find what put it there. The
reason is usually recoverable from a comment, a commit, or a linked ticket, and
usually still good.

An official recommendation, such as a vendor's example policy, is a fence in
every part. Each part stays as published until an official source or a live
test shows its reason doesn't apply. Otherwise, only the user can accept
changing it.

When your requirement collides with the recommendation, its source usually
answers that collision, on the page or a page it links. Look for that answer
before designing any way around the fence. When it recommends a way to meet
your requirement that keeps the part, take that way. Tell the user what that
way changes.

When the source recommends no such way, find the part's reason, and whether it
applies, one of two ways:

- **From an official source**, such as the vendor's docs, a docs MCP server or
  the recommendation's own text. The source counts only where it says the part
  isn't needed in a case like yours. Applying a general statement to your own
  setup is your own argument.
- **From a live test.** Without the part, exercise every job the
  recommendation gives it, in a test that fails if the part was needed. With no
  job named, this route doesn't apply. For an IAM policy whose Allow statements
  let users register MFA, that is signing in as a new user and registering a
  device.

Your own argument never shows a reason doesn't apply, however sound it seems.
"It's redundant with AdministratorAccess" is such an argument. "It looks
redundant" and "it looks wrong" name no reason at all.

When no official source or live test shows the part's reason doesn't apply,
put the change to the user as a trade-off. Show its cost: what the part enables
or prevents.

The inverse of stepping over a fence is easier to miss and costs more. **When
you delete a justification, revisit what it justified.** A fence whose reason
you have just removed has stopped being a fence, and leaving it standing
preserves a restriction nothing supports any more. The edit that retires a
constraint is the moment to go looking for everything that constraint was
holding up.

Prior art is sometimes simply wrong, and then deviating is the right call —
made deliberately, with the reason recorded where the next reader will meet it.
For an official recommendation, the deviation also needs what this section
sets out for one.

---

## The test

1. What do comparable units here already do for this job, where do they live, and
   what happens if I write nothing at all?
2. Did I count the spellings, or trust one example?
3. What do the neighbours have that mine lacks?
4. Am I stepping over an opt-out without knowing what put it there?
5. Am I changing part of an official recommendation? Did I first look for the
   source's answer to the collision? Has an official source or a live test
   shown the part's reason doesn't apply, or the user taken the trade-off?
6. Did I just delete the reason for a restriction I am leaving in place?
