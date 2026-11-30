# UI/UX guidelines: Apple's Human Interface Guidelines, shadcn/ui, uiarc.dev and the command-line conventions

Sources:
- Apple Human Interface Guidelines (HIG): https://developer.apple.com/design/human-interface-guidelines/
- shadcn/ui: https://ui.shadcn.com/docs, with the Radix accessibility overview it builds on: https://www.radix-ui.com/primitives/docs/overview/accessibility
- uiarc.dev ("Arc"): https://uiarc.dev
- Command Line Interface Guidelines (clig.dev), by Aanand Prasad, Ben Firshman, Carl Tashian and Eva Parish: https://clig.dev/
- GNU Coding Standards, "Command-Line Interfaces", "--help" and "Formatting Error Messages": https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html
- POSIX, The Open Group Base Specifications Issue 8 (IEEE Std 1003.1-2024), 12.2 Utility Syntax Guidelines: https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html
- NO_COLOR: https://no-color.org/

Fetched: 2026-11-28
Cited by: the UI/UX axis, `../ui-ux.md`
Form: quoted findings, grouped by what a reviewer judges

---

## How each source was read

Quotes in "double quotes" are the source's own words. Unquoted lines are summaries, and the source named on the line holds the rule.

- **Apple HIG.** The pages are a JavaScript app, and a plain fetch of them returns only the title. Their text was read verbatim from the same pages' data, at `https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<page>.json`. Pages read: design-principles, accessibility, feedback, alerts, buttons, modality, undo-and-redo, writing, entering-data, loading, launching, onboarding, offering-help, menus, text-fields, searching, layout, color, typography, managing-notifications, charting-data.
- **clig.dev, shadcn/ui, Radix, uiarc.dev, POSIX and NO_COLOR.** Read through a fetch tool that summarises a page. Every quote from them below was then matched against the page's own HTML.
- **GNU Coding Standards.** gnu.org refused a direct download (HTTP 403), so these pages were read only through the summarising fetch, whose quotes stop at 125 characters. The GNU lines below are second-hand. Open the page before resting a finding on one.

## What each source offers a reviewer

- **Apple HIG** is design guidance. Its principles and patterns are stated for Apple platforms, and most carry to any screen. Point sizes, gestures and platform controls are Apple's own.
- **shadcn/ui** is a React component library. Its docs give component anatomy, not review criteria. What a reviewer can use from it is the anatomy it treats as standard: a field with label, description and error; button variants that include `destructive`; semantic color tokens. Its keyboard and focus behaviour comes from the primitives underneath (Base UI or Radix).
- **uiarc.dev** is "Arc", a React component library. Its guides state concrete rules for settings pages, onboarding and motion, quoted below.
- **clig.dev, GNU, POSIX and NO_COLOR** cover the command line, which Apple, shadcn/ui and uiarc.dev leave out.

## 1. The right action is easier than the wrong one

