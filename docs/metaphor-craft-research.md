# Making fresh metaphors with Gemma: research notes and a first breakdown

**Status:** Started 2026-12-21 by Claude for the Human and Gemini; expanded 2026-12-21 by Gemini with further research, an independent reading of the trial outputs (`rel-roll`, `rel-free`, `rel-roll2` + `a-motion`), and a revised mechanic design. The first trial is `private/trials/metaphor/run_metaphor.py`, separate from the Stage 1 queue in `pilot6-build-decisions.md` §5.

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


---

## Further research (Gemini, 2026-12-21)

This section closes the four gaps flagged above and adds the cognitive, poetic, and computational frameworks that translate directly into code and schema levers for `gemma4:26b`.

### 1. Image schemas beyond force dynamics (Johnson; Talmy; Hampe)

Mark Johnson (*The Body in the Mind*, 1987) defines **image schemas** as recurring, pre-linguistic sensorimotor patterns that bridge concrete bodily experience and abstract thought. Leonard Talmy (1988) formalized one specific slice of them as **Force Dynamics**: an *Agonist* pushing against an *Antagonist* (compulsion, blockage, counterforce, holding firm, giving way).

Cognitive linguists (Johnson 1987; Clausner & Croft; Hampe 2005) emphasize that force dynamics is only **one family** of image schemas. Others carry completely different movement and tone:
- **Space & Containment:** *Container, Full–Empty, Surface, Rim/Edge, Threshold.*
- **Unity & Multiplicity:** *Collection, Merging, Splitting, Part–Whole, Pairing, Thinning/Thickening.*
- **Scale & Axis:** *Near–Far, Center–Periphery, Balance, Tilting, Rising–Sinking.*
- **Process & Rhythm:** *Path, Detour/Diversion, Iteration, Cycle, Matching, Contact, Attraction, Tracing.*

**For us:** Claude's Call 1 prompt accidentally narrowed "relations" to a **Talmy force-dynamics palette** (*push, lean, resist, give way, hold firm*). In the raw trial data, **14 of 17 stretches** across all 5 days turned into *X pushes against Y → Y resists → settles into a wait*—even on a playful theming day. That single upstream funnel is the main engine of the heavy, dramatic register downstream. Giving Call 1 a broader, non-antagonistic schema taxonomy (selected *before* drafting moves) opens gentle, curious, playful, and meandering shapes without asking Gemma to "guess feelings".

- Johnson, M. (1987). *The Body in the Mind: The Bodily Basis of Meaning, Imagination, and Reason*. University of Chicago Press.
- Talmy, L. (1988). *Force Dynamics in Language and Cognition*. Cognitive Science, 12(1), 49–100.
- Hampe, B. (Ed.) (2005). *From Perception to Meaning: Image Schemas in Cognitive Linguistics*. Mouton de Gruyter.

### 2. Domain distance vs. randomness: the dual formula & optimal innovation (Tourangeau & Sternberg; Giora; Bowdle & Gentner; Olson et al.)

*Addresses Gap #3 ("how to keep 'far' from turning into 'random'").*

- **Domain-Interaction Theory (Tourangeau & Sternberg, 1981, 1982):** Empirical metaphor **aptness** does *not* track raw semantic distance. Instead it obeys a dual formula:
  1. **High between-domain distance:** the target and vehicle domains sit far apart in conceptual space (close domains feel literal, trivial, or like a workplace in disguise).
  2. **High within-domain structural similarity:** the chosen moments occupy parallel functional positions *inside* their separate domains ($\text{Target} : \text{Target Domain} :: \text{Vehicle} : \text{Vehicle Domain}$).
  "Far" turns into "random" when between-domain distance is high but within-domain alignment is missing; "far" collapses into cliché when between-domain distance is low.
