# Telling a Multinatural Story from Sealed Simulation Logs: Research Notes

**Status:** Started 2026-12-21 for the Human, paired with [storyteller-design-plan.md](storyteller-design-plan.md). Mirrors the research-to-mechanics approach of [metaphor-craft-research.md](metaphor-craft-research.md). **Not yet implemented**; Reviewed 2026-12-21: exact-assembly is checked, one citation is corrected and two sources are added (marked below); revisions to the design are in the plan's §9.

---

## The problem

Our episode engine (`venus_narrator.py` + sealed resident turns) already produces vivid, voice-distinct, embodied prose inside each resident's private transcript and journal. Yet the legacy omniscient Storyteller (`chronicler.story`) collapsed those distinct multinatural realities into a single rushed third-person summary across all rooms—sanding down every creature's voice and missing the whole point of a perspectival world.

The Human's redesign direction ([story-machinery.md](story-machinery.md) and [storyteller-design-plan.md](storyteller-design-plan.md)) shifts the Storyteller to:
1. **One resident's sealed POV at a time**, rotating across episodes in close first person (`I`).
2. **Multi-episode catch-up**, picking up after that resident's last POV turn and revisiting an earlier shared moment *only* when seeing it from this vantage adds something new or is needed for narrative continuity.
3. **Copy-paste around verbatim resident prose** (with narrow, diff-logged copy-editing rather than reauthoring or flattening), weaving 1–2 unhurried paragraphs around existing lines using Narrator and resident context blocks.

These notes synthesize three research areas—**2A. Computational Narrative & Story Sifting**, **2B. Narratology, Multi-POV Craft & Non-Human *Umwelten***, and **2C. LLM Multi-Pass Fiction & Anti-Flattening**—and map each directly into code, schemas, and prompts for `gemma4:26b`.

---

## 2A. Computational Narrative, Story Sifting & Modular Stitching

### 1. Curationist emergent narrative & story sifting (James Ryan; Max Kreminski)

In *Curating Simulated Storyworlds* (2018), **James Ryan** diagnosed the central paradox of emergent narrative simulations: autonomous worlds generate rich, surprising moments, yet raw simulation logs read as *"just one damn thing after another"* rather than story. Ryan proposed **curationist emergent narrative** ("overgenerate and curate"): treat storytelling not as inventing plots from scratch, but as **sifting** compelling micro-narratives out of an overflowing chronicle and **mounting** them for an audience.

**Max Kreminski** and collaborators (Melanie Dickinson, Michael Mateas, Noah Wardrip-Fruin) operationalized this in **Felt** (2019)—a lightweight logic-query story sifter—and the co-creative game ***Why Are We Like This?*** (2020), drawing a crucial distinction between:
- **Sifting patterns (low-level, deterministic):** Structural queries ("regular expressions for event sequences") matched directly against the simulation trace—detecting specific chains of actors, shared entities, causal links, and contrasts.
- **Sifting heuristics (high-level, evaluative):** Domain-agnostic principles for deciding *which* matched patterns are actually worth telling—drawing on statistical unexpectedness, causal connectedness, and sociolinguist **William Labov's** concept of **reportability** (the *Most Reportable Event*: what breaks routine enough to justify telling a story at all).

**How we put this into practice (Python → Pass 1 Curator):**
Instead of dumping 3 episodes of raw turns at Gemma and hoping Pass 1 spots what matters, **code runs deterministic sifting patterns** over the POV resident's sealed records + the Storyteller Ledger (zero GPU cost) and hands Pass 1 explicit, labeled salience cues:

