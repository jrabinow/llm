# Code changes

Five-axis review of the diff between `HEAD` and a fixed point the user supplies:

- **Standards** — does the code conform to this repo's documented coding standards?
- **Spec** — does the code faithfully implement the originating issue / PRD / spec?
- **Correctness** — do the changed lines contain bugs, security holes, or unsafe error handling?
- **Simplicity** — for every component and decision in the change, is there a simpler way to the same result?
- **UI/UX** — does what a person meets on a screen or at a command line pass [`ui-ux.md`](ui-ux.md)?

The axes run as **parallel sub-agents** so they don't pollute each other's context, then this skill aggregates their findings.

## Process

### 1. Pin the fixed point

Whatever the user said is the fixed point — a commit SHA, branch name, tag, `main`, `HEAD~5`, etc. If they didn't specify one, ask for it.

Capture the diff command once: `git diff <fixed-point>...HEAD` (three-dot, so the comparison is against the merge-base). Also note the list of commits via `git log <fixed-point>..HEAD --oneline`.

Before going further, confirm the fixed point resolves (`git rev-parse <fixed-point>`) and the diff is non-empty. A bad ref or empty diff should fail here — not inside the parallel sub-agents.

### 2. Identify the spec source

Look for the originating spec, in this order:

1. Issue references in the commit messages (`#123`, `Closes #45`, GitLab `!67`, etc.) — fetch via the workflow in `docs/agents/issue-tracker.md`.
2. A path the user passed as an argument.
3. A PRD/spec file under `docs/`, `specs/`, or `.scratch/` matching the branch name or feature.
4. If nothing is found, ask the user where the spec is. If they say there isn't one, the **Spec** sub-agent will skip and report "no spec available".

### 3. Identify the standards sources

Anything in the repo that documents how code should be written, such as `CODING_STANDARDS.md` or `CONTRIBUTING.md`. Prior art is a standard too, documented or not: the change should follow how comparable code in the repo is written and where it sits, in the class whose purpose it serves and in the codebase and abstraction layer that own that kind of code. Names are prior art like any other: every identifier the change introduces is spelled the way comparable code spells the same thing. Settle a convention by counting the spellings across the codebase (`git grep -c`), since a single file can carry the minority form.

On top of whatever the repo documents, the Standards axis always carries the **smell baseline** below — a fixed set of Fowler code smells (_Refactoring_, ch.3) that applies even when a repo documents nothing. Two rules bind it:

- **The repo overrides.** A documented repo standard always wins; where it endorses something the baseline would flag, suppress the smell.
- **Always a judgement call.** Each smell is a labelled heuristic ("possible Feature Envy"), never a hard violation — and, like any standard here, skip anything tooling already enforces.

Each smell reads *what it is* → *how to fix*; match it against the diff:

- **Mysterious Name** — a function, variable, or type whose name doesn't reveal what it does or holds. → rename it; if no honest name comes, the design's murky.
- **Duplicated Code** — the same logic shape appears in more than one hunk or file in the change. → extract the shared shape, call it from both.
- **Feature Envy** — a method that reaches into another object's data more than its own. → move the method onto the data it envies.
- **Data Clumps** — the same few fields or params keep travelling together (a type wanting to be born). → bundle them into one type, pass that.
- **Primitive Obsession** — a primitive or string standing in for a domain concept that deserves its own type. → give the concept its own small type.
- **Repeated Switches** — the same `switch`/`if`-cascade on the same type recurs across the change. → replace with polymorphism, or one map both sites share.
- **Shotgun Surgery** — one logical change forces scattered edits across many files in the diff. → gather what changes together into one module.
- **Divergent Change** — one file or module is edited for several unrelated reasons. → split so each module changes for one reason.
- **Message Chains** — long `a.b().c().d()` navigation the caller shouldn't depend on. → hide the walk behind one method on the first object.
- **Refused Bequest** — a subclass or implementer that ignores or overrides most of what it inherits. → drop the inheritance, use composition.

