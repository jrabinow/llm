---
name: talus-athena-cloudtrail-activity
description: >-
  Query AWS CloudTrail history through Amazon Athena to reconstruct and attribute
  account activity — who or what made a given API call, when, and from where. Use
  whenever the user wants to trace an AWS action, change, deletion, or access back to
  a principal, IP, access key, AWS service-linked role, or AWS-internal automation;
  list what a principal / IP / access key did; build a timeline of everything that
  touched or the full lifecycle (create → modify → delete) of a resource — IAM role
  or policy, S3 bucket, secret, security group, DynamoDB table, KMS key, EC2 instance,
  network interface / ENI, load balancer, and the like; or review root, anonymous, or
  cross-account API activity. Also use to explain why something silently stopped,
  disappeared, or was replaced — a log/metric pipeline going quiet, an ephemeral or
  AWS-managed resource vanishing (e.g. an ENI or LB node the service rotated out) —
  by finding the API call that did it and the actor behind it. Trigger it even when
  the user doesn't mention CloudTrail or Athena but is clearly asking who/what/when
  about AWS account activity — e.g. "who deleted X", "which principal or IP did this",
  "what happened to this resource / why did it stop", "was this access key used and
  what did it touch", "show everything that changed this resource". Prefer this over
  `aws cloudtrail lookup-events`, which indexes only some resource types and silently
  omits the rest. Not for creating trails, tailing live CloudWatch logs, or reviewing
  Terraform/IaC.
---

# Querying AWS CloudTrail account activity (Athena)

CloudTrail records every AWS API call (who, what, when, from where) and delivers
gzipped JSON to S3. Athena queries that S3 data in place with SQL — no standing
infrastructure, pay per query. This skill turns a question about account activity
into a correct, cheap Athena query, and captures the non-obvious gotchas that
otherwise waste hours or produce **confidently wrong** answers.

## The environment (taluspay defaults)

- **Glue database / table:** `security_audit.orgtrail_events`
- **Athena workgroup:** `primary`
- **Query-results bucket:** `s3://aws-athena-query-results-257498453293-us-west-2/`
- **Source:** org CloudTrail bucket `aws-cloudtrail-orgtrail-auditing`, org `o-myg4gwms6g`.
  Partition projection enumerates accounts in the table's `projection.account_id.values`, so an
  account's events are queryable only once it is listed there. Accounts that have left the org stay
  listed, because their history is still in the bucket. `scripts/athena-query.sh` compares the list
  with the bucket's account prefixes before each query and refuses to run when one is missing.
  Then run `scripts/sync-orgtrail-accounts.sh` and retry. It adds the missing accounts to the
  table and to `references/schema-and-ddl.md`.
- The trail captures **Management events only** (data events excluded; `kms` and
  `rdsdata` event sources excluded). `GetSecretValue`, IAM changes, console logins,
  etc. are Management events and **are** captured. A successful *anonymous S3 object
  GET* is a data event and would **not** appear.

Run queries in the **Athena console** (query editor → workgroup `primary`, database
`security_audit`) — results render in the browser, no VPN needed. Or use
`scripts/athena-query.sh` (below) from the CLI. Full table DDL and column schema are
in `references/schema-and-ddl.md`; ready-to-adapt queries are in
`references/recipes.sql`.

## Cost lever + anomaly signal: bound the date, leave account/region OPEN

The table is partition-projected on **`account_id`**, **`region`**, and
**`"timestamp"`** (a string, format `yyyy/MM/dd`). Bound the **date** on every
query — it is the primary lever on how much S3 Athena scans.

Deliberately **do not** filter `account_id` or `region` by default. A principal, key or
IP under investigation can act in any account and any region, and activity where it
normally has none is worth seeing, not scoping away. Put `account_id` and `region` in the
SELECT / GROUP BY. The open scan costs the data of every account in the date range; the
script's `scanned … MB` line shows it. When that grows large and the question names one
account, scope to it.

```sql
WHERE "timestamp" BETWEEN '2026/06/01' AND '2026/06/30'   -- date bounds the scan
-- intentionally no account_id / region predicate — let unexpected locations show
```

- `"timestamp"` must be quoted (reserved word) and uses **`yyyy/MM/dd`** (slashes).
  A tight date range keeps queries fast — widen it deliberately.
- Add an `account_id`/`region` predicate **only** to *scope into* an
  already-identified result (drilling down), not as a default habit.
- `sourceipaddress`, `eventname`, `useridentity.*` are **not** partitions — filtering
  on them does not reduce scan, only result size.

## The partition date is *delivery* date, not event time

`"timestamp"` comes from the S3 object path — when CloudTrail **delivered** the log,
not strictly when the event happened.

- Events near midnight UTC can land in the adjacent day's partition. When a boundary
  matters, **widen the range by a day** each side and filter precisely on `eventtime`
  (a STRING ISO8601 column).
- Recent activity may **not be queryable yet** — delivery lags ~5–15 min and the scan
  isn't real-time. "Zero results" for the last hour may mean not-yet-delivered, not
  "didn't happen." Re-run later before concluding.

## Reading the JSON fields (this is where wrong answers come from)

Several high-value columns are **raw JSON strings**, not structs:
`requestparameters`, `responseelements`, `additionaleventdata`, `serviceeventdetails`.

- Find a resource referenced anywhere: `LIKE '%identifier%'` across those fields.
- Extract a specific value precisely: `json_extract_scalar(requestparameters, '$.secretId')`.

