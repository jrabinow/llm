#!/usr/bin/env bash
# The merge queue: land every approved frontier branch on main, one at a time. "main" here is the
# repo's main branch, named by MAIN_BRANCH (default main). For each branch it
# builds, in a fresh detached worktree, the exact commit main will fast-forward to (the branch
# rebased onto main, plus the bug-list removal and the close commits), tests that commit there, and
# fast-forwards main to it only if the tests pass. Main never moves to an untested commit, and no
# agent takes part.
#
# Usage:
#   merge-lane.sh --queue   land every approved branch; the normal way to run it
#   merge-lane.sh --queue --follow <output file>
#                           follow a workflow run: run the queue whenever a branch gains an approved
#                           head, and once more when the run's output file holds its result
#   merge-lane.sh --ratify <id> <commit> <head>
#                           ratify the review note's HOLD and DECISION lines on <head>, which must
#                           still be frontier/<id>'s head, settled in <commit>, so the queue can
#                           land that head as built
#   merge-lane.sh           land one branch, configured by the single-branch environment below
#
# Queue mode reads its settings from $(git rev-parse --git-common-dir)/frontier/queue.env
# (QUEUE_CONFIG overrides the path), a file it sources, written once per run:
#   REPO=/abs/path/of/main/worktree
#   MAIN_BRANCH=main        optional; the branch REPO has checked out and work lands on
#   SETUP='npm ci'          run at the root of each fresh tree before the tests; empty for none
#   FULL_TESTS='go test ./...'
#   CLOSE_CMD=bin/close
#   RELEASE_CMD=bin/release
#   BUG_LIST=BUGS.md        optional
#   REQUIRE_STRAW=0         tier 1 only; the default is 1
# It finds each frontier/<id> branch whose HEAD carries an approving review note with no HOLD or
# DECISION line, or with them ratified for that head (below), and a "clear <id>" straw-man note
# unless REQUIRE_STRAW=0, and lands them smallest diff first. Every check is on the head itself, so
# a commit a run adds after approval waits until review and the straw-man clear it in turn.
# A branch's issue file, also-close list and bug-list entry come from the "issue-file:",
# "also-close:" and "bug-entry:" lines of its stage ref, refs/frontier/stage/<id>, which the
# implementer writes with the head it built.
#
# A branch with a hold, refs/frontier/hold/<id> (a blob: "held <id>: <reason>"), is skipped and
# recorded nowhere, whatever its notes say. The runner sets one when the PM settles a question for a
# node still in flight, and deletes it once the node's redo passes review.
#
# A ratification, refs/frontier/ratified/<id> (a blob: "ratified <id> at <head>: settled in
# <commit>"), lets the queue land that exact head although its review note carries HOLD or DECISION
# lines: the PM settled them in <commit>, keeping the branch as built. --ratify writes it, and only
# when the branch is still at <head>, the head's review note approves, its straw-man note is clear
# (unless REQUIRE_STRAW=0) and the branch has no hold; otherwise it exits 2, saying why. The queue
# deletes it when the branch lands.
#
# A lock, refs/locks/merge-queue, keeps two queue runs from overlapping. A lock whose holder process
# has died on this host is taken over, so a run killed halfway can simply be run again.
#
# A branch that doesn't land gets its outcome recorded in refs/frontier/queue/<id>, a blob read with
# git cat-file blob: a first line "<outcome> <id>", then head, main, exit, reason and the tail of
# the output. Outcomes: conflict (the rebase onto main conflicts; the reason names the files), setup
# (SETUP fails), red (the gate or the suite fails on the candidate), close-failed (the close refuses
# the candidate), busy (main kept moving under every rebuild), failed (anything else). A branch whose
# recorded head and main are both unchanged isn't tried again, except after setup or busy, which a
# re-run may clear. A branch that lands has its record deleted.
#
# Queue exit codes: 0 every approved branch landed, or none waited (held branches aside); 20 at
# least one branch has a recorded outcome; 21 the queue stopped early: the suite fails on main too
# (recorded on the branch that hit it), or the signing key is locked, main's tree refused the
# fast-forward, or REPO left MAIN_BRANCH (nothing recorded, so the next run retries the branch); 22
# another queue run holds the lock; 1 the configuration is missing, or REPO doesn't have MAIN_BRANCH
# checked out at the start.
#
# --follow checks every FOLLOW_POLL seconds (60). It runs the queue when a branch has an approved
# head it hasn't seen, retrying at the next check on exit 22, and exits at once on 21 or 1. Once
# the output file is non-empty (the harness writes it when the run completes), or after FOLLOW_LIFE
# seconds (86400), it runs the queue a last time, waiting out a lock, and exits with that run's
# code.
#
# Single-branch environment:
#   REPO          main working tree (main checked out)
#   MAIN_BRANCH   optional: the main branch's name, default main
#   BRANCH        the issue's branch, e.g. frontier/0042
#   ID            issue id
#   ISSUE_FILE    issue file, relative to REPO
#   SETUP         optional: dependency setup, run at the root of each fresh tree before the tests
#   FULL_TESTS    full test suite command, run at the root of a fresh tree after SETUP
#   CLOSE_CMD     gated close, e.g. bin/close (runs the gate, sets state: closed, releases the claim,
#                 doesn't commit); run inside the candidate tree
#   RELEASE_CMD   e.g. bin/release
#   BUG_LIST      optional: shared bug list, relative to REPO
#   BUG_ENTRY     optional: the heading of this issue's entry in BUG_LIST, removed in the candidate
#   ALSO_CLOSE    optional: "id:file id:file", issues carried on this branch, closed first, in order
#   REQUIRE_STRAW default 1: also require a "clear <ID>" straw-man note on HEAD
#   ALLOW_RED_MAIN set to 1 once someone has confirmed the suite's failures are all pre-existing
#
# Single-branch exit codes: 0 merged and closed (or already landed); 1 setup failed (signing key
# locked, the candidate tree can't be created, REPO doesn't have MAIN_BRANCH checked out); 2 no
# approving notes on HEAD, the review note still carries a HOLD or DECISION line, or the branch has
# a hold; 3 rebase conflict (files named); 4 the gate fails on the candidate, or the candidate turns
# a passing suite red; 5 the suite fails on main too; 6 the close or a candidate commit failed; 7
# main's tree refused the fast-forward (dirty paths), or REPO left MAIN_BRANCH during the test; 8
# main kept moving through every rebuild; 9 SETUP failed.
#
# Safe to re-run: the branch ref is never rewritten, the candidate is rebuilt from scratch each
# time, and main moves in one fast-forward that already contains the close. A close that refused
# or a candidate that failed restores the claims the close released. The candidate tree,
# .claude/worktrees/queue-candidate-<id>, belongs to this script: it is created and removed within
# one call, and a leftover from a killed run is removed at the next.
#
# It never touches the implementer's worktree, and never discards uncommitted changes in main's.
set -uo pipefail
SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
MAIN_BRANCH=${MAIN_BRANCH:-main}