The Talus "Technical Standards" Confluence page (TEAM space, page 1144750088) overrides every source above. Fetch its current version at review time through the `talus-atlassian` skill. Several of its sections are a heading and a link, with the rule itself in the linked text, so every page it links is kept in `references/`, in full where it is short and as a summary where it is long. Each file's header names its source and the section that cites it.

| Section | References |
|---|---|
| Intentional Programming; Descriptive title | `armstrong-thesis-4.3-4.5.md` (4.5) |
| Data structures first; Simple technical solutions; Modularity | `taoup-basics-of-unix-philosophy.md` |
| Fail fast and loud | `armstrong-thesis-4.3-4.5.md` (4.3, 4.4), `se-invariants-answer.md`, `wikipedia-assertion.md`, `aoraki-require-examples.md`, `wikipedia-robustness-principle.md` |
| Dev-prod parity | `12factor-dev-prod-parity.md` |
| Secrets management | `secrets-manager-standard.md` |
| Source Control History | `stacked-prs.md`, `jj-tutorial.md` |
| How to code review | `reviewing-code-reviews.md` |

When the fetched page links something with no file here, fetch it and add one in the same form before the review goes on.


### 4. Identify the correctness checklists

The Correctness axis reviews against per-language defect checklists. Open Code Review (`ocr`) supplies them when installed: `command -v ocr`.

- **`ocr` present** — the Correctness sub-agent runs `ocr delegate rule <paths>` over every path in `git diff --name-only <fixed-point>...HEAD`. It prints a checklist per file group (Python, Go, Rust, …, with a generic default for the rest). `ocr` only supplies checklists: its own file selection drops files it can't parse, such as patches, and those still get reviewed.
- **`ocr` absent, or the command fails** — the sub-agent uses the fallback checklist below for every file, and the final report says which source was used.

Fallback checklist: logic and boundary conditions; error handling (swallowed, overly broad, or lost errors); security (injection, secrets, missing permission checks); resource leaks; concurrency (races, blocking in async code); obvious performance traps on a hot path.

### 5. Spawn the sub-agents in parallel

Send a single message with five `Agent` tool calls (four when the spec is missing). Use the slim `reviewer` subagent type for each. Where the session doesn't have that type ("Agent type not found"), use `general-purpose`. Start the UI/UX sub-agent as `general-purpose` when the work has a page to open: the `reviewer` type lacks the browser tools.

**Standards sub-agent prompt** — include:

- The full diff command and commit list.
- The list of standards-source files you found in step 3, **plus the prior-art standard and the smell baseline from step 3** pasted in full — the sub-agent has no other access to them.
- The Technical Standards page text as fetched, and the path of the `references/` directory. The sub-agent reviews against the page and its sources, so a summary of your own stands in for neither. Leave out the page's _Simple technical solutions_ section: the Simplicity sub-agent carries it, and step 6 would put a finding both axes report to the user twice.
- Additions of your own, such as corrections the user made earlier in the session, as further standards. They extend the brief; they never stand as examples of what prior art covers, because a list of examples becomes the edge of what gets checked.
- The brief: "Report — per file/hunk where relevant — (a) every place the diff violates a documented standard or departs from prior art: cite the standard (file + the rule) or the comparable code; and (b) any baseline smell you spot: name it and quote the hunk. Distinguish hard violations from judgement calls — documented-standard breaches can be hard, but baseline smells are always judgement calls, and a documented repo standard overrides the baseline. Skip anything tooling enforces. The Rule of Simplicity and the Rule of Parsimony in `references/taoup-basics-of-unix-philosophy.md` belong to the Simplicity reviewer; apply the rest of that file. Work read-only, because other reviewers are reading this checkout at the same time. Read older code with `git show $(git merge-base <fixed-point> HEAD):<path>`. Under 400 words."

**Spec sub-agent prompt** — include:

- The diff command and commit list.
- The path or fetched contents of the spec.
- The brief: "Report: (a) requirements the spec asked for that are missing or partial; (b) behaviour in the diff that wasn't asked for (scope creep); (c) requirements that look implemented but where the implementation looks wrong. Quote the spec line for each finding. Work read-only, because other reviewers are reading this checkout at the same time. Read older code with `git show $(git merge-base <fixed-point> HEAD):<path>`. Under 400 words."

