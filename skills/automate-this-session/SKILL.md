---
name: automate-this-session
description: Find where the user had to step in during a session, why, and what would remove the need; file each tooling cause with the productivity agent. To repair a failing rule, skill or command here, with approval, use /tune.
argument-hint: [session id; omit for this session]
disable-model-invocation: true
---

An **intervention** is a point where the user had to act for the session to go on. They corrected or redirected the agent, supplied a fact or pointer, or took an action only they could take, such as signing in. Find the **cause** of each: what made it necessary, and what change would remove it. A **tooling cause** is one that a change to the agent tooling would remove, and it goes to the productivity agent.

/tune starts from the rules, skills and commands, and repairs those the session showed failing, in the session, with the user's approval. This skill starts from the interventions, whatever caused them, including causes no artifact covers yet. It edits nothing; each tooling cause goes to triage.

## 1. Gather the interventions

The session is the one the argument names, or this one, `$CLAUDE_CODE_SESSION_ID`. Its transcript is `~/.claude/projects/<slug>/<session-id>.jsonl`. Read the evidence as "A. Corrections" in `~/.local/share/llm/commands/tune.md` says. The session's notes in `~/.claude/tune/notes.jsonl`, those whose `session` field is its id, are evidence for the causes.

A **user turn** is a message the user typed. The transcript's `user` role also carries tool results, hook and command output, compaction summaries and other agents' messages; read those as context.

Mark a user turn a **decision** when it starts new work. Mark it one too when it answers a question the rules make the user's, such as approving a plan or authorizing a production command. The answer is an **intervention** instead when the rules left the question to the agent, or when the user had to ask what it meant. A turn that is partly a decision and partly an intervention is an intervention. Any other user turn after the opening request is an intervention when the session needed it to go on, and an **aside** otherwise. Every tool call the user refused is an intervention too, and so is every classifier refusal the user had to get past.

Quote the user's own words. Copy no customer data, credential or token from the transcript into anything you write (`~/.local/share/llm/rules/security/data-governance.md`).

Done when every user turn and every refusal that counts is listed, marked intervention, decision or aside, with what the agent did just before it.

## 2. Deconstruct each intervention

Read `~/.local/share/llm/skills/deconstruct/SKILL.md`; it is user-invoked, so read it rather than invoking it. Run its steps 3 and 4 on the session, with this learning goal: what made each intervention necessary, and what change would make it unnecessary. Its steps read this way here:

- Step 3 runs its quality-gap lens alone. The gap lies, at each intervention, between the session as run and one where the user never had to step in. What separates them is the cause. When a tooling change would remove it, name where. It may be a text that pulled the agent the wrong way, one that should have fired and didn't, or a missing script, pointer or settings entry. When a loaded rule covered the case and went unapplied, find what stopped it firing at that moment.
- Step 4's transferable pile holds the tooling causes. The agent tooling is what the user keeps for agents across projects, including tooling kept for one org. The case-specific pile holds the rest. Their fix lies in a project's own CLAUDE.md, memory or settings, or only this project or moment explains them.

Done when every intervention has a cause backed by transcript evidence, and each cause sits in one of step 4's piles.

## 3. File each cause

Interventions that share a cause are one change. Send each tooling cause to `role:productivity-agent` as one `REQUEST` message. "A yak in our own tooling" in `~/.local/share/llm/rules/methodology/yak-shaving.md` sets its form. The message holds the user's verbatim words at each intervention it covers, the session id, and the evidence for the cause.

Done when every tooling cause has gone out in exactly one message.

## 4. Report

Tell the user one line per cause: the interventions it covers, the cause, and the title it was filed under. For a case-specific cause, the line gives instead what in this project would remove it, or why nothing would. When the session held no intervention, say that in one line.
