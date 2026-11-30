# Jujutsu (jj) tutorial

Source: https://www.jj-vcs.dev/latest/tutorial/
Fetched: 2026-10-20
Cited by the Technical Standards page under: Source Control History ("Recommended: check out")
Form: summary of the tutorial

---

Jujutsu is a Git-compatible version control system. The page recommends it as a tool for keeping history to one specific problem per commit, so this summary covers how it supports that, not how to install or operate it.

- **A change keeps its identity while its content changes.** Each change has a stable change ID, separate from its commit hash. Editing a change gives it a new commit hash but keeps the change ID, so revising an earlier commit doesn't lose track of it.
- **The working copy is itself a commit.** There is no staging area. `jj describe` sets the message of the change in progress, and `jj new` starts the next change on top of it, which encourages naming a commit's purpose before writing it.
- **Rewriting history is routine.** `jj squash` folds the working change into its parent. Further commands split a change or move hunks between commits. Descendants are rebased automatically after an earlier change is edited, which is how a stack of commits stays one problem per commit as review feedback arrives.
- **Conflicts are recorded instead of blocking.** A rebase that conflicts still completes. The conflicted change is marked, and resolving it later updates its descendants.
- **Every operation can be undone.** The operation log records each command that changed the repository. `jj undo` and `jj op restore` return the whole repository to an earlier state, so history rewrites carry little risk.
- **It works inside an existing Git repo.** `jj git init` in a Git checkout creates a colocated workspace, and Git tooling and remotes keep working.