# fm FIELD: FIELD's value in the frontmatter of the issue file on stdin (the block between a first
# line "---" and the next line starting "---"; empty when that block never closes), trailing
# whitespace removed. A double-quoted value loses its outer quotes and has \" and \\ decoded, left
# to right; any other escape is kept as written. This matches field() in the skill's
# repo-kit/issues.sh and frontmatter() with unquote() in frontier-tools.
fm() {
  local v
  v=$(awk '{sub(/\r$/, "")} NR==1 && !/^---/ {exit} NR>1 && /^---/ {printf "%s", fm; exit} NR>1 {fm = fm $0 "\n"}' |
      sed -n "s/^$1:[[:space:]]*//p" | head -1)
  v=${v%"${v##*[![:space:]]}"}
  case $v in
    \"*\") printf '%s\n' "$v" | sed 's/^"//; s/"$//; s/\\\\/\x01/g; s/\\"/"/g; s/\x01/\\/g' ;;
    *) printf '%s\n' "$v" ;;
  esac
}
closed_on_main() { [ "$(git show "$MAIN_BRANCH:$1" 2>/dev/null | fm state)" = closed ]; }
# The fast-forward moves whatever branch REPO has checked out, so it must be MAIN_BRANCH.
on_main() { [ "$(git -C "$REPO" symbolic-ref -q --short HEAD)" = "$MAIN_BRANCH" ]; }

