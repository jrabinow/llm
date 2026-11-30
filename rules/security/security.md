# Security

## Credentials and secrets

Never commit credentials, API keys, tokens, or sensitive data to version control.

**One-time shell or scripts meant to run locally:** environment variables are acceptable for secrets.

**Production services and development:** use a dedicated secrets management solution — AWS Secrets Manager, HashiCorp Vault, GCP Secret Manager, or equivalent. Environment variables are not an adequate secrets store for production: they leak through process listings, logs, crash dumps, and child processes.

## Deciding who acted

A security decision about which process, user or program acted needs an identity the platform
guarantees for that exact actor. Data the actor can shape isn't identity, and neither is a lookup
the actor can race. Where the platform guarantees none, report the actor as unknown, not as a best
guess ([[aporia]]).

Each of these looks sound, and each can be defeated:

- a code-signing identifier a tool prints verbatim, where braces in the name forge structure;
- a pid, reused by a program that cycles through pids;
- a check of the process after its request, when it can exec another program in between;
- a path matched within a time window.

## Weakening a security control

Weakening a security control is the user's call. Look for what put the control there, and what it
says about the change ([[prior-art]]). Then put the change to the user as a trade-off: its cost, and
any alternative the control's source recommends. Make or test the change only once the user accepts
the trade-off. This holds even when weakening the control is how you would meet the request. The
request names an outcome, and the user hasn't seen its cost. Letting a new user change a forced
password before they have MFA is such a case.

## Security events

A tool that reports security events brings each one to the user on its own. Each goes by the
path the others take. When the volume is too much, give the user a filter they set. A throttle,
rate limit, suppression or quieter path you choose disarms the warning the user needed. This
covers events that look like noise, such as the user's own actions.

## Elevated permissions

Never use `sudo` or other elevated permissions without explicit confirmation. When elevated permissions are needed, state why before acting.

Executing code on production compute, reading a credential, and changing state in production
carry their own authorization protocol — see [[production-authorization]]. Root-by-another-route
counts as elevated permissions: agent-mediated execution, such as an SSM Run Command, a container
`exec` or a CI job step, runs privileged without ever invoking `sudo`.
