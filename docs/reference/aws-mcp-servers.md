# AWS MCP servers — on-demand catalog

Paste-ready `claude mcp add` commands for the AWS Labs MCP servers, plus how to
enable/disable them on demand. Source of truth for the full, current list:
<https://awslabs.github.io/mcp/> · repo <https://github.com/awslabs/mcp>.

## Enabling on demand

Two workflows. Prefer the first — it keeps a server configured but dormant so you
flip it on when you want it, without re-adding.

**Configure once, toggle in `/mcp`.** Add at user scope (available in every
project), then toggle it **off** in the `/mcp` panel. Claude Code records the choice
in `disabledMcpServers` in `~/.claude.json` and stops connecting to it; toggle it
back on per-project any time.

**Add/remove as needed:**

```bash
claude mcp add <name> ... -s user      # enable
claude mcp remove <name>               # disable
claude mcp list                        # inventory + connection status
claude mcp get <name>                  # one server's details
```

Scopes: `-s local` (default, this project only), `-s project` (shared via
`.mcp.json`), `-s user` (all your projects).

## Prerequisite: `uv` (local servers only)

Hosted servers are just a URL — nothing to install. Every other server is a Python
stdio server launched by `uvx`, which ships with `uv`:

```bash
sudo port install uv        # MacPorts; the launcher for all awslabs stdio servers
```

`uvx awslabs.<x>@latest` fetches and caches the server on first run — no separate
install step per server. Local servers use your normal AWS credential chain
(`AWS_PROFILE` / SSO / env).

## Hosted (URL — no `uv`, no local process)

```bash
# AWS Knowledge — docs / API refs / guidance. No AWS creds needed. (already added)
claude mcp add --transport http aws-knowledge -s user https://knowledge-mcp.global.api.aws
```

## Broad AWS API proxy (stdio proxy → hosted endpoint; needs `uv`, uses your creds)

```bash
claude mcp add aws-api -s user -- uvx mcp-proxy-for-aws@latest https://aws-mcp.us-east-1.api.aws/mcp
```

## Local stdio servers

Shape for any of them — swap name + package ID:

```bash
claude mcp add aws-cloudwatch -s user \
  --env AWS_PROFILE=your-profile --env AWS_REGION=us-west-2 --env FASTMCP_LOG_LEVEL=ERROR \
  -- uvx awslabs.cloudwatch-mcp-server@latest
```

Package ID is the `awslabs.<id>@latest` argument. Per-server README lives at
`github.com/awslabs/mcp/tree/main/src/<dir>`.

| Server | Package ID (`uvx awslabs.<id>@latest`) |
|---|---|
| CloudWatch (metrics/logs/alarms) | `cloudwatch-mcp-server` |
| CloudWatch Application Signals | `cloudwatch-appsignals-mcp-server` |
| CloudTrail | `cloudtrail-mcp-server` |
| Managed Prometheus | `prometheus-mcp-server` |
| Cost & FinOps — Pricing | `aws-pricing-mcp-server` |
| Cost & FinOps — Billing | `billing-cost-management-mcp-server` |
| IAM | `iam-mcp-server` |
| AWS docs (offline-capable) | `aws-documentation-mcp-server` |
| IaC (CFN/CDK) | `aws-iac-mcp-server` |
| EKS | `eks-mcp-server` |
| ECS | `ecs-mcp-server` |
| Serverless (SAM) | `aws-serverless-mcp-server` |
| Lambda-as-tools | `lambda-tool-mcp-server` |
| Step Functions | `stepfunctions-mcp-server` |
| DynamoDB | `dynamodb-mcp-server` |
| Aurora Postgres (Data API) | `postgres-mcp-server` |
| Aurora MySQL (Data API) | `mysql-mcp-server` |
| RDS MSSQL (Data API) | `mssql-mcp-server` |
| Redshift | `redshift-mcp-server` |
| S3 Tables | `s3-tables-mcp-server` |
| SNS/SQS | `sns-sqs-mcp-server` |
| Amazon MQ | `amazon-mq-mcp-server` |
| Bedrock KB retrieval | `bedrock-kb-retrieval-mcp-server` |
| SageMaker AI | `sagemaker-ai-mcp-server` |

The repo carries ~40 servers; the table is the frequently useful subset. Pull the
current full set from the source links above.

## Caveats

- **Trust surface.** Each stdio server runs arbitrary code under your AWS creds, and
  servers that fetch external content carry prompt-injection risk. Add per-server on
  need, not the whole set.
- **Data-API servers** (`postgres` / `mysql` / `mssql`) route through the RDS Data
  API, which standard non-Aurora-Serverless RDS instances don't expose — they won't
  reach a plain RDS instance. Use `psql` / the `talus-db-connect` skill for those.
