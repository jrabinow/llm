# Encode intent, not inventory — and state it positively

An artifact meant to be read later is a **rendering of an intended reality**: the reader
reconstructs that reality from what you wrote. This holds for anything authored — a
config file, a doc or wiki page, a commit message, a runbook, a ticket, **a short
story.** Whatever is present in the artifact but *not part of the intended reality*
corrupts the reconstruction. Two kinds of corruption recur, and both feel like diligence
while doing the opposite.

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
- **Code comment** — why the code is as it is, not a paraphrase of what it plainly does.
- **Commit / PR** — why the change, not a restatement of the diff.

---

## 2. Negation instead of assertion — the residue of a correction

The sharper, more universal failure. When a draft is corrected, the fix is to **replace
the wrong content with the right content.** The overcorrection is to append the
*negation* of the wrong content, leaving a ghost of the version that was cut.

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
- **Code comment** — why the code is as it is, not "don't change this back to X."
- **Commit / ticket** — the intended end state, not a narration of the dead ends.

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
and the "X, not Y" form drags the negation of facet 2 back in. Trust the content — enact
the intent, don't caption it. It is "show, don't tell" applied to the artifact's own
purpose, and the tell is usually a sign the content underneath isn't yet carrying its
weight.

Naming the *subject* is fine ("The production VPC, us-west-2"). Narrating the *document*
("This page documents the design of…") is the tell — cut it and let the content begin.

---

## The test — any artifact, any medium

1. Is this volatile state with an authoritative source? → reference it, don't copy it.
2. Am I stating the durable *why* / the intended reality — or restating what's already shown?
3. Am I asserting the truth, or inscribing the negation of something I just removed? →
   assert; delete the ghost.
4. Is this sentence about the *subject*, or about the *document*? → if it's about the
   document, cut it.

Pairs with `aporia.md`: name the boundary as a fact, and state it once.
