# Gemma 4 (`gemma4:26b`) Tuning Guide

Empirical lessons from our live pilots, controlled replays, and close readings of `gemma4:26b` in this engine. **Read this before proposing prompt edits, schema changes, or pipeline tweaks for Gemma.**

Related docs: [post-pilot-tuning-plan.md](post-pilot-tuning-plan.md) · [pilot6-tuning-plan.md](pilot6-tuning-plan.md) · [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) · [pilot6-build-decisions.md](pilot6-build-decisions.md)

**Stance before tuning anything (the Human's):** turning the PC's activity (building, troubleshooting, tidying) into moods, themes and dynamics is an **interpretive move, not a neutral one**. The currents, the Diviner's strands and the seed's themes are signs; the day is their referent. A building picture can pull hard without being natural to the activity, so intervene where each interpretation is made, never by changing or hiding the day, and never describe a register as what the day "really was". See [pilot6-build-decisions.md §5.1](pilot6-build-decisions.md).

---

## 1. Core Principles (Observed on `gemma4:26b`)

### Gemma is fairly deterministic and fills every open box
`gemma4:26b` does not easily "leave a prominent box blank" or wander off its highest-probability groove on prose advice alone. Whenever a schema puts a required or salient field in front of it, Gemma treats filling that field as an obligation—and its output tends to lock tightly onto whatever concrete imagery sits highest in its prompt.
- **Observed in Pilot 6:**
  - Every `venus_currents` item required a 5-sentence `unresolved` paragraph asking what remained tense and what it would press against next; Gemma faithfully turned even smooth completions and breakthroughs into looming, heavy, tectonic weight—which cascaded through the Diviner, journals, sheets, and Storyteller into a single heavy register.
  - Because `parting_gesture` appeared on every Opening turn, housemates who stayed in The Study still filled it with departure gestures (`"As they turned to leave..."`).
  - Putting `world_knowledge` ahead of `developing_notes` caused first-night impressions to land in `world_knowledge` before reaching `world_hunch`; putting `append_experience` ahead of `start` deepened notes well, *but* also caused Gemma to hallucinate a note ID when active notes were `[]` and to graft an unrelated companion's scene onto an existing relationship note.
  - Recording a specific Episode 1 tableau in `regard` and repeating it across `ways` turned those sheet fields into a deterministic script that Octopus and Inkblob re-enacted three nights running.
  - A `null` escape in a schema gets used (1 live night, C2 night 1 — a lead): a prompt allowing `null` "so the episode can be held" was taken on a first night where nothing could catch it.
  - Named places out-pull unnamed drifts (C3, 30 openings across 5 nights, 15 with hints): printing a wandering hint with the nearby known place in bold read as a heading for that place, so 0 of 15 hint openings wandered past the edge; every reply named a known place.
  - Some worn words are Gemma's own, and taking them out of the prompt does not take them out of the reply (4 residents, 2 tries each way): with `"heavy"` nowhere in a night 1 prompt, tired residents still wrote it about four times in an opening and first round, the same as with it there. Two other changes left it just as common (9 saved moments each): a rolled thing to pay attention to, with its own field, and new voice descriptions. Memory adds to it: residents' journals and places handed the word back up to 7 times on night 2 and up to 12 on night 3 (`p7-c2b`). A trimmed word can also return under a new name (C1b, 10 days / 20 happenings): `"rhythmic"` turned up in almost every happening after earlier heavy framing was trimmed.
- **Design rule:** Prefer **stripping back complexity** and **making boxes safe to fill** over layering more negative prose rules. Make tonal-pressure fields optional (`string | null`), put softer staging buckets (`set_aside`, `developing_notes`) ahead of permanent standing fields, have code silently ignore or strip harmless fills when inapplicable (e.g., same-place `parting_gesture`, stray `related_residents` tags in `3f28703`), and fix tonal or spatial gravity wells at their **earliest upstream source** (like `venus-currents.md`) rather than fighting symptoms downstream.

### Structure and mechanics beat prose rules
Telling Gemma in prose to change a deep habit rarely moves behavior on its own; changing the *shape* of the operations, schema, or code defaults moves it immediately.
- **Worked:** Splitting bundled edits into separate explicit operations (`start` / `append_experience` / `set_status` in Track B & Track C), putting a classification field ahead of prose (`kind` before `text` in G6), and enforcing hard floors/lifecycle rules in code (2-episode trait floor in Test 5; code fading of unseen phenomena in Test 4).
- **Code decides what is reachable; the model chooses what fits** (C3, 2 samples of night 2 — small sample): showing the Narrator the neighbour lists and asking it to judge reachability made it invent a route rule on one sample and allow the move on the other.
- **A place named only to be left behind needs its own field** (2 real cases before `left_behind`; 8 trial lines run twice after): `"past the edge of X"` kept X in `fitting_places` in 2 of 2 real cases before `left_behind` existed, and in 0 of 16 trials after.
- **Shared reaches relay words across places** (1 test night — a lead): 3 uses of `"velvet"` in the Diviner's text became 15 in first-contact tellings because one `woodland_air` scent reached three places every round. Code now sends only `edge` on carrying reaches (`woodland_air`, `freshwater`) outside the home place (`CARRYING_REACHES` in `tools/venus_reach.py`); still to verify in later nights.
- **Did not move:** Asking the Diviner to leave emotion to residents or vary happening kinds via prose alone (Track A A2, D1a prompt line), removing quoted forbidden forms (Test 1 / G3), or adding an impermanence metaphor without code-side removal (Test 2 / G4).

### Closing one outlet pushes material sideways ("conservation of material")
When you block or narrow one field without giving valid material a dedicated home—or an inert discard sink—Gemma moves the same content into the nearest open field.
- Removing `world_knowledge` from resident developing notes caused tentative hunches to flood onto standing sheets as one-night `"can"` laws and doubled `"When X, you Y"` traits while notes collapsed (`bc-baseline` vs `pilot5`).
- Adding the 2-episode trait gate cleared scripts off sheets, but single-night startles and world impressions leaked into `world_knowledge`, `known_places`, and `emergent_traits`-tagged notes (Test 5).
- **Rule of thumb:** Follow the [leak-triage protocol](post-pilot-tuning-plan.md#leak-triage): give discardable items an inert `set_aside` sink, give genuinely useful recurring patterns their own explicit bucket/tag (e.g., world hunches), and use code-side read framing where valid entries sound overly rule-like.

### Operation friction decides whether a capability gets used
- **High-friction edits get skipped.** In Test 5, confirming an existing sheet line required retyping the whole line via `revise` (which also conflicted with *"never retype untouched items"*). Across 5 episodes and 6 residents, confirmation happened **0 times** despite at least 7 clear opportunities—while text-free `append_experience` on notes was used readily.
- **Low-friction defaults win over retirement ops.** When touching an aging item, Gemma defaults to `revise` rather than `fade`—even when its own experience text says *"superseded"* or *"remains quiet"* (`bc-baseline`). Prefer explicit, low-friction operations (like text-free `attach_experience`) and code-managed retirement where possible.

### Schema field order steers generation
Ollama's schema-constrained JSON fills properties in schema order. Whatever Gemma writes first locks in its commitment, and later fields rationalize it.
- Putting `kind` before `text` in Pass 1 helped Gemma stop recording spent one-night phenomena before it even drafted them (Test 4).
- Putting `status` before `evidence_quote` caused Gemma to choose `"shown"` first, fail to find a quote, and copy the entry's own text from the numbered list on retry (Test 3).
- Putting `kind` after `name` in the Diviner turned `kind` into a post-hoc menu label pasted onto unchanged eerie events (D1a replay).
- **Watch `episode_weave` in the Diviner:** Because `episode_weave` is generated first, any heavy/structural framing Gemma writes there (*"structural anchoring..."*) can lock in the tone of both happenings below before they are drafted. Agents tuning Diviner variety should watch whether `episode_weave` needs to be softened, reordered after `happenings`, or removed.
- **Rule of thumb:** Place classification, evidence, or duration fields **before** titles, statuses, or prose fields, and verify the emitted key order in raw replies.

### Rolled cues must be core, schema-first parts of the task
A code-rolled creative cue loses to stronger imagery elsewhere in the prompt if it is tucked away as a prose aside without its own schema slot.
- **Observed in `p6-divvar2`/`p6-divvar3`:** `flavour` (rolled tempers) and `approach` (rolled approaches) were injected as a single sentence ~300 lines above the `happenings` instructions with **no JSON field** (and `approach` was contradicted by the prompt's own free-choice line lower down). By contrast, `world` gave its rolled seed corner a schema-first `begins_from` field, and `tellings` (`p6-a1-lens`) placed the rolled list at the bottom of the user prompt with a `told_as` field.
- **Concrete vs. abstract hypothesis (open—retest cleanly):** Even under weak framing, concrete things/states (*found curio*, *pocket of warmth*, *unfinished errand*, vivid seed details) broke through more often than abstract literary maneuvers (*a small trade*, *a soft hand-off*, *a borrowed season*). Confirm whether that gap is a real Gemma limit or an artifact of buried/contradicted prompting once all rolled cues are elevated into core schema-first fields.
- **Design rule:** Give any code-rolled variety cue explicit instructions in the core task block, remove any conflicting free-choice prose, give it an early JSON schema field so Gemma commits to it before drafting prose, and avoid overloading one happening with competing rolls that collide or dilute each other.
- **Confirmed on live rounds** (brief 39 replays, 8 saved rounds, 1 try each — small sample): a rolled line with no field to answer it was passed over (0 moves; 7 of 8 replies never mentioned it). With two fields (`from_elsewhere`, then `do_i_follow`), all 8 answered and 1 followed.
- **Confirmed on Diviner rolls** (C1 and C1b, 10 days / 20 happenings each): rolled concrete tempers (`kind`), motions (`how_it_moves`), and distinct starting places landed in every happening; concrete motions moved the happening's shape where abstract approaches and static doorways did not.
- **Magnet scenes and choice bias** (C1, 10 days; deck runs 1 and 2, 30 days each — 90 and 94 cards): offered three far scenes, Gemma picks some every time they roll (in C1, one hearth-embers scene won 3 of 3; in deck run 1, 29 of 90 cards repeated earlier scenes, with four returning at 7 nights right as the 6-night cooldown ended). Choice is not driven by list order (C1 split 12/11/13 across shuffled positions). Recent-use weighting (30-night window, 0.25 factor, deck run 2) raised distinct scenes from 61 to 69 and cut repeats to 25 of 94, but magnets still won when offered. Choice leans toward scenes with a clear mover and toward creature and domestic scenes (deck run 1: creature 1.34×, domestic 1.28×, plant/fungi 0.63×, sound/light 0.62×; deck run 2 after allowing mid-motion endings: plant/fungi doubled to 22 cards / 1.32×, while sound/light fell to 9 of 75 / 0.36×). Views and distant sounds with no mover are passed over (0/10, 0/9, 0/8) even when seasonally boosted.

### Field definitions overpower general style and tense rules
A general bullet saying *"write in the past tense"* loses every time to a field definition that calls a field *"lasting discoveries, recurring patterns"* (`world_knowledge`) or *"what you actually do with them"* (`ways`), or to an example written in the opposite tense (Test 5). Make the field definition, the rule bullet, and every worked example agree on tense and voice.

### Write all Gemma-facing language in the tone of the world
Every prompt, field definition, section heading, block label, turn cue, and retry message that reaches `gemma4:26b` colors how it writes. Check `world/worldbuilding/seed.md` (*Vibe and Tone*) before drafting or editing any model-facing text: keep the voice aligned with the world's tactile, dusk-lit, damp, quietly strange—and occasionally dryly silly—register, cozy without being saccharine and eerie without being hostile.
- **No clinical, textbook, courtroom, detective, or ledger phrasing—not even in narrow labels, headings, or retry errors.** Prefer concrete lakeside language (*"its damp wood, stone, water, warmth, scents, small creatures, and quiet habits"*, *"if tonight changed how it sits, looks, or behaves"*, *"odd lakeside detail"*, *"familiar reflexes from the starting sheet"*) over dry mechanical phrasing (*"environmental phenomenon"*, *"local processes"*, *"state shifted"*, *"physical alteration"*, *"structural trace"*, *"witness"*, *"physical clue"*, *"built-in species startles"*). Never copy dry phrasing forward just because an older label used it—warm it up whenever you touch it.
- **Say what to reach for instead of quoting what to avoid.** Describe the sensory, lived-in thing you want rather than quoting worn clichés or mechanical jargon to ban them (keep `"never"` for true privacy and canon boundaries).
- **Self-audit every Gemma-facing draft before handing it off:** Read every block label, heading, cue, and retry line aloud as a prompt reaching `gemma4:26b` and strip any remaining engineering, spec, or meta-code phrasing (like *"code carries them straight into play"*) before finishing.
- **Avoid flattening the strangeness into plain pastoral weather** when steering away from over-dramatic or teleological habits—leave room for quiet alienness, cosmic/gothy atmosphere, odd correspondences, and small curiosities alongside earthy, lived-in detail. Never overcorrect against an existing pattern in prose: the goal is wider range, not scrubbing the seed's soul (and heavy negative rules can reinforce the very pattern you name).

### Write a prompt someone could follow with no other context (the Human's method, 2026-12-22)
**Real before-and-after wording, with results: [prompt-worked-examples.md](prompt-worked-examples.md).** Include it in every wording brief for Gemini.

Reached after several rounds of a judge prompt that neither the Human nor Gemma could follow. Four abstract fields became two plain ones. **Tested once on saved scenes:** with one comparison pair per line it found both clear returns in 2 of 2 tries, and its one-sentence reasons made the weak matches easy to spot. The same words over a list of earlier comparisons missed both clear returns in both tries, so the layout still matters.
1. **Open with what the task is for:** how this part of the world works, in a sentence or two, and what the answer sets in motion. The model can then fill small gaps sensibly by itself.
2. **Say what it is looking at,** and what each kind of input is for.
3. **One job per call.** Ask the one question that decides something. If a call needs several judgements, split it.
4. **Decide first, then explain.** A plain `yes` or `no`, then one sentence on what it saw, only if yes. Asked for a connection first, Gemma found one nearly everywhere, because it fills every box. The sentence is also how we see what Gemma is seeing. In the day-showing-through reading (12 clean pieces, one try each, and 3 retold pieces, four tries each), it left 11 of the 12 clean pieces alone and caught all 3 retold pieces every time, though it missed one technical phrasing 4 of 4 times and once matched a figurative phrase to a device name on a shared word.
5. **Say what most answers will be** ("most pairs will have no connection, and that is fine").
6. **Name things a stranger could point at.** Cut words that need our design history: *carries across*, *likeness*, *lived out*, *turns toward*.
7. **Test it on a person first.** Give the whole prompt, in context, to the Human before any GPU time. If a line needs explaining, change the line, not the explanation.

### Give it a fact to work out, not a quality to convey (cold checks, 2026-12-22; small samples)
Gemma works out the details of a decided fact well. Asked to convey a quality, or how something "turns toward" someone, it falls back on its usual sensory habits (damp, velvet, weight, blurred edges).
- **Worked:** "this creature is one of your own kind", "what they likened it to is now really there", a borrowed body given in place of the resident's own.
- **The nouns in the prompt win.** With "the rug" printed twelve times, telling Gemma to write something other than the rug failed in every sample. With the word left out, the same prompt gave amber resin, solidified moonlight and glowing silt.
- **Reusable prompt nouns come back** (small trial, takes-it-up wording): `"pocket"` and `"weight"` in the prompt returned as `"weightless pocket"` voids; removing reusable nouns varied the replies.
- **Vivid cards pass on their objects** (C1 vs C1b, 10 days / 20 happenings each): when step 2's cards were object-rich and included `told_as` and `left_behind`, the Diviner placed the card's props into the lakeside and copied `left_behind` into `what_it_leaves_open` across most C1 happenings. Cutting the Diviner's cards to `name`, `what_happens`, and `small_details` (hiding `told_as` and `left_behind`) cut prop borrowing to 3 of 20 happenings in C1b (each time from the card named in `woven_into_the_currents`), though `what_it_leaves_open` became almost always a small physical trace rather than a question.
- **An ordinary action can explain away a strange destination** (small trial — a lead): naming an impossible destination beside an ordinary act was read as staying put; wording alone only partly fixed it.
- **Choosing a new noun is not enough while the old one is in view.** Three residents met one mist. Asking Gemma to pick another thing first, from the resident's own life or from rolled far places, failed in nearly every sample: it picked one, then wrote "The mist is a damp veil". Giving it more of the character sheet did not help either.
- **Separate calls helped (first probe, 9 texts):** one call finds the thing, and the next is given it as fact and never sees the original word. It worked where the first call found a real thing (a drifting ghost-shape, the house's breath) and failed where it found a quality of the original ("velvet shroud"). The Diviner's vehicle step works the same way.
- **A place that is humid and enclosed tends to become a lung** (5 of 6 samples in the unnamed version across rounds 2 and 3, 1 of 3 in the plain one). The word is not in the input: it is Gemma's own habit.
- **Contradicting lines cancel out.** "Name it plainly" lost to two softer lines saying to hold back. Have code show one or the other.

### To change what something appears as: literal thing, then bare structure, then new form
Gemma redescribes whatever literal thing it can see. To get a new form that still holds the original's relationships, use separate calls with a wall between them:
1. **One call sees the literal thing** and writes only what must stay true however it appears: a shape of movement, or a relationship. No objects, places or names. Test: could the line be just as true of something completely different?
2. **The next call sees only that structure** and works out what it is now. The literal thing is left out of its input, name included.
- **Proven for the currents** (`currents-shape.md`, then `currents-vehicle.md`, then `currents-telling.md`): the stock pictures went and each day got its own. Work words in the shape call's patterns did not reach the vehicle or telling text on any of the 10 C1 days (nor in C1b). Any field that carries first-call words past the wall brings the original back (`the_mapping` did). In deck run 2 (30 days, 94 stretches) and C1b (10 days), giving the shape call open or mid-motion endings and having the vehicle call write sensory particulars and turns before the scene widened endings so about half stopped mid-motion instead of settling.
- **World building needs the same shape.** With the literal place and the invention in one call, a glasshouse became "the breathing greenhouse", and "relationships" came back as contact between surfaces ("the humid air and the Cat's whiskers").
- **What every other question in the system is for:** `docs/why-each-question.md`. Traced by agents from the record; it says how sure each reason is.
- **What each world-building question is for, and what was tried:** `docs/worlding-why-each-question.md`. Read it before cutting one; an answer no later step reads may still be doing its job.
- **World building, first tests with the Human's wording (one run a version):** naming a place's relationships in one call and letting them meet a resident's own in the next carried neighbours, companions and care into the place. What helped: a `how_you_know` field before each answer; 3-5 or 4-6 sentences instead of 1-2; telling a field to build directly on the one before; showing linked things by their relationships, not their descriptions. What stayed vague: a closing summary ("a fragile sanctuary"). Asking it to gather its own strongest lines, and naming which answers to draw on, worked better.
- **To check for leaks without a word list:** let a fresh call guess what the text is about and point to what gave it away.
- **Say what the task is before asking for fields:** what the material is, who reads the answer, and what each kind of input is for. The Human could not follow field instructions given without this.

### Complex imagination comes from small, ordered steps (the Human's synthesis, 2026-12-24)
Gemma can do imaginative work it could not do in one go when the work is broken into small steps that carry it there. The literal thing, bare structure, new form chain above is one case. These are the general principles, with what we saw when a place's lines had to become things in the Octopus's own world (a hammock as kelp, not a hammock described without its name).

1. **Too many fields in one reply thin out the writing.** Quality, specificity and imagination all drop. Break a long block into pieces and give each piece its own pass.
2. **Given a list, Gemma tends to write one thing for each item.** So how the material is cut into lines decides what gets made. If each line must be handled alone, give each its own slot in the reply: asked only in words, Gemma merged neighbouring lines in 6 of 6 tries.
3. **It works through the fields in order, so order is a scaffold.** Each answer becomes the ground for the next. Use that to walk Gemma to something it would not reach directly. Asked what a hammock becomes, it wrote *"a suspended, braided pendulum"*. Asked first how the hammock's relationships would translate into a kelp forest's world, and then what the thing would become, it wrote kelp.
4. **Say directly what you want it to do.** Many failures are only this. Gemma had chosen "a kelp forest" and then ignored it, because nothing told it to make the thing from what it chose.
5. **Say directly how to do it.** Name the steps, and name the earlier answer each step builds on.
6. **When it needs supplied material, say what the material is, what it is for, and what to do with it.** This includes answers from earlier passes.
7. **Absence helps creative leaps.** Choose what each pass does *not* see. Whatever stays in view gets redescribed, including Gemma's own earlier images: a basin it once called *"a bright, reflective eye"* stayed an eye in all nine runs that could see that answer or ones built on it.
8. **The pass around a question changes which question gets answered.** How a pass is framed, and what else is in it, turns Gemma's attention. Move a question to another pass, or give it a pass of its own, and Gemma may answer a different question, even though its words have not changed.
   - **What we saw:** `how_it_holds_there` asks how a relationship holds in an octopus's own life. Beside the questions that name relationships, it was answered about octopuses and the sea. The same words were then moved to a pass that said its job was how things reach *this* Octopus's body, and that also held the character sheet and the original description. All 29 answers became about the resident's character (*"a collector of oddities and a seeker of order"*).
   - **What brought it back:** taking out that framing and the extra material. The question then worked in three positions: inside the first pass, beside the body questions, and alone.
   - **In practice:** when a question moves, reread the whole pass as Gemma will meet it. Ask what the opening says the job is, what the nearby questions are about, and what the material invites it to talk about. If good answers go flat, check these before rewriting the question.

**The evidence.** One place (ten lines), one resident, mostly one try a version, judged by close reading. Things, happenings and other residents are untested.

| Lines in one pass | Every earlier answer in view | Only four earlier answers in view |
|---|---|---|
| 1 | 4-6 of 10 transformed | 9-10 |
| 2 | 1-2 | about 10 |
| 5 | 0 | 9-10 |
| 10 | about 0 | 0: every line became ordinary garden furniture |

**A not understood oddity: pairs.** With only four earlier answers in view and no world introduction, two lines in a pass did worse than one or five. About 8 of 10 lines became things (one: 9-10, five: 10), and about 6 were given invented labels (one: 1, five: 0): a slow drip became *"a 'Resonant Leak'"*, where one and five both gave a warm vent. One try each, so it may be chance. Threes and fours are untried. One line in a pass is the default, for its fuller detail.

The ten-line run with less in view also had no world introduction. The number of fields for each line stayed the same, so here withholding did more than splitting: five lines held once there was less to look at. Bigger batches gave shorter, plainer answers, and the pieces in a batch began to refer to each other (one line's puddle was disturbed by the next line's ripple).

### Data comments are invisible to models
`tomllib` strips `#` comments when loading `.toml` character sheets and config files. Any visual or behavioral boundary models must respect (such as Inkblob emitting no light or glow) must live inside actual loaded data fields, never only in `# Note:` comments.

### Examples act as templates and menus
- **A list of ways to answer inside a field's wording becomes the answer** (`meanwhile` in `resident-round.md`; 9 saved rounds, 2 tries for each new wording). Asked how the mood sits, *"holding steady, deepening, or shifting"*, nearly every reply opened *"My calm deepens, turning into a heavy…"*, whichever resident it was and whatever else was changed. The Human's plain question, *"how does your mood feel in your body"*, ended it: "deepens" in 0 of 18 replies, and each body answers in its own way (*"my claws unsheathing and retracting into the soft peat"*). When every resident frames things alike, read the field's own wording first.
- Worked examples get copied closely—use strictly fictional, non-canon details and placeholder IDs (`<supplied-note-id>`, never `note-001`, which caused a live hold when Gemma tried to revise a nonexistent `note-001`).
- Lists of quoted adjective examples (such as 7 happening-kind labels) become a rotation menu that Gemma cycles through mechanically without changing the underlying event (D1a). Prefer concrete event shapes in prose over quoted label menus.
- Naming a worn word or negative pattern to ban it can prime it, *but* removing quotes alone does not fix structural pressure (see §2, G3).

### A director's list of banned words made no clear difference (36 saved pages, 2026-12-27; a count, not a trial)
A director step was asked *"which words would never occur to them?"*, and answered with words to avoid in every one of the 28 replies checked (rounds 7 to 9). Did those words stay off the writer's page?

**What we found**
- **Most of the banned words were never coming.** 40 of the 47 that could be compared (*"engine"*, *"machinery"*, *"lantern"*) were on no page either way, banned or not.
- **The few that were likely did not clearly drop.** Going by pages where they were not banned, about 5 of the 47 should have turned up. 3 did. That gap is too small to tell from chance.
- **What was dropped:** the question, because its answers took up notes in every reply. We have not tested whether pages read better without it.

**How it was counted.** Plain code with no model in it: `trials/count_banned_words.py`, in the private story-machinery folder beside the saved replies (`--list` prints every word). It reads rounds 6 to 9 and changes nothing.
1. For each page, take its own director's `writing_guidance`. Collect the words in quotation marks that follow *never use*, *avoid*, *never say*, *not use* or *would never*, stopping at *instead*, *, but*, a semicolon or a dash. Bans written without quotation marks are missed.
2. Look for each word at the start of a word on that page, so *"heavy"* does not count *"heavier"*, and *"engine"* does count *"engines"*.
3. Find the comparison pages: same creature, same moment, a different director who did not ban that word.

| | Banned word on the page |
|---|---|
| All bans, on their own page | 4 of 65 (6.2%) |
| Bans with a page to compare, on their own page | 3 of 47 (6.4%) |
| The same words where they were not banned, each ban weighted once | 10.5%, which is 4.9 of 47 expected |
| The same words where they were not banned, all pages pooled | 42 of 361 (11.6%) |

The expected number is the sum, over the 47 bans, of (comparison pages with the word ÷ comparison pages). Nearly all of it is four words: *"vibration"* (banned 3 times, kept twice, 2.1 expected), *"heavy"* (banned once, kept, 1.0), *"grinding"* (banned once, gone, 0.9) and *"wood"* (banned once, gone, 0.8).

**Read it carefully.** Every comparison is the Axolotl's, and most are one moment. The same page serves as a comparison for many words, so the 361 are not separate pieces of evidence. The pooled row overstates the gap, because words with many comparison pages count for more; use the weighted one. A real test would run the same moments with and without the question.

### Leaning into a favourite word can open the writing up (the Human's observation, 2026-12-27; one page, not a finding)
- A director step, asked for guidance on one creature's voice, named one of Gemma's favourites among words to reach for (*"'thrum,' 'steady,' or 'heavy'"*). The page that leaned into it was the best of three from the same instructions: short lines, a sound standing on a line by itself, sentences that lengthened as the feeling changed.
- The range was in sentence shape, breaks and images, not in the number of different words: by count it was in the middle of the three, and it repeats *"thrum"* on purpose. The other two directors also gave *"heavy"* (three and four times), so the word alone does not explain it. In the better one it came with a feeling that moves toward the thing (*"a pulse you want to lean into"*).
- So a worn word is not always a fault to be stripped out. Look first at whether it is doing something in the moment.

### Physical duration vs. subjective salience (do not mix them)
- **Physical duration (`gone_in`) works well for outward world state (`world_entries`)**: Gemma judges *"how long does this physically last?"* (`seconds_or_minutes` / `by_dawn` / `a_few_nights` / `until_changed`) much more reliably than abstract editorial boundaries, letting code route transient events to `set_aside` automatically.
- **Never apply physical-duration gates to resident sheets or `developing_notes`.** A 3-second flash or sudden kindness vanishes physically in moments, yet can legitimately change a resident's `regard`, spark a `world_hunch` or `relationship_updates` note, form a belief in `world_knowledge`, or add a learned shape to `form_vocabulary`. Resident fields are governed by *subjective salience and recurrence*, kept fluid through belief framing, past tense, and code-side read framing.

### Avoid brittle verbatim-quoting proxies for relevance
Asking Gemma to prove an entry was seen by copying an exact substring from a noisy episode slice (`entry_checks`) checks *transcription* rather than *relevance*: harmless paraphrasing or case slips burn retries (Test 3, `test4-g6-fixed`, `section17-world` Ep 3), while unrelated verbatim lines pass—and saving raw quotes into `experiences` leaks forward-looking Diviner prose into history. Prefer low-friction, past-tense `attach_experience` operations where leaving an absent entry untouched is the default.

### Verify-call resending is normal Gemma behavior
When asked to preview and verify staged edits, Gemma routinely re-sends already-staged operations verbatim. Any verify loop must absorb identical resends as confirmations (logged, not fatal) while still catching changed edits to a staged target.

### Retry messages must name items by text and show the way out
- Never refer to reply items solely by array index (`append[7]`): Gemma confused an append position with a 1-based list number and overwrote an unrelated standing entry (Test 2, Episode 5). Name items by their own text.
- Always show the full offending string (don't truncate before the error, e.g., a trailing `"..."`), name the exact prompt heading where valid material lives, and offer the safe fallback (`not_shown`, `set_aside`, or empty list) explicitly.

---

## 2. What We Tested and Ruled Out (Do Not Re-Try Alone)

| Idea tested | Result on `gemma4:26b` | Decision |
|---|---|---|
| **G3: Removing quoted forbidden forms** (Test 1) | Surface-only shift. Dropped `"can"` in some places by turning one-night impressions into *firmer* present-state facts (*"The lake has been replaced by..."*) and drained remaining hunches out of notes onto sheets. | **Not adopted.** Structural outlets and belief/read framing matter more than deleting quotes. |
| **G4: Tide-line metaphor alone** (Test 2) | Inert. Kept nearly the same entries as baseline because the metaphor made "the tide" responsible for removal while no code removed anything, and *"heavy enough to stay"* didn't filter in a world where the Diviner calls everything *"heavy"*. | **Not adopted alone.** Only fits as light flavor alongside G6, where code is the tide. |
| **Single-pass World Chronicler** (Track B V1 & V3) | Inflated `open_mysteries`, kept either/or binaries, never produced themes, and tripped on `world_entries` indexing while juggling 5 boxes at once. | **Rejected.** Keep two sequential world passes (`record` → `growth`). |
| **Raising Diviner temperature to `1.0` or `1.1` + `min_p = 0.05`** (Ep 3, 6 samples; `p6-divvar2/minp`) | No clear gain over `0.8`. Higher temperature and `min_p` kept the same locking/settling/pulsing shapes, Study monitor leaks, and portentous framings. | **Keep default `0.8`.** Address variety structurally (upstream inputs, core schema-first rolls, map/sky/turns). |
| **First-pictures discard sink** (`p6-divvar2/firsts`) | Backfired. Asking Gemma to list its first 2–3 obvious images before going elsewhere put those exact images into context, and Gemma rehearsed them in the happenings. | **Do not use** a "list what to avoid first" sink on Gemma. |
| **Blocking continuity checks** (`pilot5` + rehearsals) | Narrator continuity checks repeatedly compared rounds *within* an episode (`quote_found: false`) rather than against established records and flagged legitimate multinatural beats. | **Keep `log_only`** for both `diviner_conflict_policy` and `narrator_conflict_policy`. |
| **Ollama repetition penalties** (`repeat_penalty`, etc.) | Act only within a single reply (not across episodes) and risk damaging schema-constrained JSON. | **Do not use** for cross-episode repetition; use D5 measures + prompt/framing levers instead. |

---

## 3. Evaluation and Testing Discipline

- **Close reading always governs; metrics only point.** `tools/venus_measures.py` uses narrow pattern heuristics to surface passages worth reading. Never treat a lower count as proof a problem is solved, and never tune prompts to push a count down (Test 1 dropped `"can"` while making laws stricter; D1a varied kind labels while keeping identical eerie events).
- **Single-sample variance is wide.** Identical Pass 1 prompts produced noticeably different folding, keeping, and dropping choices across `pilot5`, `bc-baseline`, and `test1-g3`. Treat small single-run diffs as noise; look for consistent directional shifts across several entries or multiple samples.
- **Replays cannot test feedback loops.** Chronicler and Diviner replays reuse saved `pilot5` outputs, so they measure *what one role writes on fixed inputs*, never whether a cleaner record changes what a live Diviner writes next night or how residents respond in live rounds. Always follow selective replays with a short fresh multi-night run before judging loop-breaking fixes.
- **Try the old wording again before crediting the new one.** *"Light-bearers"* looked like a wording fault until the old wording was run three more times and gave the wanted *"a sequence of lights"* in two of them. The replacement did no better.
- **Test one variable at a time** (staged). Use `venus_replay.py chronicle --passes world|resident --reuse bc-baseline` to isolate the changed group cheaply before running a full episode.
- **Use a consistent `num_ctx` across all calls in a run.** Changing `num_ctx` between pipeline stages forces Ollama to reload the model and can exhaust system commit memory on long runs. Disable Ollama context truncation and shifting.
- **Cap output tokens on constrained JSON calls.** Uncapped schema-constrained replies can occasionally loop until context fills; keep the output token cap and bounded retry in `call_ollama`.
