# Secrets Manager standard, naming and per-service access (Confluence)

Source: https://taluspay.atlassian.net/wiki/spaces/TEAM/pages/1454276615 (version 1, 2026-09-09)
Fetched: 2026-10-20
Cited by the Technical Standards page under: Secrets management ("see … for full details")
Form: full text
Every secret in Secrets Manager (account 257498453293, us-west-2) is readable by the service that owns it and by nobody else. This page explains the rule, how to add a secret without breaking it, and the mistakes that have actually caught people out.

If you only read one thing: creating a secret is not enough. A new secret is readable by roughly twenty broadly privileged principals until you give it a resource policy, and nothing does that for you.

## Why it works this way
A Secrets Manager resource policy can contain an explicit Deny, and an explicit Deny beats every identity-based Allow, including AdministratorAccess. That is the only mechanism that can restrict a secret without editing dozens of IAM roles, many of which are legacy or managed by AWS. So each secret carries a policy that denies GetSecretValue to everyone except an allowlist.

Only GetSecretValue is denied. DescribeSecret, GetResourcePolicy and DeleteResourcePolicy stay open on purpose, so that a mistaken allowlist can always be inspected and repaired. If those were denied too, a bad policy would need an account administrator to undo.

## Naming
Three segments, all lowercase:

```
<env>/<project>/<secret_name>

prod/myproject/db_password
staging/myproject/api_key
sandbox/myproject/webhook_url
```

env is prod, staging or sandbox. production is an accepted alias for prod on older secrets, but do not create new ones with it.