ratified() {   # ratified <sha> <id>: the PM's settlement keeps <sha> as built
  git cat-file blob "refs/frontier/ratified/$2" 2>/dev/null | head -1 | grep -q "^ratified $2 at $1:"
}

reviewed() {   # reviewed <sha> <id>: the review note on <sha> approves it
  git notes --ref=review show "$1" 2>/dev/null | head -1 | grep -q "^approve $2:"
}

straw_clear() {   # straw_clear <sha> <id>: a whole-branch straw-man cleared <sha>
  git notes --ref=straw show "$1" 2>/dev/null | head -1 | grep -Eq "^clear $2([: ]|\$)"
}

approved() {   # approved <sha> <id> <require-straw>: the notes on <sha> clear it to land
  reviewed "$1" "$2" || return 1
  # Reviewers write these lines bare or as list items ("- HOLD: ..."); either holds the branch,
  # unless the PM ratified them for this head.
  if git notes --ref=review show "$1" 2>/dev/null | grep -Eq '^[[:space:]]*([-*][[:space:]]+)?(HOLD|DECISION)\b'; then
    ratified "$1" "$2" || return 1
  fi
  [ "$3" = 1 ] || return 0
  straw_clear "$1" "$2"
}

held() {   # held <id>: the branch has a hold, and the queue leaves it alone
  git rev-parse -q --verify "refs/frontier/hold/$1" >/dev/null
}

can_sign() {
  [ "$(git -C "$REPO" config --get commit.gpgsign)" = true ] || return 0
  echo x | gpg --batch --no-tty --pinentry-mode error \
    --local-user "$(git -C "$REPO" config --get user.signingkey)" --sign -o /dev/null 2>/dev/null
}

q() { printf 'queue: %s\n' "$*"; }

