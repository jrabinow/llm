#!/usr/bin/env bash
#
# sync-orgtrail-accounts.sh — add every account that has CloudTrail logs in the org bucket to the
# orgtrail_events table's partition projection, so Athena queries see its events.
#
# Usage:
#   sync-orgtrail-accounts.sh
#
# Run it when athena-query.sh refuses a query for missing accounts. Idempotent: with nothing
# missing it changes nothing. It only adds accounts. One that left the org stays listed, because
# its history is still in the bucket.
#
# Also rewrites the account list in references/schema-and-ddl.md, so the DDL there recreates the
# live table.

set -euo pipefail

REGION="${ATHENA_REGION:-us-west-2}"
DB=security_audit
TABLE=orgtrail_events
BUCKET_PREFIX=s3://aws-cloudtrail-orgtrail-auditing/AWSLogs/o-myg4gwms6g/
DDL="$(cd "$(dirname "$0")/.." && pwd)/references/schema-and-ddl.md"

log() { printf '[sync-accounts] %s\n' "$*" >&2; }

command -v aws >/dev/null || { echo "FATAL: aws CLI not found" >&2; exit 1; }
command -v jq >/dev/null || { echo "FATAL: jq not found" >&2; exit 1; }

TABLE_JSON="$(aws glue get-table --region "$REGION" --database-name "$DB" --name "$TABLE" --output json)" \
  || { echo "FATAL: could not read $DB.$TABLE" >&2; exit 1; }
LISTED="$(jq -r '.Table.Parameters["projection.account_id.values"]' <<<"$TABLE_JSON")"
IN_BUCKET="$(aws s3 ls "$BUCKET_PREFIX" | awk '{print $2}' | tr -d /)" \
  || { echo "FATAL: could not list $BUCKET_PREFIX" >&2; exit 1; }
[[ -n "$IN_BUCKET" ]] || { echo "FATAL: no account prefixes under $BUCKET_PREFIX" >&2; exit 1; }

MISSING="$(comm -13 <(tr ',' '\n' <<<"$LISTED" | sort) <(sort <<<"$IN_BUCKET") | paste -sd, -)"
if [[ -z "$MISSING" ]]; then
  log "every account in the bucket is already listed: $LISTED"
  exit 0
fi

NEW="$(printf '%s\n%s\n' "$(tr ',' '\n' <<<"$LISTED")" "$(tr ',' '\n' <<<"$MISSING")" \
       | grep . | sort -u | paste -sd, -)"
log "adding $MISSING"
BACKUP="$(mktemp -t orgtrail-table-before-XXXX.json)"
printf '%s\n' "$TABLE_JSON" > "$BACKUP"

# update-table takes a TableInput, which accepts only these fields of what get-table returns.
TMP="$(mktemp -t orgtrail-table-input-XXXX.json)"
jq --arg v "$NEW" '.Table
  | {Name, Description, Owner, LastAccessTime, LastAnalyzedTime, Retention, StorageDescriptor,
     PartitionKeys, ViewOriginalText, ViewExpandedText, TableType, Parameters, TargetTable,
     ViewDefinition}
  | with_entries(select(.value != null))
  | .Parameters["projection.account_id.values"] = $v' <<<"$TABLE_JSON" > "$TMP"
aws glue update-table --region "$REGION" --database-name "$DB" --table-input "file://$TMP"

GOT="$(aws glue get-table --region "$REGION" --database-name "$DB" --name "$TABLE" \
       --query 'Table.Parameters."projection.account_id.values"' --output text)"
[[ "$GOT" == "$NEW" ]] || { echo "FATAL: table lists '$GOT' after update, expected '$NEW'" >&2; exit 1; }
log "table now lists: $GOT (previous definition saved in $BACKUP)"

# Through a temp file: GNU and BSD sed disagree on the syntax of -i.
sed -E "s/('projection\.account_id\.values'=')[^']*'/\1$NEW'/" "$DDL" > "$DDL.tmp" && mv "$DDL.tmp" "$DDL"
grep -q "'projection.account_id.values'='$NEW'" "$DDL" \
  || { echo "FATAL: could not update the account list in $DDL" >&2; exit 1; }
log "updated $DDL"
