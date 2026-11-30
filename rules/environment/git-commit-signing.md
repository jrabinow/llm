# Git commit signing

Commits are GPG-signed (`commit.gpgsign true`). The agent caches the passphrase
and that cache expires, so signing works for a stretch and then stops with no
warning.

Check before anything that writes a commit — `commit`, `--amend`, `rebase`,
`pull --rebase`, `cherry-pick`, `merge`, `revert`:

```bash
~/.local/share/llm/bin/can-sign <repo>
```

Pass the path of the repo the commit lands in; `cd <repo> && can-sign` is a
compound command, which a worktree-isolated session's guard refuses. It signs a
test message with the key git will sign with there, in about 0.2s.

- Exit 0: git can sign, or the repo doesn't sign commits. The output names the
  repo it checked. The commit waits for this exit 0 from this repo: a check
  that was refused, failed to start or was skipped is not a pass.
- Exit 1: the key is locked. Stop and ask the user to unlock it themselves,
  with the `!` command the script prints, then re-run the check.
- Any other exit: stop and show the user what it printed. It couldn't check, or
  the key can't sign at all, and unlocking won't help.

Do not route around a failed check by passing `--no-gpg-sign`: that lands an
unsigned commit among signed ones, and the gap survives into the pushed history.

## Check first because the failure is not atomic

A refused signature fails the commit, not the sequence around it. A multi-step
history rewrite — `reset`, `--amend`, `cherry-pick` — performs the destructive
half, fails at the commit, and leaves the branch parked on an earlier commit
with the working tree rewound to match. It reads exactly like lost work.

So save the tip before any rewrite, whatever the key's state:

```bash
git branch -f <name>-backup HEAD
```

Recover with `git reset --hard <name>-backup`, which restores the commit and the
tree without creating a commit object, so it works while the key is still
locked. Delete the backup once the new history is in place: for a pushed branch, once the
push of it has succeeded.

`gpg-connect-agent 'keyinfo --list' /bye` reports the cache per key; field 7 is
`1` when a passphrase is held.