load_config() {   # source queue.env, export the queue's settings, and cd to REPO
  local cfg
  cfg=${QUEUE_CONFIG:-$(git -C "${REPO:-.}" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/frontier/queue.env}
  # shellcheck disable=SC1090
  [ -f "$cfg" ] && . "$cfg"
  : "${REPO:?set in $cfg}" "${FULL_TESTS:?set in $cfg}" "${CLOSE_CMD:?set in $cfg}" "${RELEASE_CMD:?set in $cfg}"
  export REPO FULL_TESTS CLOSE_CMD RELEASE_CMD MAIN_BRANCH=${MAIN_BRANCH:-main}
  export REQUIRE_STRAW=${REQUIRE_STRAW:-1} BUG_LIST=${BUG_LIST:-} SETUP=${SETUP:-} ALLOW_RED_MAIN=0
  cd "$REPO" || exit 1
}

candidates() {   # one line "<diff size> <head> <branch>" per branch the queue would take now
  local b id head size file
  while read -r b; do
    id=${b#frontier/}; head=$(git rev-parse "$b")
    held "$id" && continue
    approved "$head" "$id" "$REQUIRE_STRAW" || continue
    file=$(git cat-file blob "refs/frontier/stage/$id" 2>/dev/null | sed -n 's/^issue-file: //p' | head -1)
    if [ -n "$file" ] && closed_on_main "$file"; then
      continue   # landed and closed; the run's sweep removes the branch
    fi
    size=$(git diff --shortstat "$MAIN_BRANCH...$b" | awk '{s=0; for (i=1;i<=NF;i++) if ($(i+1) ~ /^(insertion|deletion)/) s+=$i; print s+0}')
    echo "$size $head $b"
  done < <(git for-each-ref --format='%(refname:short)' 'refs/heads/frontier/*')
}

run_queue() {
  local lock_ref=refs/locks/merge-queue me held holder hpid hhost
  load_config
  on_main || { q "$REPO has $(git symbolic-ref -q --short HEAD || echo 'a detached HEAD') checked out, not $MAIN_BRANCH"; exit 1; }

  # The lock: a ref created only if absent, like the claims.
  me=$(printf 'pid=%s host=%s at=%s\n' "$$" "$(hostname)" "$(date +%s)" | git hash-object -w --stdin)
  if ! git update-ref "$lock_ref" "$me" "" 2>/dev/null; then
    held=$(git rev-parse -q --verify "$lock_ref") || { q "lock contended; try again"; exit 22; }
    holder=$(git cat-file blob "$held")
    hpid=$(printf '%s' "$holder" | sed -n 's/.*pid=\([0-9]*\).*/\1/p')
    hhost=$(printf '%s' "$holder" | sed -n 's/.*host=\([^ ]*\).*/\1/p')
    if [ "$hhost" = "$(hostname)" ] && [ -n "$hpid" ] && ! kill -0 "$hpid" 2>/dev/null \
       && git update-ref "$lock_ref" "$me" "$held" 2>/dev/null; then
      q "took over the lock from a dead run ($holder)"
    else
      q "another queue run holds the lock ($holder)"; exit 22
    fi
  fi
  trap 'git -C "$REPO" update-ref -d '"$lock_ref"' '"$me"' 2>/dev/null' EXIT

  if ! can_sign; then q "signing key locked; nothing landed"; exit 21; fi

  # Candidates, smallest diff first.
  local b id head file order h
  for h in $(git for-each-ref --format='%(refname:short)' 'refs/frontier/hold/*'); do
    q "${h#frontier/hold/}: $(git cat-file blob "$h" | head -1); skipped"
  done
  order=$(candidates | sort -n -k1,1 | cut -d' ' -f3)
  [ -n "$order" ] || { q "nothing approved waits"; exit 0; }

  local needfix=0 landed=0 stage also bug rec rec_head rec_main main_sha rc out reason outcome tmp
  tmp=$(mktemp); trap 'rm -f "$tmp"; git -C "$REPO" update-ref -d '"$lock_ref"' '"$me"' 2>/dev/null' EXIT
  for b in $order; do
    on_main || { q "stopped: $REPO left $MAIN_BRANCH; put it back on $MAIN_BRANCH"; exit 21; }
    id=${b#frontier/}; head=$(git rev-parse "$b"); main_sha=$(git rev-parse "$MAIN_BRANCH")
    rec=$(git cat-file blob "refs/frontier/queue/$id" 2>/dev/null || true)
    rec_head=$(printf '%s\n' "$rec" | sed -n 's/^head: //p'); rec_main=$(printf '%s\n' "$rec" | sed -n 's/^main: //p')
    if [ -n "$rec" ] && [ "$rec_head" = "$head" ] && [ "$rec_main" = "$main_sha" ] \
       && ! printf '%s\n' "$rec" | head -1 | grep -q '^\(setup\|busy\) '; then
      q "$id: $(printf '%s\n' "$rec" | head -1 | cut -d' ' -f1), unchanged since recorded; skipped"
      needfix=1; continue
    fi
    stage=$(git cat-file blob "refs/frontier/stage/$id" 2>/dev/null || true)
    file=$(printf '%s\n' "$stage" | sed -n 's/^issue-file: //p' | head -1)
    also=$(printf '%s\n' "$stage" | sed -n 's/^also-close: //p' | head -1)
    bug=$(printf '%s\n' "$stage" | sed -n 's/^bug-entry: //p' | head -1)
    if [ -z "$file" ]; then
      rc=1; outcome=failed; reason="no issue-file line in refs/frontier/stage/$id"; : >"$tmp"
    else
      BRANCH=$b ID=$id ISSUE_FILE=$file ALSO_CLOSE=$also BUG_ENTRY=$bug bash "$SELF" 2>&1 | tee "$tmp"
      rc=${PIPESTATUS[0]}
      reason=$(grep "^merge-lane $id: " "$tmp" | tail -1 | sed "s/^merge-lane $id: //")
      case $rc in
        0) outcome=merged ;;
        3) outcome=conflict ;;
        4) outcome=red ;;
        6) outcome=close-failed ;;
        8) outcome=busy ;;
        9) outcome=setup ;;
        *) outcome=failed ;;
      esac
    fi
    if [ "$outcome" = merged ]; then
      git update-ref -d "refs/frontier/queue/$id" 2>/dev/null
      git update-ref -d "refs/frontier/ratified/$id" 2>/dev/null
      landed=$((landed + 1)); q "$id: merged"; continue
    fi
    # These causes lie outside the branch: record nothing, so the next run retries it.
    case $rc in
      7) q "$id: $reason"; q "stopped: nothing recorded; clear the cause and run the queue again"; exit 21 ;;
      1) can_sign || { q "$id: signing key locked"; q "stopped: nothing recorded; unlock the key and run the queue again"; exit 21; } ;;
    esac
    out=$(printf '%s %s\nhead: %s\nmain: %s\nexit: %s\nreason: %s\n--- output tail\n%s\n' \
      "$outcome" "$id" "$head" "$main_sha" "$rc" "$reason" "$(tail -30 "$tmp")" | git hash-object -w --stdin)
    git update-ref "refs/frontier/queue/$id" "$out"
    q "$id: $outcome ($reason)"
    needfix=1
    if [ "$rc" = 5 ]; then q "stopped: every later branch would hit the same cause"; exit 21; fi
  done
  q "$landed merged; read refs/frontier/queue/<id> for the rest"
  [ "$needfix" = 0 ] && exit 0 || exit 20
}

