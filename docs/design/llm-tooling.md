# llm-tooling — agent-agnostic tooling, wired into each agent

> System design for the `~/.local/share/llm` tree. This is the **generic** layer:
> directory layout, the generic-core / per-agent-adapter split, the per-agent
> `setup` contract, and how the tree is installed. Feature-specific docs (e.g.
> `../prd/browser-agent.md`, `../decisions/browser-agent.md`) cover only what is
> unique to that feature and defer the generic mechanics here.

## Problem

`~/.local/share/llm` is a synced tree of AI-coding-agent tooling — skills, rules,
commands, and executable wrappers (e.g. MCP servers). I use more than one agent
(Claude Code today; opencode installed; others later) across more than one machine
(macOS + Linux). I want everything **as generic / agent-agnostic as possible**, the
agent-specific glue **quarantined and minimal**, and a new machine or agent brought up
with **one command per agent** — no per-machine hand-editing.

## Core principle: generic core vs per-agent adapters

Two layers, and the directory structure makes the boundary explicit:

- **Generic core** — agent-agnostic, lives once, shared by every agent:
  - `bin/` — executable tools/wrappers. They speak *standard* interfaces (an MCP
    server over stdio, a plain CLI), so any agent can drive them. Single source of
    truth, editable in place.
  - `skills/`, `commands/`, `rules/` — follow cross-agent standards. They reach each
    agent by **symlink**, never by being copied or bundled into an agent's packaging.
- **Per-agent adapters** — `agentsetup/<agent>/`, just a **`setup` script**. There are no
  per-agent artifacts beyond it: the script wires the generic core into that agent
  using the agent's own commands/config.

### Why the split falls exactly here — MCP is the only per-agent thing

The one thing that genuinely differs per agent is **how you register a local MCP
server**. Every agent has its own dialect — they mimic each other closely but none
match:

| | Register the wrapper as a local stdio MCP server |
|---|---|
| **Claude Code** | `claude mcp add browser --scope user -- <wrapper>` (CLI → `~/.claude.json`) |
| **opencode** | edit `~/.config/opencode/opencode.json` → `"mcp": { "browser": { "type": "local", "command": ["<wrapper>"], "enabled": true } }` |

Same concept ("run this local command as an MCP server"), two incompatible
expressions. So each agent's `setup` owns that registration — and nothing else needs
to be agent-specific:

- **Skills / commands / rules are agent-agnostic** (shared `SKILL.md` conventions, etc).
  They live once at the top level and are symlinked in — never bundled inside an
  agent's plugin. (A skill buried in a Claude Code plugin is invisible to opencode and
  duplicates what the symlink already provides.)
- **No plugin / marketplace.** Earlier this used a Claude Code plugin to declare the
  MCP server; that was just Claude Code's dialect for the registration above. Since
  `claude mcp add` does it in one line — version-controlled inside the `setup` script —
  the plugin/marketplace was pure ceremony and was removed.

> Rule of thumb: skill/command/rule → generic, top level + symlink. MCP server →
> per-agent, registered by that agent's `setup` via its native mechanism. The only
> agent-specific code is the registration glue; it never *contains* generic content.

## Directory layout

```
~/.local/share/llm/             a symlink to the llm repo's checkout
  setup                         links the checkout here; --agent-setup runs agentsetup/*/setup
  bin/                          generic executables, most installed by agent-framework's ./install
  skills/                       generic skills      (symlinked into each agent)
  commands/                     generic commands    (symlinked)
  rules/                        generic rules/memory (symlinked)
  tests/                        tests for the generic tools
  docs/{design,prd,decisions}/  this doc + feature docs
  agentsetup/
    claude-code/
      setup                     bash installer (self-gating, idempotent)
    opencode/                   (planned) setup that writes opencode.json mcp block
  local/ state/ cache/          machine-local, gitignored (per-machine and runtime state)
```

## The per-agent `setup` contract

Every `agentsetup/<agent>/setup` is:

- **Executable, bash.** (CLI/config orchestration is shell-shaped work.)
- **Self-gating.** Detects whether its agent is installed (`command -v <agent>`).
  Installed → run. Absent → print a skip notice and **exit 0**. A dispatcher can
  therefore invoke every agent's setup blindly; only installed agents act, and a skip
  is success, not failure.
- **Idempotent / safe to re-run.**
- Structured as two functions:
  1. **symlinks** — wire the generic dirs into the agent's config location.
  2. **MCP servers** — register the shared wrapper(s) via the agent's native mechanism.
- It **owns all** of that agent's integration

### Safe symlink semantics (the symlink function's contract)

For each `link_path → target`, exactly four cases:

| State of `link_path`        | Action                                         |
|-----------------------------|------------------------------------------------|
| absent                      | `mkdir -p` parent; create the symlink          |
| correct symlink already     | no-op, report "already linked" (idempotent)    |
| wrong symlink (points away) | re-point it (`rm` + relink) — it's a managed link |
| **real file/dir in the way**| **fail loudly, never clobber** — stop, report  |

The ~15-line safe helper is **duplicated** in each consumer (the repo's `setup` + each
agent setup) rather than sourced across repos — duplication is cheaper than coupling
the scripts' locations.

### Example: Claude Code: what its `setup` does

- **Symlinks** (targets are the generic dirs):
  - `~/.claude/agents` → `agents/`
  - `~/.claude/skills` → `skills/`
  - `~/.claude/rules` → `rules/`
  - `~/.claude/commands` → `commands/`
  - `~/.claude/plugins/marketplaces` → `plugins/` (version-controls cloned marketplaces)
- **MCP servers:**
  - `claude mcp add browser --scope user -- "$LLM_ROOT/bin/browser-agent"`
  - `claude plugin disable playwright@claude-plugins-official` (retire the conflicting
    official browser plugin so there are no duplicate browser tools)
- **Requires a Claude Code restart** afterward (MCP/plugin changes load at startup).
  Skills/commands/rules, being symlinks, take effect immediately — no restart.

## Installing the tree

- The tree is its own git repo. `./setup` links `~/.local/share/llm` to the checkout, so
  every edit made through that path (by hand, by an agent, by a tool such as
  `vendor-skills`) is an edit to the working tree, and `git status` shows it.
- `./setup` initialises the `plugins/` submodules and runs agent-framework's `./install`,
  which supplies most of `bin/`. The repo ignores what that install copies in, so
  agent-framework stays the one source for those scripts.
- `./setup --agent-setup` **globs** `agentsetup/*/setup` and invokes each. Glob, not a
  hardcoded list → drop in `agentsetup/<new>/setup` and it's picked up with zero edits.
  Each self-gates, so blind invocation is safe.

## State & portability

- `~/.claude/settings.json` and `~/.claude.json` are **machine-local, not
  source-controlled** → absolute paths in them are fine. The **portable mechanism is
  the setup script**, which resolves the tree root from its own location at runtime per
  machine. The synced artifact is this repo, linked into place at `~/.local/share/llm`.
- Machine-local, non-synced state lives under `local/`, `state/` and `cache/`, all gitignored.
- Observed Claude Code CLI behaviour the setup script relies on:
  - `claude mcp add <name> --scope user -- <cmd>` writes to `~/.claude.json` (user
    scope, all projects). Re-adding an existing name **errors (exit 1)**, so setup does
    `claude mcp remove … || true` then `add` — idempotent, and it refreshes the command
    if the wrapper path changed.
  - `claude plugin disable <p>` is idempotent (exit 0 even if already disabled).

## Adding a new agent

1. `mkdir agentsetup/<agent>/`; write a self-gating, idempotent `setup` (reuse the safe
   symlink helper).
2. In `setup`: symlink the generic dirs into the agent's config location, and register
   the shared `bin/` wrapper(s) as MCP server(s) via that agent's mechanism (a CLI like
   `claude mcp add`, or a config-file merge like opencode's `opencode.json`).
3. Nothing else to wire — `./setup --agent-setup` discovers it by glob.