| Sifting pattern (code-computed) | What Python checks | Why it earns space in Pass 1 |
|---|---|---|
| **1. Multinatural Divergence (Rashomon revisit)** | Same `happening_id` appears in a prior installment's `happenings_shown` (from another POV) AND in `pov_id`'s `notices` / `resident_happening_views` | High-value `revisit_adds_vantage`; paired with the **shared outward hinge** (§2B.3) |
| **2. Asymmetric Exchange Callback** | Prior installment showed an exchange from companion `Y`'s side where `pov_id` had `pulling_away: true`, a failed Holding check, or a contrasting `how_i_read_it` | Shows the unspoken other side of a shared gesture |
| **3. Recurring / Echoing Thread** | A `happening_id`, `resident_happening_views`, or `what_lingers` from `pov_id`'s *own* earlier archive resurfaces in a later untold episode | Natural multi-episode arc spine; automatically cues `lookup_episodes` if the origin predates `last_pov_episode` |
| **4. Labovian Disruption (Altered Roll / Jolt)** | A round with a failed Holding check (`holding_reaction`) or a missed/partway dice attempt | Inherently high-reportability physical turning point; also flags `what_i_do` as an interrupted attempt |
| **5. Threshold Crossing / First Meeting** | First appearance of a companion not yet in `known_others`, or first arrival in a place newly discovered (e.g., via wandering) | Clear narrative milestone worth full scene pacing |
| **6. Deep-to-Sky Echo (Anglerfish)** | `deep_signal` emitted or `pending_deep_reply` received | Anchors the Anglerfish's Deep Coda or rare POV turn |

**How far to trust the patterns (added 2026-12-21):** *Narrative Gold Digging* (FDG 2026; abstract read, not the full paper) scored short stories made from six sifted event chains with 24 readers. Whether "unexpectedness" or "dramatic situations" had picked the chain made no clear difference, and the authors suggest that better telling can cope with weak material. So the signals above are hints to Pass 1, never a filter. Begin with 1, 4 and 5, and give the effort to the telling.

- Ryan, J. (2018). *Curating Simulated Storyworlds*. PhD Dissertation, UC Santa Cruz.
- Kreminski, M., Dickinson, M., & Wardrip-Fruin, N. (2019). *Felt: A Simple Story Sifter*. ICIDS 2019.
- Kreminski, M., Dickinson, M., Mateas, M., & Wardrip-Fruin, N. (2020). *Why Are We Like This?: The AI Architecture of a Co-Creative Storytelling Game*. FDG 2020.
- Labov, W. (1972 / 1997). *Language in the Inner City* & *Some Further Steps in Narrative Analysis* (reportability / MRE).

### 2. Salience-based selection & stitching modular prose (Emily Short; Bruno Dias)

