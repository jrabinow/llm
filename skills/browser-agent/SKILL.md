---
name: browser-agent
description: Use when driving a browser for the user - navigating to a URL, clicking, filling forms, taking screenshots, scraping, or verifying a web UI via browser/Playwright MCP tools. Covers login walls, handing control to the human, and changing which browser is used.
---

# browser-agent browser

When you drive a browser through the browser MCP tools, it's a **real, installed browser**
(Brave by default), **headed** and visible, in a **dedicated persistent profile** — a separate
process from the user's everyday browser. It is NOT a throwaway bundled Chromium.

(The exact tool names depend on the agent — e.g. under Claude Code they're
`mcp__browser__*`. The behaviour below is the same everywhere.)

## What this means for you

- **Persistent profile, shared across runs.** Logins survive between sessions. The profile
  starts logged-out, so the *first* time you hit a **login wall** on a site, do not flail or
  guess credentials — **ask the human to sign in once** in the visible window. It then persists
  for future runs.
- **The human can take the wheel anytime.** It's a normal interactive window; the human may grab
  mouse/keyboard to finish a step, clear a captcha, or correct course. You're the primary driver,
  but hand off cleanly when a step needs a human.
- **The browser was auto-picked if you saw a warning.** A `WARNING: no browser configured;
  auto-picked …` at launch means no per-machine default is set. Mention the human can set one with
  `browser-agent --select` to silence it.

## Changing or inspecting the browser

`browser-agent` is a command on the user's PATH (the same wrapper the MCP server runs):

- `browser-agent --list` — show detected browsers and the current default.
- `browser-agent --select` — interactively choose this machine's default browser.
- `browser-agent --set <name>` — set the default non-interactively (e.g. `brave`, `chrome`).

The choice is per-machine. Chromium browsers are preferred; Firefox is a last resort.
