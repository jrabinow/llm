# vendor-skills — contract

`bin/vendor-skills` vendors selected skills from a third-party clone into
`~/.local/share/llm/skills/`, and re-runs to pull upstream improvements into copies that have
been locally edited. Rationale in [`../decisions/vendor-skills.md`](../decisions/vendor-skills.md).

Manifest: `~/.local/share/llm/skills/.vendored.json`.

## Subcommands

| Command | Does |
|---|---|
| `status` | Fetch the clone, classify every allowlisted skill against `synced_sha` |
| `diff <skill>` | Upstream diff for one skill's directory, `synced_sha`..HEAD |
| `merge <skill>` | Three-way merge into `<file>.merged`, print the paths written |
| `take <skill>` | Replace the local skill with current upstream |
| `add <name> [path]` | Install a skill and add it to the allowlist; infer path by name when omitted |
| `record [--force]` | Advance `synced_sha` to the fetched HEAD |
| `bootstrap [--write]` | Recover each installed skill's fork point; `--write` records the manifest |

The clone defaults to `~/src/thirdparty/llm/skills`, overridden by `VENDOR_SKILLS_CLONE`.
Machine paths stay out of the manifest; `repo` identifies the upstream and the clone's origin
is asserted against it.

## Classification

`status` puts each allowlisted skill in exactly one class:

- **unchanged** — no upstream commits touched it
- **changed** — upstream diff exists, with added and removed files called out
- **moved** — recorded path is gone, and `git log --follow` locates the new one
- **gone** — recorded path is gone with no successor

`bootstrap` asks a different question — where each local copy came from — and answers it from
content hashes alone, holding no state, so it is accurate on every re-run. A **stale copy**
hashes equal to some upstream ancestor; a **local fork** matches no upstream version; a
**local-only** skill has no upstream counterpart and stays out of the allowlist.

`bootstrap --write` sets `synced_sha` to HEAD, so skills still behind HEAD read as `unchanged`
to `status` and re-running `bootstrap` is how they surface. It reports which ones on write.

## Behaviour

`take` and `merge` preserve the local `disable-model-invocation` frontmatter value. Skill
content is vendored; `agents/` is OpenAI packaging and stays upstream.

`record` refuses while any allowlisted skill is still `changed`, `moved`, or `gone` — one SHA is
only exact when every skill forks from the same commit. `--force` overrides, and says what it
skipped. `add` holds the same bar for the same reason, and advances `synced_sha` itself once the
new skill is in.

Local skills are never deleted. Upstream removing a skill is reported, and the local copy stands.

Every subcommand is safe to re-run. `status`, `diff` and `bootstrap` only read.

## Failure

A missing clone, an unreadable manifest, or a `synced_sha` absent from the clone's history is
fatal and says which. A `synced_sha` that no longer resolves means the clone was re-created or
upstream rewrote history; `bootstrap` recovers from it.

Logs go to stderr with enough detail to reconstruct which upstream commit range each decision
was made against.
