# UI/UX

The UI/UX axis judges what a person meets when they use the work. That is what it shows on a screen, and what it accepts and prints at a command line. It judges from the seat of someone unfamiliar with the tool and its setup, who knows only what the work shows them. Its question is how easy the right action is for them, and how easy and costly a wrong one is. The guidelines it judges with are in [`references/ui-ux-guidelines.md`](references/ui-ux-guidelines.md).

The work is a code change, a design document, or surfaces the user names to review as they stand.

## When it applies

The axis applies when the work changes something a person meets while using it: what it shows, what it accepts, or what it says back. For a change, ask of each hunk whether its effect reaches a person. A changed label, flag, prompt, help text, error message or page layout does. So does a change to data that a page or a terminal then shows. The work's setup and docs are surfaces too. Surfaces named to review as they stand always qualify.

When nothing in the work reaches a person, the axis reports "not applicable" with that reason, and stops.

## Steps

1. **List the tasks.** Name each surface the work touches, such as a page or a command with its subcommands. Under each, name the tasks a person comes to it for. For a change or a design, those are the tasks its changed parts reach. For surfaces as they stand, they are every task the surface serves. Done when every part of the work that reaches a person belongs to a task.

2. **Walk each task** as the unfamiliar person meets it, without counting on what only the docs say. At each step, ask whether they would notice the action the task needs before reaching for a wrong one. Ask how easy each wrong action within reach is beside the right one, and what it costs them. A step where they would miss the right action, could as easily take a costly wrong one, or can't go on, is a finding.

   Run what you can. Run a command in a terminal, with its `--help` and its errors. Open a page in a browser, through the `browser-agent` skill. Before each action, read in the code what it changes. Take it only when every change lands in a scratch directory outside the checkout, which is the work under review. Walk anything you can't run that way from its code, and a design from the design document. Done when every task has been run or walked to its end.

3. **Judge against the guidelines.** Hold what each task showed against `references/ui-ux-guidelines.md`. Apple's point sizes, gestures and controls belong to its own platforms. Its contrast ratios are WCAG's, and they hold on any screen, as its other guidance does. A broken guideline is a finding when it lies in what the work brings a person. For a change or a design, that is a breach it introduced, or one on a part whose look or behaviour it changed. Where the reference records that its sources differ, work that follows any one of them passes, since none outranks another. Done when every guideline that bears on what the work brings has been checked against it.

## Report

For each finding, give:

- the task;
- what the person meets, quoted: the command and its output, or the screen's text and state;
- what they would miss or do wrong, and what that costs them, when the walk showed a cost;
- the guideline it breaks, by source and rule, when one does. A finding from the walk alone stands without one.

Order findings by what they cost the person, worst first. End with the tasks checked, and which were run and which walked.
