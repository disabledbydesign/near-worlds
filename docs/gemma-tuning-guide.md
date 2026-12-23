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
- **Design rule:** Prefer **stripping back complexity** and **making boxes safe to fill** over layering more negative prose rules. Make tonal-pressure fields optional (`string | null`), put softer staging buckets (`set_aside`, `developing_notes`) ahead of permanent standing fields, have code silently ignore or strip harmless fills when inapplicable (e.g., same-place `parting_gesture`, stray `related_residents` tags in `3f28703`), and fix tonal or spatial gravity wells at their **earliest upstream source** (like `venus-currents.md`) rather than fighting symptoms downstream.

### Structure and mechanics beat prose rules
Telling Gemma in prose to change a deep habit rarely moves behavior on its own; changing the *shape* of the operations, schema, or code defaults moves it immediately.
- **Worked:** Splitting bundled edits into separate explicit operations (`start` / `append_experience` / `set_status` in Track B & Track C), putting a classification field ahead of prose (`kind` before `text` in G6), and enforcing hard floors/lifecycle rules in code (2-episode trait floor in Test 5; code fading of unseen phenomena in Test 4).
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

### Rolled cues must be core, schema-first parts of the task (provisional—confirm in next test)
A code-rolled creative cue loses to stronger imagery elsewhere in the prompt if it is tucked away as a prose aside without its own schema slot.
- **Observed in `p6-divvar2`/`p6-divvar3`:** `flavour` (rolled tempers) and `approach` (rolled approaches) were injected as a single sentence ~300 lines above the `happenings` instructions with **no JSON field** (and `approach` was contradicted by the prompt's own free-choice line lower down). By contrast, `world` gave its rolled seed corner a schema-first `begins_from` field, and `tellings` (`p6-a1-lens`) placed the rolled list at the bottom of the user prompt with a `told_as` field.
- **Concrete vs. abstract hypothesis (open—retest cleanly):** Even under weak framing, concrete things/states (*found curio*, *pocket of warmth*, *unfinished errand*, vivid seed details) broke through more often than abstract literary maneuvers (*a small trade*, *a soft hand-off*, *a borrowed season*). Confirm whether that gap is a real Gemma limit or an artifact of buried/contradicted prompting once all rolled cues are elevated into core schema-first fields.
- **Design rule:** Give any code-rolled variety cue explicit instructions in the core task block, remove any conflicting free-choice prose, give it an early JSON schema field so Gemma commits to it before drafting prose, and avoid overloading one happening with competing rolls that collide or dilute each other.

### Field definitions overpower general style and tense rules
A general bullet saying *"write in the past tense"* loses every time to a field definition that calls a field *"lasting discoveries, recurring patterns"* (`world_knowledge`) or *"what you actually do with them"* (`ways`), or to an example written in the opposite tense (Test 5). Make the field definition, the rule bullet, and every worked example agree on tense and voice.

### Write all Gemma-facing language in the tone of the world
Every prompt, field definition, section heading, block label, turn cue, and retry message that reaches `gemma4:26b` colors how it writes. Check `world/worldbuilding/seed.md` (*Vibe and Tone*) before drafting or editing any model-facing text: keep the voice aligned with the world's tactile, dusk-lit, damp, quietly strange—and occasionally dryly silly—register, cozy without being saccharine and eerie without being hostile.
- **No clinical, textbook, courtroom, detective, or ledger phrasing—not even in narrow labels, headings, or retry errors.** Prefer concrete lakeside language (*"its damp wood, stone, water, warmth, scents, small creatures, and quiet habits"*, *"if tonight changed how it sits, looks, or behaves"*, *"odd lakeside detail"*, *"familiar reflexes from the starting sheet"*) over dry mechanical phrasing (*"environmental phenomenon"*, *"local processes"*, *"state shifted"*, *"physical alteration"*, *"structural trace"*, *"witness"*, *"physical clue"*, *"built-in species startles"*). Never copy dry phrasing forward just because an older label used it—warm it up whenever you touch it.
- **Say what to reach for instead of quoting what to avoid.** Describe the sensory, lived-in thing you want rather than quoting worn clichés or mechanical jargon to ban them (keep `"never"` for true privacy and canon boundaries).
- **Self-audit every Gemma-facing draft before handing it off:** Read every block label, heading, cue, and retry line aloud as a prompt reaching `gemma4:26b` and strip any remaining engineering, spec, or meta-code phrasing (like *"code carries them straight into play"*) before finishing.
- **Avoid flattening the strangeness into plain pastoral weather** when steering away from over-dramatic or teleological habits—leave room for quiet alienness, cosmic/gothy atmosphere, odd correspondences, and small curiosities alongside earthy, lived-in detail. Never overcorrect against an existing pattern in prose: the goal is wider range, not scrubbing the seed's soul (and heavy negative rules can reinforce the very pattern you name).

### Write a prompt someone could follow with no other context (the Human's method, 2026-12-22)
Reached after several rounds of a judge prompt that neither the Human nor Gemma could follow. Four abstract fields became two plain ones. **Tested once on saved scenes:** with one comparison pair per line it found both clear returns in 2 of 2 tries, and its one-sentence reasons made the weak matches easy to spot. The same words over a list of earlier comparisons missed both clear returns in both tries, so the layout still matters.
1. **Open with what the task is for:** how this part of the world works, in a sentence or two, and what the answer sets in motion. The model can then fill small gaps sensibly by itself.
2. **Say what it is looking at,** and what each kind of input is for.
3. **One job per call.** Ask the one question that decides something. If a call needs several judgements, split it.
4. **Decide first, then explain.** A plain `yes` or `no`, then one sentence on what it saw, only if yes. Asked for a connection first, Gemma found one nearly everywhere, because it fills every box. The sentence is also how we see what Gemma is seeing.
5. **Say what most answers will be** ("most pairs will have no connection, and that is fine").
6. **Name things a stranger could point at.** Cut words that need our design history: *carries across*, *likeness*, *lived out*, *turns toward*.
7. **Test it on a person first.** Give the whole prompt, in context, to the Human before any GPU time. If a line needs explaining, change the line, not the explanation.

### Give it a fact to work out, not a quality to convey (cold checks, 2026-12-22; small samples)
Gemma works out the details of a decided fact well. Asked to convey a quality, or how something "turns toward" someone, it falls back on its usual sensory habits (damp, velvet, weight, blurred edges).
- **Worked:** "this creature is one of your own kind", "what they likened it to is now really there", a borrowed body given in place of the resident's own.
- **The nouns in the prompt win.** With "the rug" printed twelve times, telling Gemma to write something other than the rug failed in every sample. With the word left out, the same prompt gave amber resin, solidified moonlight and glowing silt.
- **Choosing a new noun is not enough while the old one is in view.** Three residents met one mist. Asking Gemma to pick another thing first, from the resident's own life or from rolled far places, failed in nearly every sample: it picked one, then wrote "The mist is a damp veil". Giving it more of the character sheet did not help either.
- **Separate calls helped (first probe, 9 texts):** one call finds the thing, and the next is given it as fact and never sees the original word. It worked where the first call found a real thing (a drifting ghost-shape, the house's breath) and failed where it found a quality of the original ("velvet shroud"). The Diviner's vehicle step works the same way.
- **A place that is humid and enclosed tends to become a lung** (5 of 6 samples in the unnamed version across rounds 2 and 3, 1 of 3 in the plain one). The word is not in the input: it is Gemma's own habit.
- **Contradicting lines cancel out.** "Name it plainly" lost to two softer lines saying to hold back. Have code show one or the other.

### To change what something appears as: literal thing, then bare structure, then new form
Gemma redescribes whatever literal thing it can see. To get a new form that still holds the original's relationships, use separate calls with a wall between them:
1. **One call sees the literal thing** and writes only what must stay true however it appears: a shape of movement, or a relationship. No objects, places or names. Test: could the line be just as true of something completely different?
2. **The next call sees only that structure** and works out what it is now. The literal thing is left out of its input, name included.
- **Proven for the currents** (`currents-shape.md`, then `currents-vehicle.md`, then `currents-telling.md`): the stock pictures went and each day got its own. Any field that carries first-call words past the wall brings the original back (`the_mapping` did).
- **World building needs the same shape.** With the literal place and the invention in one call, a glasshouse became "the breathing greenhouse", and "relationships" came back as contact between surfaces ("the humid air and the Cat's whiskers").
- **World building, first tests with the Human's wording (one run a version):** naming a place's relationships in one call and letting them meet a resident's own in the next carried neighbours, companions and care into the place. What helped: a `how_you_know` field before each answer; 3-5 or 4-6 sentences instead of 1-2; telling a field to build directly on the one before; showing linked things by their relationships, not their descriptions. What stayed vague: a closing summary ("a fragile sanctuary"). Asking it to gather its own strongest lines, and naming which answers to draw on, worked better.
- **To check for leaks without a word list:** let a fresh call guess what the text is about and point to what gave it away.
- **Say what the task is before asking for fields:** what the material is, who reads the answer, and what each kind of input is for. The Human could not follow field instructions given without this.

### Data comments are invisible to models
`tomllib` strips `#` comments when loading `.toml` character sheets and config files. Any visual or behavioral boundary models must respect (such as Inkblob emitting no light or glow) must live inside actual loaded data fields, never only in `# Note:` comments.

### Examples act as templates and menus
- Worked examples get copied closely—use strictly fictional, non-canon details and placeholder IDs (`<supplied-note-id>`, never `note-001`, which caused a live hold when Gemma tried to revise a nonexistent `note-001`).
- Lists of quoted adjective examples (such as 7 happening-kind labels) become a rotation menu that Gemma cycles through mechanically without changing the underlying event (D1a). Prefer concrete event shapes in prose over quoted label menus.
- Naming a worn word or negative pattern to ban it can prime it, *but* removing quotes alone does not fix structural pressure (see §2, G3).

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
- **Test one variable at a time** (staged). Use `venus_replay.py chronicle --passes world|resident --reuse bc-baseline` to isolate the changed group cheaply before running a full episode.
- **Use a consistent `num_ctx` across all calls in a run.** Changing `num_ctx` between pipeline stages forces Ollama to reload the model and can exhaust system commit memory on long runs. Disable Ollama context truncation and shifting.
- **Cap output tokens on constrained JSON calls.** Uncapped schema-constrained replies can occasionally loop until context fills; keep the output token cap and bounded retry in `call_ollama`.
