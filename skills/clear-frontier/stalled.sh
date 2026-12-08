#!/usr/bin/env bash
# List in-flight frontier nodes that have stopped making progress, so no agent has to watch them.
# A node is in flight while refs/claims/<id> is held by wf-<id>. Its last sign of life is the
# newest of a commit on frontier/<id> and an update to its stage record or claim. A review writes
# none of these, so set the threshold above a review's length. A node silent for longer than the
# threshold is printed as "<id> <minutes>". A node whose branch HEAD carries an approving review
# is queued, waiting on the merge queue rather than an agent, and isn't listed.
#
# Usage: stalled.sh [minutes]    (default 60; run from anywhere in the repo)
set -uo pipefail
limit=${1:-60}
now=$(date +%s)
common=$(git rev-parse --path-format=absolute --git-common-dir)
fr() { "${FRONTIER_RECORD:-$HOME/.local/share/llm/bin/frontier-record}" "$@"; }   # the run's records
git for-each-ref --format='%(refname:lstrip=2)' refs/claims/ | while read -r id; do
  [ "$(git cat-file blob "refs/claims/$id" 2>/dev/null)" = "wf-$id" ] || continue
  branch="frontier/$id"
  if git rev-parse -q --verify "$branch" >/dev/null; then
    fr show review "$id" "$(git rev-parse "$branch")" 2>/dev/null | head -1 | grep -q "^approve $id:" && continue
  fi
  last=0
  if git rev-parse -q --verify "$branch" >/dev/null; then
    t=$(git log -1 --format=%ct "$branch"); [ "$t" -gt "$last" ] && last=$t
  fi
  # A loose claim ref's file carries its last update time; a packed ref has none and is skipped.
  for f in "$(fr path stage "$id")" "$common/refs/claims/$id"; do
    [ -f "$f" ] || continue
    t=$(date -r "$f" +%s); [ "$t" -gt "$last" ] && last=$t
  done
  [ "$last" -eq 0 ] && continue
  age=$(( (now - last) / 60 ))
  [ "$age" -gt "$limit" ] && echo "$id $age"
done
