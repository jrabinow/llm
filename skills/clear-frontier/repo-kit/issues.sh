# Shared by frontier, claim, release, close and new-issue: how issues, claims and issue numbers are
# read. Sourced, not run, from the repository root.
#
# Repo settings, set once when the kit is installed:
ISSUES_DIR=issues   # where the issue files live, relative to the repository root
ID_WIDTH=4          # digits in an issue id, zero-padded: 4 gives 0001
MAIN_BRANCH=main    # the branch issues are filed on; new-issue commits in the worktree that has it
#
# An issue is $ISSUES_DIR/<id>-<slug>.md, its id ID_WIDTH digits, with frontmatter id, title,
# labels, state (open or closed), blocked-by (a list of ids) and gate (a shell command run from the
# repo root that exits 0 when the issue's "Done when" holds). The frontmatter is the block between
# a first line "---" and the next line starting "---", one "field: value" per line: a list inline,
# any other value unquoted (with no " #" comment) or double-quoted (with nothing after it). A
# trailing carriage return is ignored. frontmatter_problem() names a file that breaks this; claim
# and close refuse it and frontier names it, just as frontier-tools reports it as an error. field()
# reads only that block, and nothing when it never closes, as merge-lane.sh's fm() does.
#
# A claim is the ref refs/claims/ID, pointing at a blob that names the claimant. Refs live in the
# git common dir, so every worktree sees the same claims. `git update-ref` with an empty old value
# creates the ref only if it does not exist, under the ref's lock file, so of two agents claiming
# at once exactly one succeeds.

ID_RE="^[0-9]{$ID_WIDTH}\$"
ID_EXAMPLE=$(printf "%0${ID_WIDTH}d" 1)

# issue_file ID: the issue's path; fails when there is no such issue.
issue_file() {
  local f
  for f in "$ISSUES_DIR/$1"-*.md; do [ -f "$f" ] && { printf '%s\n' "$f"; return; }; done
  return 1
}

