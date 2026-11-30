Agent-agnostic tooling for AI coding agents: rules, skills, commands, agent definitions,
scripts and plugin marketplaces. Agents reach it at `~/.local/share/llm`, which links to this
checkout, so edits made there are edits to this working tree.

To install:
```
$ ./setup
```

To also configure installed AI coding agents (Claude Code, …), symlinking the shared
skills/rules/commands/agents into each agent and registering its MCP servers:
```
$ ./setup --agent-setup
```
Each agent's setup self-gates, so only installed agents are touched. The per-agent scripts
live in `agentsetup/*/setup`.

Most of `bin/` is installed from `~/src/playground/agent-framework` by its `./install`, which
`./setup` runs when that checkout is present. Design: `docs/design/llm-tooling.md`.