- Apple, design principles, Agency: "Help people recover from mistakes. When people know they can reverse an action or return to a previous state, they feel free to explore". "Build forgiveness into your design, and make it easy."
- Apple, buttons: "Don’t assign the primary role to a button that performs a destructive action, even if that action is the most likely choice. Because of its visual prominence, people sometimes choose a primary button without reading it first."
- Apple, buttons: "use a button that has a prominent visual style for the most likely action in a view". "Keep the number of prominent buttons to one or two per view."
- Apple, alerts: "If there’s a destructive action, include a Cancel button to give people a clear, safe way to avoid the action." "Note that you don’t want to make a Cancel button the default button."
- Apple, alerts: "Avoid displaying alerts for common, undoable actions, even when they’re destructive." "In comparison, when people take an uncommon destructive action that they can’t undo, it’s important to display an alert in case they initiated the action accidentally."
- Apple, feedback: "Warn people when they initiate a task that can cause data loss that’s unexpected and irreversible. In contrast, don’t warn people when data loss is the expected result of their action."
- Apple, modality: "if closing the view could result in the loss of user-generated content, be sure to explain the situation and give people ways to resolve it."
- Apple, entering-data: "When data entry is necessary, make sure people understand that they must provide the required data before they can proceed." "When possible, offer choices instead of requiring text entry."
- uiarc.dev, settings guide (https://uiarc.dev/guides/react-settings-page): "Put the dangerous things last". "Say exactly what will be removed, and in what state it leaves the account." "When deletion cannot be undone, keep a typed confirmation for the rarest and largest actions".
- clig.dev, "Confirm before doing anything dangerous", in three levels. "Mild: A small, local change such as deleting a file." "Moderate: A bigger local change like deleting a directory, a remote change like deleting a resource of some kind, or a complex bulk modification that can’t be easily undone." "Severe: Deleting something complex, like an entire remote application or server." For severe: "You don’t just want to prompt for confirmation here—you want to make it hard to confirm by accident." It suggests a `--confirm="name-of-thing"` flag so the action stays scriptable.
- clig.dev: "Make the default the right thing for most users." "Doing a dry-run of a complex operation before running it for real." "-n, --dry-run: Dry run."
- clig.dev: "If the user did something wrong and you can guess what they meant, suggest it." It advises against running the guess silently: invalid input can signal a logical mistake, and a silent fix keeps the user from learning the syntax.
- clig.dev: "Don’t have ambiguous or similarly-named commands." "Don’t allow arbitrary abbreviations of subcommands."

## 2. A person can find each action they need

- Apple, design principles, Familiarity: "Use concepts that people know." "Keep visuals and interactions consistent." Simplicity: "Establish hierarchy. When form and function are readily apparent, people know how to reach a desired outcome."
- Apple, accessibility, Cognitive: "Keep actions simple and intuitive. Ensure that people can navigate your interface using easy-to-remember and consistent interactions."
- Apple, menus: "Show people when a menu item is unavailable." "If all of a menu’s items are unavailable, the menu itself needs to remain available so people can open it and learn about the commands it contains." "Append an ellipsis to a menu item’s label when the action requires more information before it can complete."
- Apple, modality: "Always give people an obvious way to dismiss a modal view." "Make it easy to identify a modal view’s task."
- Apple, writing: "Provide clear next steps on any blank screens." "An empty screen can be daunting if it isn’t obvious what to do next, so guide people on actions they can take, and give them a button or link to do so if possible."
- Apple, onboarding: "Ideally, people can understand your app or game simply by experiencing it, but if onboarding is necessary, design a flow that’s fast, fun, and optional." "Teach through interactivity."
- Apple, offering-help: "directly relate the help you provide to the precise action or task people are doing right now and make it easy for people to dismiss or avoid the help if they don’t need it."
- Apple, searching: "If search is important, give it a primary position in your app or view."
- uiarc.dev, onboarding guide (https://uiarc.dev/guides/onboarding-flows): "Let people hide the checklist without finishing it." "Replace “No projects” with one sentence about what a project is for". "Keep Back always available and never clear a field when someone goes back."
- clig.dev: "Discoverable CLIs have comprehensive help texts, provide lots of examples, suggest what command to run next, suggest what to do when there is an error." "Suggest commands the user should run."
- clig.dev on help: "Display concise help text by default." "Lead with examples." "Don’t overload -h."
- GNU, "Command-Line Interfaces": "All programs should support two standard options", `--version` and `--help`. The `--help` page (summary): print brief usage to standard output, ignore other options, and exit with success.

## 3. The work says what is happening and what changed

- Apple, feedback: feedback helps people "know what’s happening, discover what they can do next, understand the results of actions, and avoid mistakes." "Show people when a command can’t be carried out and help them understand why." "When it makes sense, confirm that a significant action or task has completed."
- Apple, feedback: "Use alerts to deliver critical — and ideally actionable — information." Apple, alerts: "Avoid using an alert merely to provide information."
- Apple, undo-and-redo: "Show the results of an undo or redo." "Help people predict the results of undo and redo as much as possible."
- Apple, loading: "Show something as soon as possible." "Clearly communicate that content is loading and how long it might take to complete."
- uiarc.dev, settings guide: "A Save button next to a switch makes people wonder whether the switch did anything." "Confirm the save where it happened." "A toast in a corner is easy to miss." "Keep focus where it was after saving."
- uiarc.dev, onboarding guide: "A bar that sits at 90 percent for three more screens teaches people to distrust it."
- clig.dev: "If you change state, tell the user." "Responsive is more important than fast." "Print something to the user in <100ms." "Show progress if something takes a long time."
- clig.dev: "Put the most important information at the end of the output." "Signal-to-noise ratio is crucial." "Don’t treat stderr like a log file, at least not by default."

## 4. Errors say what to do next

- Apple, writing: "display it as close to the problem as possible, avoid blame, and be clear about what someone can do to fix it. For example, “That password is too short” isn’t as helpful as “Choose a password with at least 8 characters.”" "Avoid robotic error messages with no helpful information, like “Invalid name.”"
- Apple, alerts: "Avoid writing a title that doesn’t convey useful information — like “Error” or “Error 329347 occurred”".
- Apple, entering-data: "Dynamically validate field values." uiarc.dev's settings guide differs: "Validate when someone leaves a field or presses Save, not on every keystroke." Both have each error shown where it happened.
- shadcn/ui, Field (https://ui.shadcn.com/docs/components/field): "Add `aria-invalid` on the input itself for assistive technologies." The error renders directly after its control.
- clig.dev: "Catch errors and rewrite them for humans." On an unexpected error, give debug information and how to report it: "Make it effortless to submit bug reports."
- GNU, "Formatting Error Messages" (summary): a non-interactive program writes `program: message`, or `program:sourcefile:lineno: message` when a source file is relevant. Interactive programs leave the program name out. A message after a program or file name starts lower-case, and no message ends with a period.

## 5. Words

- Apple, writing: "When labeling buttons and links, it’s almost always best to use a verb." "just saying “Send” often works better than “Let’s do it!”" "Avoid using we altogether". "Create a list of common terms, and reference that list to keep your language consistent."
- Apple, alerts: "Avoid using OK as the default button title unless the alert is purely informational." "A specific button title like “Erase,” “Convert,” “Clear,” or “Delete” helps people understand the action they’re taking."
- Apple, writing: "Describe what it does when turned on, and people can infer the opposite."
- uiarc.dev, onboarding guide: "Label the last button with what it does, like “Create workspace”, not “Finish”." Settings guide: "Name settings by their effect."
- clig.dev: "Be consistent across subcommands." It says to use the same flag names for the same things and similar output formatting.

## 6. Everyone can use it

- Apple, accessibility: contrast minimums from WCAG Level AA, 4.5:1 for text up to 17 pt and 3:1 for larger or bold text. "Convey information with more than color alone." Apple, color: "Avoid using the same color to mean different things."
- Apple, accessibility: "Let people use the keyboard alone to navigate and interact with your app." "Minimize use of time-boxed interface elements." "Prefer dismissing views with an explicit action."
- Apple, buttons: "a button needs a hit region of at least 44x44 pt". Apple, accessibility, gives each platform's default and minimum control sizes.
- Apple, accessibility: when Reduce Motion is on, reduce "automatic and repetitive animations, including zooming, scaling, and peripheral motion."
- uiarc.dev, motion (https://uiarc.dev/docs/motion): "Motion explains cause and effect: what opened, what changed, and where it came from." "Actions repeated many times a minute, like keyboard navigation, do not animate." "When someone asks for reduced motion, keep the end state, focus, and feedback, and remove travel, looping, and parallax."
- Radix accessibility overview: labels stay the developer's: "Ultimately it's up to you to provide those labels".
- shadcn/ui, button: a link styled as a button keeps its link role. Base UI's `Button` "always applies `role="button"`", which overrides it.

## 7. Command-line conventions

- POSIX 12.2 Utility Syntax Guidelines: "All options should be preceded by the '-' delimiter character." "Option-arguments should not be optional." "All options should precede operands on the command line." "The first -- argument that is not an option-argument should be accepted as a delimiter indicating the end of options." "the '-' operand should be used to mean only standard input".
- GNU, "Command-Line Interfaces": "It is a good idea to follow the POSIX guidelines for the command-line options of a program". Define long options equivalent to the single-letter ones.
- clig.dev: "Prefer flags to args." "Use standard names for flags, if there is a standard."
- clig.dev: "The primary output for your command should go to stdout." Log messages and errors go to stderr. "Return zero exit code on success, non-zero on failure."
- clig.dev: "Human-readable output is paramount." A TTY on the output stream is the simplest sign of a human reader. Machine-readable forms are `--plain` and `--json`.
- clig.dev: "Only use prompts or interactive elements if stdin is an interactive terminal (a TTY)." "Never require a prompt." "If --no-input is passed, don’t prompt or do anything interactive."
- clig.dev: "Let the user escape." "If your program hangs on network I/O etc, always make Ctrl-C still work."
- clig.dev: "Use color with intention." NO_COLOR: software that adds ANSI color by default "should check for a `NO_COLOR` environment variable that, when present and not an empty string (regardless of its value), prevents the addition of ANSI color."

## Where the sources differ

- **Confirming a destructive action.** Apple confirms only an uncommon action that can't be undone, and relies on undo for the common ones. uiarc.dev's settings guide puts a deliberate act, a hold or a typed confirmation, on every deletion in its danger zone. clig.dev scales the confirmation to the risk. Apple's Assistive Access guidance asks for confirmation twice for an action "that’s difficult to recover from".
- **When to validate.** Apple validates as values are entered. uiarc.dev validates on leaving a field or on Save.

## Open questions

- **Arc's per-component guidance.** Each Arc component page has a "Keyboard, accessibility, and motion" section (https://uiarc.dev/docs/introduction). None was read. When a reviewed change uses an Arc component, read that section of its page.
- **shadcn/ui accessibility.** The docs carry no accessibility page. The accessibility a shadcn component gives comes from Base UI or Radix, depending on the install. The primitive library's docs for that component settle it.