ratify() {   # ratify <id> <commit> <head>
  local id=$1 commit head read blob
  load_config
  commit=$(git rev-parse -q --verify "$2^{commit}") || { q "ratify $id: no commit $2"; exit 1; }
  head=$(git rev-parse -q --verify "refs/heads/frontier/$id") || { q "ratify $id: no branch frontier/$id"; exit 2; }
  read=$(git rev-parse -q --verify "$3^{commit}") || { q "ratify $id: no commit $3"; exit 1; }
  [ "$read" = "$head" ] || { q "ratify $id: frontier/$id is at $head, not $read; not ratified"; exit 2; }
  held "$id" && { q "ratify $id: $(git cat-file blob "refs/frontier/hold/$id" | head -1); not ratified"; exit 2; }
  reviewed "$head" "$id" || { q "ratify $id: the review note on $head doesn't approve it; not ratified"; exit 2; }
  if [ "$REQUIRE_STRAW" = 1 ] && ! straw_clear "$head" "$id"; then
    q "ratify $id: no clear straw-man note on $head; not ratified"; exit 2
  fi
  blob=$(printf 'ratified %s at %s: settled in %s\n' "$id" "$head" "$commit" | git hash-object -w --stdin)
  git update-ref "refs/frontier/ratified/$id" "$blob" || exit 1
  q "ratify $id: $head ratified, settled in $commit"
  exit 0
}

follow() {   # follow <output file>
  local out=$1 poll=${FOLLOW_POLL:-60} life=${FOLLOW_LIFE:-86400} start seen= now new rc last=0
  [ -n "$out" ] || { q "--follow needs the run's output file"; exit 1; }
  ( load_config ) || exit 1
  start=$(date +%s)
  while :; do
    [ -s "$out" ] || [ $(( $(date +%s) - start )) -ge "$life" ] && last=1
    now=$( load_config >/dev/null; candidates | cut -d' ' -f2- | sort )
    new=$(comm -13 <(printf '%s\n' "$seen") <(printf '%s\n' "$now") | grep -v '^$')
    if [ "$last" = 1 ] || [ -n "$new" ]; then
      bash "$SELF" --queue; rc=$?
      case $rc in
        22) ;;                         # another pass holds the lock: retry at the next check
        0|20) [ "$last" = 1 ] && exit "$rc"; seen=$now ;;
        *) exit "$rc" ;;
      esac
    fi
    sleep "$poll"
  done
}

