# Running code, reading a credential and changing state in production

Running code inside a production container or on a production host requires authorization
**requested and granted beforehand**. So do reading a credential in production and changing
state in a production account, unless the user named that exact change. Without a grant in hand
each is DENIED. Silence, ambiguity, an unanswered question, and inferred consent are all DENIED.

On production compute, a read-only shell command needs the same authorization as a mutating
one, because the decision being delegated is not "will this change state" but "does anyone
get a shell on this box right now, and on whose say-so."

Packet capture, environment and secret inspection, and log tailing are the sharpest cases
because they feel harmless. They mutate nothing, and they are how credentials end up in
transcripts.

## Running code on production compute

Any mechanism that executes a payload on production compute:

- `aws ssm send-command`, `aws ssm start-session`
- `docker exec`, `kubectl exec`, `aws ecs execute-command`
- SSH, and anything wrapping it

`aws ssm send-command` is itself an AWS CLI call, but the payload runs on the host.

## What is ordinary work

Read-only calls against the AWS control plane and its data stores. Run them freely —
no grant, and no narrating them:

- `describe-*`, `get-*`, `list-*`
- CloudWatch metrics and logs
- Athena over CloudTrail, VPC flow logs, S3, and the query results it writes
- S3 object reads

These answer most questions, and they leave an ordinary audit trail. Reach for a
production shell only when the evidence genuinely lives on the host and nothing above can
produce it — then say exactly that in the **why**.

This list settles which reads need no production grant. A read of a store that keeps protected
data still goes to the user first, as [[data-governance]] says. A customer database keeps it,
and so does a bucket of customer recordings or documents.

A read that returns a credential needs a grant, whatever the call is named, because the value
lands in the transcript. Such reads include `aws secretsmanager get-secret-value`,
`aws ssm get-parameter --with-decryption` and `aws ecr get-login-password`. Reading one on a
host, with `printenv` or from a secrets file, is both running code and a credential read, and
needs both grants. Every credential read goes as the request below, as running code does. Its
**why** says what you need the value for. Reads of a secret's metadata, such as
`describe-secret` or `list-secrets`, stay free. If a free read turns up a credential, leave the
credential unused and tell the user.

## Changing production state

A call or command that creates, changes or deletes anything in production needs a grant too,
including a command run on production compute. That covers data, resources, settings,
permissions, credentials and contracts. The scratch files a read leaves behind, such as a
capture file or Athena's query results, count as part of the read. The grant comes from the
request below, or from the user naming that exact change. A goal, an ask relayed from someone
else, or a go-ahead such as "get it done" names an outcome. The commands that reach it are your
design, with every Region, resource and side effect they add. A relayed ask that holds an exact
command still comes to the user as the request. They may not have read what was sent.

Before each production change, ask yourself whether the user's own words fixed what it changes
and where, Regions included. If not, bring it as the request below, from the first change in a
session. Their naming covers one run, as a Yes does, so a repeat comes as the request too.

The request holds whatever the tone of the go-ahead before it, a frustrated "just do it" or a
correction for stalling included. Answer the hurry by bringing the request at once, commands
ready. Your own check that the change breaks nothing goes in the **why**, and the user still
answers.

Judge a call by what it changes, whatever the API is named. Two changes that are easy to miss:

- Accepting an AWS Marketplace agreement, which is a contract. Invoking a Marketplace model
  through `bedrock-runtime` creates one when the account has none for that model. Treat the
  invocation as a change until you have seen the agreement exists.
- Writing to a secret store, such as Secrets Manager's `create-secret` or `put-secret-value`.

## Recognizing a production target

Compute or an account is production when it serves real users, moves real money, or holds real
customer data. An account that holds production compute is a production account. The reliable
markers:

- Hostnames, tags, or DNS names containing `prod`
- Account names, aliases or CLI profiles containing `prod`
- Container images under a `production/` path

When a target's environment is unclear, it is production until established otherwise.

## The request

State three things, in this order, before running anything:

1. **What** — the exact command(s), verbatim, as they will run. Every flag and filter
   included, and the account and Region each AWS call runs against. A description of the
   commands is not the commands.
2. **Why** — for running code, the specific question this answers, and why no read-only
   source can answer it. For a change, what it is for, how you checked it breaks nothing, and
   how it is undone, or that it can't be.
3. **The question** — close by asking whether they are ready to go to clowntown.

Then offer exactly three choices for running code or reading a credential. Offer only Yes or No
for a change, even one made by running code:

- **Yes** — authorizes the commands as written, once.
- **Yes to all for this session** — authorizes, for the remainder of the session, only the kind
  of action the request was for: running code on production compute, or reading credentials.
  A user who approved one kind has not seen a request for the other. Keep stating what and why
  before each one; stop waiting for an answer. Each production change still waits for its own
  Yes, unless the user named that exact change.
- **No** — denied. Route around it, or report the gap as a gap.

## Scope of a grant

A grant covers the commands shown, or the change the user named, on the hosts, accounts and
Regions named. A Yes to all covers every action of its kind, on any production host, account or
Region.

Under a Yes or a named change, anything that differs needs a new request. That covers a
different host, account or Region, a different command, an added flag, a longer capture or a
wider filter.
