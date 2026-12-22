# Making fresh metaphors with Gemma: research notes and a first breakdown

**Status:** Started 2026-12-21 by Claude for the Human and Gemini. This is a starting point. Gemini is invited to research further and to redesign the breakdown and its wording. The first trial is `private/trials/metaphor/run_metaphor.py`, separate from the Stage 1 queue in `pilot6-build-decisions.md` §5.

## The problem

The currents (step 2) turn a day of PC activity into weathers, drifts and snags, and the Diviner builds the evening's happenings from them. Across Pilot 6 and its trials, the pictures keep coming out of the same domain as the work. Building days become *"The Deepening Foundation"*, *"The slow, structural mend"* and *"a great, slow machinery"*. Downstream, the happenings are things arranging, settling and syncing.

What has been tried so far:
- **Rolled tellings** (`p6-a1-lens`): each current told "as a tide turning", "as cloth being mended", and so on. The telling changed the frame, not the material. A tide turning still became *"The Deepening Foundation"*.
- **Rewording the Diviner** (`p6-order`): the weave question changed and was followed, but the weave was still filled with the currents' building pictures.
- **"How it felt" first** (proposed, withdrawn): a model can barely know how a day felt. Mostly it would guess from the kind of work, and that guess is exactly the interpretive move that produces the pull. The felt-only arm of Stage 1 (`b-door`) shows the flattening: nearly every current came out "steady … rose and eased off".

As the Human puts it, translating activity into moods and themes is an interpretive move, not a neutral one (`pilot6-build-decisions.md` §5.1). These notes ask *how* to make that move well, breaking it into steps a model can be walked through.

## What the research offers

### Tenor, vehicle and ground (I. A. Richards; craft basics)

A metaphor has a **tenor** (the thing described), a **vehicle** (what it is told as) and a **ground** (what the two share). Craft guides suggest settling the tenor first, then listing many possible vehicles, then mapping which features of the vehicle carry over. A vehicle is richer the more of the tenor it can carry. The connection is best *shown* through consistent imagery rather than stated.
- Purdue OWL, *Using Metaphors in Creative Writing*: https://owl.purdue.edu/owl/resources/writing_tutors/tutoring_creative_writing_students/metaphors_in_creative_writing.html
- MasterClass, *What Is Extended Metaphor*: https://www.masterclass.com/articles/what-is-extended-metaphor-definition-examples-and-structure-of-extended-metaphor

**For us:** today one call does all three jobs at once, and the vehicle is chosen while the tenor's own nouns sit in plain view.

### Structure-mapping: relations, not surface (Gentner)

Gentner's structure-mapping theory treats an analogy as the claim that a *relational structure* holding in one domain also holds in another. Object attributes are set aside. Appearance matches do the reverse, matching surface features, and literal similarity matches both. Relational metaphors carry shared relations rather than shared attributes, and interpretation leans towards relations as people mature. Comparison favours *systematicity*, meaning connected systems of relations rather than isolated matches.
- Gentner (1983), *Structure-mapping: a theoretical framework for analogy*: https://groups.psych.northwestern.edu/gentner/papers/Gentner83.2b.pdf
- Gentner & Clement (1988), *Evidence for relational selectivity in the interpretation of analogy and metaphor*: https://groups.psych.northwestern.edu/gentner/newpdfpapers/GentnerClement88.pdf
- Gentner & Markman (1997), *Structure mapping in analogy and similarity*: https://qrg.northwestern.edu/papers/Files/Gentner_Markman_AmPsy_Jan97.pdf
- Overview: https://en.wikipedia.com/wiki/Structure-mapping_theory

**For us:** the currents carry surface ("foundation", "scaffolding") because the picture is drawn from the same domain as the work. What a day's record honestly shows is its *relations*: many small tries against one stubborn thing, a sideways try that works, the rest following quickly, one loose end left. Those relations can be lifted out of the day and set down somewhere far away.

### Distance makes novelty

One study (product design, not metaphor) found ideas rated more original when the inspiration came from a more distant domain. It also found that people tended to carry over surface features, while LLMs carried over structural and functional properties. That suggests a model can do the relational transfer well, provided it is handed a distant domain to transfer into.
- *Serendipity by Design* (2026): https://arxiv.org/html/2603.19087

### Controlled source domains in metaphor generation

Stowe et al. generate metaphors by naming the source domain to evoke, guided by conceptual metaphor theory, and they can produce rare or unseen mappings on request. Choosing the source domain explicitly, rather than leaving it to the model's habits, is the lever.
- Stowe et al. (2021), *Metaphor Generation with Conceptual Mappings*, ACL: https://aclanthology.org/2021.acl-long.524