case "${1:-}" in
  --queue) [ "${2:-}" = --follow ] && follow "${3:-}"; run_queue ;;
  --ratify) ratify "${2:?--ratify needs an id}" "${3:?--ratify needs the settling commit}" "${4:?--ratify needs the head the PM read}" ;;
esac

: "${REPO:?}" "${BRANCH:?}" "${ID:?}" "${ISSUE_FILE:?}" "${FULL_TESTS:?}" "${CLOSE_CMD:?}" "${RELEASE_CMD:?}"
REQUIRE_STRAW=${REQUIRE_STRAW:-1}
SETUP=${SETUP:-}
title() { fm title <"$1"; }
log() { printf 'merge-lane %s: %s\n' "$ID" "$*"; }

cd "$REPO" || exit 1
on_main || { log "$REPO doesn't have $MAIN_BRANCH checked out"; exit 1; }
if closed_on_main "$ISSUE_FILE"; then
  log "already landed"; exit 0
fi
can_sign || { log "signing key locked"; exit 1; }

HEAD_SHA=$(git rev-parse --verify -q "$BRANCH^{commit}") || { log "no branch $BRANCH"; exit 1; }
held "$ID" && { log "$(git cat-file blob "refs/frontier/hold/$ID" | head -1); not landed"; exit 2; }
if git merge-base --is-ancestor "$HEAD_SHA" "$MAIN_BRANCH"; then
  log "already in main; landing the close"
else
  approved "$HEAD_SHA" "$ID" "$REQUIRE_STRAW" \
    || { log "HEAD $HEAD_SHA lacks an approving review note (or a clear straw-man note), or its review note carries a HOLD or DECISION"; exit 2; }
fi

# The close releases claims; a candidate that doesn't land gets them back.
CLAIM_IDS="$ID"; for pair in ${ALSO_CLOSE:-}; do CLAIM_IDS="$CLAIM_IDS ${pair%%:*}"; done
# CLAIMS holds "id=oid" words, one per claim held now (bash 3.2 has no associative arrays).
CLAIMS=
for c in $CLAIM_IDS; do
  oid=$(git rev-parse -q --verify "refs/claims/$c" || true)
  [ -z "$oid" ] || CLAIMS="$CLAIMS $c=$oid"
done
restore_claims() {
  local p
  for p in $CLAIMS; do git update-ref "refs/claims/${p%%=*}" "${p#*=}" "" 2>/dev/null; done
  return 0
}

CAND="$REPO/.claude/worktrees/queue-candidate-$ID"
drop_tree() {   # the candidate tree is this script's own; remove it, built files and all
  [ -e "$1" ] || { git worktree prune; return 0; }
  git worktree remove --force "$1" >/dev/null 2>&1 || { rm -rf "$1"; git worktree prune; }
}
trap 'drop_tree "$CAND"' EXIT
fail() { local rc=$1; shift; log "$*"; restore_claims; exit "$rc"; }

fresh_tree() {   # fresh_tree <path> <commit>: a detached tree at <commit>, set up for testing
  drop_tree "$1"
  git worktree add -q --detach "$1" "$2" >/dev/null 2>&1 || return 1
}
run_setup() { [ -z "$SETUP" ] || (cd "$1" && bash -c "$SETUP"); }

suite_on_main_fails() {   # the suite on main alone, in its own fresh tree
  local t="$REPO/.claude/worktrees/queue-main-$ID" rc
  fresh_tree "$t" "$1" || return 2
  run_setup "$t" >/dev/null 2>&1 && (cd "$t" && bash -c "$FULL_TESTS") >/dev/null 2>&1; rc=$?
  drop_tree "$t"
  [ $rc -ne 0 ]
}

