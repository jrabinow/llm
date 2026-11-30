# Pull before you read

Before reading or changing a repository, bring it up to date with its remote. On the user's
checkout, `git pull` when it is clean and on the default branch. If it is not, or pulling would
disturb their work, `git fetch` and work from `origin/<default>` without touching their tree. A
worktree for new work branches from the freshly fetched default branch; one for an existing PR's
branch is set up as [[worktrees]] says.

A local checkout records what the remote looked like the last time someone pulled. Code read from
it describes that moment, and a conclusion drawn from it can be a month out of date while looking
current. Reading the remote's state costs one command.
