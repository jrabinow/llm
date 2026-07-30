---
name: communicating-effectively
description: >
  Use when producing anything whose job is to move information into someone else's head
  efficiently — docs, wiki pages, diagrams, READMEs, onboarding guides, ADRs, PR/commit
  descriptions, tickets, status updates, Slack messages, emails, incident write-ups,
  summaries, or a spoken/written explanation. Also when reviewing such an artifact, or when
  a reader says something is dense, buried, rambling, or hard to follow.
---

# Communicating Effectively

**Maximum signal, minimum noise:** lead with the point, go breadth-first, one idea at a time,
and cut everything that doesn't earn its place. You're spending the reader's attention — every
word, element, and diagram either advances the message or competes with it.

## Principles

1. **Lead with the point.** Conclusion, answer, or ask first; support and caveats after. The
   reader should get the payload in sentence one and be free to stop there.

2. **Write for this reader.** Match depth, vocabulary, and length to what they already know and
   what they'll do with it. Shorter is a gift.

3. **Whole before parts.** Give the one-sentence what/why before any component — no one can hold
   an unexplained part in mind.

4. **Same shape at every scale.** A doc nests sections, a section nests paragraphs, a paragraph
   nests sentences — and every rule here applies at each level. Finish one level before
   descending (that's breadth-first), so a reader who stops at any depth still has a true,
   coarser answer.

5. **One idea at a time.** One new idea per sentence, bullet, and diagram, each resting on the
   last. Two at once → split.

6. **Cut what doesn't earn its place.** True but irrelevant is still noise. Per element ask:
   *would removing it weaken the point I'm making now?* If not, cut it or push it down a layer.
   (Your fluency with the details is exactly why you over-include them.)

7. **Order for the reader, not your discovery path.** Front-load and make it skimmable — reveal
   detail when they're ready, not when you found it.

8. **Fit the form to the message.** Table for a lookup, diagram for structure or flow, list for
   steps, prose for reasoning, a number for a magnitude. One diagram, one idea. Pick the
   smallest form that carries it.

9. **Bookend for retention.** Preview, then recap. Repetition earns its place
   in proportion to how linear and un-rewindable the medium is: a full preview *and* recap in a
   talk; a ToC or TL;DR in a re-readable doc; neither in a short message.

## Before you send

- [ ] Point in the first sentence — could a busy reader stop there and be right?
- [ ] Shape before detail?
- [ ] Rules applied at every level — stop at any depth and the reader's still right?
- [ ] Any unit with two new ideas? → split.
- [ ] Cut test run on every element?
- [ ] Right form, right length, for this reader?
- [ ] Bookended to fit the medium — preview (at least a ToC) up front, recap only if it earns its place?

## Related

- `~/.claude/rules/methodology/encode-intent.md` — *what* to include (intent, not inventory),
  stated positively; this skill governs how to order, weight, and present it.
- `~/.claude/rules/methodology/aporia.md` — precision about what's known; pairs with one clear
  idea at a time.
- `domain-modeling` skill — consistent names, so each idea keeps its label as the reader descends.
