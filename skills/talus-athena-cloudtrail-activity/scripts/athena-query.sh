#!/usr/bin/env bash
#
# athena-query.sh — run an Athena query, poll to completion, print bytes scanned
# (the cost signal) and the result rows.
#
# Usage:
#   athena-query.sh "SELECT ..."          # inline SQL
#   athena-query.sh path/to/query.sql     # SQL from a file
#   athena-query.sh -                     # SQL from stdin
#
# Env overrides (defaults are the taluspay security_audit environment):
#   ATHENA_REGION     (us-west-2)
#   ATHENA_WORKGROUP  (primary)
#   ATHENA_RESULTS    (s3://aws-athena-query-results-257498453293-us-west-2/)
#   ATHENA_MAXROWS    (200)  rows to print inline; full JSON always saved to a tempfile
#
# Prints bytes scanned so you can gauge cost (~$5/TB) and whether partition
# pruning worked. Exits nonzero on query failure with the AWS reason.

set -euo pipefail

REGION="${ATHENA_REGION:-us-west-2}"
WORKGROUP="${ATHENA_WORKGROUP:-primary}"
RESULTS="${ATHENA_RESULTS:-s3://aws-athena-query-results-257498453293-us-west-2/}"
MAXROWS="${ATHENA_MAXROWS:-200}"

[[ $# -ge 1 ]] || { echo "usage: athena-query.sh \"<SQL>\" | <file.sql> | -" >&2; exit 2; }

# Resolve the SQL from arg / file / stdin
arg="$1"
if [[ "$arg" == "-" ]]; then
  SQL="$(cat)"
elif [[ -f "$arg" ]]; then
  SQL="$(cat "$arg")"
else
  SQL="$arg"
fi
[[ -n "${SQL// /}" ]] || { echo "FATAL: empty query" >&2; exit 2; }

command -v aws >/dev/null || { echo "FATAL: aws CLI not found" >&2; exit 1; }

log() { printf '[athena] %s\n' "$*" >&2; }

# Partition projection only reads accounts listed in the table, so an account that joined the
# org since the table was last updated is silently missing from every result. Refuse to run.
if grep -qi 'orgtrail_events' <<<"$SQL"; then
  LISTED="$(aws glue get-table --region "$REGION" --database-name security_audit --name orgtrail_events \
            --query 'Table.Parameters."projection.account_id.values"' --output text)" \
    || { echo "FATAL: could not read the orgtrail_events table definition" >&2; exit 1; }
  IN_BUCKET="$(aws s3 ls s3://aws-cloudtrail-orgtrail-auditing/AWSLogs/o-myg4gwms6g/ \
               | awk '{print $2}' | tr -d /)" \
    || { echo "FATAL: could not list the CloudTrail bucket's accounts" >&2; exit 1; }
  MISSING="$(comm -13 <(tr ',' '\n' <<<"$LISTED" | sort) <(sort <<<"$IN_BUCKET") | paste -sd, -)"
  [[ -z "$MISSING" ]] || {
    echo "FATAL: accounts with CloudTrail logs but absent from orgtrail_events: $MISSING." >&2
    echo "       Results would omit them. Run $(dirname "$0")/sync-orgtrail-accounts.sh, then retry." >&2
    exit 1; }
fi

QID="$(aws athena start-query-execution \
  --region "$REGION" \
  --work-group "$WORKGROUP" \
  --query-string "$SQL" \
  --result-configuration "OutputLocation=$RESULTS" \
  --query 'QueryExecutionId' --output text)" \
  || { echo "FATAL: start-query-execution failed (check workgroup/results/creds)" >&2; exit 1; }
log "query id: $QID"

# Poll (up to ~10 min)
for _ in $(seq 1 120); do
  ST="$(aws athena get-query-execution --region "$REGION" --query-execution-id "$QID" \
        --query 'QueryExecution.Status.State' --output text 2>/dev/null || echo UNKNOWN)"
  case "$ST" in
    SUCCEEDED) break ;;
    FAILED|CANCELLED)
      REASON="$(aws athena get-query-execution --region "$REGION" --query-execution-id "$QID" \
                --query 'QueryExecution.Status.StateChangeReason' --output text 2>/dev/null)"
      echo "FATAL: query $ST — $REASON" >&2; exit 1 ;;
  esac
  sleep 3
done
[[ "$ST" == "SUCCEEDED" ]] || { echo "FATAL: query did not finish (last state: $ST)" >&2; exit 1; }

BYTES="$(aws athena get-query-execution --region "$REGION" --query-execution-id "$QID" \
         --query 'QueryExecution.Statistics.DataScannedInBytes' --output text 2>/dev/null || echo 0)"
MS="$(aws athena get-query-execution --region "$REGION" --query-execution-id "$QID" \
      --query 'QueryExecution.Statistics.EngineExecutionTimeInMillis' --output text 2>/dev/null || echo 0)"
MB=$(( BYTES / 1024 / 1024 ))
# cost estimate: $5 per TB scanned
COST="$(awk "BEGIN{printf \"%.4f\", $BYTES/1099511627776*5}")"
log "SUCCEEDED | ${MS} ms | scanned ${MB} MB (~\$${COST})"

# Save full results to a tempfile and print rows (tab-separated) up to MAXROWS
OUT="$(mktemp -t athena-XXXX.json)"
aws athena get-query-results --region "$REGION" --query-execution-id "$QID" \
  --output json > "$OUT" 2>/dev/null || true
log "full JSON: $OUT"

python3 - "$OUT" "$MAXROWS" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1])).get("ResultSet", {}).get("Rows", [])
cap = int(sys.argv[2])
for i, r in enumerate(rows):
    if i >= cap:
        print(f"... ({len(rows)-cap} more rows; see full JSON above)")
        break
    print("\t".join(c.get("VarCharValue", "") for c in r.get("Data", [])))
PY