**Correctness sub-agent prompt** — include:

- The diff command and commit list.
- Whether `ocr` is present. If it is, the exact `ocr delegate rule …` command to run; if not, the fallback checklist from step 4 pasted in full.
- The brief: "Review only the changed (+) lines, reading surrounding code where needed to confirm a finding. Report each issue as **High** (clear bug, security hole, or data loss — give the fix) or **Medium** (plausible concern that needs a judgement call). Drop anything you aren't confident is real. Cite the checklist item for each finding, and state which checklist source you used. Work read-only, because other reviewers are reading this checkout at the same time. Read older code with `git show $(git merge-base <fixed-point> HEAD):<path>`. Under 400 words."

**Simplicity sub-agent prompt** — include:

- The diff command and commit list.
- The path or fetched contents of the spec, when there is one.
- The Technical Standards page's _Simple technical solutions_ section as fetched, and the path of `references/taoup-basics-of-unix-philosophy.md`.
- The brief: "Pressure-test every component and every decision in the change. A component is each part the change adds or reshapes; a decision is each choice it makes between ways of doing something, such as what it depends on. The required result is what the spec asks for; with no spec, it is what the change does that its callers or users can observe. For each, ask whether a simpler approach reaches the same result: fewer parts, a library or platform behaviour that already exists, or nothing at all. Judge against the _Simple technical solutions_ section and its source. This axis also carries two Fowler smells: Speculative Generality (abstraction, parameters or hooks for needs the required result doesn't have) and Middle Man (a class or function that mostly delegates onward). An alternative counts only if it keeps every required result; one that drops a requirement is a trade-off. Behaviour no requirement asks for is scope creep, which the Spec axis reports; how code is written, where it sits, and code in the repo that already does the job are prior art, which the Standards axis reports. Report each component or decision that has a simpler alternative, with what it removes and what it would cost. For a library or platform behaviour, cite the `file:line` or documentation that shows it does the job. Report a trade-off, with what it drops, only when it removes much and drops little. Order them by what they remove, most first, and end with how many components and decisions you checked. Work read-only, because other reviewers are reading this checkout at the same time. Read older code with `git show $(git merge-base <fixed-point> HEAD):<path>`. Under 500 words."

**UI/UX sub-agent prompt** — include:

- The diff command and commit list.
- The path or fetched contents of the spec, when there is one.
- The path of `ui-ux.md`.
- The brief: "Follow `ui-ux.md` over this diff, and report as it says. A requirement the spec asks for and the diff lacks is the Spec axis's to report; how the code is written is the Standards axis's. Work read-only, because other reviewers are reading this checkout at the same time. Read older code with `git show $(git merge-base <fixed-point> HEAD):<path>`. Under 500 words."

If the spec is missing, skip the Spec sub-agent and note this in the final report.

### 6. Aggregate

Present the reports under `## Standards`, `## Spec`, `## Correctness`, `## Simplicity`, and `## UI/UX` headings, verbatim or lightly cleaned. Do **not** merge or rerank findings — the axes are deliberately separate (see _Why separate axes_).

End with a one-line summary: total findings per axis, and the worst issue _within each axis_ (if any). Don't pick a single winner across axes — that's the reranking the separation exists to prevent.

## Why separate axes

A change can pass one axis and fail another:

- Code that follows every standard but implements the wrong thing → **Standards pass, Spec fail.**
- Code that does exactly what the issue asked but breaks the project's conventions → **Spec pass, Standards fail.**
- Code that follows the conventions and the spec but dereferences a value that can be null → **Standards and Spec pass, Correctness fail.**
- Correct, conventional code that does what the spec asks through an interface, a factory and their one implementation, where a single class gives the same result → **Standards, Spec and Correctness pass, Simplicity fail.**
- Conventional, correct, simple code that adds the flag the spec asks for, where `--help` never mentions the flag → **the other four pass, UI/UX fail.**

Reporting them separately stops one axis from masking the other.
