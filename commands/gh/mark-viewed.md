---
name: "GH: Mark PR Files as Viewed"
description: "Mark GitHub PR files as viewed after rigorously verifying every changed file satisfies a stated criterion"
category: GitHub
tags: [github, pr, review]
---

Mark trivial files in a GitHub PR as "viewed" so they collapse in the review UI.
A file may only be marked when its changes are **100% mechanically verifiable** against
an explicit criterion — every changed line must satisfy it; one deviation disqualifies
the whole file.

**Input**: `$ARGUMENTS` — PR URL, optional criterion, optional flags.

```
/gh:mark-viewed https://github.com/org/repo/pull/123
/gh:mark-viewed https://github.com/org/repo/pull/123 "pure javax→jakarta import swaps"
/gh:mark-viewed https://github.com/org/repo/pull/123 --dry-run
/gh:mark-viewed https://github.com/org/repo/pull/123 --undo
/gh:mark-viewed https://github.com/org/repo/pull/123 --undo a3f9c2
```

With `--undo`, go straight to Step 5.

---

## Step 1 — Understand the criterion

If the user supplied a criterion, restate it as a falsifiable per-line rule before proceeding.

If no criterion was given:
1. Fetch the PR title and body: `gh pr view <PR-URL> --json title,body`
2. Infer what the PR claims to be doing
3. Propose a criterion and confirm with the user before proceeding

A valid criterion is **explicit** (evaluable per changed line), **exhaustive** (applied to
every line), **binary** (100% pass or the file is disqualified), and **falsifiable** (clear
what would disqualify a file). Reject vague criteria like "cleanup" or "minor refactors".

---

## Step 2 — Check each file's patch

```bash
gh api repos/<owner>/<repo>/pulls/<number>/files --paginate
```

For each file, extract changed lines from the `patch` field:
- Removed lines: lines starting with `-`
- Added lines: lines starting with `+`

Apply the criterion to every changed line. A file qualifies only if 100% satisfy it.
A file GitHub returns without a `patch` field does not qualify. Its changed lines can't be
checked: a binary edit, an oversized diff and a pure rename all look alike in the response.
Record each disqualified file's reason: the lines that failed, or the missing `patch`.

---

## Step 3 — Report before acting

Before marking anything, show:
- The criterion (restated)
- Files that qualify (will be marked)
- Files that don't qualify, each with the specific reason

If `--dry-run` was passed, stop here.

---

## Step 4 — Mark files

Write qualifying paths to a temp file and invoke:

```bash
gh-mark-viewed <PR-URL> \
  --paths-file /tmp/gh-mark-viewed-paths.txt
```

---

## Step 5 — Undo

To unmark files from a prior operation:

```bash
# Find most recent mark record for this PR
jq -s 'map(select(.op == "mark" and .pr_url == "<PR-URL>")) | last' \
  ~/.cache/llm/gh-mark-viewed.jsonl

# Or find by id
jq -s 'map(select(.id == "<id>")) | first' \
  ~/.cache/llm/gh-mark-viewed.jsonl
```

Write the record's `files.marked` paths, one per line, to `/tmp/gh-mark-viewed-paths.txt`, replacing
what it holds, and invoke the script with `--unmark`, adding `--dry-run` if it was passed:

```bash
gh-mark-viewed <PR-URL> \
  --paths-file /tmp/gh-mark-viewed-paths.txt \
  --unmark
```

If `--undo` is given with no id, use the most recent mark record for the current PR URL.
If `--undo <id>` is given, use that specific record.
If no matching record is found, report it and exit without touching GitHub.
