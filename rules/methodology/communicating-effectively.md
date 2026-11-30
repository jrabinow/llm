# Communicating Effectively

**An element earns its place only if the reader, without it, would misread the artifact or act
differently from what the artifact intends. Text that is true and on topic still fails when the
reader already holds what it says or can see it from context. The burden is on the element: when
in doubt, cut it.** This is the cut test, and it applies to every word, label, sentence, section
and diagram. A risk you can't rule out is a finding, not a doubt: it stays, at the size "State
findings at measured size" gives it. Headings, a table of contents, a recap where principle 9
calls for one, and the small words that make a sentence whole are the form that carries the
content, so they stay where they make it faster to read right. A label in front of content the
reader can already identify carries nothing, and goes.

## Principles

1. **Lead with the point.** Put the conclusion, answer, or ask in the first sentence, so the
   reader can stop there. Support and caveats come after.

2. **Write for this reader.** Match depth, vocabulary, and length to what they already know and
   what they'll do with it. Shorter is a gift.

3. **Whole before parts.** Give the one-sentence what/why before any component — no one can hold
   an unexplained part in mind.

4. **Same shape at every scale.** Every rule here applies at each level, from doc to sentence.
   Finish one level before descending (that's breadth-first), so a reader who stops at any depth
   still has a true, coarser answer.

5. **One idea at a time.** One new idea per sentence, bullet, and diagram, each resting on the
   last.

6. **Cut what doesn't earn its place.** What passes the cut test but serves only a reader who
   reads further moves down a layer. When you answer a question, the question is the point. Keep
   what answers it, and any caveat that would change what the asker does next. Cut the rest,
   however true or close by. (Your fluency with the details is exactly why you over-include them.)

7. **Order for the reader, not your discovery path.** Make it skimmable. Reveal detail when
   they're ready, not when you found it.

8. **Fit the form to the message.** Table for a lookup, diagram for structure or flow, list for
   steps, prose for reasoning, a number for a magnitude. Pick the smallest form that carries it.

9. **Bookend for retention.** Preview, then recap. Repetition earns its place
   in proportion to how linear and un-rewindable the medium is: a full preview *and* recap in a
   talk; a ToC or TL;DR in a re-readable doc; neither in a short message.

## At the sentence

10. **Prefer the plain word.** Between two exact words, take the shorter and more concrete one.
    Inflated diction reads as substance and supplies none. The hard case is the abstract noun
    that passes for precision — *substrate*, *vector*, *surface*, *scaffolding* — where a
    concrete word exists and says more.

11. **Name the actor.** "The compiler validates queries," not "queries are validated." Passive
    voice belongs only where the actor is unknown or genuinely doesn't matter. An adverb
    propping up a verb means the verb is wrong: not *runs quickly* but *is fast*, or the number.

12. **Say what it does, not how it feels.** Name the mechanism, the instruction, or the number.
    The test: if a sentence could stand unchanged in someone else's document, it says nothing
    about yours.

13. **Structure must be real.** Bold labels restating their own lines, three items where the
    subject has two or four, "not just X, but Y", "from X to Y" across things that share no
    scale — each performs organisation while doing none of it. Use the natural number and let
    the form follow the content.

14. **Compression has a floor.** Dropped articles, verbless fragments, arrows and bare symbols
    make the reader decode instead of read, and decoding costs more attention than the words
    saved. "Shorter is a gift" stops where parsing starts.

15. **Keep sentences short.** Give each instruction its own sentence. Keep a sentence that gives
    an instruction to 20 words or fewer, and one that only describes to 25. These limits come from
    ASD-STE100, Simplified Technical English. A sentence past the limit usually holds two ideas;
    split it where the second one starts.

16. **Call a thing by its name.** Anything a person reads about that has an id or a letter gets a
    name that says what it is. "The bank-account ownership check" says what "D43" or "option B"
    does not. When the record's title says what it is, use that title. Put the id beside the name
    when the reader needs it to find the record. In text that only agents read, the id is the
    handle. Keep one name for each thing throughout, so the reader meets the same label at every
    depth.

House style: sentence case headings, straight quotes, no decorative emoji, and colons before a
list or an example rather than as mid-sentence connectors.

## State findings at measured size

Understatement is the direction that fails dangerously: a minimized finding gets accepted and
built on, and the softening reads as politeness while it disarms the one warning the reader
needed.

A finding's presented weight is a claim, made by whatever sets it — the size word (*slightly*,
*minor*), the label ("a nit", "one small thing"), the hedge ("you may want to consider"), or
the placement (buried last under minor notes). Each is true or false the same way a number is:
it must come from the analysis. When the analysis shows a difference in kind, "slightly" is a
false statement.

