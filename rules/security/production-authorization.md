# Executing Code in Production

Running code inside a production container or on a production host requires authorization
**requested and granted before it runs**. Without a grant in hand it is DENIED. Silence,
ambiguity, an unanswered question, and inferred consent are all DENIED.

The grant is required regardless of what the code does. A read-only shell command needs
the same authorization as a mutating one, because the decision being delegated is not
"will this change state" but "does anyone get a shell on this box right now, and on whose
say-so."

Packet capture, environment and secret inspection, and log tailing are the sharpest cases
precisely because they feel harmless. They mutate nothing, and they are how credentials
end up in transcripts.

## What this covers

Any mechanism that executes a payload on production compute:

- `aws ssm send-command`, `aws ssm start-session`
- `docker exec`, `kubectl exec`, `aws ecs execute-command`
- SSH, and anything wrapping it

`aws ssm send-command` is itself an AWS CLI call, but the payload runs on the host. The
vector doesn't change what it is.

## What is ordinary work

Read-only calls against the AWS control plane and its data stores. Run them freely —
no grant, and no narrating them:

- `describe-*`, `get-*`, `list-*`
- CloudWatch metrics and logs
- Athena over CloudTrail, VPC flow logs, S3
- S3 object reads

These answer most questions, and they leave an ordinary audit trail. Reach for a
production shell only when the evidence genuinely lives on the host and nothing above can
produce it — then say exactly that in the **why**.

Mutating control-plane actions fall under the ordinary standard for hard-to-reverse work:
confirm before acting.

## Recognizing a production target

Compute is production when it serves real users, moves real money, or holds real customer
data. The reliable markers:

- Hostnames, tags, or DNS names containing `prod`
- Container images under a `production/` path

When a target's environment is unclear, it is production until established otherwise.

## The request

State three things, in this order, before running anything:

1. **What** — the exact command(s), verbatim, as they will run. Every flag and filter
   included. A description of the commands is not the commands.
2. **Why** — the specific question this answers, and why no read-only source can answer
   it.
3. **The question** — close by asking whether they are ready to go to clowntown.

Then offer exactly three choices:

- **Yes** — authorizes the commands as written, once.
- **Yes to all for this session** — authorizes production execution for the remainder of
  the session. Keep stating what and why before each one; stop waiting for an answer.
- **No** — denied. Route around it, or report the gap as a gap.

## Scope of a grant

A grant covers the commands shown, on the hosts named, in the session it was given. It
expires at the session boundary.

Re-request when anything changes: a different host, a different command, an added flag, a
longer capture, a wider filter. A grant applies to what was actually authorized, and a
modified command was not.

Pairs with [[aporia]]: an ungranted question is a stated gap, not a reason to proceed.
