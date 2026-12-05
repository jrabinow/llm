---
name: db-migrations
description: Database migrations. Use when writing or reviewing a schema migration, a data migration or a backfill. Also use when changing or reviewing a model or schema file a migration is generated from. Also use when planning or carrying out a deploy that carries a migration, or the rollback of such a deploy.
---

# Database migrations expand before a deploy and contract after it

Every migration that ships with a release works for both the old and the new version of the
service, at every point it can run. Hold to this on every deploy, whatever the rollout strategy.
Nearly every deploy has a window where both versions run against the same database: a rolling
restart, a canary or percentage rollout, a blue-green switch. And any deploy can be rolled back or
reverted, which puts the old version back in front of whatever the migration left behind.

That splits a schema change in two:

- **Pre-deploy expands.** It runs before the new version starts and stays applied if the deploy
  rolls back, so the old version must keep working against it indefinitely. Only changes the old
  version tolerates go here: adding a nullable column or a table, adding an index, backfilling data
  the new version needs.
- **Post-deploy contracts.** It runs only after the deploy has fully finished and the old version
  has stopped serving. Anything that narrows what the database accepts goes here: `NOT NULL`, a
  `CHECK`, a unique constraint, dropping or renaming a column the old version reads or writes.

A constraint is contract work even when the data already satisfies it. A query showing no NULLs
today is a fact about this moment. The constraint is a promise binding every writer from then on,
including the old version for as long as it serves. Backfill in pre-deploy so the new version finds
the data it expects, and add the constraint in post-deploy, once only the new version writes.

A change that needs both halves ships both, its post-deploy half in the same release or the next
one.

## The test

For each statement in the migration, ask:

1. Can the old version run against it, both during the deploy and after a rollback? If not, it
   doesn't go in pre-deploy.
2. Does the new version need it before it takes traffic? If so, it can't wait for post-deploy, and
   it must be one the old version tolerates.
3. Does it narrow what the database accepts? Then it goes in post-deploy, whatever the data shows
   today.