In ***The Annals of the Parrigues*** (2015) and her essays on **storylets** and **salience** (and downstream tools like Bruno Dias's **Improv**), **Emily Short** showed two key principles for assembling modular text fragments without reading like mechanical collage:
1. **Salience (contextual specificity)** *(corrected 2026-12-21: this is not what Short calls "Venom"; see below)*: A stitched passage works when surrounding connective text actively reflects the *most specific* true facts of the current world state (exact light, weather, companion posture, lingering question) rather than generic transition filler.
2. **Form justifies the seams:** *The Annals of the Parrigues* used a travel-guide form so rhythmic breaks between modular entries felt natural. In our engine, a **close first-person chronicle across several dusks** naturally welcomes quiet white space, `* * *` dusk-thresholds between episodes, and a brief reflective shift into a closing journal fragment—provided the prose doesn't fake continuous unbroken real-time across separate nights.

**How we put this into practice:**
- Pass 2's connective weave slots (`lead_in`, `after_quotes`) are **optional (`string | null`)**: whenever two verbatim resident quotes already sit right beside each other organically, Gemma returns `null` rather than padding a generic bridge.
- Whenever a weave *is* written, it draws directly on high-salience Narrator context (exact sky/phase, `places_perceived`, `what_they_did`, `room_events`, `outcome`, `holding_reaction`)—never generic transition phrases.
- New-episode boundaries get an explicit `new_episode_threshold` flag and typographic dusk break (`* * *`) distinct from within-episode scene shifts.

**What Short's "Principle of Venom" says (checked in the book, 2026-12-21):** put the variation into the most statistically implausible, meaning-bearing words of a sentence. She suggests at most two such elements in a sentence and three or four in a longer continuous passage, because beyond that the reader tires. For the weaves: one exact, unexpected detail from the record does more than several.

- Short, E. (2015). *The Annals of the Parrigues* & post-mortem essays on salience and storylets (`emshort.blog`).
- Dias, B. *Improv*: salience-scored procedural text generation (`Voyageur`).

---

## 2B. Narratology, Multi-POV Craft & Non-Human *Umwelten*

### 1. Structural narratology for pacing and revisits (Gérard Genette)

In ***Narrative Discourse: An Essay in Method*** (1972 / 1980), **Gérard Genette** broke storytelling choices into three axes that map 1-to-1 onto our Storyteller's design:

- **Duration (Speed — Story Time vs. Narrative Time):**
  - **Scene** ($\text{ST} \approx \text{NT}$): Slow down into real-time physical gestures and sensory exchange.
  - **Summary** ($\text{NT} < \text{ST}$): Compress routine travel or already-shown background into 1–2 sentences (`brief_bridge`).
  - **Ellipsis** ($\text{NT} = 0$): Omit cleanly (`skip`)—never apologize for or recap what was cut.
  - **Pause** ($\text{ST} = 0$): Let sensory stillness linger (essential for `seed.md` §7's quiet non-events).
- **Frequency (How often an event is told vs. how often it happened):**
  - **Singulative:** Tell once what happened once (default).
  - **Repetitive:** Tell again an event already told in another installment—justified *only* under **multiple internal focalization** when the second resident's body/reality reveals something genuinely different (`revisit_adds_vantage`) or is required for continuity (`needed_for_continuity`).
  - **Iterative:** Tell once what happened across multiple quiet nights (*"For two dusks the mist held close to the glass..."*)—a powerful tool for Pass 1/2 to compress two quiet filler episodes without erasing the passage of time!
- **Focalization ("Who sees?" vs. "Who speaks?"):**
  - Moving from legacy **zero focalization** (omniscient) to **variable + multiple internal focalization** (each installment locked strictly to one resident's perception, rotating across installments).

**How we put this into practice:**
- Pass 1's `beat_decisions` (`full_scene` = Scene/Pause, `brief_bridge` = Summary/Iterative, `skip` = Ellipsis) operationalize Genette's duration and frequency directly in JSON schema order *before* scenes are drafted.
- Explicitly invite **iterative bridges** in Pass 1/2 when two quiet nights share a mood or routine, and explicitly welcome 1–2 scene quiet installments when an entire arc was unhurried stillness.
- Treat `journal` passages as **selective emotional residue** (often just `what_lingers` or one sharp paragraph that adds interior reflection the live turns didn't voice), rather than appending a full journal recap right after the action scenes we just told.

- Genette, G. (1980 [1972]). *Narrative Discourse: An Essay in Method* (trans. J. E. Lewin). Cornell University Press.

### 2. Non-human *Umwelten* & zoopoetics (Jakob von Uexküll; Caracciolo; Herman)

Biologist **Jakob von Uexküll** introduced the concept of ***Umwelt*** (1934 / 2010): every organism inhabits its own self-centered phenomenal world built strictly from the perception signs (*Merkzeichen*) and action signs (*Wirkzeichen*) its body can register. Everything outside its receptors literally does not exist as an object in its world. In literary animal studies and zoopoetics (David Herman, Marco Caracciolo; classic non-human POV fiction like Henry Williamson's *Tarka the Otter* and Kira Jane Buxton's *Hollow Kingdom*), *Umwelt* is the biological twin of Viveiros de Castro's **multinaturalism**:

- **The narrative paradox:** Human language inherently pulls toward human abstractions, categories, and sight-first explanations. Left unchecked, an LLM writing first-person connective weaves will slip from a creature's body into human diary commentary (*"I sensed a quiet tension in the room"*).
- **Defamiliarization (*ostranenie*):** Filtering the lakeside through a creature's *Umwelt* strips human labels from objects—the Study monitor is not "a computer screen" to the Cat, and the Water's Surface is not "a lake" to the Anglerfish; each appears only through the *Merkzeichen* that creature's body meets (whisker-hum, warm glass, sucker-taste, current-pressure, refracted glow, viscosity).

**How we put this into practice:**
- Pass 2 (`storyteller.weave`) always receives the resident's single-source `[body].physical_vocabulary` (or Inkblob's `form_vocabulary`), `character_self`, and spatial horizon (`places_for_resident` / `places_for_anglerfish`).
- Prompt Pass 2 to ground every connective weave in **that creature's *Merkzeichen* (what touches their receptors) and *Wirkzeichen* (how their body answers)**—never human emotional labels or human object names outside their horizon.
- Separate mode guidance cleanly into `storyteller-mode-multinatural.md` vs. `storyteller-mode-situated-knowledge.md` so both ontology modes stay coherent across mode switches.

- Uexküll, J. von (2010 [1934]). *A Foray into the Worlds of Animals and Humans* (trans. J. D. O'Neil). University of Minnesota Press.
- Herman, D. (2018). *Narratology Beyond the Human: Storytelling and Animal Life*. Oxford University Press.
- Caracciolo, M. (2021). *Narrating the Mesh: Form and Story in the Anthropocene*. University of Virginia Press.

### 3. The shared concrete "hinge" in rotating-POV fiction (Akutagawa, Faulkner, Woolf, Le Guin)

Master multi-POV works (*Rashomon* / Akutagawa's *"In a Grove"*, Faulkner's *As I Lay Dying*, Virginia Woolf's *The Waves*, and Ursula K. Le Guin's *Steering the Craft* on POV and pacing) prevent rotating viewpoints from flying apart into disconnected monologues by pinning disparate minds to a **shared concrete anchor ("hinge")**:
- **Event hinge (*Rashomon*):** One outward happening refracted into contradictory realities.
- **Physical object hinge (*As I Lay Dying*):** One material anchor (in our world: the potted seedling, the hanging pink lantern, a washed-up shell, a sudden thud beneath the dock) that every creature relates to differently.
- **Temporal / sky hinge (*The Waves*):** Recurring light and weather interludes (our rolled `time_of_day` and `sky_weather`) grounding disparate inner lives in one shared passage of dusk and dawn.

**The Rashomon seam problem in our system:** Because Cat and Octopus can inhabit materially different realities in Episode 1 (*"moths trapped under the varnish"* vs. *"glancing shadows thick enough to touch"*), a reader reading Installment 2 (Octopus) might not realize they are re-entering the *exact same moment* from Installment 1 unless one recognizable outward touchpoint appears on the page!

**How we put this into practice:**
- Extend the Storyteller Ledger's `happenings_shown` entries to record a short **`outward_hinge`** (the concrete outward cue—e.g., *"the pink lantern dimming"*, *"a sudden leap off the sill"*, *"the Inkblob looping around a limb"*, *"a dull thud through the dock pilings"*—taken from `room_events`, `what_they_did`, or `sky_weather`).
- When `compute_reader_overlaps` flags a revisit for Pass 1 & Pass 2, it passes that **shared outward hinge** alongside `happening_id`. Pass 2 drops that recognizable outward beat naturally into the creature's own sensory weave—giving the reader the unmistakable perspectival click with zero clunky `"Earlier, back in Episode 1..."` signposting.

- Akutagawa, R. (1922). *"In a Grove"* (*Yabu no naka*) / Kurosawa, A. (1950), *Rashomon*.
- Faulkner, W. (1930). *As I Lay Dying*.
- Woolf, V. (1931). *The Waves*.
- Le Guin, U. K. (1998 / 2015). *Steering the Craft* (especially chapters on Point of View, Pacing, and Indirectness).

---

## 2C. LLM Multi-Pass Literary Craft & Anti-Flattening

### 1. Hierarchical outline control & per-section drafting (Yang et al., *Re3* & *DOC*)

Kevin Yang, Dan Klein, Nanyun Peng, and Yuandong Tian showed across **Re3** (EMNLP 2022) and **DOC: Detailed Outline Control** (ACL 2023) that single-shot or high-level-outline story generation loses coherence and rushes later beats. Shifting structural decision-making into a **detailed scene-level outline** (*DOC*) and drafting **one focused section at a time**—injecting only the relevant outline node plus immediate preceding prose—significantly outperforms one-shot drafting on plot coherence, pacing, and human-rated interestingness.

**How we put this into practice:**
- Directly validates our **Pass 1 (Detailed Scene Plan) → Pass 2 (Dedicated Per-Scene Weaver)** architecture, plus passing only the closing paragraph of Scene *i−1* into Scene *i* to hold rhythm without bloating context.
- Code pre-assembles the verbatim quote skeleton (`lead_in`, `after_quotes`) before Pass 2 runs, giving *DOC*-style structural control that guarantees zero dropped or fabricated `passage_id`s.

- Yang, K., Tian, Y., Peng, N., & Klein, D. (2022). *Re3: Generating Longer Stories With Recursive Reprompting and Revision*. EMNLP 2022. https://aclanthology.org/2022.emnlp-main.296/
- Yang, K., Klein, D., Peng, N., & Tian, Y. (2023). *DOC: Improving Long Story Coherence With Detailed Outline Control*. ACL 2023. https://aclanthology.org/2023.acl-long.190/

### 2. Empirical anatomy of "AI flattening" & why holistic self-critique fails (Chakrabarty et al.)

In ***Art or Artifice? Large Language Models and the False Promise of Creativity*** (CHI 2024), **Chakrabarty et al.** evaluated LLM fiction with professional writers on the 14-test **Torrance Test of Creative Writing (TTCW)** and uncovered two results that directly govern our Storyteller design:
1. **Specific mechanisms of flattening:** LLMs pass 3–10× fewer TTCW tests despite fluent syntax because statistical decoding pulls toward (a) high-frequency tropes, (b) **explicitly explaining subtext/emotions** instead of leaving physical gesture to carry them, (c) **tidy, moralistic or thematic wrap-up sentences** at scene endings, and (d) sanding off character idiosyncrasies into one smooth narrator voice.
2. **Models fail as holistic creative-writing judges:** LLM self-assessments showed *zero positive correlation* with professional writer evaluations on TTCW. Asking a model to "grade and improve" a story holistically cannot be trusted.

*(Note, 2026-12-21: the paper's abstract supports the 3–10× result and the lack of positive correlation with expert judgement. The four mechanisms (a)–(d) were not checked against it; the source below is the firmer basis.)*

**Added 2026-12-21: a tested list of faults for Pass 3.** In *Can AI Writing Be Salvaged?* (Chakrabarty, Laban & Wu, 2024/2025), professional writers' edits to model-written prose gave seven categories: cliché; unnecessary or redundant exposition; purple prose; poor sentence structure; lack of specificity and detail; awkward word choice and phrasing; tense inconsistency. Readers ranked writer-edited text first, model-edited second and unedited last, so narrow model editing can help but does not match a person's. For Pass 3, exposition, specificity and tense match the checks already planned.

- Chakrabarty, T., Laban, P., & Wu, C.-S. *Can AI writing be salvaged? Mitigating Idiosyncrasies and Improving Human-AI Alignment in the Writing Process through Edits*. https://arxiv.org/abs/2409.14509

### 3. Recursive stylistic drift ("LLM-on-LLM degradation") & separating expansion from editing

Work on multi-pass LLM revision and creative-writing benchmarks (e.g., *Chain of Revisions* / targeted revision agents and EQ-Bench creative-writing / slop analyses, 2024–2025) highlights two twin traps when running iterative passes:
- **Holistic "polishing" triggers stylistic drift:** Asking an LLM to "polish" or "improve" an entire draft sands off jagged sentence rhythms, overwrites distinct character voices into neutral hyper-articulate prose, and inserts generic transitions.
- **Vague "expansion" triggers semantic padding:** Asking an LLM to "write more" or "expand" without grounding it in concrete unused beats makes it restate the same feeling in flowerier synonyms instead of adding physical action.

**How we put this into practice (major architectural safeguard for Pass 3):**
1. **Preserve resident prose by code, not willpower:** Deterministic `passage_id` splicing keeps the resident's own raw cadence immune to LLM-on-LLM drift; narrow `quote_edits` are diff-logged and capped at `max_quote_edit_ratio = 0.20`.
2. **Keep Pass 3 strictly microscopic and concrete—never holistic "make it better":**
   - *Seam check:* Edit a `[WEAVE]` only if it echoes the exact image/phrase of its adjacent `[QUOTE]` or clashes in tense/pronoun at the boundary.
   - *Anti-wrap-up / anti-telling check:* If a scene's closing `[WEAVE]` slips into a tidy thematic summary or named emotion instead of ending on the concrete last thing sensed, replace *only* that closing line with physical sensory ground from the scene record.
   - *Pronoun & title hygiene:* Fix companion `"it"`/`"its"` → `"they"`/`"their"` (including via surgical `quote_edits`), and pick a fresh `title` while seeing the last ~5 installment titles so titles don't drift into a template.
3. **Human close reading governs (`--no-polish` A/B test on `pilot6`):** Following Chakrabarty et al. and [gemma-tuning-guide.md](gemma-tuning-guide.md), we evaluate Pass 2 alone vs. Pass 2 + Pass 3 by close reading real `pilot6` outputs—never by asking Gemma to rate its own draft.
4. **If Pass 2 weaves still feel rushed:** Use the recorded fallback of a **grounded per-scene expansion pass** that explicitly hands back *specific unused physical beats* from that scene's Narrator record (`what_they_did`, `notices`, `outcome`), rather than vaguely asking Gemma to "add depth."

- Chakrabarty, T., Laban, P., Agarwal, D., Muresan, S., & Wu, C.-S. (2024). *Art or Artifice? Large Language Models and the False Promise of Creativity*. ACM CHI 2024. https://arxiv.org/abs/2309.14556

---

## Summary: Research → Concrete Machinery Mapping

| Research source | Concrete mechanism in `storyteller-design-plan.md` |
|---|---|
| **Ryan (2018) & Kreminski (*Felt*, *WAWLT*) + Labov** | 6 deterministic Python **story-sifting patterns** handed to Pass 1 (multinatural divergence, asymmetric exchange, recurring thread, Labovian roll/jolt disruption, threshold/first meeting, deep-to-sky echo) |
| **Emily Short (*Annals*, salience, storylets)** | Optional `string \| null` weave slots (no forced filler bridges); high-salience Narrator grounding in every weave; `* * *` dusk-thresholds justifying multi-episode seams |
| **Gérard Genette (*Narrative Discourse*)** | Pass 1 `beat_decisions` map directly to *Scene/Pause* (`full_scene`), *Summary/Iterative* (`brief_bridge`), and *Ellipsis* (`skip`); selective journal residue rather than full recaps |
| **Jakob von Uexküll (*Umwelt*) & Zoopoetics** | Pass 2 weaves grounded strictly in species *Merkzeichen*/*Wirkzeichen* from `[body]` & horizon blocks; mode-split `storyteller-mode-{multinatural,situated-knowledge}.md` |
| **Rashomon / Faulkner / Woolf / Le Guin** | `outward_hinge` saved in Storyteller Ledger `happenings_shown` and surfaced in `compute_reader_overlaps` so revisits click through a shared physical cue without meta-signposting |
| **Yang et al. (*Re3*, *DOC*)** | Detailed Pass 1 Scene Plan → dedicated per-scene Pass 2 calls with code-assembled quote skeleton + previous scene's closing paragraph |
| **Chakrabarty et al. (*Art or Artifice?*) & Drift studies** | Deterministic copy-paste spine + bounded `quote_edits`; strictly microscopic Pass 3 (seam/anti-wrap-up/pronouns only, never holistic "polish"); last-5-titles context; A/B close reading with `--no-polish` |

---

## Pre-Implementation Follow-ups (For Later Research / Semantic Scholar Pass)

- **exact-assembly review (done 2026-12-21; plan §9.7):** Inspect the separate exact-assembly tooling for reusable deterministic copy-paste, span-splicing, or diff-logged editing utilities before writing `tools/venus_storyteller.py`.
- **Optional Semantic Scholar deep-dives (on Mac with Semantic Scholar API)** *(2026-12-21: sifting searched. Searches on turning multi-agent simulations into novels and on follow-ups to editing AI prose were rate-limited and are still open. None of these blocks the build)*:
  - Pull exact sifting-pattern catalogues from Kreminski et al. (2019–2022, e.g., *Story Sifting in Felt* and *Sifting Heuristics*) to check if any additional domain-agnostic patterns (such as *missed connections* or *unanswered gestures*) translate cleanly to our lakeside logs.
  - Check recent 2024–2026 *Chain of Revisions* / *TTCW* follow-up papers on localized revision prompts for 20B–30B open-weights models to sharpen Pass 3's exact wording before live `pilot6` trials.
  - Check Marco Caracciolo's & David Herman's concrete stylistic markers for non-human focalization (e.g., syntax pacing and sensory verb hierarchies) to refine `storyteller-weave.md`.