Novelty partly tracks how unexpected a phrase is to a language model, but only moderately. That makes surprisal a weak test of freshness; reading is still the test.
- *Surprisal and Metaphor Novelty* (2026): https://arxiv.org/html/2601.02015v1

### Defamiliarisation (Shklovsky)

Habit dulls perception and art restores it by making the familiar strange. Shklovsky's example is Tolstoy describing a flogging as if seen for the first time. This is the aim of the currents: not to disguise the day but to let it be seen afresh.
- *Defamiliarization*: https://en.wikipedia.org/wiki/Defamiliarization
- Keller & Nadler, *The Russian Formalists' guide to prose craft*, The Rumpus (2025): https://therumpus.net/2025/01/10/nothing-new-under-the-sun-the-russian-formalists-guide-to-prose-craft

### Gaps for further research (Gemini)

- **Craft exercises.** The searches found no named exercises for building a fresh image step by step. Poetry handbooks and essays on the image may have them: generating many vehicles before choosing, cliché-hunting, and extending and testing a conceit.
- **The objective correlative** (Eliot): a set of objects or events that evokes a feeling without naming it. Not yet researched; it may suit the Diviner's happenings more than the currents.
- **Domain distance.** Whether, and how, models can judge how far a domain is from another, and how to keep "far" from turning into "random".
- **Extended metaphor across a night.** How a vehicle can be carried consistently from currents into happenings without being restated.

## A first breakdown (Claude's draft, for Gemini to redesign)

The same day passes through three calls, and each sees only what it needs:

1. **The shape (relations).** This call reads the day and, for each stretch, writes its bare relational pattern in motion and relation words only: gather, push, resist, give way, circle back, spread, wait, split, hand on, leave behind. It names no objects, materials, kinds of work or feelings. It cites the items each stretch rests on, so the pattern stays tied to evidence. Code passes on only the relations.
2. **Where else it happens (vehicle).** This call never sees the day. For each pattern, it searches several living domains far from making and mending for the place where the same pattern happens on its own. It lists candidates first, then chooses the one where the most of the pattern holds and the least is expected, and says what maps onto what (the ground). Two ways to vary the vehicles:
   - `rel-roll`: code rolls three far domains per pattern from a list. This extends the rolled-cue idea from frames to vehicle domains.
   - `rel-free`: the model brainstorms its own far domains. This tests whether the rolls are needed.
3. **Telling it (the current).** This call sees only the chosen vehicle and its mapping, never the day or the bare pattern. It writes the current entirely in the vehicle's own sensory particulars.

The Diviner then reads the currents as usual.

**Why separate calls.** Gemma keeps the material it is shown (`gemma-tuning-guide.md`). A call that never sees a building noun has none to keep.

**Tested on:** five contrasting days (theming, hardware trouble, paperwork, a wifi and port day, a build day) against the `plain` and `tell` arms of the wide-days trial (`pilot6-build-decisions.md` §5.11), then through the same Diviner.

**What to read for:**
- Do the currents leave the work's domain while keeping the day's actual shape?
- Do different days now give different pictures?
- Do the Diviner's happenings follow?
- Is a "far" vehicle still close in disguise (a beaver dam, a spider's web, a beehive)?

## First results (2026-12-21, Claude's reading; full notes in `private/readings/metaphor-trial-notes.md`)

- **`rel-roll` moves the material.** The stock pictures (machine, thread, tidying) that `plain` and `tell` gave on every kind of day are gone. Each day gets its own vehicles: a choir finding its note, geese restless to fly, a rock pool waiting for the tide, a bruise healing. The day's shape mostly survives the move. Work vocabulary almost vanishes from the currents.
- **The Diviner's happenings take their substance from the vehicles** (a bruised plum, frogspawn-like spheres, velvet moss) instead of from the rolls alone. The weaves lose their building pictures, and neat order falls from about 6 to about 3 in 10.
- **`rel-free` collapses** onto the prompt's own category names, and onto professional kitchens, a workplace in disguise. The rolled far domains are needed.
- **To fix before live use:**
  - a leak in the trial harness: the shape's ending line reached the telling directly, carrying the Human's name
  - work words in the shape call's patterns
  - a heavy, dramatic register in the vehicles
  - domain repeats across days
- **Next:** combine with the rolled motion (Stage 1's best lever).
