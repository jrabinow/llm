# vendor-skills — design decisions log

Captured during a /grill-with-docs session, 2026-08-09. Supersedes
`~/data/llm/handoffs/2026-08-09_vendor-mattpocock-skills-command.md`, which raised the
questions this log answers.

## Goal

Copy selected skills from the `mattpocock/skills` clone into this store, and re-run over time
to pull upstream improvements into copies that have been locally edited — with the two
diverging further on every cycle.

## Topology

Two copies of the skills tree, and the direction of the hop decides where the tool writes:

| Copy | Role |
|---|---|
| `$tparty/llm/skills` | upstream clone, a git repo |
| `~/.local/share/llm/skills` | live and versioned — `~/.local/share/llm` links to the llm repo's checkout, `~/.claude/skills` symlinks here, and edits happen here |

## Resolved

**Write target — home.** The tool writes merged skills to `~/.local/share/llm/skills/`, and the
manifest beside them at `skills/.vendored.json`. Home is the llm repo's working tree, so merged
content and the SHA that explains it reach version control in one commit, and a fresh machine
gets both together. A dotfile at that level is inert to the `*/SKILL.md` scan.

**One SHA for the whole set.** The manifest records the repo, the last synced commit, and a map
of skill name → upstream path:

```json
{ "repo": "github.com/mattpocock/skills",
  "synced_sha": "84fdeff",
  "skills": { "tdd": "skills/engineering/tdd" } }
```

One SHA is exact because **sync is atomic**: `record` advances it only once every allowlisted
skill has been dealt with, so every skill's fork point is the same commit. Per-skill SHAs buy
nothing until sync becomes partial. The path per skill is what makes an upstream category move
read as a move; the map is also the allowlist.

**The base comes from git.** `git show <synced_sha>:<path>` reconstructs what was forked from,
so the clone's own history is the base and nothing needs storing alongside each skill.

**Not `git subtree`,** which is otherwise the canonical tool for this. Subtree maps one upstream
subtree onto one prefix. This needs a scatter: `skills/engineering/tdd` → `skills/tdd`,
flattening upstream categories across an allowlisted subset of skills.

**Diff and judge, by default.** `git diff <synced_sha>..HEAD -- <path>` is "what upstream
changed"; the local file already holds "what I changed." Applying one to the other is judgment
work — these are prose instructions to an agent, and a textual merge that succeeds can still be
semantically wrong. Three-way merge stays available as a fallback for a diff too tangled to
apply by hand.

This also keeps conflict markers out of a `SKILL.md`, where they would sit as live instructions
to an agent until resolved.

**Script owns everything else.** Exactly one step in the cycle needs judgment; fetching,
classifying, diffing, merging, and advancing the SHA are deterministic. `bin/vendor-skills` owns
those, a user-invoked command drives it for the apply step. Contract in
[`../prd/vendor-skills.md`](../prd/vendor-skills.md).

**`status` reports only allowlisted skills.** Upstream carries roughly three times what is
installed. A report that re-lists everything declined trains you to skip the report. Discovery
happens by browsing upstream; `add` is how a skill enters the allowlist.

**Local frontmatter stands on `disable-model-invocation`.** `take` and `merge` keep the local
value. Invocation is a local decision about this store's context budget.

**A skill is a directory.** Most installed skills carry sibling reference files
(`tdd/mocking.md`, `teach/*-FORMAT.md`), so the verbs operate on trees and `status` reports
added and removed files as first-class. Upstream also ships `agents/openai.yaml` in every skill
— OpenAI packaging rather than skill content, and outside what gets vendored.

**Renames are a path change; deletions are a report.** Four renames landed upstream in the last
300 commits, including a rename-plus-restructure, so this is routine. A recorded path that no
longer exists is reported with the new path where `git log --follow` finds it, and fixing the
manifest entry resolves it. When upstream deletes a skill outright, the local copy stays — once
vendored, it is this store's.

**The initial manifest bootstraps itself.** For each installed skill, walking upstream history
for a commit whose version hashes equal to the local file recovers the fork point exactly. What
that walk finds decides the work:

- **Stale copy** — an exact upstream ancestor. `take` is safe, and no judgment is needed.
- **Local fork** — matches no upstream version. Wants a diff read.

Measured 2026-08-09 across the 8 skills then differing from upstream: 4 stale
(`prototype`, `tdd`, `to-spec`, `wayfinder`), 4 forked (`code-review`, `grill-with-docs`,
`handoff`, `research`). Re-run the walk rather than trusting those names.

The `grill-with-docs` fork illustrates why the walk matters: its local `CONTEXT-FORMAT.md` and
`ADR-FORMAT.md` came from upstream commit `221ffca` and were refactored out upstream in
`fb847c6`. What reads as a local invention is an old upstream state.