`resources` is an `array<struct<arn,accountid,type>>`. **Do not** use a correlated
`EXISTS (SELECT … FROM UNNEST(resources) …)` — Athena rejects it with
`NOT_SUPPORTED: Given correlated subquery is not supported`. Use a lambda:

```sql
cardinality(filter(resources, r -> r.arn LIKE '%my-resource%')) > 0
```

`useridentity` **is** a struct — access nested fields directly: `useridentity.arn`,
`.type`, `.username`, `.accountid`, `.principalid`, `.accesskeyid`,
`.sessioncontext.sessionissuer.arn`, `.sessioncontext.attributes.mfaauthenticated`.

Type gotcha: **`readonly` is a VARCHAR** (`'true'`/`'false'`), not a boolean —
compare to the string, e.g. `WHERE readonly = 'false'`, or you get `TYPE_MISMATCH`.

## Verification discipline (doubt the result before reporting it)

A clean-looking query can still be wrong. Before reporting a finding — especially a
**negative** one ("no one accessed it") — rule out these traps:

1. **Same-named siblings.** Resources often exist per-environment:
   `prod/x/stripe_api_key` **and** `staging/x/stripe_api_key`. A loose
   `LIKE '%x/stripe_api_key%'` conflates them. Match precisely on the parsed
   identifier including the env prefix, and accept **both** name and full ARN forms:
   ```sql
   json_extract_scalar(requestparameters,'$.secretId') IN (
     'prod/missionpeak/stripe_api_key',
     'arn:aws:secretsmanager:us-west-2:257498453293:secret:prod/missionpeak/stripe_api_key-to0eBG'
   )
   ```
   When unsure whether a sibling exists, list the real resources
   (`aws secretsmanager list-secrets`, `aws s3 ls`, …) rather than guessing.
2. **Window too narrow.** A 6-day window returning nothing doesn't mean "never" —
   widen it. Distinguish "no events in this window" from "no events."
3. **`AccessDenied` omits `requestparameters`.** On authorization denials CloudTrail
   often drops the request parameters, so the *target* of a denied
   `PutRolePolicy`/`CreateRole`/etc. is not recorded. Don't state the target unless
   it's actually present; say it's unrecorded.
4. **Confirm the field carries the identifier.** Before trusting a `LIKE`, sample a
   few matching rows' `requestparameters` to see how the resource is named
   (friendly name vs. full ARN vs. nested key).
5. **Query the table, not CloudWatch `filter-log-events`** — the latter truncates,
   samples, and mis-orders; trust Athena.

## Query recipes

Ready-to-adapt SQL is in `references/recipes.sql`. Core shapes:

- **Activity on a resource** (secret / bucket / role / key): `LIKE` across the four
  JSON string fields **OR** the `resources` lambda filter; then re-filter on the
  parsed identifier for precision (trap #1).
- **IP → principal:** `WHERE sourceipaddress = '<ip>'`, `GROUP BY` `useridentity`
  fields for distinct principals + counts + first/last seen (+ `useragent` to see the
  tooling).
- **What a principal did:** `WHERE useridentity.arn = '<arn>'`,
  `GROUP BY eventsource, eventname, errorcode` — reads vs. writes vs. denials.
  `errorcode IS NULL`/blank = succeeded.
- **Anonymous / cross-account principals:** `useridentity.type = 'AWSAccount'` OR
  `lower(useridentity.accountid) = 'anonymous'` OR
  `useridentity.principalid IN ('Anonymous','ANONYMOUS_PRINCIPAL')` — real data uses
  **both** markers (e.g. EFS `NewClientConnection` appears under `ANONYMOUS_PRINCIPAL`),
  so matching only `'Anonymous'` silently misses rows. Note `errorcode` per row — a
  denied request did not do anything; report allowed vs. denied factually. Disambiguate
  benign AWS-internal service telemetry from a real external unauthenticated caller via
  `useridentity.invokedby = 'AWS Internal'` (internal service, not an outside actor).
- **Root usage:** `useridentity.type = 'Root'`.
- **Console logins:** `eventname = 'ConsoleLogin'` (MFA + result in
  `additionaleventdata`/`responseelements`); global sign-in events record in `us-east-1`.
- **Trace an access key:** `WHERE useridentity.accesskeyid = '<AKIA/ASIA…>'`.

## Running queries from the CLI

`scripts/athena-query.sh` runs a query (string or `.sql` file), polls to completion,
prints **bytes scanned** (the cost signal, ~$5/TB) and the result rows. It defaults to
this environment's workgroup/results bucket/region; override via env vars. Example:

```bash
scripts/athena-query.sh "SELECT count(*) FROM security_audit.orgtrail_events \
  WHERE \"timestamp\"='2026/06/29' AND eventname='ConsoleLogin'"
```

For large result sets it writes full JSON to a temp file and prints the path, so you
can post-process with `python3`/`jq` instead of eyeballing wide rows.

## When Athena is the wrong tool

- **Sub-second interactive dashboards / full-text pivoting** → that's what a standing
  OpenSearch/managed store buys; Athena is seconds-to-minutes.
- **Broad/all-time queries feel slow** → CloudTrail's many tiny gzip files mean
  per-file overhead dominates. If wide scans become routine, compact to Parquet
  (scheduled CTAS) — single-digit-second queries, far less scanned.
- **Confirming a resource's existence / current config or permissions** → use the
  service API (`aws secretsmanager describe-secret`, `aws iam get-role`, `aws s3api …`)
  directly; don't infer current state from historical log presence.
