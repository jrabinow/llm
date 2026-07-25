"""Behavioral tests for the `browser-agent` CLI.

Drives the script as a subprocess and asserts only on external behavior at the
CLI boundary: what it prints, what it persists, and the exact argv it *would*
exec (via the no-side-effect `--print-command` dry-run). Mirrors the voitta-yolt
plugin's subprocess-driven tests.

    python3 -m unittest discover -v -s tests

Seams exercised (see PRD Testing Decisions):
  S1 — management commands (--list / --set / --select) -> stdout + persisted file
  S2 — launch resolution -> --print-command argv (resolution order, auto-pick
       warning, firefox-last-resort, browser->flag mapping, profile path)
  S3 — browser detection injected via BROWSER_AGENT_BROWSERS_OVERRIDE so S1/S2
       are deterministic and OS-independent.
"""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "bin" / "browser-agent"

# A representative cross-section of installed browsers, keyed the way the tool
# expects, with fake absolute executable paths.
FULL_INVENTORY = {
    "brave": "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "chrome": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "chromium": "/usr/bin/chromium",
    "edge": "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "vivaldi": "/usr/bin/vivaldi",
    "firefox": "/Applications/Firefox.app/Contents/MacOS/firefox",
}


def run(args, env_overrides=None, home=None, cache=None, stdin=""):
    """Invoke browser-agent with an isolated HOME/cache and injected detection."""
    env = dict(os.environ)
    # Strip anything that would leak real machine state into the test.
    for k in ("AGENT_BROWSER", "BROWSER_AGENT_BROWSERS_OVERRIDE", "XDG_CACHE_HOME"):
        env.pop(k, None)
    if home is not None:
        env["HOME"] = str(home)
    if cache is not None:
        env["XDG_CACHE_HOME"] = str(cache)
    if env_overrides:
        for k, v in env_overrides.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


def inv(d):
    return json.dumps(d)


class TempHomeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.home = root / "home"
        self.cache = root / "cache"
        self.home.mkdir()
        self.cache.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def base_env(self, **overrides):
        env = {"BROWSER_AGENT_BROWSERS_OVERRIDE": inv(FULL_INVENTORY)}
        env.update(overrides)
        return env

    def print_command(self, env_overrides):
        res = run(
            ["--print-command"],
            env_overrides=env_overrides,
            home=self.home,
            cache=self.cache,
        )
        return res

    def saved_default_files(self):
        p = self.home / ".local/share/llm/local/browser-agent/default-browser"
        return [str(p)] if p.exists() else []