- **Optimal Innovation Hypothesis (Giora et al., 2004):** Aesthetic pleasure peaks neither at pure familiarity (dead cliché) nor at pure strangeness (unreadable surrealism), but at *optimal innovation*—a fresh twist that still lets the reader recognize a vivid, concrete baseline.
- **The Career of Metaphor (Bowdle & Gentner, 2005):** Novel metaphors are processed by active *structural comparison*, whereas conventional metaphors decay into passive *categorization* (slotting into a tired category word like *"foundation"* or *"machine"*). Handing Gemma an unfamiliar concrete domain forces it out of categorization and back into active comparison.
- **Computational distance via embeddings (Olson et al., 2021, *Divergent Association Task*):** Cosine distance in embedding space tracks divergent association and metaphor originality. Because we already run `nomic-embed-text` locally on CPU, **code** can enforce between-domain distance (scoring candidate domains against the day's work items and recent nights' chosen domains) while **Gemma** supplies within-domain structural alignment.

- Tourangeau, R., & Sternberg, R. J. (1981). *Aptness in metaphor*. Cognitive Psychology, 13(1), 27–55.
- Tourangeau, R., & Sternberg, R. J. (1982). *Understanding and appreciating metaphors*. Cognition, 11(3), 203–244.
- Giora, R., Fein, O., Kronrod, A., Elnatan, I., Shuval, N., & Zur, A. (2004). *Weapons of Mass Distraction: Optimal Innovation and Pleasure Ratings*. Metaphor and Symbol, 19(2), 115–141.
- Bowdle, B. F., & Gentner, D. (2005). *The Career of Metaphor*. Psychological Review, 112(1), 193–216.
- Olson, J. A., Nahas, J., Chmoulevitch, D., Cropper, S. J., & Webb, M. E. (2021). *Naming unrelated words predicts creativity* (Divergent Association Task). PNAS, 118(25).

### 3. Interaction, Conceptual Blending, and the four poetic operations (Black; Fauconnier & Turner; Lakoff & Turner)

- **Interaction Theory (Max Black, 1954, 1962):** A vehicle is not a passive synonym table; its *system of associated commonplaces* acts as a **filter** that highlights some features of the tenor, suppresses others, and reorganizes perception.
- **Conceptual Blending Theory (Fauconnier & Turner, 2002):** Creative metaphors operate as a four-space network: two **Input Spaces** (the day; the living vehicle), a **Generic Space** (the stripped relational shape—our Call 1), and a **Blended Space** where **selective projection** yields *emergent structure* through *composition*, *completion*, and *elaboration* ("running the blend"). Crucially, projection is **selective**, not an exhaustive 1-to-1 checklist.
- **Four poetic operations (Lakoff & Turner, 1989, *More than Cool Reason*):** Poets make metaphors live via:
  1. **Extending** — activating dormant, unused peripheral slots of a source scene (not just its headline action).
  2. **Elaborating** — filling a slot with a hyper-specific, unusual sub-case (*ancient dry bread* rather than generic *dough*).
  3. **Questioning** — letting the scene refuse or complicate a tidy parallel.
  4. **Composing** — superimposing two distinct metaphors in one space (what the Diviner does when two currents meet at one lakeside place).

**For us:** In Claude's Call 2, forcing an exhaustive 1-to-1 `move → becomes` table for every abstract bullet pushed Gemma into strained, clinical biology-textbook correspondences (*"abscission layers"*, *"cell walls"*, *"white blood cells"*, *"chemical signals traveling through the nerves"*—present in **12 of 17** `rel-roll` vehicle replies). By contrast, the trial's best downstream images worked through *elaboration* and *selective projection* (a bruised plum leaking syrup, pebbles turning to ancient dry bread, jelly-like spheres *"not quite fruit, and not quite eggs"*).

- Black, M. (1954/1962). *Metaphor*, in *Models and Metaphors*. Cornell University Press.
- Fauconnier, G., & Turner, M. (2002). *The Way We Think: Conceptual Blending and the Mind's Hidden Complexities*. Basic Books.
- Lakoff, G., & Turner, M. (1989). *More than Cool Reason: A Field Guide to Poetic Metaphor*. University of Chicago Press.

