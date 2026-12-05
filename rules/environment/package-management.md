# Package management

**Installing software is the user's decision.** A command installs software when it downloads a package or tool onto the machine. Every install waits for the user's approval. In the user's words: "Do not install software without going through me." The user's own request to install it is that approval. Otherwise ask with the exact command and why the work needs it, and run it once they approve. A command that calls `sudo` needs their password, so that request asks them to run it. When an approved install is denied permission, handle it as [[user-queue]] handles a denied command.

Hand-roll a substitute for a missing tool only if the user declines its install.

**Where an approved install goes.** A project dependency, and any Python tool, goes in the project's own environment:
- Python: a virtualenv, since the user would "much prefer local virtualenvs". Every `pip install` runs in one.
- Node: `node_modules` via `package.json`
- Ruby: Gemfiles and bundler within the project directory

Any other tool comes from the **system package manager**, which on macOS is MacPorts (`sudo port install`). Never install system-wide packages through language-specific package managers (pip, npm, gem).

**No curl | bash installs.** Never download and execute installation scripts from the internet. A script piped into a shell runs unreviewed with the user's rights. No package manager records what it does, or can undo it.
