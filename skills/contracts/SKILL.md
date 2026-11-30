---
name: contracts
description: Writing about a change to an interface whose callers ship separately, such as another team's code, another repo or a client app. Use before writing anything about such a change.
---

# State the contract, not the callers

When a change touches an interface whose callers ship separately, such as another team's code,
another repo or a client app, everything written about that change describes the interface by its
contract. The contract is what the interface accepts, what it refuses, what it returns, and the
promise it keeps. Nothing written about it describes how today's callers use it.

Write the contract as the rule the interface enforces, with its condition, input and outcome:

> While `FLAG` is on, `POST /foo` accepts only a `for_user_id` equal to the `User-Id` header.
> Anything else gets 403 with "…", and nothing is saved.

---

## Why the callers stay out

The contract is the part the change controls, and the part every caller must meet. A caller that
fails to meet it has a bug, and the fix belongs to that caller. That stays true when the change
tightens the contract on purpose: the tightening is the decision, and callers adapt to it.

Callers written into the provider's description undo this in two ways:

- **The contract stops being the verdict.** "The iOS app still sends X" next to the rule invites
  the reader to weigh one against the other. Once a client's behaviour appears in the server's
  description, a client defect reads as something the server must accommodate.
- **It goes stale on someone else's clock.** Callers ship on their own schedule. The description
  is wrong the first time a caller changes, and nothing in the provider shows it.

## What belongs, and where the rest goes

**The whole contract, including how it changes.** Flags that gate the rule, a transition window
("accepts the legacy field until v3") and a deprecation date are promises the interface makes, so
they belong. Explain a flag by what it decides, not by which caller isn't ready.

**What the provider observed, stated in contract terms.** Requests it received and rows it holds
are facts about the provider. "On prod, 5 requests a day would now get the 403" belongs. If the
provider's data identifies the caller, as a user agent or an app version would, leave the caller
out of the description and take it to the owner.

**A caller that will break goes to the person you are working for.** They decide whether it
becomes a ticket for the caller's owner or a reason to stage the rollout. The provider's
description keeps the contract either way.

---

## The test

Does any sentence name a caller, or say what a caller does, shows or sends? Rewrite it as the
contract, or cut it and take the finding to the person you are working for.

Pairs with [[encode-intent]] facets 1 and 5 (a caller's behaviour is external state, and a
neighbouring subject) and with [[placement]], which decides where a caller's problem goes instead.