### 4. The objective correlative (T. S. Eliot, 1919)

*Addresses Gap #2.*

In *"Hamlet and His Problems"* (1919), T. S. Eliot defined the **objective correlative** as *"a set of objects, a situation, a chain of events which shall be the formula of that particular emotion; such that when the external facts, which must terminate in sensory experience, are given, the emotion is immediately evoked."*

**For us:** This clarifies the division of labor between Step 2 (Currents) and Step 3 (Diviner):
- Right now, **both** Call 3 and the Diviner's `episode_weave` / `currents_strand` narrate abstract emotional states directly (*"desperate hunger"*, *"frustrated suspension"*, *"layered tension"*, *"holding its breath"*).
- Under Eliot's rule, **external facts must terminate in sensory experience.** Call 3 should hand over concrete physical actions, temperatures, textures, and leftovers from the vehicle—never mood-commentary—and the Diviner should assemble a lakeside *objective correlative* (objects, motions, and a physical trace) so the residents react to what touches their senses rather than to announced "tension".

- Eliot, T. S. (1919/1920). *Hamlet and His Problems*, in *The Sacred Wood*.

### 5. Extended metaphor without restating: megametaphors & metaphor scenarios (Werth; Musolff)

*Addresses Gap #4.*

- **Megametaphor & Text World Theory (Paul Werth, 1994, 1999):** A sustained figurative undercurrent (**megametaphor**) runs across a whole text *without* re-declaring its central thesis; it works through localized **micrometaphors**—small peripheral details, verbs, and textures that belong to the source world and keep the double-vision alive.
- **Metaphor Scenarios (Andreas Musolff, 2006):** Source domains carry dynamic **mini-scenarios**—props, actors, side-effects, leftovers, and next beats—not static nouns.

**For us:** Today, Call 3 writes a 6–9 sentence atmospheric essay (`description` + `movement`), and the Diviner responds by *quoting or summarizing the current's thesis* inside `episode_weave` (*"like a choir holding a single, vibrating note"*, *"like tea steeped too long"*). If Call 3 instead outputs a **compact scenario card**—what physically happens plus 2–3 **peripheral sensory details** (*micrometaphors* / Lakoff-Turner *extensions*, such as *"warm floorboards buzzing underfoot"*, *"a papery rustle"*, *"a smear of flour on a cuff"*) and a concrete **leftover trace**—the Diviner can drop those small physical entailments directly into the lakeside without ever restating the vehicle's headline!

- Werth, P. (1994). *Extended Metaphor—a Text-World Account*. Language and Literature, 3(2), 79–103.
- Musolff, A. (2006). *Metaphor Scenarios in Public Discourse*. Metaphor and Symbol, 21(1), 23–38.

### 6. Poetic craft exercises that translate into pipeline mechanics

*Addresses Gap #1.*