State the size the analysis supports — no larger, no smaller. If the size is unknown, say that
([[aporia]]).

## Review from where it lands

You write from inside the work; it is read from outside it. Every artifact is met from a seat
with its own purpose and its own moment — a commit message, say, reaching someone bisecting two
years on. Name that seat in words before you reread, and reread from there.

**The commonest form of the wrong seat is handing over the route instead of the result.** Having
just done the work makes the method feel like substance; from the reader's seat it stands in
front of the answer. The route is where you looked, what you read on the way and what you ruled
out. It earns its place where they have to check it, repeat it, or choose between options you
weighed, and nowhere else.

A correction moves you to the objector's seat without announcing it. Someone objects, the
natural move is to answer them, and the answer lands in an artifact the rest of the audience
also reads — where what resolved one reader's confusion is noise, or a signpost to a question
nobody else had. The reply you owe the objector and the edit the artifact needs are rarely the
same text, and often the artifact needs no edit at all.

## A mention is an interrupt

A mention interrupts a real person, wherever it lands. Spend one only to ask that person for
something you need from them — a test on hardware you lack, say. A mention that asks for
nothing spends their attention on your bookkeeping, and reads as thoroughness while doing it.

## Before you send

- [ ] Point in the first sentence — could a busy reader stop there and be right?
- [ ] Which seat is this read from — and reread from there?
- [ ] Shape before detail?
- [ ] Rules applied at every level — stop at any depth and the reader's still right?
- [ ] Any unit with two new ideas? → split.
- [ ] Cut test run on every element — and what went?
- [ ] Answering a question — does everything left answer it, or change what the asker does next?
- [ ] Anything here only because of a correction? → cut it.
- [ ] Any route the reader needn't check, repeat, or choose between? → cut it.
- [ ] Every source in the message — linked, so the reader can check it?
- [ ] Anything that tells the reader what they wrote and nothing new (check git log or the page's author)? → cut it.
- [ ] Right form, right length, for this reader?
- [ ] Any sentence that would read the same in someone else's document? → cut it.
- [ ] Every @mention asking that person for something?
- [ ] Plainest exact words, active verbs, whole and short sentences?
- [ ] Everything with an id or a letter called by its name?
- [ ] Every finding at the size the analysis supports — nothing softened by word, label, or placement?
- [ ] Every list, triad, and bold label carrying real structure?
- [ ] Bookended to fit the medium, as principle 9 sets out?

## A second reader

The checklist catches what you can still see. It cannot catch what your own context hides,
because you reread what you meant rather than what you wrote — so run it, then escalate when the
stakes justify a second pair of eyes: anything a third party will read, and anything you have
revised more than twice.

The second reader gets finished work. Before the hand-off, do everything you can check yourself,
and check each claim against its source. A claim you could have checked spends the reader's
attention on your own pass.

Escalating means handing the finished artifact to a reader who has none of your context: a
subagent given the text and its intended seat, and nothing else. What they cannot reconstruct is
what is missing; what they stumble on is what is noise.

Ask them which sentences to cut and why. "Is this clear?" invites agreement and gets it, and
"what's missing?" invites a reader with no context to ask for everything. Add something they ask
for only when it passes the cut test for the artifact's own reader, with what that reader already
holds.

Each of the reader's points you act on is a lesson about how you write. Name the kind of writing
it caught, and look for that kind in the rest of the artifact. Then add it to your own pass for
every later draft this session. A point that only this artifact's subject explains is fixed in
this draft and goes no further.
