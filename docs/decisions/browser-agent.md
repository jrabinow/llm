# Browser-agent — design decisions log

Personal tooling (not MissionPeak domain code). Captured during a /grill-with-docs session.

> **Chronological trail — read to the end.** The "Resolved" entries below (esp. Q3/Q3b:
> Claude Code plugin + marketplace + `settings.json` activation, tools namespaced
> `mcp__plugin_setup_browser__*`, and Q2's `<hostname>` path) record what was decided *at the
> time*. They were **later superseded** — there is no plugin/marketplace; the `browser-agent`
> wrapper is registered directly via `claude mcp add` (tools `mcp__browser__*`). See the
> "DESIGN COMPLETE — build artifacts" section at the bottom and `../design/llm-tooling.md` for
> the current design.

## Goal (user, verbatim intent)
Give the agent the **most browser capabilities possible** — both **viewing** and **interacting
directly** — and make it **as platform-independent as possible** (macOS + Linux, multiple
DEs/WMs).

## Hard constraints (stated by user)
- Launched browser must be a **separate process** from the browser the user uses manually.
- **No attaching** to an already-running browser. Ever.
- Launched browser uses its **own user profile under `$XDG_CACHE_HOME`**.
- Browser must stay **fully human-usable** (mouse/keyboard); agent is primary driver, but the
  human can take the wheel at any time.
- **Cross-platform**: macOS + Linux.
- **Simplest, foolproof**; must NOT launch the bundled Playwright Chromium like the earlier attempt.
- Browser selection: enumerate installed browsers (+ addons); prefer ones with the Claude addon
  (intent — functional vs. ranking heuristic — still being resolved).

## Resolved
- **Q1 — driver stack = (A) Playwright MCP, launched headed Chromium.** LOCKED.
  - Rationale: user goal = most capability (view + interact) + maximally platform-independent.
    Playwright MCP is Microsoft's official, agent-native MCP (accessibility-tree snapshots,
    deterministic, Chromium/Firefox/WebKit, `--caps=vision` for canvas). Cross-platform.
  - Claude-in-Chrome extension rejected: Chrome/Edge-only desktop beta (not even Brave, no Linux),
    drives the user's *real* running browser (violates separate-process + dedicated-profile +
    no-attach constraints), and has auth-modal/`chrome-extension://` instability. Its only edge
    (real authenticated session) is the use case the user explicitly excluded.
  - Selenium rejected: WebDriver framework adapted to MCP, "not designed for LLM consumption,"
    weaker tooling/auto-wait, higher maintenance. Playwright is the agent-native pick.
  - **"Favor browsers with the Claude addon" — DROPPED.** It's a non-functional signal for the
    Playwright stack (Playwright doesn't use the addon), and per-profile extension detection
    cross-platform is the fragility the user wanted to avoid.
  - Headed Playwright Chromium is a normal interactive window → satisfies "agent primary, human
    can take the wheel anytime."
  - Later (not now): Playwright MCP is token-hungry; Playwright CLI / Chrome DevTools MCP are
    same-engine, lower-token swaps that won't disturb the browser-launch design.

## Resolved (cont.)
- **Q2 — browser selection policy.** LOCKED.
  1. `AGENT_BROWSER` env override wins (browser key or absolute path), per machine.
  2. Else read a **saved per-machine default**. No hardcoded priority order.
  3. If no saved default: auto-detect installed browsers, **list them**, user selects, save as
     this machine's default, notify where saved.
  4. Preference path: **`~/.local/share/llm/local/<hostname>/browser-agent/default-browser`** —
     `local/` = not-synced convention, `<hostname>` = machine-specific so a source-controlled
     `~/.local/share/llm/` never clobbers across machines. (Browser *profile* lives separately
     under `$XDG_CACHE_HOME` — see Q4.)
  5. Firefox = last resort: shown in the list, flagged; only auto-chosen if zero Chromium exists
     (loud log, never silent).
  6. This machine's pick: **Brave** (user is Firefox-centric personally but wants chrome-based here).
  - OPEN sub-point (Q2b): the agent runs the selector via Bash with **no interactive TTY**, so
    "list + user selects" can't be a blocking terminal prompt mid-agent-run. Resolving next.

- **Q2b — selection without an interactive TTY.** LOCKED. Resolution order every run:
  1. `AGENT_BROWSER` env → use silently.
  2. Saved per-machine default (`--set`/`--select`) → use silently.
  3. Neither → auto-pick highest-priority installed Chromium (**Brave-first** order), print a
     loud warning naming the choice + how to change it. **Not persisted** → nudge recurs until
     the user explicitly sets one. Never hangs, never silent.
  - Subcommands: `--list` (detected browsers), `--set <browser>` (persist explicit default),
    `--select` (interactive list+prompt+persist for terminal use).
  - Auto order: Brave → Chrome → Chromium → Edge → Vivaldi/Opera → (Firefox only if no Chromium).

- **Q3 — how the resolved browser reaches the MCP.** LOCKED.
  - Findings (Claude Code, via claude-code-guide + docs): you **cannot** override a plugin
    server's command/args/env from a stable location; hooks can't change which browser launches;
    same-name "shadowing" doesn't reliably suppress plugin tools (plugin tools are namespaced
    `mcp__plugin_<plugin>_<server>__*`, so you'd get duplicates).
  - Decision: **package our own local Claude Code plugin under `~/.local/share/llm/`** that
    declares an MCP server whose `command` is our **wrapper script**. The wrapper resolves the
    browser (env → saved default → auto-pick+warn) and `exec`s
    `npx @playwright/mcp@latest --browser chromium --executable-path <resolved> --user-data-dir <$XDG_CACHE_HOME/…>`.
  - **Retire the official `playwright` plugin** (it's just a thin wrapper around the same npx
    package; provides nothing but that server — confirm MCP-only before disabling). No
    duplication, no cache edits, survives updates.
  - Lives in source control with the rest of `~/.local/share/llm/`; per-machine browser default
    stays local (Q2 path), so one synced plugin adapts to each machine's installed browsers.

- **Q3b — local plugin + marketplace authoring.** LOCKED (per Claude Code docs via guide agent).
  - Layout under `~/.local/share/llm/` (source-controlled):
    ```
    <marketplace-dir>/
      .claude-plugin/marketplace.json        # {name, owner, plugins:[{name, source:"./plugins/<p>", description}]}
      plugins/<plugin>/
        .claude-plugin/plugin.json           # {name, description, version}
        .mcp.json                            # {mcpServers:{<server>:{type:"stdio", command:"${HOME}/.local/share/llm/bin/browser-agent", ...}}}
    ```
  - **REVISED (Q5): plugin is THIN — no bundled script.** The real script lives at
    `~/.local/share/llm/bin/browser-agent` (single source of truth, source-controlled, on PATH,
    editable in place). The plugin's `.mcp.json` `command` points directly at
    `${HOME}/.local/share/llm/bin/browser-agent` (`.mcp.json` supports `${VAR}` expansion).
  - Why NOT `${CLAUDE_PLUGIN_ROOT}`: it resolves to the machine-local *cache copy*
    (`~/.claude/plugins/cache/...`) made at install time — editing the source wouldn't take
    effect until reinstall. Pointing at the external script avoids that indirection.
  - Tool namespace: `mcp__plugin_<plugin>_<server>__<tool>`.
  - **Cross-machine reproducibility = version-controlled `.claude/settings.json`:**
    ```json
    { "extraKnownMarketplaces": { "<mp>": { "source": { "source": "directory", "path": "<abs path>" } } },
      "enabledPlugins": { "<plugin>@<mp>": true, "playwright@claude-plugins-official": false } }
    ```
    This both enables our plugin AND retires the official playwright plugin, declaratively.
  - Machine-local generated (gitignore, do NOT sync): `~/.claude/plugins/{known_marketplaces.json,
    marketplaces/,cache/,installed_plugins.json}`.
  - Official `playwright` plugin = MCP-server-only (no skills/commands/hooks) → safe to disable.
    TODO at build: confirm via `claude plugin details playwright@claude-plugins-official`.
  - NOTE: the `path` in `extraKnownMarketplaces` is absolute → if `$HOME` differs across machines,
    use a path that resolves consistently (open item for build: confirm `~`/env expansion in that field).

- **Q4 — profile handling.** LOCKED.
  - **Persistent, per-browser** profiles at `${XDG_CACHE_HOME:-$HOME/.cache}/browser-agent/profiles/<browser-key>/`.
  - Persistent (NOT `--isolated`) → logins survive; first run logged-out → one-time sign-in per site.
  - User accepts the `$XDG_CACHE_HOME` disposability tradeoff (cache wipe ⇒ re-login).

- **Q5 — wrapper script (`~/.local/share/llm/bin/browser-agent`).** LOCKED.
  - One script, two roles: (a) no management subcommand → resolve browser → headed
    `exec npx @playwright/mcp@latest <mapped flags> --user-data-dir <profile> "$@"`;
    (b) `--list` / `--set <browser>` / `--select` → manage the per-machine default, exit.
  - Browser→flags: chrome→`--browser chrome`; msedge→`--browser msedge`; brave/vivaldi/opera/
    other-chromium→`--browser chromium --executable-path <path>`; firefox→`--browser firefox`.
  - **Headed always** (no `--headless`) → human can take the wheel.
  - Management CLI = the same script on PATH (`browser-agent --list`). No separate launcher.
    MCP invokes it by full expanded path (PATH-independent); bare invocation needs
    `~/.local/share/llm/bin` on PATH — VERIFY (was absent in a non-interactive shell test).
  - CLEANUP: delete obsolete `~/.local/share/llm/bin/brave-cdp` (CDP approach dropped).

- **Q6 — skill.** LOCKED: yes, a **minimal skill bundled in the plugin** (~30 lines), triggers on
  browser/web-automation work; conveys: persistent dedicated profile → ask user to log in once on
  a login wall; human can take the wheel; `browser-agent --select`/`--list` to change/inspect;
  meaning of the auto-pick warning.
- **Naming.** LOCKED: command/script = **`browser-agent`**; plugin = **`setup`** (general bucket
  for future MCP-server setups too); marketplace = **`llm-local`**; MCP server key = `browser`
  → tools namespaced `mcp__plugin_setup_browser__*`.

## DESIGN COMPLETE — build artifacts

> **Generic structure moved out.** The plugin/marketplace layout, the per-agent `setup`
> script, skills-by-symlink, settings.json/state handling, and how the tree is installed are now
> documented in `../design/llm-tooling.md` (refined during a later `/grill-with-docs`
> session). The earlier build plan here named a flat `llm-local/…` tree, a skill bundled
> *inside* the plugin, and settings.json-driven activation — all superseded. The per-machine
> default path (Q2) also later dropped its `<hostname>` segment: the `local/` subtree is
> machine-local (gitignored, not synced), so one machine has one host and needs no host key.
> Below is only what is browser-specific; see `llm-tooling.md` for the mechanics.

Browser-specific artifacts (under `~/.local/share/llm/`):
1. `bin/browser-agent` — resolver + launcher + management CLI (`--list`/`--set`/`--select`).
   Agent-agnostic (speaks MCP over stdio); the shared core.
2. `skills/browser-agent/SKILL.md` — the workflow skill, **agent-agnostic and top-level**
   (reaches each agent by symlink; genericized off any one agent's tool namespace). NOT
   bundled in the plugin.
3. No plugin/marketplace. The `browser` MCP server is registered by
   `agents/claude-code/setup` via `claude mcp add browser --scope user --
   "$LLM_ROOT/bin/browser-agent"` (each agent registers MCP its own way — see
   `llm-tooling.md`). Tools surface as `mcp__browser__*`.
4. Cleanup: deleted obsolete `bin/brave-cdp`; reverted the `--cdp-endpoint` edit in the
   playwright plugin cache.

Activation (Claude Code): `agents/claude-code/setup` runs `claude mcp add browser …` and
`claude plugin disable playwright@claude-plugins-official`; needs a restart. See
`llm-tooling.md`.

Browser-specific things verified against reality: cross-platform detection (mac
`/Applications`; linux PATH/`.desktop`), `@playwright/mcp@latest` flag names
(`--browser`/`--executable-path`/`--user-data-dir`, headed by default), and the
resolve→map→argv pipeline via `--print-command` (21 unit tests).
