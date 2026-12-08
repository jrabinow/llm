---
name: talus-db-connect
description: >
  Use in the taluspay / jobox AWS environment (account 257498453293, us-west-2)
  when you need to (1) connect to / query a service's Postgres database, or
  (2) understand how a given service obtains its DB credentials — locating its
  deployment and tracing the credential-provisioning path. Covers pg_service /
  psql, Secrets Manager and RDS lookups, and deployment archaeology.
---

# Talus/Jobox database access

Two things this skill helps with:
1. **Connect to a database** to query it (below).
2. **Trace how a service gets its DB credentials** — its deployment and wiring
   (second half).

Environment (verified): **account `257498453293`**, region **`us-west-2`**. Databases
are Postgres on RDS, **private** (not publicly accessible), and reachable only over the corp
VPC/VPN.

Prod runs in this account too, which makes the whole account production under
[[production-authorization]].

## Safety

- **Use `staging`.** Do **not** use `prod`, and **don't treat `sandbox` as safe** — here
  sandbox is externally exposed too. Default to staging unless told otherwise.
- **Read-only by default.** These are live payment databases. A write, DDL or migration
  needs a grant requested as [[production-authorization]] sets out, or the user naming that
  exact change.
- **Never print or persist secret values.** Fetch into a subshell/variable; don't `echo`,
  log, or commit them.

## Nothing here is universal — verify per service

The naming conventions and secret shapes below were observed for specific services; do
**not** assume they hold elsewhere. Check each time: the DB name (often `postgres`, not
always), the DB user, the secret key name and shape (raw string vs JSON vs split fields),
and the `<service>db-<env>` / `<service>-<env>` naming. Prefer discovering (list/describe)
over assuming.

---

# 1. Connect to a database

These databases are kept for customer payment data. A query that reads their data goes to the
user first, with its purpose and where the rows will go ([[data-governance]]).

## Fastest: pg_service (psql)

`~/.pg_service.conf` (machine-specific) usually bundles host/port/user/password + the
network path.

```bash
grep -E '\[.*\]' ~/.pg_service.conf                 # list services
# Observed naming: <service>db-<env>  (verify)

psql "service=<service>db-staging" -c "SELECT current_database(), current_user, inet_server_addr();"

# Non-secret fields only (no password):
awk '/^\[<service>db-staging\]/{f=1;print;next} /^\[/{f=0} f' ~/.pg_service.conf | grep -vi password
```

Don't assume which database holds the tables — confirm:
```bash
psql "service=<service>db-staging" -c "SELECT datname FROM pg_database WHERE NOT datistemplate;"
```

## No pg_service entry: build the connection from Secrets Manager + RDS

Find the endpoint:
```bash
aws rds describe-db-instances --region us-west-2 \
  --query 'DBInstances[].{Id:DBInstanceIdentifier,Endpoint:Endpoint.Address,Port:Endpoint.Port,Public:PubliclyAccessible}' \
  --output table
# Observed naming: <service>-<env>  (verify)
```

Discover the secret, then fetch it and connect. `get-secret-value` is a credential read in a
production account. Run it only under a grant, requested as [[production-authorization]] sets
out. The snippet keeps the value out of the output:
```bash
aws secretsmanager list-secrets --region us-west-2 \
  --query "SecretList[?starts_with(Name, 'staging/<service>/')].Name" --output json

set +x
export PGPASSWORD="$(aws secretsmanager get-secret-value --secret-id staging/<service>/<KEY> \
  --region us-west-2 --query SecretString --output text)"   # may be raw OR JSON — inspect shape
psql -h <service>-staging.<...>.rds.amazonaws.com -U <user> -d <db> -c "SELECT 1;"
unset PGPASSWORD
```

Note: RDS also has an **RDS-managed master secret** named `rds!db-<uuid>` — separate from
the app secret and usually not readable by service instance roles. Use the app's secret.

---

# 2. How a service obtains its DB credentials

Two steps: locate where the service runs, then read how its credentials are wired in.

## Locate the deployment

- **From a hostname:** `dig +short <host>` → internal ELB name →
  `aws elbv2 describe-load-balancers` / `describe-target-groups` / `describe-target-health`
  → the EC2 instance id or ECS target behind it.
- **ECS:** `aws ecs list-clusters`, then per cluster `list-services` and
  `describe-task-definition` (inspect `image`, `environment`, `secrets`).
- **EC2 instance role → secret scope:** `aws ec2 describe-instances` → IAM instance profile
  → `aws iam list-attached-role-policies` / `get-policy-version`. The policy's `Resource`
  (e.g. `secret:staging/<service>/*`) tells you exactly which secrets that box may read.

## Provisioning patterns (confirm which one; don't assume)

1. **ECS task `secrets`:** the task definition maps Secrets Manager entries straight to
   container env vars — read it with `describe-task-definition`.
2. **SSM + Secrets Manager (EC2):** `scripts/deploy_to_ec2_instances.sh` drains the ALB
   target, then `aws ssm send-command` (AWS-RunShellScript) runs an on-box
   `/opt/webapps/<project>/deploy_and_restart.sh` as `ec2-user`, which calls
   `aws secretsmanager get-secret-value --secret-id <env>/<name>` (via the instance role)
   and injects each secret as a `docker run -e` var. Nothing baked into the image.
3. **docker-compose + static `.env` (EC2):** on-box `/opt/webapps/<project>/` has
   `docker-compose.yml` (`env_file: .env`) and `scripts/pull_and_restart.sh` (ECR login →
   `docker pull` → `docker-compose up -d`). The `.env` is hand-maintained — no automated
   Secrets Manager fetch at deploy.

## Read on-box config (needs both grants)

`ssm send-command` runs code on the host, and reading `.env` there is a credential read. Request
both grants as [[production-authorization]] sets out. Redact values you don't need:
```bash
aws ssm send-command --region us-west-2 --instance-ids <id> \
  --document-name AWS-RunShellScript \
  --parameters 'commands=["cat /opt/webapps/<project>/docker-compose.yml","sed -E \"s/^([A-Za-z0-9_]+)=.*/\\1=<redacted>/\" /opt/webapps/<project>/.env"]'
aws ssm get-command-invocation --command-id <cmd> --instance-id <id> \
  --query StandardOutputContent --output text
```
Reading the redacted `.env` keys + the task/compose definition tells you which env vars the
app expects (`DATABASE_URL`, `DATABASE_URL_<ENV>`, …) and where each value comes from —
which is the answer to "how does this service get its DB credentials."