Practical poetry handbooks converge on four named procedures for breaking dead-metaphor grooves, and each maps cleanly onto a code/schema step:
1. **Everyday Activity Lexicon & Controlling-Metaphor Switch-Out** (Addonizio & Laux, *The Poet's Companion*): Before drafting, harvest concrete physical nouns, textures, and small actions from a chosen mundane domain; during revision, force a complete domain swap when a cliché appears. → *Schema step:* harvest 3–4 concrete sensory particulars from the chosen vehicle *before* drafting the scene.
2. **De-Clichéing by Hyper-Specific Substitution** (Steve Kowit, *In the Palm of Your Hand*): Reject general/abstract nouns (*"liquid"*, *"energy"*, *"structure"*) in favor of mundane, tangible, eye-level specifics. → *Prompt & scale rule:* porch-and-pond eye level only; no microscope or textbook vocabulary.
3. **Energy Transfer / Thought-Fox** (Ted Hughes, *Poetry in the Making*): Embody an inner movement as a living creature or natural event moving through a landscape—transferring *kinetic energy and habit*, not static visual resemblance. → *Call 2 focus:* track the *gesture and pace* of the living scene rather than forcing static noun-to-noun equivalents.
4. **Generative Constraints & Associative Leaping** (Kenneth Koch, *Wishes, Lies, and Dreams*; Robert Bly, *Leaping Poetry*, 1972; Jane Hirshfield, *Nine Gates*; Matthew Zapruder, *Why Poetry*): Arbitrary external rules bypass habitual grooves (our rolled far domains and rolled motions are Koch constraints). Bly's *leap* ("dragonsmoke") jumps from concrete ground to distant concrete image *without explaining the bridge*—directly reinforcing why Call 3 and the Diviner must never explain `"just as X, so Y"`.

### 7. Recent LLM metaphor generation research (2021–2026)

- **Cliché homogenization in LLMs (Chakrabarty et al., CHI 2024, *Art or Artifice?*):** Evaluated by professional writers on the Torrance Test of Creative Writing (TTCW), LLM outputs passed 3–10× fewer originality tests than human writing because next-token probability and alignment pull relentlessly toward high-frequency tropes. Naive prompting cannot overcome this; architectural separation and explicit constraints are required.
- **Ground as Chain-of-Thought *before* generation (Shao et al., LREC-COLING 2024, *CMDAG*):** Explicitly articulating the metaphorical **ground** (shared relational bridge) *before* generating the figurative text significantly improves both creativity and aptness over direct tenor→vehicle prompting. This directly supports flipping Call 2's schema order so the mapping/beats precede `the_scene`.
- **Structured cross-domain & visual-sensory elaboration (Chakrabarty et al., NAACL 2021 *MERMAID*; ACL 2023 *I Spy a Metaphor*; recent ACL/EMNLP divergence frameworks):** Breaking dead metaphors requires decoupling domain selection from surface drafting, forcing cross-domain distance externally, and elaborating concrete visual/sensory detail rather than abstract paraphrases.

- Chakrabarty, T., Zhang, X., Muresan, S., & Peng, N. (2021). *MERMAID: Metaphor Generation with Symbolism and Discriminative Decoding*. NAACL 2021. https://aclanthology.org/2021.naacl-main.336/
- Chakrabarty, T., Saakyan, A., Winn, O., Panagopoulou, A., Yang, Y., Apidianaki, M., & Muresan, S. (2023). *I Spy a Metaphor: Large Language Models and Diffusion Models Co-Create Visual Metaphors*. Findings of ACL 2023.
- Chakrabarty, T., Laban, P., Agarwal, D., Muresan, S., & Wu, C.-S. (2024). *Art or Artifice? Large Language Models and the False Promise of Creativity*. CHI 2024.
- Shao, Y., Yao, X., Qu, X., Lin, C., Wang, S., Huang, W., Zhang, G., & Fu, J. (2024). *CMDAG: A Chinese Metaphor Dataset with Annotated Grounds as CoT for Boosting Metaphor Generation*. LREC-COLING 2024, 3357–3366.

---

## Independent assessment of Claude's tested mechanics (Gemini, 2026-12-21)

Close reading of `private/readings/metaphor-trial-raw.md`, `private/trials/metaphor/run_metaphor.py`, and all five `rel-roll2` currents + `a-motion` divinations confirms Claude's headline win—**the blind wall + rolled far domains (`rel-roll`) is a genuine breakthrough**, and stacking it with `a-motion` drops neat order to ~1/10 while letting the day's vehicles supply the happenings' actual material.

It also exposes **six mechanical bugs and structural bottlenecks** in the trial harness that code and schema changes can fix directly:

### 1. Residual leak in `rel-roll2`: Call 1's `move` strings still crossed the wall into Call 3
Claude fixed the `how_it_ended` leak (which carried the Human's name), but `run_metaphor.py` still passed `its_moves: v['the_mapping']`—each item of which contains **both** Call 1's raw `move` string and Call 2's `becomes` string—into Call 3. As a result, **3 of 17 `rel-roll2` currents still leaked work words**:
- Ep 3 (*frogspawn*): *"from a singular, internal **fix**"* (from `move: "one small fix is applied"`)
- Ep 4 (*rock pool*): *"began as **automated**, pulsing hits"* (from `move: "automated pulses against the system"`)
- Ep 5 (*bruise*): *"as fluids gather and **security layers** form"* (from `move: "security layers being laid down"`)

**Code fix:** Strip `move` completely before Call 3; pass **only** the vehicle's own beats (`becomes`) and Call 2's mapped ending. Call 3 never sees a single word emitted by Call 1.

### 2. The heavy/dramatic register starts in Call 1 (Force-Dynamics trap)
Because `SHAPE_SYSTEM` offers an almost exclusively force-dynamic verb list (*push, lean, resist, give way, hold firm*), **14 of 17 stretches** in Call 1 defaulted to `"pushes against"` / `"resists"` / `"tension"` / `"weight"`—even on Day 1 (theming). Downstream, Call 2 and Call 3 had to force gentle domains into high drama: *"a household going to sleep"* became *"a massive, cooling weight... pressing harder against the walls"*; *"moss after rain"* became *"crushing weight of falling droplets"*.

**Code + schema fix:** Add a schema-first **movement-family** classifier in Call 1 (drawn from Johnson's non-force image schemas: *gathering/sorting, wandering/browsing, tuning/tinkering, snag-and-detour, handing-on/clearing, sudden-shift*) placed **before** `the_pattern`, paired with non-antagonistic relation verbs (*drift, pair, peel back, trade, nudge, loosen, stray, echo, thin out, spill, nestle*). Also add a code-side leak check on Call 1's patterns against the day's step-1 terms + a short generic tech-word blocklist, retrying once by naming the exact offending phrase.

### 3. Call 2's schema order is inverted, and 1-to-1 exhaustive mapping triggers textbook jargon
In `run_metaphor.py`, Call 2 writes `the_picture` **before** `the_mapping`, violating both `gemma-tuning-guide.md` (schema order steers generation) and Shao et al. (ground-first CoT). Worse, requiring a strict 1-to-1 `move → becomes` for every abstract step pushed Gemma into clinical, biology-textbook metaphors in **12 of 17 `rel-roll` vehicle replies** (*"abscission layers"*, *"cell walls"*, *"mycelial"*, *"microbes"*, *"capillary"*, *"white blood cells"*, *"chemical signals traveling through the nerves"*, *"embryos"*, *"larvae"*, *"tannins"*, *"gluten"*).

**Schema + prompt fix:**
- Reorder Call 2: `candidates` → `chosen` → `sensory_palette` (3–4 concrete eye-level sights/sounds/smells/touches from the chosen place—Addonizio & Laux) → `beats` (3–4 selective turning points in the vehicle's world, including how the scene ends—Fauconnier & Turner selective projection, not exhaustive 1-to-1 line copying!) → `the_scene` (2–3 sentences written *from* those beats) → `leftover_trace` (one small physical residue or `null`).
- Keep scale strictly **porch-and-pond eye level** (what a hand, ear, nose, or eye meets without a microscope or textbook).

### 4. The domain pool is unstratified, stormy-skewed, and contains disguised workplaces
Claude's 34 domains skew toward storms and bodily injury (*fever*, *bruise*, *cold in a chest*, *river in flood*, *gusty wind*, *wave breaking*, *after a storm*), include workplace-adjacent setups (*a kitchen on a feast day* immediately became *"chef"*, *"stations"*, *"timer"*, *"override"*; *bread dough* became *"working complex layers"* and recurred twice), and lack dryly silly, homely, or quietly eerie domains matching `seed.md`. Rolling 3 candidates flatly from one bucket lets a light stretch draw 3 grim domains.

**Code fix:**
- Expand to ~60–80 domains in a dedicated prompt file (`prompts/metaphor-domains.toml`), tagged by **register** (`light_playful`, `quiet_homely`, `lush_strange`, `weather_tide`, `slow_change`) and **realm** (`creature`, `plant_fungi`, `water_air`, `domestic_everyday`, `sound_light`).
- **Stratified rolling:** Each stretch's 3 rolled candidates must span 3 different realms, and code matches/counterbalances register against Call 1's movement family and strength (e.g., guaranteeing at least 2 light/homely/strange options for light or meandering stretches, and never rolling 3 heavy/stormy domains together).
- **Multi-night cooldown** (5–7 nights) so chosen domains don't repeat across a week.
- **CPU embedding distance guard (Tourangeau & Sternberg / DAT):** Optionally check rolled candidates with local `nomic-embed-text` against the day's work nouns and the prior night's chosen domains, re-rolling any candidate that lands too close.

### 5. Call 3's schema manufactures dominance prose and bloated abstract moods
`TELL_SYSTEM` introduces every current as *"a weather, a drift, a relief, a snag, a turning"*, includes a required `strength` field asking *"which it overrode, sat beside, or gave way to"* (pure dominance framing), duplicates the arc across `description` (4–6 sentences) and `movement` (2–3 sentences), and uses the JSON key `unresolved` (which pulls Gemma toward suspense even when nullable). The Diviner ignored the dominance prose and absorbed the abstract mood adjectives (`heavy`, `tension`, `suspended`, `rhythmic`) straight into every weave.

**Schema fix (Eliot + Werth + Musolff):** Reshape Call 3 from an atmospheric essay into a **compact Metaphor Scenario Card** (still JSON, strictly blind to Call 1):
- `name`: 2–4 concrete words from inside the scene (noun/action, not abstract mood).
- `what_happens`: 2–3 crisp sensory sentences following the scene's beats (temperature, texture, sound, pace; zero named emotions or `"tension"`/`"suspension"`).
- `small_details`: 2–3 peripheral concrete details from the scene (Werth's *micrometaphors* / Lakoff-Turner *extensions*—props and side-effects the Diviner can weave into the lakeside without repeating the headline noun).
- `left_behind`: one concrete physical trace or unfinished small thing, or `null` when it passed cleanly (replaces `unresolved`).
- Drop `strength` (the dominance paragraph) and drop `intensity` from Diviner-facing output.

### 6. Downstream in the Diviner: why `rel-roll2` + `a-motion` still hit 5/5 stock weaves and ~50% fork endings
In `rel-roll2` (`a-motion`), **5 of 5 weaves** still contained `heavy`, **4 of 5** `tension`, **3 of 5** `layered`, and **2 of 5** `caught between X and Y` / `suspended`. Two structural causes:
1. Upstream Call 3 flooded the Diviner with `tension`/`suspended`/`heavy` prose (fixed by #2 and #5 above).
2. Asking `episode_weave` to synthesize 3–4 currents at once triggers Gemma's default `"caught between A and B"` summary template, and `OPEN_NEW` in `run_stage1.py` still literally lists `"or a question about what they saw"`, which brings back `"The question of whether… or…"`.

**Code + schema fix (for Wave B1 / A3):**
- Anchor the weave in one concrete dusk observation first (`first_noticed` or an evening-air opening that starts from a physical detail of the lakeside rather than summarizing every current as a pair of opposing forces).
- **Optional code-driven Composing (Lakoff & Turner):** Instead of handing all 3–5 currents in an undifferentiated pile where the loudest two win, consider having code roll/assign 1–2 specific currents to each fresh beginning (so quieter, playful currents reliably drive happenings too).
- Remove `"question"` completely from `what_it_leaves_open` and frame it purely as an Eliot-style findable physical trace (scent, crumb, wet track, snag, sound that stopped, small leftover).

---

## Revised breakdown (proposed for next trial)

| Step | Sees | Hidden by code | Code push | Key schema order |
|---|---|---|---|---|
| **1. Shape** *(Generic Space)* | Day's step-1 items | — | Leak check against day terms + tech-word list (1 retry naming exact phrase) | `item_ids` → `movement_family` (non-force image schemas) → `the_pattern` (3–5 short moves) → `how_it_ended` → `scale` (`passing` / `steady` / `wide`) |
| **2. Vehicle** *(Domain Selection + Blending)* | Bare patterns + 3 stratified rolled far domains per pattern | Day's items, names, tools | Stratified domain rolls (3 realms, register-balanced, cooldown, optional CPU embedding distance check) | `candidates` (3) → `chosen` → `sensory_palette` (eye-level) → `beats` (3–4 selective vehicle turns + scene ending) → `the_scene` (2–3 sentences) → `leftover_trace` (`string \| null`) |
| **3. Scenario Card** *(Currents)* | Chosen scene, `sensory_palette`, `beats`, `leftover_trace` **only** | Day's items **AND** Call 1's `the_pattern` / `how_it_ended` / `move` | Strict blind wall (only vehicle-world text enters) | `told_as` → `name` (concrete) → `what_happens` (2–3 sensory sentences) → `small_details` (2–3 micrometaphor details) → `left_behind` (`string \| null`) |
| **4. Diviner** *(Objective Correlative)* | Shuffled scenario cards (optionally 1–2 code-assigned per happening) + world state | All step-1 & Call 1 material; `scale`/`intensity` | Rolled `temper` (`kind`), rolled `motion` (`how_it_moves`), rolled seed `theme`; novelty log on CPU | Concrete evening anchor → `episode_weave` → per happening: `kind` → `where` → `how_it_moves` → strands → `what_begins` → findable physical trace |


---

## Growing the domain deck over months: tools, generative options, and seasonal decks (Gemini, 2026-12-21)

No drop-in open-source library builds voice-safe, eye-level far-domain metaphors, because existing NLP metaphor tools focus on detection (`MelBERT`, `FrameBERT`), benchmarks (`VUA`, `TroFi`), or *conventional* conceptual metaphors (`MetaNet`). Three lightweight ideas fit our staged architecture:

1. **Offline corpus-seeded expansion (recommended for long-term play over runtime grammars):** Rather than generating template strings at runtime via a Tracery grammar—which tends to repeat structural shapes (*"[liquid] cooling in [vessel]"*) and lose quirky micro-narratives (*"two crows arguing politely over a shiny walnut"*)—use Darius Kazemi's public-domain [`corpora`](https://github.com/dariusk/corpora) (birds, herbs, fabrics, weather, everyday objects) as raw seeds for an offline generation pass, then deduplicate near-twins with local CPU `nomic-embed-text` and skim-audit once. That scales `prompts/metaphor-domains.toml` from 90 → ~300–400 bespoke, non-formulaic domains with zero runtime complexity or tone drift.
2. **Seasonal / phenological decks (`seasons` tag):** Tag entries in `prompts/metaphor-domains.toml` with an optional `seasons` list (default `["any"]`, or subsets of `["spring", "summer", "autumn", "winter"]`). Code gently boosts (e.g., 2× weight, never hard-excluding `"any"`) domains matching the current season of the incoming day packet—giving the world a subtle, year-long phenological drift (frost, embers, migrating geese → fiddleheads, snowmelt, apple blossom → clover, warm stone, cicadas → blackberries, woodsmoke, curling leaves) without ever writing calendar dates into `world/` story files.
3. **Staged order:** Keep the curated 90-domain TOML clean for Wave C1 and Pilot 7 (with optional `seasons` supported/ignored cleanly in the loader if added), then run an Option B `corpora`-seeded expansion + seasonal weighting once Pilot 7 confirms which realms and registers sing best in live episodes.