# frontmatter_problem FILE: why FILE's frontmatter can't be read, or nothing when it can.
frontmatter_problem() {
  awk 'function bad(m) { print m; done = 1; exit }
    function closing(v,    i, ch) {   # where the double-quoted value opening v closes, or 0
      for (i = 2; i <= length(v); i++) { ch = substr(v, i, 1); if (ch == "\\") i++; else if (ch == "\"") return i }
      return 0
    }
    { sub(/\r$/, "") }
    NR == 1 { if (!/^---/) bad("has no frontmatter"); next }
    /^---/ { done = 1; exit }
    /^[ \t]*$/ || /^#/ { next }
    !/^[A-Za-z][A-Za-z0-9_-]*:/ { bad("line " NR " is not \"field: value\" on one line") }
    { v = $0; sub(/^[^:]*:[ \t]*/, "", v); sub(/[ \t]+$/, "", v); c = substr(v, 1, 1)
      if (c == "\047" || c == ">" || c == "|") bad("line " NR ": write the value unquoted or double-quoted, on one line")
      if (c == "\"" && closing(v) != length(v)) bad("line " NR ": nothing may follow the closing quote")
      if (c != "\"" && v ~ /[ \t]#/) bad("line " NR ": a comment follows the value; remove it") }
    END { if (!done) print "its frontmatter never closes" }' "$1"
}

# field FILE NAME: a frontmatter field's value, trailing whitespace removed. A double-quoted value
# (one that both starts and ends with ") loses its outer quotes and has the escapes \" and \\
# decoded, left to right; any other escape is kept as written. merge-lane.sh's gate decoder and
# frontier-tools' unquote do exactly this, so a gate runs the same under close and the merge queue.
# Any other value, single-quoted, unquoted or with only one end quoted, is returned unchanged.
field() {
  local v out=
  v=$(awk '{sub(/\r$/, "")} NR==1 && !/^---/ {exit} NR>1 && /^---/ {printf "%s", fm; exit} NR>1 {fm = fm $0 "\n"}' "$1" |
      sed -n "s/^$2:[[:space:]]*//p" | head -1)
  v=${v%"${v##*[![:space:]]}"}
  case $v in \"*\") ;; *) printf '%s\n' "$v"; return ;; esac
  v=${v#\"}; v=${v%\"}
  while [ -n "$v" ]; do
    case $v in
      '\'?*)
        case ${v:1:1} in
          '"' | '\') out+=${v:1:1} ;;
          *) out+=${v:0:2} ;;
        esac
        v=${v:2} ;;
      *) out+=${v:0:1}; v=${v:1} ;;
    esac
  done
  printf '%s\n' "$out"
}

# blockers FILE: the ids in its blocked-by list, space-separated.
blockers() { field "$1" blocked-by | tr -d '[]"'"'" | tr ',' ' '; }

# claimant ID: who holds the claim; fails when nobody does.
claimant() { git cat-file blob "refs/claims/$1" 2>/dev/null; }

# claimed_ids: every claimed id, one per line (seat claims such as coord included).
claimed_ids() { git for-each-ref --format='%(refname:lstrip=2)' refs/claims/; }

# release_claim ID [WHO]: drop the claim, but only the one read here: the ref is read once, the
# holder is read from the blob at that oid, and the delete is conditional on that same oid, so a
# claim that changed hands in between survives. With WHO, release it only if WHO holds it. Sets
# released_holder to the holder released. Fails, saying why on stderr, when the ID is not
# claimed, is held by someone other than WHO, or changed hands before the delete.
release_claim() {
  local oid holder
  oid=$(git rev-parse -q --verify "refs/claims/$1") || { echo "$1 is not claimed" >&2; return 1; }
  holder=$(git cat-file blob "$oid") || return 1
  if [ $# -ge 2 ] && [ "$holder" != "$2" ]; then
    echo "$1 is claimed by $holder, not $2" >&2
    return 1
  fi
  git update-ref -d "refs/claims/$1" "$oid" 2>/dev/null ||
    { echo "$1 changed hands while releasing it" >&2; return 1; }
  released_holder=$holder
}

# An issue number is reserved by the ref refs/issue-numbers/<id>, created the same way as a claim,
# so of two agents filing at once exactly one gets each number, even before either has committed
# its file. The ref points at a blob naming the slug and the call that filed it. Every issue file's
# number has a ref, so the highest ref is the floor for a new number even in a worktree whose
# checkout lacks issues committed elsewhere.

# issue_files: every issue file here whose name starts with a canonical id, one per line.
issue_files() {
  local f base
  for f in "$ISSUES_DIR"/[0-9]*-*.md; do
    [ -f "$f" ] || continue
    base=${f#"$ISSUES_DIR"/}
    [[ ${base%%-*} =~ $ID_RE ]] && printf '%s\n' "$f"
  done
  return 0
}

# reserve_issue_numbers: create the ref for every issue file here that lacks one.
reserve_issue_numbers() {
  local f base id slug
  while IFS= read -r f; do
    base=${f#"$ISSUES_DIR"/}; id=${base%%-*}; slug=${base#*-}; slug=${slug%.md}
    git rev-parse -q --verify "refs/issue-numbers/$id" >/dev/null && continue
    git update-ref -m "issue number $id for existing $base" "refs/issue-numbers/$id" \
      "$(printf '%s\n' "$slug" | git hash-object -w --stdin)" "" 2>/dev/null ||
      git rev-parse -q --verify "refs/issue-numbers/$id" >/dev/null ||
      echo "warning: could not reserve issue number $id for existing $base" >&2
  done < <(issue_files)
}

# highest_issue_number: the highest number taken by an issue file here or by a reservation from
# any worktree, without leading zeros; 0 when there is none.
highest_issue_number() {
  { echo 0
    issue_files | sed 's|.*/||; s/-.*//'
    git for-each-ref --format='%(refname:lstrip=2)' refs/issue-numbers/ | grep -E '^[0-9]+$' || :
  } | sort -n | tail -1 | sed 's/^0*\(.\)/\1/'
}
