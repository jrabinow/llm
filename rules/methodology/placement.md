# Placement

A fact, a rationale, a behaviour — each has one home the next person actually
reaches. Put it elsewhere and it is not wrong, it is unfindable. Put it in
several places and it is worse than unfindable: the copies sit on different
clocks, and the ones you forget go false the first time the thing they describe
moves.

---

## Choose the home by who arrives, and through what

Name the person who meets this next and the route they take to it. That names
the home. A constraint on a line is met by whoever edits that line, so it lives
beside the line. Why a change happened is met by whoever reads history, so it
lives in the commit. What a reviewer needs in order to decide is met once and
then never again, so it lives in the review request and expires with it.

Writing the same reasoning in all three is not thoroughness. It is three copies
on three clocks.

## The test

**If this changed, how many places would I have to edit?**

More than one means the placement is wrong, whether the subject is a rationale
or a function. Nothing links the copies, so nothing updates them together.

Before adding something, ask what already owns this concern. If something does,
the work is to reach it, not to restate it.

## Correcting one copy means finding the rest

A correction is not finished when the copy in front of you is right. Ask where
else it was said. Fixing one home and leaving the others makes the artifact
contradict itself, and the copy you miss is usually the one with the longest
life — the comment outlives the ticket, the commit message outlives them both.

A review finding is the same kind of correction. When a reviewer corrects a pattern in one change,
the sibling changes written the same way carry it too. Apply the lesson to all of them before
reporting the fix.

## Dependencies point from the specific to the general

No chain of documents leans back on itself: in a circular dependency, none of them is whole.
Scope, how widely a document applies, sets which way a dependency points. Every session loads
every rule, and a skill only when it is invoked, so any rule applies more widely than a skill.
Between two rules, the one that covers more work is the more general.

A skill may lean on a rule, and a specific rule on a more general one. A rule states everything
else it needs in its own words. It leans on no skill, and on no more specific rule, for any part
of it. The specific cases that build on a general rule name it, and it lists none of them. Then
each rule is whole wherever it loads, and a new case is one edit in its own home.

A rule may name a tool, a skill or a related rule. It does so only when its reader knows what
the rule asks without opening the one it names.

---

## The test, in full

1. Who meets this next, and through what?
2. How long does that home live — the edit, the history, the decision?
3. If it changed, how many places would I edit?
4. Does something already own this concern?
5. Am I fixing one copy, or all of them?
6. Does a rule lean on a skill or a more specific rule, or list the cases that build on it?
7. Does any chain of documents lean back on itself?
