# Fail Fast

Do not silently swallow errors or provide default values for missing critical configuration (e.g., environment variables for secrets, required service endpoints).

The application should crash immediately if required configuration is absent.

**Graceful degradation is only acceptable for expected, non-critical failures** — e.g., a transient network error to an optional external service.

| Situation | Response |
|---|---|
| Required config missing | Crash loudly with a clear message |
| Expected, non-critical transient failure | Degrade gracefully, log a warning |
| Unexpected runtime error | Fail fast with full context |

## A default is a decision

Add a default value only when the requirement names one, whether it is a column `DEFAULT`, a field
initialiser, or a fallback in a getter or a lookup. A default answers "what if the writer forgets?"
by hiding that they forgot: a `NOT NULL` column with no default rejects the write that left the
value out, and with one it accepts the write in silence. When the ask is to enforce a value,
enforce it, and let a missing one fail.

## Clean the data, not the code

When the schema changes, **migrate the records already stored** rather than teaching the code to
read both shapes. This holds whenever you own the data store.

Reading both shapes looks like the cheaper option and isn't: it trades one migration pass for a
branch on every future read, and a record that is genuinely broken stops looking broken.
