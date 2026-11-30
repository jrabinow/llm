# Encode intent, not inventory — and state it positively

An artifact meant to be read later is a **rendering of an intended reality**: the reader
reconstructs that reality from what you wrote. This holds for anything authored, even
**a short story.** Whatever is present in the artifact but *not part of the intended
reality* corrupts the reconstruction.

---

## 1. Inventory instead of intent — a decaying snapshot of external state

Most systems already have an authoritative source of truth for their *current state* —
the running environment, the database, the code itself. Copy that state into a secondary
artifact (IDs, addresses, counts, versions, statuses) and you start a clock: when the
source changes, the copy is silently wrong and a reader acts on the stale value.

- If the source of truth already holds it → **reference it, don't transcribe it.**
- Write what the source *can't* hold: design, rationale, trade-offs, the why.

Instances:
- **Docs / wiki** — the design and reasoning; defer to the console/CLI for live IDs and addresses.
- **Code comment** — the why the code can't show; a comment with no why to carry is deleted.
- **Commit / PR** — why the change, not a restatement of the diff.

---

## 2. Negation instead of assertion — the residue of a correction

When a draft is corrected, the fix is to **replace the wrong content with the right
content.** The overcorrection is to append the *negation* of the wrong content, leaving a
ghost of the version that was cut.

Fiction shows it in its purest form — there the text *is* the reality, with no external
source to blame. Say a draft has the party riding north, and the correction is: *they
didn't go north, they went to the coast.* Two ways to apply it:

- **Right** — rewrite the passage so they ride to the coast. In the finished story, the
  northern route simply never existed; there is nothing to say about it.
- **Wrong (the overcorrection)** — leave the scene as written and bolt on a denial, "they
  did not ride north," or have a character remark on not having gone that way.

The wrong version reads fine to *you*, because you remember the earlier draft. To the
reader — who never saw a northern route — it is a line ruling out a possibility they
never entertained: a signpost pointing at a place the story never goes. It does two kinds
of damage:

- It **relitigates a question that was already settled.** The choice was decided in the
  edit; the denial drags it back onto the page and asks the reader to adjudicate a case
  they were never party to. The artifact should show the verdict, not replay the trial.
- It **foregrounds the very thing removed** — "don't picture an elephant." Negation
  spotlights its object, so the cut road ends up more vivid than the one actually taken,
  and the reader is left reading your correction instead of the story.

Why it happens: being told "not X" primes you on X, and writing "not X" *feels* like
acknowledging the note. (For an assistant especially, there is a pull to visibly comply
by referencing the correction.) But the reader wants the corrected reality — not proof
the note was processed.

Same shape in every medium:
- **Docs** — "The live AWS environment is the source of truth," not "Terraform is *not*
  authoritative, never treat it as…"
- **Code comment** — why the code is as it is, not "don't change this back to X" or why a
  reviewer's point was taken; that answer goes in the reply.
- **Commit / ticket** — the intended end state, not a narration of the dead ends.
- **Reply** — the corrected answer, not a recap of the wrong turn that preceded it.

### Intended negation vs residual negation

This is **not** "never write a negative." Fiction is exactly where that matters: "She did
not look back" is a powerful line, because the *not-doing* is a deliberate act that
carries meaning in the intended reality. That negation belongs. So does a technical
warning that names a genuine, tempting pitfall ("allow the endpoint SG, not the client
CIDR — the client CIDR never appears here"). What does *not* belong is a negation that is
merely the shadow of your edit.

The test: **would this exist if the piece had been written correctly the first time?**
If yes, it's intended — keep it. If it exists only because of a correction, it's residue
— cut it, and make sure the positive content it was standing in for is actually there.

---

## 3. Announcing intent instead of enacting it

An artifact should *embody* its intent, not describe it. Sentences that tell the reader
what the artifact is, is for, or is careful *not* to be — "This page describes the model,
not an inventory," "This section covers the why, not the how," "The following is a
high-level overview" — are commentary on the rendering, not part of the rendered reality.
They fail twice: they are redundant (if the content is right, its nature is self-evident),
and the "X, not Y" form drags the negation of facet 2 back in. Enacting the intent is
"show, don't tell" applied to the artifact's own purpose, and the announcement usually means
the content underneath isn't yet carrying its weight.

Naming the *subject* is fine ("The production VPC, us-west-2"). Narrating the *document*
("This page documents the design of…") is the tell — cut it and let the content begin.

---

## 4. Enumeration instead of definition — a boundary you didn't mean to draw

Facet 1 is inventory standing in for intent about *state*. This is inventory standing in for
intent about *scope*.

**A list of examples doesn't sample the scope, it defines it.** Every case you name makes the
unnamed ones look deliberately excluded — the reader takes the list as the edge of the set,
because why else would you have stopped there. State the rule; reach for an example only where
one resolves a genuinely ambiguous edge.

This one is invisible from the inside, because each item on the list is individually true and
relevant. The damage is done by implication, not by noise, so the cut test in
[[communicating-effectively]] waves it through: each item looks like one the reader would miss. A
longer list reads as more thorough while scoping more narrowly.

The tell: an artifact whose scope is a rule, but whose rule is only recoverable by
generalising from the examples underneath it.

---

## 5. Adjacent subject instead of this one — a true paragraph in the wrong document

Facet 4 is scope of a *rule*. This is scope of a *document*. Every document has a subject, and
content that asks the reader to accept a **neighbouring** subject belongs in its own home however
true it is.

This one survives the cut test in [[communicating-effectively]]: without the passage, the reader
would misread the claim it supports, which is exactly why it stays. The claim had already drifted
off the subject, so the test grades the drifted claim rather than the document.

The tell: justifying a claim requires explaining a second domain, or the passage would need its own
heading in a different document to make sense.

---

## 6. Offloading instead of finishing — your task handed to the audience

Facet 5 is content whose *subject* belongs elsewhere. This is *work* that does: the artifact
carries a job you owed, addressed to whoever happens to read it.

The question is whose task it is, not whether you may address the reader. An artifact may
legitimately ask, where the asking is its purpose or serves the reader's own decision — an RFC
invites comment, a review request puts a real design choice to a reviewer. What does not belong
is a task that was yours, handed over because the audience was in front of you while the person
who set it was not. Take it to them; the artifact carries the answer that comes back, not the
request that went out.

This is easy to miss because the sentence reads as candour. Naming a gap is the honest move —
to your principal. Published to an audience, the same words convert your unfinished work into
theirs, somewhere declining is conspicuous and every later reader inherits it. The cost falls
hardest on volunteers, who can least afford to refuse.

The tell: I could not finish this, so I wrote down who might.

---

## The test — any artifact, any medium

1. Is this volatile state with an authoritative source? → reference it, don't copy it.
2. Am I stating the durable *why* / the intended reality — or restating what's already shown?
3. Am I asserting the truth, or inscribing the negation of something I just removed? →
   assert; delete the ghost.
4. Is this sentence about the *subject*, or about the *document*? → if it's about the
   document, cut it.
5. Am I defining the scope, or listing cases and hoping the edge is inferred? → state the rule.
6. Am I still on this document's subject, or drifted into a neighbouring one? → give the neighbour
   its own home.
7. Is the artifact carrying a task that was mine? → finish it, or take it to whoever set it; the
   artifact keeps the answer, not the request.
