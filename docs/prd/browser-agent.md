# PRD: `browser-agent` — agent-driven browser via a local MCP server

> Personal cross-machine dev tooling. Not a Talus/MissionPeak product feature — deliberately
> not filed in the company tracker. Architectural rationale and the full decision trail live in
> the design log (captured during a `/grill-with-docs` session): `../decisions/browser-agent.md`.
>
> **Generic mechanics live elsewhere.** The plugin/marketplace, the per-agent `setup` contract,
> the generic-core/per-agent-adapter split, skills-by-symlink, and the dotfiles hookup are
> *system-level* concerns shared by all agents — see `../design/llm-tooling.md`. This doc covers
> only what is specific to the browser feature (driver stack, browser resolution, flag mapping,
> profiles, detection). Where the two overlap, `llm-tooling.md` is authoritative for the mechanics.

## Problem Statement

When I ask Claude Code to drive a browser (navigate, click, screenshot, verify a web UI), the
Playwright MCP spins up its own bundled Chromium. I don't want that: it's not a browser I chose,
it carries none of my context, and I can't comfortably watch or take over the session. I want the
agent to drive **a real browser of my choosing**, on **any machine I work on** (macOS or Linux,
whatever's installed there), in a window I can **grab the wheel of at any moment** — without the
agent ever touching the browser I'm personally using, and without per-machine fiddling each time.

## Solution

A small script, `browser-agent`, is registered as a local MCP server (on Claude Code via
`claude mcp add`), replacing the official Playwright server. It launches an **installed** browser
of my choosing (Brave by default), Playwright-driven and **headed**, in **its own dedicated
profile** that persists logins across runs. It runs as a separate process from my everyday browser,
so the agent never disturbs my real session, and because it's a normal visible window I can interact
with it by mouse and keyboard whenever I want — the agent is the primary driver, but the wheel hands
back to me freely. Browser choice is resolved per-machine (explicit override → my saved default →
auto-pick the best installed Chromium with a loud warning), so the same source-controlled tooling
adapts to whatever each machine has installed. Deploying to a new machine: sync the tooling
directory and run the per-agent setup script (see `../design/llm-tooling.md`).

## User Stories

1. As a developer, I want Claude to drive a real installed browser instead of Playwright's bundled
   Chromium, so that I'm using a browser I actually chose.
2. As a developer, I want the agent's browser to run as a separate process from the browser I use
   manually, so that automation never disturbs my personal tabs or session.
3. As a developer, I want the agent's browser to be headed and interactive, so that I can watch
   what it does in real time.
4. As a developer, I want to take over the agent's browser with mouse and keyboard at any moment,
   so that I can intervene, finish a step manually, or handle something the agent can't.
5. As a developer, I want the agent to be the primary driver by default, so that automation
   proceeds without me babysitting it.
6. As a developer, I want the agent's browser to use a dedicated persistent profile, so that I log
   into a site once and stay logged in across runs.
7. As a developer on a fresh profile, I want a clear one-time login flow, so that I know to
   authenticate once and then it persists.
8. As a developer with multiple browsers installed, I want to set which browser the agent uses,
   so that it matches my preference on this machine.
9. As a developer, I want an environment variable (`AGENT_BROWSER`) to force a specific browser or
   executable path, so that I can override the choice ad hoc or per machine without editing config.
10. As a developer, I want my chosen default browser saved per-machine, so that the choice sticks
    across sessions on that machine.
11. As a developer who syncs config across machines, I want the per-machine browser default to NOT
    sync, so that a machine without Brave isn't forced to use Brave.
12. As a developer, I want the tool to auto-pick the best available Chromium when I haven't chosen
    one, so that it works immediately on a new machine.
13. As a developer, I want a loud warning whenever the browser was auto-picked, so that I'm nudged
    to set an explicit default and never silently surprised by the choice.
14. As a developer, I want to list the browsers the tool detected, so that I can see my options
    before choosing.
15. As a developer, I want to set my default browser non-interactively (`--set`), so that scripts
    and the agent can persist a choice.
16. As a developer, I want to choose my default browser interactively (`--select`), so that I can
    pick from a list in my terminal.
17. As a developer, I want to revisit and change the browser choice later easily, so that I'm not
    locked into the first pick.
18. As a developer, I want Chromium browsers preferred over Firefox, so that the agent gets the
    most capable, most reliable automation surface (full DevTools Protocol).
19. As a developer with only Firefox installed, I want Firefox used as a last resort with a loud
    warning, so that the tool still works but I know it's degraded.
20. As a privacy-minded developer who runs Firefox personally, I want the *agent's* browser to
    still default to a Chromium (Brave), so that capability isn't sacrificed for the agent's work.
21. As a developer switching browsers, I want each browser to have its own profile directory, so
    that switching never corrupts a profile.
22. As a developer, I want the agent's browser profile stored under `$XDG_CACHE_HOME`, so that it
    lives where I expect disposable per-machine state.
23. As a developer on macOS, I want browser detection to work via the OS's mechanisms, so that the
    tool finds my installed browsers.
24. As a developer on Linux across different desktop environments, I want detection to work via
    standard mechanisms, so that the tool is portable across my machines.
25. As a developer, I want the launch logic to fail loudly and clearly when something's wrong
    (e.g. no browser found), so that I'm never left guessing.
26. As a developer, I want the agent's browser tools to come from my own tooling, so that I'm not
    dependent on the official Playwright plugin's defaults.
27. As a developer, I want the official Playwright plugin retired automatically, so that I don't
    get duplicate browser tools or conflicting behavior.
28. As a developer deploying to a new machine, I want registering my browser server and retiring
    the official one to be a single reproducible command, so that setup is repeatable.
29. As a developer, I want the MCP registration to reference my script by a path that resolves the
    same across machines, so that it works regardless of differing usernames/home directories.
30. As a developer, I want the real script to live in my standard `bin` directory (single source
    of truth, editable in place), so that I'm not editing a generated cache copy.
31. As a developer, I want to manage the browser choice with the same command on my PATH
    (`browser-agent --list`/`--set`/`--select`), so that the interface is obvious and memorable.
32. As the agent, I want guidance that the browser is a persistent dedicated profile, so that on a
    login wall I ask the human to sign in once instead of flailing.
33. As the agent, I want to know the human can take over, so that I can hand off cleanly when
    appropriate.
34. As the agent, I want to know how the browser choice is managed, so that I can point the human
    at `--select` when they want to change it.
35. As a developer, I want a general per-agent "setup" step, so that I can add further MCP servers
    later without new per-agent scaffolding.
36. As a developer, I want the launch path to be testable without actually launching a browser, so
    that I can verify the logic deterministically in CI-style runs.
37. As a developer, I want to keep my browsing data out of the agent's reach, so that the agent's
    dedicated profile never has access to my real cookies/sessions.

## Implementation Decisions

**Driver stack.** Playwright (via the Playwright MCP, `npx @playwright/mcp@latest`) is the driver.
Rejected: the Claude-in-Chrome extension (Chrome/Edge-only desktop, drives the user's *real*
browser, not cross-platform — conflicts with the separate-process/dedicated-profile/no-attach
requirements) and Selenium (not agent-native; weaker tooling). No CDP endpoint and **no attaching
to a running browser** — the browser is always launched fresh by Playwright as its own process.

**Modules.**
- `browser-agent` — a python3 CLI (matches the repo's existing python scripts and test
  convention). Two roles in one executable:
  - *Launch mode* (invoked by the MCP server): resolve the browser, then `exec` the Playwright
    MCP with the mapped flags, headed, pointed at the dedicated profile.
  - *Management mode* (invoked by the human): `--list`, `--set <browser>`, `--select`.
- Per-agent MCP registration — each agent's `agents/<agent>/setup` registers `browser-agent`
  as a local stdio MCP server via that agent's native mechanism (Claude Code: `claude mcp add`).
  No plugin/marketplace. See `../design/llm-tooling.md`.
- A minimal skill at the top-level `skills/browser-agent/` — behavioral guidance, agent-agnostic,
  reaching each agent by symlink (not bundled in any plugin).

**Browser resolution order** (every launch):
1. `AGENT_BROWSER` environment variable (browser key or absolute executable path) → used silently.
2. Saved per-machine default → used silently.
3. Neither → auto-pick the highest-priority installed Chromium in **Brave-first** order
   (Brave → Chrome → Chromium → Edge → Vivaldi/Opera), print a **loud warning**, and **do not
   persist** the pick (so the nudge recurs until an explicit default is set). Firefox is used only
   if no Chromium exists at all, also with a warning.

**Browser → Playwright flag mapping.**
- Chrome → `--browser chrome`; Edge → `--browser msedge` (first-class channels).
- Brave / Vivaldi / Opera / other Chromium → `--browser chromium --executable-path <path>`.
- Firefox (last resort) → `--browser firefox`.
- Always headed (never `--headless`).
- The decision is keyed on whether resolution produced an executable **path**, not on the
  browser name: an explicit `AGENT_BROWSER` path (even one named `chrome`/`firefox`) launches via
  `--executable-path`, so it runs that exact binary rather than collapsing to the channel.

**State locations.**
- Browser *profile* (persistent, per-browser): under `$XDG_CACHE_HOME` (falling back to
  `~/.cache`), in a per-browser subdirectory, so switching browsers can't corrupt a profile. The
  `$XDG_CACHE_HOME` choice is accepted with its disposability tradeoff (a cache wipe means
  re-login).
- Per-machine browser *default preference*: under the tooling directory in the machine-local,
  non-synced `local/` subtree (gitignored), so a source-controlled config never clobbers the
  choice across machines. No per-host segment — one machine has one host.

**Registration & retiring the official plugin.** `agents/claude-code/setup` runs
`claude mcp add browser --scope user -- "$LLM_ROOT/bin/browser-agent"` (writes machine-local
`~/.claude.json`; idempotent) and `claude plugin disable playwright@claude-plugins-official` to
avoid duplicate browser tools. The setup script resolves its tree root at runtime, so the synced
tree is `$HOME`-portable with no hardcoded paths. Full mechanics: `../design/llm-tooling.md`.

**Tool namespace.** Tools surface as `mcp__browser__*`.

## Testing Decisions

**What makes a good test here:** exercise only **external behavior at the CLI boundary** — what
`browser-agent` prints, what it persists, and the exact command line it *would* launch — never
internal functions or implementation details. This mirrors the existing `voitta-yolt` plugin
tests, which drive the public entry point (calling the public API directly, or invoking the script
as a subprocess and asserting on stdout/JSON) using **stdlib `unittest`**
(`python3 -m unittest discover -v tests`). That is the prior art to follow, including its directory
shape (`tests/` with `test_*.py`).

**Seams (highest point first):**
- **S1 — management commands.** Run `--list`, `--set <browser>`, `--select` as a subprocess
  against a temp HOME/state dir; assert stdout and the contents of the persisted per-machine
  default file.
- **S2 — launch resolution (core risk), via a no-side-effect dry-run.** A `--print-command` mode
  (equivalently a `BROWSER_AGENT_DRY_RUN` env) prints the exact `npx @playwright/mcp@latest …`
  argv the tool would `exec`, then exits without launching. Tests feed combinations of (env
  override, saved default, injected browser inventory) and assert: resolution order, the
  Brave-first auto-pick **and its warning**, Firefox-last-resort, the browser→flag mapping, and the
  per-browser profile path. This makes the whole resolve→map→argv pipeline verifiable with zero
  browser/npx side effects.
- **S3 — browser detection (the only OS-specific layer).** Detection is seamed behind an injection
  point (e.g. `BROWSER_AGENT_BROWSERS_OVERRIDE`) so S1/S2 are deterministic and cross-platform. The
  raw OS probe (`osascript` on macOS; `xdg-settings`/`.desktop`/PATH on Linux) is a thin layer,
  verified manually per-OS rather than unit-tested against the live machine.

**Modules tested:** `browser-agent` (S1, S2, with detection injected per S3). MCP registration and
the `agents/claude-code/setup` symlinks are verified by running the setup script and checking
`claude mcp get browser` (server connects) — not unit tests.

## Out of Scope

- The Claude-in-Chrome extension stack, Selenium, and any "attach to my already-running browser"
  or CDP-endpoint approach — all explicitly rejected.
- Firefox (or WebKit) as a primary/preferred engine — Firefox is last-resort only.
- Syncing the per-machine browser default across machines — deliberately machine-local.
- Adding `~/.local/share/llm/bin` to `$PATH` — the user owns that.
- The unrelated Better Stack on-call attribution investigation from earlier in the session.
- Loading the Claude (or any) browser extension into the dedicated profile.
- Token-efficiency optimization of the browser MCP (see Further Notes).
- Headless/CI usage — the tool is for interactive, headed, human-in-the-loop work.

## Further Notes

- **Token cost.** The Playwright MCP can be token-hungry (large accessibility snapshots). A
  same-engine, lower-token swap (Playwright CLI, or Chrome DevTools MCP) is a possible future
  change; the chosen architecture (a thin per-agent MCP registration over the wrapper) means
  swapping the underlying driver later won't disturb the browser-selection/profile design.
- **`$XDG_CACHE_HOME` disposability.** A cache cleaner can legitimately wipe the profile, costing
  logins; `$XDG_STATE_HOME` would be the semantically-correct alternative if that becomes annoying.
- **Cleanup on build.** Delete the now-obsolete `bin/brave-cdp` and revert the earlier
  `--cdp-endpoint` edit to the official playwright plugin's cached config (moot once disabled).
- **Activation.** MCP/plugin changes load at Claude Code startup, so a restart is required to
  switch from the official Playwright server to `mcp__browser__*`.
- **Confirm at build:** `claude plugin details playwright@claude-plugins-official` to verify it
  ships only the MCP server (no skills/commands/hooks) before disabling.
