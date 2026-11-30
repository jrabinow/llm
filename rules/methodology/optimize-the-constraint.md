# Optimize the constraint, or don't optimize

For any property of a system you are trying to improve, the achievable
improvement is bounded by whichever component dominates that property. Effort
spent anywhere else does not partially help — it buys nothing.

## The same shape, per property

| Property | How components compose | What therefore dominates |
|---|---|---|
| Latency / throughput | terms sum | the largest term — the bottleneck |
| Reliability (series) | probabilities multiply | the least reliable component |
| Security | the attacker picks | the weakest control |
| Cost | line items sum | the largest line item |
| Accuracy | error terms sum | the largest error term |
| Trust in a result | the chain is only as good as its worst link | the least trustworthy step |

Reliability is the case most often got wrong. Hardening a component that
already fails a thousand times less often than its neighbour changes the
system's reliability in the fourth decimal place.

## Effort elsewhere is worse than neutral

Work on a non-dominant component is usually **negative** value, because the
work is not free:

- every guard is a line that can be wrong, and some of them will be
- the machinery needs its own tests, which crowd out tests of the real risk
- it reads as diligence, so it discourages anyone from asking whether the
  dominant term was ever addressed
- defending against an impossible failure often introduces a possible one

A guard protecting a component that does not fail, which itself fails, has
made the system strictly worse.

## Identify before optimizing, and know which you did

Which component dominates is an empirical question and predictions about it are
unreliable — especially predictions about code you wrote. Measure it, and state
whether the answer is observed or inferred (see [[aporia]]). "This is obviously
the slow part" and "this is obviously the fragile part" are hypotheses.

A common measurement trap: the dominant term may be hidden by the very thing
you are testing. A cost that vanishes when the real constraint is active — disk
work absorbed inside network wait, cache work absorbed inside a database wait —
is not a cost worth removing, and only a test under realistic conditions
reveals that.

## The pull toward the component you own

The most common way this rule breaks: you harden what you control instead of
what actually fails. Your own code, your own disk, your own process. The
unreliable component is usually the one you have no authority over — a third
party's server, a network, a human, a vendor API — and hardening it is not
available to you, so effort flows to the nearest thing that accepts effort.

Notice the pattern by its feel: it feels productive and safe, and it produces
a lot of visible work.

## The constraint moves

Fix the dominant term and something else becomes dominant. A past decision to
optimize X is not a standing licence to keep optimizing X. Re-measure after
each real improvement, and expect the answer to change.

## Declaring a component out of scope

The legitimate move when a component is not the constraint is to say so, in
writing, as an assumption: *the disk is assumed cooperative*, *the identity
provider is assumed available*. Saying so tells a later reader that the
absence of hardening was chosen rather than overlooked, and it stops the
question being re-litigated every time someone notices the gap.

An assumption stated this way is also falsifiable, which an omission is not.

## The test

1. What property am I improving — speed, reliability, security, cost?
2. Which component dominates that property, and did I measure it or guess?
3. Is the work I am about to do on *that* component? If not, stop.
4. Am I working here because it dominates, or because it is the part I control?
5. If this component is genuinely not the constraint, write the assumption down
   instead of writing code.
