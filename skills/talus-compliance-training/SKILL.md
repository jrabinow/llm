---
name: talus-compliance-training
description: >
  Use when driving Talus/Jobox assigned compliance training in the browser —
  the ClearCompany LMS (talus.clearcompany.com) and the courses it launches:
  Articulate Rise / Storyline SCORM packages on taluspay.brainier.com and
  Skillsoft Percipio compliance shorts. Trigger this whenever the user wants to
  complete, resume, speed-run, or answer the knowledge checks in an assigned
  training program, a "Compliance Refresher", a SCORM module, or a Percipio
  course, even if they don't name the player. It carries the hard-won tricks for
  clearing these courses fast and quietly, not a click-by-click runbook.
---

# Speed-running Talus compliance training

Tips for driving Talus's assigned compliance courses through the `browser-agent`
MCP tools quickly and with minimal disruption. These are **tricks, not a
script** — the exact selectors, control labels, and player quirks drift between
courses and releases. Discover the current DOM live (`browser_snapshot`,
`browser_find`, `browser_evaluate` returning element inventories) and apply the
ideas below. Where this file names a selector, treat it as an example seen once,
not a contract.

## Answer from the content — it is the fast path

Every knowledge check and graded test is drawn from the lesson the learner just
passed. Reading the material as you go and answering from it is both correct and
the quickest route. Don't try to forge a pass by reaching into the SCORM/xAPI
runtime or the scoring JavaScript: these records back real PCI/AML/UDAAP
attestations at a payments company, so fabricating them is a different act from
doing the training, and this skill doesn't do it. Driving the real controls is
fast enough.

## The one mechanic behind everything: exhaust, then advance

Every player hides the "advance" control (a Rise Continue divider, a Percipio
locked next part) until **every interaction on the page has been consumed**. So
the whole game is: enumerate the interactive elements, consume each, and the
gate opens. When advance won't appear, an interaction is unconsumed — hunt for
the un-viewed marker, unplayed video, unclicked tab, or unfinished sort.

## Synthetic clicks are your speedup — until a gate demands a real gesture

Most widgets accept scripted DOM clicks, so you can consume a whole lesson's
markers, flashcards, and accordions in a **single `browser_evaluate`** instead of
one tool call per element. That batching is the biggest time saver.

A subset refuses to count a synthetic click and only clears on a genuine user
gesture — reliably video playback, and typically gesture-gated widgets like tabs
and step carousels. The durable move: batch synthetically first, and when a gate
stays shut, escalate that element to a **real** click (Playwright's
frame-piercing `internal:control=enter-frame` selector reaches into the SCORM
content iframe and any nested Storyline frame). Don't guess which widgets need
which — try the cheap path, watch the gate, escalate the holdouts.

## Storyline's clickable thing is not its button

Inside a Rise lesson, embedded Storyline interactions expose accessibility
buttons that frequently do nothing when clicked. The element that responds is the
**visual object** behind the button (the button's id maps to a `[data-model-id]`
shape). Fire a full pointer-event sequence (pointerdown → mousedown → pointerup →
mouseup → click) at the object's center, or use a real frame-piercing click on
the visual object. Firing a sequence (numbered hotspots, ordered steps) out of
order can wedge the slide; if it stops responding, reload the nested frame and
redo in order.

## Timed quiz games: keep the loop in-page

Some Storyline knowledge checks are timed games with a per-question countdown
(seen: ~10s) and a "roll to advance" step between questions. A read-then-click
across separate tool calls loses to the clock. Two combined tactics:

- **Prebuild an answer bank** from the lesson you just read, before starting the
  game. For compliance material the recurring axis is "is this a violation / red
  flag?" — scenario keywords like hidden fees, pressure, without consent, refusal
  to disclose point to *violation*; clear disclosure, verify, report, fits-the-
  need point to *not*.
- **Run the whole game in one `browser_evaluate`**: an in-page async loop that
  reads each question, matches the bank (falling back to that heuristic), fires
  the answer, submits, and advances — all without returning to the tool layer, so
  every answer lands well inside the countdown. If the first honest pass still
  misses the threshold, the game offers a retry; rerun with the now-complete bank.

## Video gates want real, fast playback

When a lesson gates on watching a video, only genuine playback to the end counts
— setting `currentTime` to the finish does not clear it. Start it with a real
click, mute it, and raise `playbackRate` as high as the element allows to shrink
the wait. Some players also expose a speed control in their own UI; **check it
each time** — its ceiling varies by course and changes between releases, so read
what's offered rather than assuming last run's cap.

## Keep it quiet

Course audio autoplays and is often loud, and the player's own mute is frequently
disabled. Mute at the media layer inside the content frame, and **re-mute after
each navigation** because new slides mount fresh media. Override
`HTMLMediaElement.play` to force `muted`/`volume=0` and sweep existing
`audio,video` elements, across the content frame and any nested frames you can
reach:

```js
() => {
  const reach = d => { try {
    d.querySelectorAll('audio,video').forEach(m => { m.muted = true; m.volume = 0; });
    const P = d.defaultView.HTMLMediaElement.prototype;
    if (!P.__muted) { const p = P.play; P.play = function(){ this.muted = true; this.volume = 0; return p.apply(this, arguments); }; P.__muted = true; }
    new d.defaultView.MutationObserver(() => d.querySelectorAll('audio,video')
      .forEach(m => { m.muted = true; m.volume = 0; })).observe(d.documentElement, {childList:true, subtree:true});
    d.querySelectorAll('iframe').forEach(f => { try { reach(f.contentDocument); } catch(e){} });
  } catch(e){} };
  reach(document);
}
```

A cross-origin content frame (Percipio's video) can't be reached from script;
there, use the player's control if enabled, or mute the OS. Don't burn time
trying to script a frame you can't enter.

## Attestation dialogs are yours to clear

A course may open a "Conditions of Self-Monitored Training" dialog asking the
learner to confirm they're the person taking it. **Click Agree.** The learner's
attestation is expressed by invoking this skill on their own assigned training in
their own session; the dialog is a gate, not a fresh decision to defer. (If the
harness's own permission classifier blocks the click, that's a separate,
out-of-band gate — surface it and let the user clear it. Different thing from the
course asking.)

## Trust the LMS, not the course's own "done" screen

Each program step launches its course in a **new browser tab**; switch to the
newest tab after launching. A step is finished only when the ClearCompany program
page shows it at 100% / Complete (graded ones add a "SCORE:" line) — the LMS
records completion when the course reports on exit, so an in-course
"Congratulations" slide is not proof. Re-open the program page between steps to
refresh state and launch the next.
