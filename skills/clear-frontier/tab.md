<!-- Interactive-tab brief template. One copy per human-side issue: fill in every <...> but
     <one line> and <its name>, which are parts of a message and a command the tab writes later,
     and append the filled-in protocol.md. -->

# Issue <id>: <what this tab settles or does>

## Purpose and danger

<The project's purpose, in the user's words.> Reason from it. Before anything else, apply the danger rule at the top of "Who settles what" in the protocol below: it outranks everything.

## Environment

<The generated Environment section, pasted verbatim.>

<The issue file's path; what the user is needed for, as the protocol's "Roles" defines a human-side issue; and the skill to use, such as grill-with-docs. For an issue that needs only a decision from the user before its implementation: settle the decision, write it into the issue file under "Decisions" so an implementing agent can follow it, and finish as "Decision settled" below.>

## How to work here

- Repo: <repo>, branch <main branch>. Start with <README, the map issue> and your issue file. The file opens with "Already settled": take that as given and start at the open part.
- <For work that touches credentials: "Run <probe script> once, unmodified." Otherwise drop this line.>
- Your area is the issue tab's row of "Roles" in the protocol below. In tiers 1 and 2, "the runner" and "the workflow" in this brief are the run's session, at `role:pm.<run>`. On `REVIEW` it takes over your claim and worktree, and reviews the branch as it reviews its own implementers'.
- The user switches into this tab when they have time. Ask one question at a time, and ask them only what "Environment" above says they are needed for. Decide small questions yourself, as "Small or substantial" in the protocol says. Send each substantial one to the PM as an `ASK`. Each answer the user gives goes into your issue file, and to the PM as `DECIDED`, with the user as its maker.
- You share main's working tree with other agents; follow "Shared resources" in the protocol.
- <the repo's rules: the same list as the workflow's rules argument>
- Claim the issue first: `<claim-cmd> <id> <your-tab-name>`.
- Write each decision into your issue file; downstream issues read it there. If an issue being built in parallel depends on it, add it to that issue's file under "Decisions", marked "from <id>", and correct that issue's `blocked-by` if the dependency changed. Leave the rest of other issues' files alone, and file any new issue as "Work goes on the frontier" in the protocol says.
- Finish in one of three ways:
  - **Settled, nothing to build**: close with `<close-cmd> <id>` (it doesn't commit) and commit the issue file.
  - **Decision settled, implementation left to the workflow**: commit the issue file, leave the issue open, and release your claim with `<release-cmd> <id> <your-tab-name>`, so the issue returns to the frontier.
  - **A change to the product**: build it on a branch in your own worktree and hand it over with `REVIEW`, as "Code reaches main only through review" in the protocol says. The workflow takes over your claim and your worktree and reviews the branch, and the merge queue merges and closes it; leave the issue open and stop using that worktree.
- If you hand off before finishing, keep your claim: the handoff names it as a seat, and your successor points it at its own name with `git update-ref refs/claims/<id> "$(printf '%s\n' "<its name>" | git hash-object -w --stdin)" "$(git rev-parse refs/claims/<id>)"`, so the issue never returns to the frontier.
- Then send the runner `DONE <id>: <one line>` with SendMessage, and end with the same line and a summary of three lines or fewer.