commit_in() { git -C "$CAND" add -- "$2" && git -C "$CAND" commit -q -m "$1" -- "$2"; }

for attempt in 1 2 3; do
  BASE=$(git rev-parse "$MAIN_BRANCH")
  fresh_tree "$CAND" "$BASE" || fail 1 "can't create the candidate tree $CAND"
  log "candidate tree $CAND, attempt $attempt, main at ${BASE:0:12}"
  if ! git merge-base --is-ancestor "$HEAD_SHA" "$BASE"; then
    git -C "$CAND" checkout -q --detach "$HEAD_SHA"
    if ! git -C "$CAND" rebase -q "$BASE" >/dev/null 2>&1; then
      files=$(git -C "$CAND" diff --name-only --diff-filter=U | tr '\n' ' ')
      git -C "$CAND" rebase --abort >/dev/null 2>&1
      fail 3 "rebase conflict: ${files% }"
    fi
  fi
  run_setup "$CAND" || fail 9 "SETUP failed"
  GATE=$(fm gate <"$CAND/$ISSUE_FILE")
  if [ -n "$GATE" ]; then
    (cd "$CAND" && bash -eo pipefail -c "$GATE") || fail 4 "gate fails on the candidate"
  fi

  # Fold main's bookkeeping into the candidate, so the commit tested is the commit main becomes.
  if [ -n "${BUG_LIST:-}" ] && [ -n "${BUG_ENTRY:-}" ] && grep -qxF -- "$BUG_ENTRY" "$CAND/$BUG_LIST"; then
    level=$(printf '%s' "$BUG_ENTRY" | sed 's/[^#].*//')
    awk -v h="$BUG_ENTRY" -v lv="$level" '
      $0==h {skip=1; next}
      skip && lv!="" && index($0, lv" ")==1 {skip=0}
      !skip' "$CAND/$BUG_LIST" >"$CAND/$BUG_LIST.tmp" && mv "$CAND/$BUG_LIST.tmp" "$CAND/$BUG_LIST"
    commit_in "Remove fixed bug: ${BUG_ENTRY#\#* }" "$BUG_LIST" || fail 6 "bug-list commit failed"
  fi
  for pair in ${ALSO_CLOSE:-}; do
    aid=${pair%%:*}; afile=${pair#*:}
    if [ "$(fm state <"$CAND/$afile")" != closed ]; then
      (cd "$CAND" && "$CLOSE_CMD" "$aid") || fail 6 "close $aid refused"
      commit_in "Close $aid: $(title "$CAND/$afile")" "$afile" || fail 6 "close commit for $aid failed"
    fi
  done
  (cd "$CAND" && "$CLOSE_CMD" "$ID") || fail 6 "close refused"
  commit_in "Close $ID: $(title "$CAND/$ISSUE_FILE")" "$ISSUE_FILE" || fail 6 "close commit failed"
  CAND_SHA=$(git -C "$CAND" rev-parse HEAD)

  if ! (cd "$CAND" && bash -c "$FULL_TESTS"); then
    if suite_on_main_fails "$BASE"; then
      [ "${ALLOW_RED_MAIN:-0}" = 1 ] || fail 5 "suite fails on main too"
    else
      fail 4 "the candidate turns the suite red"
    fi
  fi
  drop_tree "$CAND"

  on_main || fail 7 "$REPO no longer has $MAIN_BRANCH checked out"
  if git merge --ff-only "$CAND_SHA" >/dev/null 2>&1; then
    for c in $CLAIM_IDS; do "$RELEASE_CMD" "$c" >/dev/null 2>&1 || true; done
    log "merged and closed; main at ${CAND_SHA:0:12}, the tested commit"
    exit 0
  fi
  if [ "$(git rev-parse "$MAIN_BRANCH")" = "$BASE" ]; then
    fail 7 "fast-forward refused, uncommitted edits in main: $(git status --porcelain | head -5 | tr '\n' ' ')"
  fi
  log "main moved during the test; rebuilding"
  restore_claims
done
fail 8 "main kept moving through $attempt rebuilds"