The unit of ownership is the project, not the individual service. If five components of one system all read prod/myproject/*, that is the standard working correctly, not a violation. A shared secret is one read by two different projects, and that is what we avoid: each project gets its own copy.

## Who ends up on an allowlist
Three groups, and nothing else:

- 
The owning service. Its fargate-<project>-<env>-execution and -task roles.

- 
Break glass. Four principals present on every policy without exception: the SSO wildcard, the two Terraform CI roles for plan and apply, and the account root. These must never be removed. SSO is the reason an administrator signed in normally can always read a secret.

- 
Observed readers. Anything else CloudTrail shows genuinely reading that secret, such as a Lambda role or a legacy EC2 instance role. These vary per secret and are not guaranteed to be anywhere.

Individual people appear on some allowlists because the audit found them reading that secret. That is history, not a rule. Do not assume a person can read a secret just because they can read a similar one, and do not treat a person's absence as a bug.

## Adding a new secret
Nothing blocks creation and there is no approval gate. The protection step is manual and it is on you.

- 
Create it with a three segment lowercase name and a description saying what it is for.

- 
Give it a resource policy the same day, by copying one from a sibling in the same namespace. Siblings are already proven in production, so this grants exactly the readers the rest of that namespace has and nothing more.

- 
Verify by simulation before you consider it done.

```
NEW=staging/myproject/my_key
SIB=staging/myproject/an_existing_secret     # same namespace, always

aws secretsmanager get-resource-policy --secret-id "$SIB" \
  --query ResourcePolicy --output text > /tmp/pol.json

aws secretsmanager put-resource-policy --secret-id "$NEW" \
  --resource-policy file:///tmp/pol.json
```

Two situations where copying a sibling is wrong. If the sibling's allowlist contains only the four break-glass principals, that secret is retired or read by nothing, and copying it will lock out the service you just created the secret for. If the namespace is brand new there is no sibling at all, and you have to build the allowlist from the roles that will actually read it.

## Verifying, and why "it has a policy" proves nothing
A policy that looks perfect can still deny the service that owns the secret. The audit tooling counts secrets with no policy; it cannot tell a correct policy from a wrong one. The only real check is to simulate the roles that must read it.

```
ARN=$(aws secretsmanager describe-secret --secret-id "$NEW" --query ARN --output text)

aws iam simulate-principal-policy \
  --policy-source-arn arn:aws:iam::257498453293:role/fargate-myproject-staging-task \
  --action-names secretsmanager:GetSecretValue \
  --resource-arns "$ARN" \
  --resource-policy file:///tmp/pol.json \
  --context-entries \
    ContextKeyName=aws:PrincipalArn,ContextKeyValues=arn:aws:iam::257498453293:role/fargate-myproject-staging-task,ContextKeyType=string \
    ContextKeyName=aws:MultiFactorAuthPresent,ContextKeyValues=true,ContextKeyType=boolean \
  --query 'EvaluationResults[0].EvalDecision' --output text
```

The simulator has three quirks that will otherwise give you a confident wrong answer:

- 
It does not populate aws:PrincipalArn by itself. Omit that context entry and every principal comes back denied, including ones demonstrably working in production.

- 
It needs every condition key your policies use. If an identity policy is gated on MFA, pass aws:MultiFactorAuthPresent too.

- 
It rejects "Resource": "*", which is the normal form inside a secret's own policy. Substitute the real ARN for the simulation only.

Read the verdict carefully. explicitDeny is a real failure. implicitDeny usually is not: it means no identity policy grants that role, which is entirely normal for a role that has not been wired to the secret yet. Only allowed, explicitDeny and implicitDeny are valid answers; anything else is an API error you are misreading as a result.

## Mistakes that have actually happened
- 
Copying from the wrong namespace. A policy was copied from a similarly named but different service. Right shape, right Sid, wrong allowlist, and the owning service was explicitly denied on its own secret. It looked correct in the console and passed the "has a policy" check.

- 
Protecting one secret and forgetting its siblings. A service reads several secrets. Locking down one and leaving the rest of the namespace inconsistent took a production service down. When a new service starts reading, fix the whole namespace at once.

- 
Assuming the execution role reads everything. The execution role only reads the secrets injected as container environment variables, at task start. The task role reads the rest at runtime. A check expecting the execution role to read a whole namespace reports failures that are not real.

- 
Case. get-role and describe-secret ignore case; policy evaluation does not. prod/denali/* does not match prod/Denali/web, and a role ARN missing its IAM path (role/service-role/x versus role/x) will never match. Always resolve a role ARN with aws iam get-role --query Role.Arn rather than assembling the string yourself.

- 
Trusting timestamps. LastChangedDate moves when the policy is written, not only when the value changes, so it does not tell you a secret was rotated. Useful in reverse: an unchanged timestamp is solid proof nobody has touched it.

## How a denial actually shows up
If a Fargate service cannot read an injected secret, it fails at task start. You see ResourceInitializationError in the ECS service events and a running count of zero. You see nothing in the application logs, because the container never starts. If a service is stuck at zero tasks and the logs are empty, check the service events before anything else.

## Terraform
Terraform does not create these secrets, and it does not manage their resource policies. It consumes them in two ways, and each needs different care.

- 
Injecting a secret into a container grants the execution role access through IAM. Note that changing environment variables or secrets on a Fargate service needs a terraform taint on the task definition; a plain apply silently does nothing. Be aware that a taint re-renders the entire container definition, so it applies every accumulated difference between config and what is running, not just your change. Read the whole diff, not only the lines you expected.

- 
Reading a secret value at plan time puts that value in remote state, so it is avoided where possible. Where it is unavoidable, the secret needs both sides configured: the CI plan role in the Terraform config, and every principal that runs a plan on the resource policy. Running plans through SSO rather than a long-lived IAM user avoids this entirely, because the SSO wildcard is already on every policy.

## Checking the estate
As of the last full audit: 910 secrets, 896 carrying a resource policy, and 14 managed by AWS itself (the rds!, sqlworkbench! and redshift! prefixes) which cannot take one. Nothing outside that is unprotected.

Known and accepted deviations, so nobody re-reports them as findings: a small number of older secrets use non standard names or mixed case; a handful are read at plan time by Terraform; one shared observability key is used across environments on purpose; and most secrets are untagged, which was left out of scope deliberately.

There is no automated enforcement. A secret created outside the normal path arrives unprotected and nothing raises an alert. This is a known, accepted gap, and it is exactly why step 2 above matters. If you create a secret and walk away, it stays open.

---

This is a Talus page and can change: when its live version is newer than version 1, the live page is the standard.