# --------------------------------------------------------------------------- #
# S2 — launch resolution & flag mapping (the core risk)
# --------------------------------------------------------------------------- #
class TestLaunchResolution(TempHomeTest):
    def assert_launches(self, res, expect_tokens, profile_key):
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout.strip())
        self.assertEqual(argv[0], "npx")
        self.assertEqual(argv[1], "@playwright/mcp@latest")
        self.assertNotIn("--headless", argv)
        for tok in expect_tokens:
            self.assertIn(tok, argv, f"missing {tok!r} in {argv}")
        # profile path: per-browser, under the cache dir
        self.assertIn("--user-data-dir", argv)
        profile = argv[argv.index("--user-data-dir") + 1]
        self.assertTrue(
            profile.startswith(str(self.cache)),
            f"profile {profile} not under cache {self.cache}",
        )
        self.assertIn(f"browser-agent/profiles/{profile_key}", profile)

    def test_env_override_known_key_chrome(self):
        res = self.print_command(self.base_env(AGENT_BROWSER="chrome"))
        self.assert_launches(res, ["--browser", "chrome"], "chrome")

    def test_env_override_edge_maps_to_msedge(self):
        res = self.print_command(self.base_env(AGENT_BROWSER="edge"))
        self.assert_launches(res, ["--browser", "msedge"], "edge")

    def test_env_override_brave_uses_chromium_with_executable_path(self):
        res = self.print_command(self.base_env(AGENT_BROWSER="brave"))
        self.assert_launches(
            res,
            ["--browser", "chromium", "--executable-path", FULL_INVENTORY["brave"]],
            "brave",
        )

    def test_env_override_absolute_path_treated_as_chromium(self):
        custom = "/opt/custom/MyChromium"
        res = self.print_command(self.base_env(AGENT_BROWSER=custom))
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout.strip())
        self.assertIn("--browser", argv)
        self.assertEqual(argv[argv.index("--browser") + 1], "chromium")
        self.assertIn("--executable-path", argv)
        self.assertEqual(argv[argv.index("--executable-path") + 1], custom)

    def test_env_override_path_with_channel_basename_keeps_executable_path(self):
        # A literal path whose basename collides with a channel key (chrome/edge/
        # firefox) must still launch via --executable-path, not be silently
        # dropped to the channel.
        chrome_path = "/opt/google/chrome/chrome"
        res = self.print_command(self.base_env(AGENT_BROWSER=chrome_path))
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout.strip())
        self.assertEqual(argv[argv.index("--browser") + 1], "chromium")
        self.assertIn("--executable-path", argv)
        self.assertEqual(argv[argv.index("--executable-path") + 1], chrome_path)

    def test_configured_channel_browser_not_detected_warns(self):
        # chrome explicitly requested but not installed -> surface it at resolve
        # time (not a silent deferral to a deep Playwright runtime error).
        res = self.print_command({
            "BROWSER_AGENT_BROWSERS_OVERRIDE": inv({"brave": FULL_INVENTORY["brave"]}),
            "AGENT_BROWSER": "chrome",
        })
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--browser", shlex.split(res.stdout.strip()))
        self.assertRegex(res.stderr.lower(), r"not detected|not installed")

    def test_env_override_silent_no_warning(self):
        res = self.print_command(self.base_env(AGENT_BROWSER="brave"))
        self.assertNotIn("warning", res.stderr.lower())

    def test_env_override_unknown_key_fails_loudly(self):
        res = self.print_command(self.base_env(AGENT_BROWSER="netscape"))
        self.assertNotEqual(res.returncode, 0)
        self.assertTrue(res.stderr.strip(), "expected a loud error on stderr")

    def test_saved_default_used_silently(self):
        # persist a default, then a bare launch should use it without warning
        set_res = run(
            ["--set", "chrome"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        self.assertEqual(set_res.returncode, 0, set_res.stderr)
        res = self.print_command(self.base_env())
        self.assert_launches(res, ["--browser", "chrome"], "chrome")
        self.assertNotIn("warning", res.stderr.lower())

    def test_env_override_beats_saved_default(self):
        run(
            ["--set", "chrome"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        res = self.print_command(self.base_env(AGENT_BROWSER="edge"))
        self.assert_launches(res, ["--browser", "msedge"], "edge")

    def test_autopick_brave_first_with_warning_and_not_persisted(self):
        res = self.print_command(self.base_env())
        self.assert_launches(
            res,
            ["--browser", "chromium", "--executable-path", FULL_INVENTORY["brave"]],
            "brave",
        )
        self.assertIn("warning", res.stderr.lower())
        # auto-pick must NOT persist a default (nudge recurs)
        self.assertEqual(self.saved_default_files(), [])

    def test_autopick_prefers_chrome_when_no_brave(self):
        inventory = {k: v for k, v in FULL_INVENTORY.items() if k != "brave"}
        res = self.print_command(
            {"BROWSER_AGENT_BROWSERS_OVERRIDE": inv(inventory)}
        )
        self.assert_launches(res, ["--browser", "chrome"], "chrome")

    def test_firefox_only_chosen_as_last_resort(self):
        res = self.print_command(
            {"BROWSER_AGENT_BROWSERS_OVERRIDE": inv({"firefox": FULL_INVENTORY["firefox"]})}
        )
        self.assert_launches(res, ["--browser", "firefox"], "firefox")
        self.assertIn("warning", res.stderr.lower())

    def test_no_browser_found_fails_loudly(self):
        res = self.print_command({"BROWSER_AGENT_BROWSERS_OVERRIDE": inv({})})
        self.assertNotEqual(res.returncode, 0)
        self.assertTrue(res.stderr.strip())

    def test_passthrough_args_forwarded(self):
        res = run(
            ["--print-command", "--", "--caps=vision"],
            env_overrides=self.base_env(AGENT_BROWSER="brave"),
            home=self.home,
            cache=self.cache,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout.strip())
        self.assertIn("--caps=vision", argv)


# --------------------------------------------------------------------------- #
# S1 — management commands
# --------------------------------------------------------------------------- #
class TestManagement(TempHomeTest):
    def test_list_shows_detected_browsers(self):
        res = run(
            ["--list"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        for key in ("brave", "chrome", "firefox"):
            self.assertIn(key, res.stdout)

    def test_list_flags_firefox_as_last_resort(self):
        res = run(
            ["--list"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        # firefox line should carry some "last resort" annotation
        fx_line = [l for l in res.stdout.splitlines() if "firefox" in l.lower()]
        self.assertTrue(fx_line)
        self.assertRegex(fx_line[0].lower(), r"last resort|fallback|degraded")

    def test_set_persists_default_to_machine_local_file(self):
        res = run(
            ["--set", "brave"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        files = self.saved_default_files()
        self.assertEqual(len(files), 1, f"expected one default file, got {files}")
        self.assertEqual(Path(files[0]).read_text().strip(), "brave")

    def test_set_rejects_unknown_browser(self):
        res = run(
            ["--set", "netscape"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.saved_default_files(), [])

    def test_set_rejects_a_flag_as_the_browser_name(self):
        res = run(
            ["--set", "--list"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.saved_default_files(), [])

    def test_select_interactive_persists_choice(self):
        # choose entry for chrome from the interactive menu via stdin
        res = run(
            ["--select"],
            env_overrides=self.base_env(),
            home=self.home,
            cache=self.cache,
            stdin="chrome\n",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        files = self.saved_default_files()
        self.assertEqual(len(files), 1, f"expected one default file, got {files}")
        self.assertEqual(Path(files[0]).read_text().strip(), "chrome")


if __name__ == "__main__":
    unittest.main()
