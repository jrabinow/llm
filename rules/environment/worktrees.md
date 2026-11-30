# Working in a worktree

## A worktree on an existing PR's branch

A session that works on an existing PR works in a worktree on the PR's head branch, with a local
branch of the same name. `git push` here pushes to the remote branch of the same name
(`push.default` is `current`), so a branch named anything else pushes beside the PR. Reuse a
worktree already on that branch, or add one, and enter it with `EnterWorktree` and its `path`.
`EnterWorktree` with `name` only creates a new branch from the default branch. When something
blocks this, report it to whoever set your task.

Before any reset, rebase or force-push of a reused branch, every commit it has that
`origin/<head branch>` lacks must be your own, or one a force-push replaced. Its uncommitted
changes must be yours too. When you can't tell, stop and ask whoever set your task, naming the
worktree. Two sessions pushing one branch overwrite each other.

## What the worktree guard lets through

In a worktree-isolated session, a guard refuses every Bash command it can't prove keeps git
inside the worktree. It lets through one plain command per call with literal paths, such as
`git -C <path> status` or `~/.local/share/llm/bin/can-sign <path>`.

It refuses `cd … &&` and other compound commands, a pipe into a program it doesn't know, `$(…)`,
a variable passed to a program, and a heredoc. A refusal is about the command's shape, not about
the word `git` in it.

So pass data through a file: write it with the Write tool into the scratchpad, then name that
file in a plain command. A sequence becomes one call per step.
