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

## Step 2 — Count files and apply the large-PR guardrail

```bash
gh api repos/<owner>/<repo>/pulls/<number>/files --paginate --jq 'length'
```

- **≤ 50 files**: proceed to Step 3.
- **> 50 files AND a local checkout is found** (Step 3 probe succeeds): proceed without prompting.
- **> 50 files AND no local checkout found**:
  1. Fetch repo size: `gh api repos/<owner>/<repo> --jq '.size'` (result in KB)
  2. Present both numbers: "This PR has N files. The repo is X MB."
  3. Ask the user to choose:
     - Provide a local checkout path → use it for structural analysis
     - Proceed without a checkout → patch-text analysis (higher token cost)
     - Abort
  4. If the repo size fetch fails, still prompt but omit the size figure.

---

## Step 3 — Probe for a local checkout

Try these locations in order. For each candidate, verify it is a git repository whose
remote URL contains `<owner>/<repo>` before accepting it.

1. `$tcode/<repo-name>` (if `$tcode` is set)
2. `/tmp/<repo-name>`
3. Current working directory

If a valid checkout is found, record the path and proceed to Step 4.

If no checkout is found and the file count is ≤ 50, proceed to Step 5 (patch fallback).
If no checkout is found and the file count is > 50, the guardrail in Step 2 already
handled the prompt — proceed based on the user's response.

If the user supplies a path manually: verify it with `git -C <path> remote -v` and
confirm the remote matches the PR repo. If invalid, report the specific problem and ask again.

---

## Step 4 — Structural analysis (local checkout available)

### 4a — Probe for structural tools

```bash
which sg    # ast-grep
```

If ast-grep is absent, fall back to Step 5 (patch-text analysis).

### 4b — Synthesize a qualifying-node rule

Write a YAML rule for ast-grep that matches the **AST node type that every valid
change must fall within**. The question the rule answers is: "is this changed line
inside a node of the right kind?"

Example for "all changes are javax→jakarta import swaps":
- Match `import_declaration` nodes — every changed line must be part of an import

This is a *qualifying-node* rule, not a violation-detecting rule. The script will
check that each changed line falls within a matching node; lines that don't are the
disqualification reason. Files where the rule finds no matching nodes at all (e.g.,
a Dockerfile evaluated against a Java import rule) automatically disqualify all their
changed lines.

Write the rule to `/tmp/gh-mark-viewed-rule.yaml`.

### 4c — Validate with a dry run

```bash
gh-mark-viewed <PR-URL> \
  --rule /tmp/gh-mark-viewed-rule.yaml \
  --checkout <checkout-path> \
  --dry-run
```

Review the qualify/skip verdicts. If the rule misclassifies files, revise it and
repeat. Confirm before proceeding.

### 4d — Run the full analysis and mark

```bash
gh-mark-viewed <PR-URL> \
  --rule /tmp/gh-mark-viewed-rule.yaml \
  --checkout <checkout-path>
```

The script fetches the PR patch data, extracts changed line numbers, runs the
qualifying-node containment check per file (HEAD from checkout, BASE via
`git show`), marks qualifying files in batches, and writes the session log record.

**Reasons come from the patch and tool output only — never read file contents into context.**

---

## Step 5 — Patch-text fallback (no local checkout or no structural tool)

```bash
gh api repos/<owner>/<repo>/pulls/<number>/files --paginate
```

For each file, extract changed lines from the `patch` field:
- Removed lines: lines starting with `-` (skip `---` headers)
- Added lines: lines starting with `+` (skip `+++` headers)

Apply the criterion to every changed line. A file qualifies only if 100% satisfy it.
For disqualified files, record which specific lines failed as the reason.

---

## Step 6 — Report before acting

Before marking anything, show:
- The criterion (restated)
- Files that qualify (will be marked)
- Files that don't qualify, each with the specific reason

If `--dry-run` was passed, stop here. Do not mark or write to the log.

---

## Step 7 — Mark files and write the session log

In structural mode, marking and logging happen automatically as part of Step 4d.
The script fetches the PR node ID, runs the analysis, marks qualifying files in
batches of 50, and appends the session log record.

In patch-text fallback mode, write qualifying paths to a temp file and invoke:

```bash
gh-mark-viewed <PR-URL> \
  --paths-file /tmp/gh-mark-viewed-paths.txt \
  [--dry-run] [--batch-size 50]
```

---

## Step 8 — Undo

To unmark files from a prior operation:

```bash
# Find most recent mark record for this PR
jq -s 'map(select(.op == "mark" and .pr_url == "<url>")) | last' \
  ~/.cache/llm/gh-mark-viewed.jsonl

# Or find by id
jq -s 'map(select(.id == "<id>")) | first' \
  ~/.cache/llm/gh-mark-viewed.jsonl
```

Build an unmark record:

```json
{
  "id":         "<new id>",
  "ts":         "<now>",
  "op":         "unmark",
  "pr_node_id": "<same as original>",
  "reverses":   "<original record id>",
  "files": {
    "unmarked": ["<paths from original files.marked>"]
  }
}
```

Invoke the script with `--unmark`:

```bash
gh-mark-viewed <PR-URL> \
  --paths-file /tmp/gh-mark-viewed-paths.txt \
  --unmark
```

If `--undo` is given with no id, use the most recent mark record for the current PR URL.
If `--undo <id>` is given, use that specific record.
If no matching record is found, report it and exit without touching GitHub.

---

## Key facts

- GraphQL mutation: `markFileAsViewed` / `unmarkFileAsViewed` (no REST equivalent)
- `gh api graphql --input <file>` avoids shell-escaping issues for large batches
- GitHub resource limit: ~58 mutations per batch — use 50
- When the limit is hit mid-batch, `gh` appends non-JSON text after valid JSON output;
  the script recovers the longest valid JSON prefix
- Session log: `~/.cache/llm/gh-mark-viewed.jsonl` (XDG cache, append-only)
- Script interface: two modes — structural (`--rule` + `--checkout`) and executor (`--paths-file`)
- The script fetches the PR node ID and changed file list from the PR URL; these are not caller-supplied
