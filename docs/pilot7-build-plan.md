# Pilot 7 build plan

**Status (updated on `main`):** Waves A and B, brief 21 updates, brief 24–42 follow-ups, and post-test-night fixes are now built on `main`:
- **What replaced what:** the planned slips table and temporary `no_place` were replaced by the Narrator taking things up (`tools/venus_taken_up.py`, `prompts/roles/narrator-takes-it-up.md`); name and equipment matching in the cards and Diviner text was replaced by the piece-by-piece reading (`tools/venus_shows_through.py`, `prompts/roles/shows-through.md`; the shape call's word check was removed after comparing eight days with and without it); place word-matching was removed in favour of the Narrator navigation call (`tools/venus_navigation.py`, with `on_the_lakeside`, `left_behind`, and looking beyond), multi-step journeys (`tools/venus_journeys.py`), and something from elsewhere (`tools/venus_elsewhere.py`). Carrying reaches (`woodland_air`, `freshwater`) now deliver `edge` outside the happening's home place (`CARRYING_REACHES` in `tools/venus_reach.py`), and a cut-off pilot night continues with the same command (`tools/venus_pilot.py`).
- **Numbers that changed:** `season_boost` lowered from `2.0` to `1.5`, with recent-use weighting added (`recent_use_window = 30`, `recent_use_factor = 0.25`); something from elsewhere rolls at `25% / 45% / 40%` across rounds 1–3 (about `75%` over an evening alone; to revisit in longer runs).
- **Agreed order:** Storyteller and world building on `main` first, then Pilot 7's three nights (three contrasting real days, not consecutive ones).

**Who does what.**
- Code is Claude's or Codex's.
- All Gemma-facing wording (prompts, lists, labels, retry messages) is Gemini's. Where this plan quotes Claude's trial wording, it is an illustration only.
- Gemini also reads the trial results independently and may redesign any part of this, the metaphor steps above all.

**Sources:**
- `pilot6-build-decisions.md`: Gemini's decisions, plus Claude's review in §5
- `pilot6-tuning-plan.md`: §3 verification, §4 fallbacks, §8 loose threads
- `metaphor-craft-research.md`
- the trial readings in `private/readings/`

## 1. Ledger: everything tested, and where it lands

The Human asked that nothing found to work be left untested-and-forgotten. Every result from the Pilot 6 tuning round is listed here with its fate: already live, built in this plan, or deliberately not built.

### 1a. Found to work; built in this plan

| Finding | Evidence | Build item |
|---|---|---|
| Cut the work account (`day_summary`, `work`, `the_life_around_the_work`) and `from_work` from the Diviner's input | `p6-divvar4`: the literal leaks stopped; Study happenings fell to 0 of 10 | §2, A2 |
| Shuffle the currents' order and drop `intensity` from the Diviner's input | Decision 1.2; used in every Stage 1 and metaphor arm | §2, A2 |
| Brief 19 as the Diviner job file ("rhythm" removed, no named neat-order patterns, the world carries its own temper, living things take the lead) | Decision 2.1; the baseline of every 2026-12-21 trial | §3, B1 |
| The evening weave question (what kind of evening the day makes, not where forces "press together") | `p6-order`: "press together" gone | §3, B1 |
| The rolled temper becomes `kind` | `p6-order`, Stage 1: carried in about 8 of 10 | §2, A3; §3, B1 |
| A rolled seed theme for the soul strand | `p6-order`: only the roll spread the themes (*Cataloguing* fell from 4 to 1 of 10) | §2, A3; §3, B1 |
| The currents strand as translation into the place's own living things | `p6-order` bundle | §3, B1 |
| Strangeness as things going further into their own nature | `p6-order` bundle | §3, B1 |
| A rolled motion (`how_it_moves`) as the Diviner's second cue | Stage 1: neat order fell from about 6 to about 2 of 10; concrete endings | §2, A3; §3, B2 |
| Step 2 makes its currents through metaphor in steps (shape, then a rolled far vehicle, then the telling, each call blind to the earlier material) | Metaphor trial: the stock pictures went, each day got its own pictures, and the happenings took their substance from them; with motion, neat order fell to about 1 of 10 | §2, A4; §3, B3 |
| Rolled far domains for the vehicle call (not Gemma's own choice), stratified by realm/register and gently weighted by season | `rel-free` collapsed onto the prompt's words and professional kitchens; seasonal weighting gives slow year-long drift without putting dates in `world/` | §2, A4; §3, B3; §9.4 |
| Offline `corpora`-seeded domain deck expansion (`100 → ~300–400` bespoke domains + CPU embedding dedup) | Keeps long-term live play fresh without template flatness or runtime risk | §5, D3 |
| The telling sees only the chosen scene and its mapping | Closed the name leak (`rel-roll2`); Gemini's audit found Call 1's `move` strings inside `the_mapping` still leaked work words (`fix`, `automated`, `security`), so code must strip all Call 1 text before Call 3 | §2, A4 |
| Same-place dedup retry at 0.80, different-place at 0.88, log-only at 0.75 | Sweep of 25 records, 130 labelled pairs (§5.9) | §2, A1 |
| A faded entry that returns is a revival (the Human, 2026-12-21) | Sweep: 4 of 5 faded restatements were re-appends | §2, A1; §3, B4 |
| Log what each dedup retry produced | §5.9 | §2, A1 |
| Embedding novelty log for happenings (log only) | Decision 5.2 | §2, A5 |
| Wandering at Openings (Options A and B) | Decision on Openings (§2 Early Additions) | §2, A6; §3, B5; §4, C3 |
| Character-sheet polishes (Inkblob's dark-ink baseline, Cat's coat, Jellyfish and Anglerfish voices) | Decision 5 / Stage 2.7 | §3, B6 (the Human approves the diff) |
| Docs refresh (tuning guide, README, tuning-plan status) | Decision 5.4; tuning plan §8 | §5, D1 |

### 1b. Already live (done before this plan)

- Carry linking fix, promote-first with the review cue, first-night parting gestures (`c0e1e94`, merged).
- Place glimpses at Openings (`p6-b2g`: the Study fell from 14 of 15 Openings to 4).
- Phantom departures; `unresolved` optional; copied clichés taken out of the currents; transient phenomena fading; single-question `open_mysteries`; Venus answering the deep signal; unlinked carried happenings; part-level containment (all in `pilot6-build-decisions.md` §2).

### 1c. Tested and not adopted (deliberately not built)

| Tried | Result | Fate |
|---|---|---|
| Felt-only currents (Path B) | Flat input, quoted back; no better than no currents | Dropped |
| No currents at all (Path C) | Same happenings as with currents; loses the day | Dropped as a mode. It stays the control that showed the currents weren't reaching the happenings. |
| Rolled sensory doorway | Barely registered | Dropped as a main cue. Gemini may keep it as a light option. |
| Rolled tellings for the currents | Changed the frame, not the material (`p6-a1-lens`, wide days) | Superseded by the rolled far domains |
| Rolled approaches (allegory, inversion…) | Abstract cues did not land (variety trials); not retested | Superseded by temper plus motion. Recorded here so it does not hang. |
| World corners, first-pictures sink, min-p sampling | None changed the shape (variety trials) | Dropped |
| Theme shuffled, or "farthest theme" | Did not spread the themes | Dropped in favour of the rolled theme |
| Taking "window and screen" out of the seed's *Distance & Reflection* | Bundled into every 2026-12-21 trial, never tested alone; the other fixes address the same pull | Not adopted (the Human, 2026-12-21): the seed stays as it is |
| Reply order with the strands moved after the scene | Withdrawn: the strands come first on purpose | Not built |
| A "how it felt" step before the picture | Withdrawn before it ran: a model guesses feelings from the kind of work | Not built |

### 1d. Found, still open (need a decision, a fix, or a watch)

- **Step 2 narrates the work** (*"a command wouldn't run"*, *"frayed edges of code"*). The metaphor steps replace the currents writer, so this goes away if they land. If step 2 kept any free-writing call, it would need fixing there.
- **The shape call lets work words through** (*"codebase"*, *"commit"*) **and funnels into force dynamics** (14/17 stretches used `push`/`resist`/`tension`/`weight`). Fixed by schema-first non-force `movement_family` + code leak check + Gemini's wording (A4, B3, §9.1).
- **Residual Call 1 → Call 3 leak via `the_mapping`** (`fix`, `automated`, `security` survived into `rel-roll2` because `the_mapping` carried Call 1's raw `move` strings). Fixed by a strict blind wall that passes only Call 2's vehicle-world fields to Call 3 (A4, §9.2–9.3).
- **Call 2 schema order & biology-textbook jargon** (`the_picture` preceded `the_mapping`, and forced 1-to-1 line copying triggered textbook terms in 12/17 `rel-roll` replies). Fixed by reordering (`sensory_palette` → selective `beats` → `the_scene` → `leftover_trace`) and keeping scale at eye level (A4, B3, §9.2).
- **Heavy register & unstratified domain pool** (storm/injury skew, disguised workplaces, dominance `strength` paragraph, suspense-pulling `unresolved` key). Fixed by a 100-domain stratified pool (`prompts/metaphor-domains.toml`), register/realm-balanced rolling, and compact Scenario Cards in Call 3 (A4, B3, §9.3–9.4).
- **Endings:** about half are still "the question of whether… or…" forks (because `OPEN_NEW` still lists *"or a question about what they saw"*). Fixed by removing `"question"` and asking strictly for an Eliot-style findable physical trace (B1, §9.5).
- **The weave's stock frame** (`heavy` in 5/5 `rel-roll2` weaves, `tension` in 4/5, `layered` in 3/5). Fixed upstream by Call 1/Call 3 redesign and downstream by anchoring the weave in one concrete dusk detail first (A3, B1, §9.5).
- **Unrolled H2 place collapses onto a few map spots** (29 of 65 H2 happenings in The Grotto, 13 in The Overgrown Glasshouse including 12 of 12 on Night 5, 10 in The Old Orchard; 7+ map places never picked). Fixed by rolling a distinct starting place for H2 too (A3).
- **Sticky cue words echoed verbatim** (e.g., `"solemnity"` in Night 1's temper produced *"The Solemn / Solemnity of..."* in 12 of 12 rolled arms; `"fizzy"` echoed on Night 5). Fixed by auditing the temper list (B1).
- **Wildlife vs. resident seam:** Rather than treating wild animals as background scenery beside creature-residents, bypass animal-actor nudges for now (B1, B2); animal appearances stay parked as a possible way to introduce new characters/visitors later.
- **The world record carries machinery** (the Study monitor entries feed back). This only affected the trials, which replayed Pilot 6's history. Pilot 7 starts a fresh world, so it is a watch item: read whether machine-like entries build up again.
- **The Octopus pull in the places strand** (about 45% of happenings, "for the methodical"). Watch. Decision 5.1 keeps the Octopus sheet as it is until the Diviner changes land.

## 2. Wave A: code (Claude/Codex), no new wording needed

Each item gets tests. Prompts and lists live in prompt files (one source per element), so Gemini can rewrite them without touching code. Where a prompt does not exist yet, the trial wording goes in, marked as a draft.

**A1. World-entry dedup** (`config.toml`, `tools/venus_world_entries.py`, `tools/venus_world_passes.py`)
- Same-place retry at 0.80, different-place retry at 0.88, log-only note at 0.75.
- Faded entries join the same-place check. A close match to a faded entry gets a retry that offers to wake it (`revive`, or a revise of the faded entry) instead of adding a new line. Retry wording: Gemini, B4.
- "Same place" counts shared places, and also shared objects or residents where both entries name them. The sweep found two entries about the same pot anchored to different places.
- Log each retry's outcome (revised, distinguished, revived, or appended anyway) to the diagnostics.

**A2. Diviner input boundary** (`tools/venus_diviner.py`, `tools/venus_replay.py`)
- The Diviner receives `venus_currents` (the compact Scenario Cards from A4) only. Code drops `day_summary`, `work`, `the_life_around_the_work`, `from_work`, `intensity`, `scale`, and `item_ids`, and shuffles the currents with the episode's dice.
- **Separate toggle (`assign_currents_to_happenings`, default `false` for Wave C1 baseline):** when enabled, code assigns 1–2 specific shuffled currents to each fresh beginning (Lakoff & Turner *composing*) so quieter, stranger currents reliably drive happenings instead of being crowded out by the loudest two. Keep off during the first C1 pass so the core metaphor redesign is evaluated cleanly on its own.
- The leak check still reads the whole day (as in the trials).

**A3. Diviner rolls & schema** (`tools/venus_diviner.py`, `rules/dice.toml`, `prompts/block-text.toml`, the dice log, the schema)
- Roll a distinct starting place for **both** fresh beginnings (H1 and H2) from the off-cooldown open pool, excluding places with live/returning threads so H2 no longer collapses onto The Grotto and The Overgrown Glasshouse. Ensure `starting_places.cooldown_episodes = 2` tracks **both** H1 and H2 starting places.
- Each fresh beginning gets two code-rolled cues: a temper (`prompts/diviner-tempers.toml`, 44 audited tempers drafted in §9.8) and a motion (`prompts/diviner-motions.toml`, 48 lakeside-material motions drafted in §9.6). Add a **6-night cooldown** on both tempers and motions (stored/checked like `starting_places`) so the dice do not repeat prematurely, and roll H1 and H2 from **distinct `group` tags** on both lists so one evening never gets two quiet-hush tempers or two leaking/dripping motions together. Each happening, the returning thread included, gets a rolled seed theme for its soul strand; once World Pass 2 promotes mature `emerging_themes`, include active `emerging_themes` in the theme-roll pool alongside the 5 seed themes so the world's own developed themes steer new evenings.
- Expand `sky_weather` from **6 → 14** entries in `rules/dice.toml` and `prompts/block-text.toml` (drafted in §9.7; update the hardcoded 6-key assertion in `tests/test_section19.py` line 59), and extend weather anti-repeat from 1 night (`previous_weather`) to **2–3 nights** (`recent_weathers`).
- The top-level Diviner schema adds `first_noticed` (one short concrete dusk detail at the lakeside—a smell, sound, touch, or sight) **before** `episode_weave`, anchoring the weave in physical sensation before describing the evening (Eliot's objective correlative, §9.5).
- The happening schema gains `how_it_moves`, placed third after `where`, as in the trial. `kind` becomes the temper in the happening's own words.
- The dice block goes into the assembled prompt where the trials put it (before the closing line), using the `[diviner_rolls]` labels drafted in §9.5.
- Every roll is logged in `dice_rolls`.
- Roll lists live in prompt files, not code.

**A4. Step 2 as metaphor in steps (redesigned)** (`tools/venus_currents.py`, new prompt files in `prompts/roles/` and `prompts/metaphor-domains.toml`; ready-to-use wording, schemas & rolling rules in §9)
- **Three calls with an airtight blind wall between Call 1 and Call 3:**
  1. *The shape* (`prompts/roles/currents-shape.md`, Generic Space) reads the day's items. Schema order: `item_ids` → `movement_family` (seven non-force-dynamic image schemas: `gathering_or_sorting`, `wandering_or_browsing`, `tuning_or_tinkering`, `waiting_or_simmering`, `snag_and_detour`, `handing_on_or_clearing`, `sudden_shift`) → `the_pattern` (3–5 short moves) → `how_it_ended` → `scale` (`passing`, `steady`, `wide`).
  2. *The vehicle* (`prompts/roles/currents-vehicle.md`, Domain Selection & Selective Blending) sees **only** the bare patterns (`pattern`, `movement_family`, `the_pattern`, `how_it_ended`) plus three stratified rolled far domains per pattern. Schema order flipped so sensory palette & beats precede the scene: `pattern` → `candidates` (3) → `chosen` → `sensory_palette` (3–4 eye-level particulars) → `beats` (3–4 selective vehicle turning points, including how the scene ends—no copied Call 1 `move` strings) → `the_scene` (2–3 sentences) → `leftover_trace` (`string | null`).
  3. *The scenario card* (`prompts/roles/currents-telling.md`, Currents) sees **only** Call 2's vehicle-world output (`chosen`, `sensory_palette`, `beats`, `the_scene`, `leftover_trace`)—**never** Call 1's `the_pattern`, `how_it_ended`, `scale`, or any `move` strings. Writes compact Scenario Cards (`told_as`, `name`, `what_happens`, `small_details`, `left_behind` as `string | null`, replacing `unresolved`; drops `strength` and `intensity`).
- **Each call writes its own handoff file** (exact model input and reply), so the Human can read the chain (see "review exact handoffs").
- **Call 1 leak check:** code checks `the_pattern` and `how_it_ended` against the day's step-1 terms (already built by step 2) plus a short generic tech-word list (`codebase`, `commit`, `file`, `files`, `os`, `hardware`, `system`, `automated`, `regression`, `security`, `override`, `session`, `command`, `build`, `queue`, `script`, `code`, `server`, `database`, `api`, `bug`, `test`, `testing`, `fix`). One retry if hit, naming the exact offending phrase in full (§9.1), and the outcome is logged.
  *(Updated on `main`: `season_boost` is now `1.5` with recent-use weighting `recent_use_window = 30` and `recent_use_factor = 0.25`; Diviner cards omit `told_as` and `left_behind`; name and equipment matching in the cards and Diviner text was replaced by `tools/venus_shows_through.py`.)*
- **Stratified & seasonally weighted domain rolling (`prompts/metaphor-domains.toml`):** 100 curated eye-level domains tagged by `realm` (5 realms, 20 each), `register` (5 registers, 16–22 each, with 3–5 entries in every `(realm, register)` cell), and `seasons` (`["any"]` or subsets of `spring`, `summer`, `autumn`, `winter`). For each stretch, code rolls 3 candidates from **3 distinct realms**, excluding domains used in the last 5–7 nights (cooldown like places'), balancing `register` against `movement_family` / `scale`, and weighting draws by the incoming day packet's meteorological season (`2.0×` current season, `1.0×` `"any"`, `0.2×` off-season, configurable in `config.toml` `[currents]` and computed in memory only—never written to `world/`). See §9.4 rules; add a unit test covering realm spread, register balance, cooldown, and seasonal weights.
- **Separate toggle (`domain_distance_guard`, default `false` for Wave C1 baseline):** when enabled, code uses local CPU `nomic-embed-text` (Tourangeau & Sternberg / DAT) to score rolled candidates against the day's step-1 work nouns and the previous night's chosen domains, re-rolling any candidate above a configurable closeness ceiling and logging distances. Keep off during the first C1 pass so the core stratified pool is evaluated cleanly first.
- **`carries` links.** Each current keeps its stretch's `item_ids` and `scale` in code/saved metadata only (never shown to Call 3 or the Diviner), so links back to the day still work.
- **The plain work account (Layer 1): dropped** (the Human, 2026-12-21). No model downstream reads it. The shape call's handoff becomes the readable record of the day, and the leak check uses the day's items directly. This saves about 3 minutes of GPU time a night.

**A5. Novelty log** (`tools/venus_diviner.py` diagnostics)
- Embed each new happening (`kind`, `what_begins`) on the CPU and log its closest match among the last few nights' happenings, with the score. Log only: never a retry or a block.

**A6. Wandering at Openings: code** (`tools/venus_navigation.py`, `tools/venus_context.py`, narrator)
*(Updated on `main`: every Opening and `move_to` now goes through `tools/venus_navigation.py` with no place word-matching, paired with `tools/venus_journeys.py`, `tools/venus_taken_up.py`, and `tools/venus_elsewhere.py`.)*
- Option A: a "wander past the edge" choice, with the Narrator resolving where they land.
- Option B: an occasional rolled sensory hint from a neighbouring unknown place (filtered to the resident's natural horizon—e.g. no underwater Deep hints for Cat, no topside hints for Jellyfish/Anglerfish—drawn from per-place `wandering_hints` in `world/worldbuilding/places.toml` or unnamed clauses from `seed.md` §5 so story lore stays out of `machinery/`).
- Wording: Gemini, B5 (§9.10).

**End of Wave A:** the full test suite passes on the real world, then a commit in `machinery/`.

## 3. Wave B: wording (Gemini)

Gemini writes and owns all of this. Claude's trial wording sits in the files as a starting point, and Gemini is free to discard it.

- **B1. The Diviner job file, opening polish, dice-block labels, and temper list (complete drafts in §9.5 & §9.8).**
  - Ready-to-drop `prompts/roles/diviner-job.md` (§9.5): folds Brief 19 into all trial keepers (`first_noticed` + concrete `episode_weave`, rolled temper as `kind`, rolled places on both H1 and H2, rolled `how_it_moves`, Scenario Card input & translating currents strand, rolled theme for `woven_into_the_soul`, strangeness as going further, Eliot-trace `what_it_leaves_open` with `"question"` removed), strips the contradictory free-choice approaches sentence and the wildlife-actor nudges, and removes the last `"rhythm"` example and `"local processes"` phrasing.
  - One-line polish on `prompts/roles/diviner-opening.md` (§9.5) to swap `"pressures"` for `"weathers, and turns"`.
  - `[diviner_rolls]` and `[diviner_currents]` labels for `prompts/block-text.toml` (§9.5).
  - Replace the old 32-item temper list with the audited, rebalanced **44-temper pool** (`prompts/diviner-tempers.toml`, §9.8), scrubbed of sticky trigger words (`solemnity`, `solemn`, `fizzy`) and wildlife actors, and grouped into 4 balanced tonal families.
- **B2. The motion list (complete draft in §9.6).** Expanded from Claude's 24-item draft to **48 motions** (`prompts/diviner-motions.toml`), grounded strictly in plants, water, weather, light, wood, stone, silt, mist, and lakeside materials (bypassing animal-actor motions for now; parked as a possible way to introduce new characters/visitors later), and widened beyond decay/spilling to include elastic, tilting, drifting, opening, and off-beat acoustic motions (with mechanical `"clicks"`/`"taps"` scrubbed).
- **B3. The metaphor steps & sky weather (complete drafts in §9.1–§9.4 & §9.7).** Redesigned from `metaphor-craft-research.md` and the empirical audit of `rel-roll`/`rel-roll2`:
  - Call 1 (`prompts/roles/currents-shape.md`, §9.1): schema-first non-force `movement_family` (7 families, including `waiting_or_simmering`), clean relation verbs, user lead-in, and exact-phrase leak retry.
  - Call 2 (`prompts/roles/currents-vehicle.md`, §9.2): flipped schema (`sensory_palette` → selective `beats` → `the_scene` → `leftover_trace`), eye-level scale (no textbook/microscope jargon), ending mapped inside the vehicle, user lead-in, and `chosen`-mismatch retry.
  - Call 3 (`prompts/roles/currents-telling.md`, §9.3): strict blind wall (zero Call 1 text), compact Scenario Cards (`name`, `what_happens`, `small_details`, `left_behind`), no `strength` dominance paragraph or `unresolved` key, user lead-in, and `told_as`-mismatch retry.
  - Stratified **100-domain pool** (`prompts/metaphor-domains.toml`, §9.4): balanced across 5 realms (20 each) × 5 registers (16–22 each, ≥3 per `(realm, register)` cell), tagged by `seasons` for gentle phenological weighting, and pruned of workplaces, illnesses, and lakeside-map/cast duplicates so between-domain distance stays high.
  - Sky weather expansion (6 → **14**, §9.7): eight additional phase-neutral sensory weathers for `rules/dice.toml` and `prompts/block-text.toml` (with 2–3 night anti-repeat).
- **B4. The revival retry & World Pass 1 `revive` wording (complete drafts in §9.9)** for dedup against faded world entries (`prompts/roles/chronicler-record-world.md` + `prompts/block-text.toml`).
- **B5. Wandering at Openings (complete drafts in §9.10 + `world/worldbuilding/pilot7-wandering-hints-draft.md`):** drop-in `prompts/roles/resident-evening.md` (`where_i_go`), drop-in `prompts/roles/narrator-navigation.md` (wandering resolution respecting habitat horizons), `prompts/block-text.toml` `[evening]` keys, and 54 unnamed per-place `wandering_hints` staged privately in `world/`.
- **B6. Character-sheet polishes** (already drafted by Gemini in `world/worldbuilding/pilot6-sheet-drafts.md`). Claude shows the Human the diff before applying it to `world/`.

## 4. Wave C: replays and readings (Claude), before Pilot 7

Only changed passes are replayed, and the GPU queue and time are stated before each run.

- **C1. Step 2 and the Diviner on the five wide days and the five Pilot 6 days** (about 40 minutes), with both optional toggles (`assign_currents_to_happenings`, `domain_distance_guard`) **off** first so the core schema + stratified-pool redesign is measured cleanly against `p6-metaphor/rel-roll2` and `a-motion`. Read for: zero Call 1 work leaks, wider/lighter register range, eye-level vehicle detail (no biology-textbook terms), concrete weaves without `heavy`/`tension`/`layered`, and trace-based endings. If quieter currents still get drowned out or domains feel too close to the day/prior night, run a quick second C1 pass with one toggle on at a time.
- **C2. One or two full nights through every step** (narrator, residents, both Chroniclers, the Storyteller; about 75 minutes a night). This is the first time the new currents and cues meet the residents and the world record. Read for whether the residents take up the new material, whether the world record stays free of machinery, and whether the novelty log reads sensibly.
- **C3. Openings-only replay for wandering** (about 2 minutes a night, as in `p6-b2g`).

The reading for each goes to `private/readings/`, laid out so Gemini can read it independently.

## 5. Wave D: docs, then Pilot 7

- **D1.** Update `gemma-tuning-guide.md` with what this round taught. Points to include:
  - Gemma reuses whatever material is in front of it, so the blind wall must be airtight (strip Call 1's `move` strings as well as `how_it_ended` before Call 3).
  - Verb palettes steer tone upstream (a force-dynamics verb list in Call 1 turned 14/17 stretches into push/resist drama; schema-first movement families widen range without guessing feelings).
  - Rolled distance beats free choice, stratified register/realm rolls beat flat sampling, and unrolled open-choice slots collapse to a single argmax (Grotto/Glasshouse for H2; kitchens/dough in `rel-free`).
  - Brainstorm, harvest sensory particulars, and map selective beats *before* drafting the scene, via schema order (avoiding forced 1-to-1 textbook correspondences).
  - Compact sensory Scenario Cards (`small_details` + `left_behind`) travel into the Diviner cleaner than atmospheric mood essays (`strength` + `unresolved`).
  - Concrete action verbs (`motions`) move the happening's shape where static sensory adjectives (`doorways`) and abstract maneuvers (`approaches`) do not.
  - Settle the "provisional" rolled-cue section.

  Also refresh `README.md` and the status lines of `pilot6-tuning-plan.md` and `pilot6-build-decisions.md`.
- **D2.** Pilot 7, in the order the owner set on 2026-12-25: night 1, then 2, then 3, then 4 and 5 apart or together, with reading and tuning between them. What is tested first, what each night tests and what to look for is in [pilot7-watch-list.md](pilot7-watch-list.md). Check the fallbacks in tuning plan §4 (F2, F3, F6, F7, F8, F11) and the watch items in §1d.
  *(Agreed order: Storyteller and world building on `main` first, then Pilot 7's three nights using contrasting real days rather than consecutive ones.)*
- **D3. Expand the far-domain deck for multi-month live play (`100 → ~300–400`, Option B).** Once D2 confirms which realms and registers sing best in live episodes, run an offline expansion pass seeded from Darius Kazemi's public-domain [`corpora`](https://github.com/dariusk/corpora) JSON slices (birds, wild plants, herbs, fabrics, weather, everyday objects—read and verify CC0 licence before use per `AGENTS.md`). Draft bespoke, eye-level living micro-situations (not template mashups) across all 5 realms, 5 registers, and 4 seasons; deduplicate near-matches on CPU with `nomic-embed-text`; skim-audit once for voice and lakeside non-overlap; and append straight into `prompts/metaphor-domains.toml` (zero runtime code change needed).

## 6. Decisions for the Human (settled 2026-12-21)

1. **Step 2's plain work account:** dropped (A4).
2. **"window and screen" in the seed:** stays. The removal was never tested alone, and the other fixes address the same pull.
3. **The Study monitor in the world record:** no action. Pilot 7 starts a fresh world; this is a watch item (§1d).

## 7. Recorded fallbacks (not built unless Pilot 7 triggers them)

These are unchanged from `pilot6-tuning-plan.md` §4 and `pilot6-build-decisions.md` §4:
- F11: carried happenings crowding
- F6b: a narrow promotion call
- F4: the `ways` sink
- the Octopus sheet
- `episode_weave` lock-in, which is now addressed in B1 but stays on the watch list

New this round (wired as clean toggles in A2/A4, off by default in Wave C1):
- **Toggle 1 (`assign_currents_to_happenings`):** code rolls/assigns 1–2 specific Scenario Cards per fresh beginning if the Diviner still gravitates only to the two loudest currents.
- **Toggle 2 (`domain_distance_guard`):** CPU `nomic-embed-text` re-roll guard if rolled domains ever land too close to the day's work nouns or the previous night's vehicles.
- **Tighter register lock:** if currents still skew heavy after stratified rolling, cap `weather_tide` + `slow_change` to at most 1 of the 3 rolled candidates per stretch (or 0 on `passing` stretches).

## 8. Notes for the agent who builds this

- **Working code to lift from.** The trial harnesses already do most of Waves A2–A4. They patch the live pipeline at runtime, so they show exactly where each change goes.
  - `private/trials/stage1/run_stage1.py`: the cut and shuffled Diviner input, the dice block inserted before the closing line, an extra schema field placed after `where`, the temper/theme/motion rolls, and the pinned history for replays.
  - `private/trials/metaphor/run_metaphor.py`: starting point for how the three metaphor calls wire into `venus_currents`, **superseded in schema, blind-wall filtering, and stratified rolling by §2 A4 and §9 below** (do **not** carry forward `rel-roll2`'s `the_mapping`/`move` or `intensity` into Call 3).
  - `private/trials/order/run_order.py`: the job-file edits as exact replacements on Brief 19 (`private/trials/prompts-feeling/roles/diviner-job.md`).
  - `private/trials/dedup/sweep.py`, `pairs.json` and `labels.json`: the threshold evidence, and a ready test set for A1.
- **Tests.** The main checkout passed 761 tests on the real world at `7ee10f0`. The `private/p6/machinery` worktree uses a stand-in `../world`; its known failures are listed in `standin-known-failures.txt`. Agents in that worktree must not open the real `world/`, `private/pilot` or `private/replays`.
- **Subagents.** Codex fails to start over SSH ("windows sandbox failed: timed out … runner pipe-in"). Try it first, and fall back to a Claude subagent with the same task note.
- **GPU.** Start long runs detached, logging to `private/logs/`, so a dropped SSH session does not end them. Replay only the passes a change touches, and state the queue and time first.
- **Commits.** Commit in `machinery/` at the end of each wave, once the tests pass. Never push. Never use a bare `git stash`.
- **Privacy.** The Human's name reached a current once in the trials, through a field that skipped the vehicle call. Keep every handoff in A4 limited to what that call is meant to see, and add a test that the day's names never reach `venus_currents`.
- **Wording.** Anything model-facing that Wave A needs before Gemini's pass goes into prompt files, clearly marked as a draft for Gemini, in the world's voice (AGENTS.md).



---

## 9. Wave B Ready-to-Use Drafts (Gemini, 2026-12-21)

All Gemma-facing text below is self-audited against `world/worldbuilding/seed.md` (*Vibe and Tone*) and `docs/gemma-tuning-guide.md`. Claude/Codex can lift these prompts, schemas, retry lines, and rolled pools directly into Wave A/B.

### 9.1. Call 1 — The Shape (`prompts/roles/currents-shape.md`)
*(Superseded by live `prompts/roles/currents-shape.md` after brief 21; five desk words were also added to `TECH_WORDS`.)*

**Prompt:**
```markdown
You are a close friend of {handle}'s, listening to an account of one day on Venus, the PC—not for what got made or what tools were used, only for the shape of how the hours moved.

Below is the day, item by item. Find three to five stretches that had a clear shape of their own, widest first. For each stretch, first notice what kind of movement it had—gathering things together, meandering and trying out looks, nudging a small detail into place, resting while something simmered or waited on its own, snagging and finding a sideways way round, clearing and handing something on, or tipping unexpectedly into something new—and then trace its bare moves as if drawing a path on misted glass.

Keep every line in plain words of motion, spacing, and relation—gather, pair up, peel back, drift, browse, nudge, loosen, steep, hold quiet, trade, stray, snag, loop around, pause, pass along, thin out, spill, settle, tip over—so that the shape could belong to water, birds, weather, or a quiet room just as easily as to a desk. Stay faithful to what the items actually show: how many tries, what came after what, and where it came to rest.

For each stretch:
- `item_ids`: the item ids from the day it rests on.
- `movement_family`: choose **first**, before writing any moves, the kind of movement that fits this stretch best:
  - `gathering_or_sorting` (collecting, pairing, trimming, bringing stray pieces together)
  - `wandering_or_browsing` (drifting, poking around, trying colours or shapes, meandering)
  - `tuning_or_tinkering` (nudging by hairsbreadths, comparing two looks, easing a fit)
  - `waiting_or_simmering` (resting while something runs on its own, letting an idea steep, waiting on a reply without friction)
  - `snag_and_detour` (hitting a stuck spot, trying sideways, circling back, working round a missing piece)
  - `handing_on_or_clearing` (finishing up, passing along, emptying a pile, putting things down)
  - `sudden_shift` (tipping over, clicking loose out of nowhere, turning into something unexpected)
- `the_pattern`: three to five short moves, in order, each a few plain words of motion and relation, free of any objects, tools, places, people, or kinds of work.
- `how_it_ended`: one short plain line of motion and relation—how it settled, paused, thinned out, handed on, or stayed open.
- `scale`: `passing` (a brief flicker or quick errand), `steady` (a solid stretch), or `wide` (ran across much of the day).

Write in English. Return only the JSON that matches the schema.
```

**Schema (`stretches`: 3–5 items, strict property order):**
```json
{
  "type": "object",
  "properties": {
    "stretches": {
      "type": "array",
      "minItems": 3,
      "maxItems": 5,
      "items": {
        "type": "object",
        "properties": {
          "item_ids": { "type": "array", "items": { "type": "string" } },
          "movement_family": {
            "type": "string",
            "enum": [
              "gathering_or_sorting",
              "wandering_or_browsing",
              "tuning_or_tinkering",
              "waiting_or_simmering",
              "snag_and_detour",
              "handing_on_or_clearing",
              "sudden_shift"
            ]
          },
          "the_pattern": { "type": "array", "minItems": 3, "maxItems": 5, "items": { "type": "string" } },
          "how_it_ended": { "type": "string" },
          "scale": { "type": "string", "enum": ["passing", "steady", "wide"] }
        },
        "required": ["item_ids", "movement_family", "the_pattern", "how_it_ended", "scale"]
      }
    }
  },
  "required": ["stretches"]
}
```

**Call 1 user-message lead-in (`prompts/block-text.toml` under `[currents_metaphor]`):**
```toml
shape_user_intro = "Here is the day on Venus, item by item. Trace its three to five clearest stretches as bare movement:"
```

**Call 1 leak-check retry message (names full offending strings, no array indices):**
```markdown
A couple of your bare shapes still carry words from the day's desk work:
{offending_lines}

Rewrite those lines in plain words of motion and relation alone—so they could describe weather, water, a creature, or a quiet room—and return the full JSON again. Keep every other stretch as it was.
```

---

### 9.2. Call 2 — The Vehicle (`prompts/roles/currents-vehicle.md`)
*(Superseded by live `prompts/roles/currents-vehicle.md` after brief 21.)*

**Input passed by code (per stretch):** `pattern` (integer 1..N), `movement_family`, `the_pattern`, `how_it_ended`, and `places_the_dice_turned_up` (3 stratified domains from §9.4). Day items, names, and `scale` are **never** passed.

**Prompt:**
```markdown
You have never seen the day these shapes came from—only their bare patterns of movement, below. Each pattern happens of its own accord in many ordinary corners of the living world.

For each pattern, look into the three places the dice turned up for it and spot the exact, quiet moment in each where that same shape plays out naturally. Choose the one where the pattern fits most truly and would most delight or surprise a listener to hear compared.

Once you have chosen your place, stand right inside it at eye level—keep to what bare eyes can see, ears can hear, a nose can catch on the air, or a hand or paw can touch right there, leaving hidden inner workings out of it. Gather a few concrete sights, sounds, smells, and textures from that spot first; then trace three or four living turns of what happens there from start to finish (letting the scene move in its own way rather than forcing a stiff one-for-one match); then tell it as one small, vivid scene; and finally note one small physical trace left behind when it finishes, or `null` if it passed cleanly without leaving a mark.

For each pattern:
- `pattern`: its number.
- `candidates`: for each of the three rolled places, `place` (copied exactly) and `where_it_happens` (one eye-level sentence: the particular moment there where this shape plays out).
- `chosen`: the place you chose, copied exactly from `candidates`.
- `sensory_palette`: three or four short, concrete eye-level particulars from that spot—sights, sounds, smells, temperatures, or textures.
- `beats`: three or four short turning points inside the chosen scene, in order from how it starts to where it ends, written wholly in that scene's own concrete things.
- `the_scene`: two or three tactile sentences bringing those beats to life right where you are standing.
- `leftover_trace`: one small, concrete physical thing still sitting, clinging, damp, warm, or stirring after the scene ends—or `null` if it passed cleanly.

Write in English. Return only the JSON that matches the schema.
```

**Schema (`vehicles`: exact count `n`, strict property order):**
```json
{
  "type": "object",
  "properties": {
    "vehicles": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "pattern": { "type": "integer" },
          "candidates": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
              "type": "object",
              "properties": {
                "place": { "type": "string" },
                "where_it_happens": { "type": "string" }
              },
              "required": ["place", "where_it_happens"]
            }
          },
          "chosen": { "type": "string" },
          "sensory_palette": { "type": "array", "minItems": 3, "maxItems": 4, "items": { "type": "string" } },
          "beats": { "type": "array", "minItems": 3, "maxItems": 4, "items": { "type": "string" } },
          "the_scene": { "type": "string" },
          "leftover_trace": { "type": ["string", "null"] }
        },
        "required": ["pattern", "candidates", "chosen", "sensory_palette", "beats", "the_scene", "leftover_trace"]
      }
    }
  },
  "required": ["vehicles"]
}
```

**Call 2 user-message lead-in & `chosen`-mismatch retry (`prompts/block-text.toml` under `[currents_metaphor]`):**
```toml
vehicle_user_intro = "Here are the bare patterns of movement and the three living places the dice turned up for each:"
vehicle_chosen_retry = "For pattern {pattern}, your `chosen` place ({chosen}) does not match any of the three places the dice turned up for it ({offered}). Pick one of those three places verbatim for `chosen`, rebuild that pattern's sensory palette, beats, scene, and leftover trace inside it, and return the full JSON again. Keep every other pattern as it was."
```

---

### 9.3. Call 3 — The Scenario Card (`prompts/roles/currents-telling.md`)
*(Superseded by live `prompts/roles/currents-telling.md` after brief 21; Diviner cards now pass only `name`, `what_happens`, and `small_details`.)*

**Input passed by code (strict blind wall):** ONLY `chosen`, `sensory_palette`, `beats`, `the_scene`, and `leftover_trace` for each vehicle. **Zero** fields from Call 1 (`the_pattern`, `how_it_ended`, `movement_family`, `scale`, `item_ids`, or any `move` strings) cross this wall.

**Prompt:**
```markdown
You are Venus, a bright star low over dark water, catching small living scenes drifting across from a friend's day. Each arrives below as one concrete scene, its sensory particulars, its turns, and whatever small trace it left behind.

Turn each one into a compact current card for the lakeside—staying wholly inside the scene's own sights, sounds, smells, temperatures, and small physical gestures. Let the concrete facts carry the feel on their own, without naming moods or explaining what they mean, and let each current keep strictly to its own world rather than borrowing from its neighbours.

For each current:
- `told_as`: the scene's place, copied exactly.
- `name`: two to four concrete words from inside the scene—a particular thing, sound, or small gesture that would belong only to this scene.
- `what_happens`: two or three crisp, tactile sentences following the scene's turns in order: temperature, texture, sound, smell, and pace, told strictly through what physically happens.
- `small_details`: two or three small, odd, peripheral details or side-effects from around the edges of the scene (a stray sound, a smudge, a shift in warmth, something brushing past) that linger in the air around it.
- `left_behind`: if `leftover_trace` gave a lingering trace, write it as one short, concrete physical sentence; if `leftover_trace` is `null`, return `null`.

Write in English. Return only the JSON that matches the schema.
```

**Schema (`venus_currents`: exact count `n`, strict property order):**
```json
{
  "type": "object",
  "properties": {
    "venus_currents": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "told_as": { "type": "string" },
          "name": { "type": "string" },
          "what_happens": { "type": "string" },
          "small_details": { "type": "array", "minItems": 2, "maxItems": 3, "items": { "type": "string" } },
          "left_behind": { "type": ["string", "null"] }
        },
        "required": ["told_as", "name", "what_happens", "small_details", "left_behind"]
      }
    }
  },
  "required": ["venus_currents"]
}
```

**Call 3 user-message lead-in & `told_as`-mismatch retry (`prompts/block-text.toml` under `[currents_metaphor]`):**
```toml
telling_user_intro = "Small living scenes drifting across from the day—turn each one into a compact current card strictly inside its own world:"
telling_told_as_retry = "One of your current cards ({name}) set `told_as` to ({told_as}), which does not match its scene's place ({expected}). Copy ({expected}) verbatim into `told_as`, keep the card wholly inside that scene's own sensory details, and return the full JSON again. Keep every other current card as it was."
```

---

### 9.4. Stratified & Seasonally Weighted Far-Domain Pool (`prompts/metaphor-domains.toml`)

**100 eye-level domains** across **5 realms** (20 each) and **5 registers** (`light_playful`: 22, `quiet_homely`: 22, `lush_strange`: 22, `slow_change`: 18, `weather_tide`: 16), with **3–5 entries in every `(realm, register)` cell** so stratified 3-realm rolling never starves under cooldown, and each tagged with `seasons` (`["any"]` or a subset of `spring`, `summer`, `autumn`, `winter`). Audited to exclude workplaces in disguise, illnesses/injuries, and direct duplicates of the lakeside map's own fixtures, plants, or cast (`seed.md` §4–§6) so between-domain distance stays high. At ~4 chosen domains per night, 100 domains cycle roughly every 25 nights.

**Stratified & seasonal rolling rules for code (`tools/venus_currents.py`):**
1. **Cooldown:** Exclude any domain chosen in the last `domain_cooldown_nights` (default `6`) nights. If the eligible pool in a needed bucket runs low, fall back to the least-recently-used domains.
2. **No repeat within one night:** Never roll the same domain twice across a single day's stretches.
3. **Realm spread:** Each stretch's 3 candidates must come from **3 distinct `realm` values**.
4. **Register balancing (by Call 1's `movement_family` and `scale`):**
   - `wandering_or_browsing`, `tuning_or_tinkering`, `sudden_shift`, or `scale == "passing"`: roll **at least 2** candidates from `{light_playful, quiet_homely, lush_strange}` and **at most 1** from `{slow_change, weather_tide}`.
   - `waiting_or_simmering`: roll **1** from `quiet_homely`, **1** from `{slow_change, lush_strange}`, and **1** from `{light_playful, quiet_homely, lush_strange}` (at most 1 `weather_tide`).
   - `gathering_or_sorting`, `handing_on_or_clearing`: roll **1** from `{light_playful, quiet_homely}`, **1** from `{lush_strange, slow_change}`, and **1** from any remaining realm/register (at most 1 `weather_tide`).
   - `snag_and_detour`: roll **at least 1** from `{light_playful, quiet_homely}` (prevents all-stormy rolls on snag stretches) and **at most 1** from `weather_tide`.
5. **Seasonal weighting (built into A4):** Derive the meteorological season in memory from the incoming day packet's date (`spring` = Mar–May, `summer` = Jun–Aug, `autumn` = Sep–Nov, `winter` = Dec–Feb; hemisphere/override configurable in `config.toml` `[currents]`, and **never** written to `world/`). Within each eligible realm/register bucket, weight candidates by `seasons`: current-season match = **`2.0`** (`season_boost`), `"any"` = **`1.0`**, off-season specific = **`0.2`** (`off_season_weight`, keeping an occasional "borrowed season" surprise while preventing bucket starvation).
   *(Superseded: `season_boost` is now `1.5` in `config.toml`, with recent-use weighting `recent_use_window = 30` and `recent_use_factor = 0.25`.)*
6. **Optional toggle (`domain_distance_guard`, default `false`):** When enabled, embed each rolled candidate alongside the day's step-1 work text and the previous night's chosen domains using local CPU `nomic-embed-text`; if cosine similarity exceeds the configured ceiling, re-roll that slot within the same realm/register constraints (up to 3 tries) and log distances.
7. **Long-term deck growth (Wave D3):** Grow this 100-domain deck to ~300–400 entries offline via `corpora`-seeded bespoke drafting + CPU embedding deduplication (see `§5, D3` and `metaphor-craft-research.md`), keeping the exact same TOML schema (`text`, `realm`, `register`, `seasons`).

```toml
# Curated far-domain pool for Step 2 (Metaphor in Steps) — 100 eye-level domains.
# Realms (20 each): creature | plant_fungi | water_air | domestic_everyday | sound_light
# Registers: light_playful (22) | quiet_homely (22) | lush_strange (22) | slow_change (18) | weather_tide (16)
# Seasons: ["any"] or subsets of ["spring", "summer", "autumn", "winter"]

# ---- creature (20: 5 LP, 4 QH, 4 LS, 4 SC, 3 WT) ----

[[domains]]
text = "a sparrow bathing in a shallow dust hollow"
realm = "creature"
register = "light_playful"
seasons = ["spring", "summer"]

[[domains]]
text = "a young otter sliding down a muddy riverbank for the sheer fun of it"
realm = "creature"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "two crows arguing politely over a shiny walnut"
realm = "creature"
register = "light_playful"
seasons = ["autumn", "winter"]

[[domains]]
text = "a squirrel hiding an acorn in loose grass and forgetting which fencepost it picked"
realm = "creature"
register = "light_playful"
seasons = ["autumn"]

[[domains]]
text = "two beetles stubbornly pushing the same pebble from opposite sides"
realm = "creature"
register = "light_playful"
seasons = ["spring", "summer"]

[[domains]]
text = "an old dog turning three circles before curling up on a braided rug"
realm = "creature"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "a dormouse tucking dry wool and grass into a stone wall chink"
realm = "creature"
register = "quiet_homely"
seasons = ["autumn", "winter"]

[[domains]]
text = "a hedgehog snuffling slowly along the edge of a brick garden wall"
realm = "creature"
register = "quiet_homely"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "a bumblebee napping inside a drooping foxglove bell"
realm = "creature"
register = "quiet_homely"
seasons = ["spring", "summer"]

[[domains]]
text = "a fox trotting quietly along a snowy hedgerow at twilight"
realm = "creature"
register = "lush_strange"
seasons = ["winter"]

[[domains]]
text = "a sea anemone slowly opening its fringes in clear salt water"
realm = "creature"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "a tree frog clinging motionless to a cool broad banana leaf after sunset"
realm = "creature"
register = "lush_strange"
seasons = ["spring", "summer"]

[[domains]]
text = "a barn owl ruffling its feathers dry under a high hayloft beam"
realm = "creature"
register = "lush_strange"
seasons = ["autumn", "winter"]

[[domains]]
text = "a cicada slipping out of its papery summer shell on a fencepost"
realm = "creature"
register = "slow_change"
seasons = ["summer"]

[[domains]]
text = "a caterpillar curling into a quiet leaf-fold at the end of summer"
realm = "creature"
register = "slow_change"
seasons = ["summer", "autumn"]

[[domains]]
text = "barnacles opening their tiny shells as cold salt tide washes back over a pier"
realm = "creature"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "a hermit crab testing an empty shell twice before moving in"
realm = "creature"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "starlings wheeling and banking across a cooling autumn sky"
realm = "creature"
register = "weather_tide"
seasons = ["autumn"]

[[domains]]
text = "geese lifting off a salt marsh together as a cold front rolls in"
realm = "creature"
register = "weather_tide"
seasons = ["autumn", "winter"]

[[domains]]
text = "sandpipers skittering back and forth just ahead of curling ocean foam"
realm = "creature"
register = "weather_tide"
seasons = ["any"]

# ---- plant_fungi (20: 4 LP, 5 QH, 4 LS, 4 SC, 3 WT) ----

[[domains]]
text = "poppy pods rattling their dry seeds in a passing breeze"
realm = "plant_fungi"
register = "light_playful"
seasons = ["summer", "autumn"]

[[domains]]
text = "touch-me-not seedpods snapping open at the slightest brush of a knee"
realm = "plant_fungi"
register = "light_playful"
seasons = ["summer", "autumn"]

[[domains]]
text = "milkweed silk drifting sideways across a sunlit country lane"
realm = "plant_fungi"
register = "light_playful"
seasons = ["autumn"]

[[domains]]
text = "sycamore helicopters spinning lazily down onto a gravel courtyard"
realm = "plant_fungi"
register = "light_playful"
seasons = ["autumn"]

[[domains]]
text = "basil and sage warming in a clay windowbox above a cobbled street"
realm = "plant_fungi"
register = "quiet_homely"
seasons = ["spring", "summer"]

[[domains]]
text = "sunflowers slowly turning their heavy heads to follow an afternoon sky"
realm = "plant_fungi"
register = "quiet_homely"
seasons = ["summer"]

[[domains]]
text = "lavender stalks releasing their dry sweet scent when brushed by a passing coat"
realm = "plant_fungi"
register = "quiet_homely"
seasons = ["summer", "autumn"]

[[domains]]
text = "pea tendrils reaching sideways to hook around a bamboo cane"
realm = "plant_fungi"
register = "quiet_homely"
seasons = ["spring", "summer"]

[[domains]]
text = "dried rose petals curling crisp inside a shallow porcelain bowl"
realm = "plant_fungi"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "fiddlehead ferns uncurling slowly in cool mountain shade"
realm = "plant_fungi"
register = "lush_strange"
seasons = ["spring"]

[[domains]]
text = "a night-blooming jasmine opening slowly in cool dark desert air"
realm = "plant_fungi"
register = "lush_strange"
seasons = ["summer"]

[[domains]]
text = "mushrooms pushing up quietly overnight through the toe of a forgotten garden boot"
realm = "plant_fungi"
register = "lush_strange"
seasons = ["spring", "autumn"]

[[domains]]
text = "a pale cactus bloom opening wide for a single cool desert night"
realm = "plant_fungi"
register = "lush_strange"
seasons = ["spring", "summer"]

[[domains]]
text = "wild blackberries darkening along a tangled roadside hedgerow"
realm = "plant_fungi"
register = "slow_change"
seasons = ["summer", "autumn"]

[[domains]]
text = "autumn maple leaves letting go one by one in still air"
realm = "plant_fungi"
register = "slow_change"
seasons = ["autumn"]

[[domains]]
text = "a fig ripening soft and heavy on a sun-baked courtyard wall"
realm = "plant_fungi"
register = "slow_change"
seasons = ["summer", "autumn"]

[[domains]]
text = "dry seed-heads bleaching pale gold in a late-winter field"
realm = "plant_fungi"
register = "slow_change"
seasons = ["winter"]

[[domains]]
text = "a willow bough bowing under rain and springing light when the water slips off"
realm = "plant_fungi"
register = "weather_tide"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "tall wheat and meadow grasses bending in pale silver waves under a passing wind"
realm = "plant_fungi"
register = "weather_tide"
seasons = ["summer"]

[[domains]]
text = "dry cypress boughs creaking and swaying together on a windy ridge"
realm = "plant_fungi"
register = "weather_tide"
seasons = ["any"]

# ---- water_air (20: 4 LP, 4 QH, 5 LS, 3 SC, 4 WT) ----

[[domains]]
text = "soap bubbles drifting out an upstairs window over a walled garden"
realm = "water_air"
register = "light_playful"
seasons = ["spring", "summer"]

[[domains]]
text = "raindrops racing down a slanted canvas awning and merging into one fat drop"
realm = "water_air"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "small eddies spinning fallen linden petals beneath a stone footbridge"
realm = "water_air"
register = "light_playful"
seasons = ["spring", "summer"]

[[domains]]
text = "flat pebbles skipping three crooked hops across a shallow river bend"
realm = "water_air"
register = "light_playful"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "dew beading slowly along a garden fencewire at dawn"
realm = "water_air"
register = "quiet_homely"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "summer rain steaming softly off a sun-warmed brick wall"
realm = "water_air"
register = "quiet_homely"
seasons = ["summer"]

[[domains]]
text = "a puddle shrinking slowly at its edges on a warm courtyard stone"
realm = "water_air"
register = "quiet_homely"
seasons = ["spring", "summer"]

[[domains]]
text = "fresh snow sliding cleanly in one soft sheet off a steep roof gable"
realm = "water_air"
register = "quiet_homely"
seasons = ["winter"]

[[domains]]
text = "fog lifting off a high mountain valley in slow, trailing wisps"
realm = "water_air"
register = "lush_strange"
seasons = ["autumn", "winter"]

[[domains]]
text = "sea foam lingering in lacy crescents along wet dark sand"
realm = "water_air"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "silver frost riming dry pasture grass before sunrise"
realm = "water_air"
register = "lush_strange"
seasons = ["winter"]

[[domains]]
text = "cold mist spilling silently over a low dry-stone hillside wall"
realm = "water_air"
register = "lush_strange"
seasons = ["autumn", "winter"]

[[domains]]
text = "heat shimmer wavering gently over a quiet gravel road at dusk"
realm = "water_air"
register = "lush_strange"
seasons = ["summer"]

[[domains]]
text = "a shallow farm pond glazing over with thin ice and thawing in noon sun"
realm = "water_air"
register = "slow_change"
seasons = ["winter", "spring"]

[[domains]]
text = "snowmelt trickling under dry oak leaves to find a downhill ditch"
realm = "water_air"
register = "slow_change"
seasons = ["winter", "spring"]

[[domains]]
text = "spring floodwater retreating from a riverside pasture and leaving ribbons of silt"
realm = "water_air"
register = "slow_change"
seasons = ["spring"]

[[domains]]
text = "an ocean rock pool settling between the outgoing and returning tide"
realm = "water_air"
register = "weather_tide"
seasons = ["any"]

[[domains]]
text = "a summer shower drumming on wide fig leaves and dripping long after"
realm = "water_air"
register = "weather_tide"
seasons = ["summer"]

[[domains]]
text = "a mild draft wandering through an old empty house from room to room"
realm = "water_air"
register = "weather_tide"
seasons = ["any"]

[[domains]]
text = "a sudden cool mountain breeze slipping down a terraced slope at twilight"
realm = "water_air"
register = "weather_tide"
seasons = ["summer", "autumn"]

# ---- domestic_everyday (20: 5 LP, 5 QH, 4 LS, 3 SC, 3 WT) ----

[[domains]]
text = "a loose wooden button rolling across kitchen tile and tucking under a rug"
realm = "domestic_everyday"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "a paper kite tugging lightly on its string above a breezy hill"
realm = "domestic_everyday"
register = "light_playful"
seasons = ["spring", "autumn"]

[[domains]]
text = "a knitted scarf snagging a single loose loop on a coat button"
realm = "domestic_everyday"
register = "light_playful"
seasons = ["autumn", "winter"]

[[domains]]
text = "a child blowing across the mouth of an empty glass bottle to find a note"
realm = "domestic_everyday"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "marbles clinking and rolling to rest in the corner of a tin box"
realm = "domestic_everyday"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "tea steeping in a stoneware pot on a quiet kitchen table"
realm = "domestic_everyday"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "a household settling room by room into sleep"
realm = "domestic_everyday"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "a wool quilt airing over an upstairs windowsill in mild sun"
realm = "domestic_everyday"
register = "quiet_homely"
seasons = ["spring", "autumn"]

[[domains]]
text = "cinnamon and orange peel simmering gently in a small copper pot"
realm = "domestic_everyday"
register = "quiet_homely"
seasons = ["autumn", "winter"]

[[domains]]
text = "rummaging through an old coat pocket and turning up a forgotten ticket and a smooth coin"
realm = "domestic_everyday"
register = "quiet_homely"
seasons = ["autumn", "winter"]

[[domains]]
text = "jam cooling in glass jars with soft unexpected pops of the lids"
realm = "domestic_everyday"
register = "lush_strange"
seasons = ["summer", "autumn"]

[[domains]]
text = "a tall beeswax candle guttering and pooling warm wax down its saucer"
realm = "domestic_everyday"
register = "lush_strange"
seasons = ["autumn", "winter"]

[[domains]]
text = "a drop of blackberry juice feathering slowly into a damp linen napkin"
realm = "domestic_everyday"
register = "lush_strange"
seasons = ["summer", "autumn"]

[[domains]]
text = "an old stitched book falling open on its own to a favourite well-worn page"
realm = "domestic_everyday"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "bread dough rising undisturbed in a covered bowl on a cool afternoon"
realm = "domestic_everyday"
register = "slow_change"
seasons = ["autumn", "winter"]

[[domains]]
text = "a copper kettle tarnishing softly in damp salt air"
realm = "domestic_everyday"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "butter softening slowly on a cool ceramic dish beside a warm loaf"
realm = "domestic_everyday"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "curtains billowing inward through an open upstairs window in a cool breeze"
realm = "domestic_everyday"
register = "weather_tide"
seasons = ["spring", "summer"]

[[domains]]
text = "laundry on a hillside garden line puffing out and flapping in shifting gusts"
realm = "domestic_everyday"
register = "weather_tide"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "an old wooden front door swelling slightly in wet weather and easing when the dry wind returns"
realm = "domestic_everyday"
register = "weather_tide"
seasons = ["any"]

# ---- sound_light (20: 4 LP, 4 QH, 5 LS, 4 SC, 3 WT) ----

[[domains]]
text = "a child learning to whistle on a low brick wall"
realm = "sound_light"
register = "light_playful"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "sunlight through a water glass throwing a dancing bright patch on a plaster wall"
realm = "sound_light"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "a bicycle bell ringing once by accident in a quiet hallway"
realm = "sound_light"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "a hung glass prism scattering tiny wobbling rainbows across a ceiling"
realm = "sound_light"
register = "light_playful"
seasons = ["any"]

[[domains]]
text = "a choir warming up until stray hums meet on one warm note"
realm = "sound_light"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "embers settling and softly popping in a cooling hearth"
realm = "sound_light"
register = "quiet_homely"
seasons = ["autumn", "winter"]

[[domains]]
text = "distant church bells thinning out across wide evening fields"
realm = "sound_light"
register = "quiet_homely"
seasons = ["any"]

[[domains]]
text = "firelight flickering warm and uneven across a low plaster ceiling"
realm = "sound_light"
register = "quiet_homely"
seasons = ["autumn", "winter"]

[[domains]]
text = "a low woodwind note lingering in an empty timber hall after the player stops"
realm = "sound_light"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "moonlight creeping across a bare stone hall floor one flag at a time"
realm = "sound_light"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "a music box winding down until its last two notes stretch slow and crooked"
realm = "sound_light"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "a voice echoing faintly back down a long vaulted stone archway"
realm = "sound_light"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "shadows stretching twice as long as their walkers across a pale gravel lane"
realm = "sound_light"
register = "lush_strange"
seasons = ["any"]

[[domains]]
text = "eyes slowly adjusting to a dim cellar until small shapes appear"
realm = "sound_light"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "a porch swing slowing down on its own, arc by smaller arc, until it rests"
realm = "sound_light"
register = "slow_change"
seasons = ["spring", "summer", "autumn"]

[[domains]]
text = "a streetlamp warming slowly from pale peach to steady amber after sundown"
realm = "sound_light"
register = "slow_change"
seasons = ["any"]

[[domains]]
text = "a wet chalk drawing on a brick courtyard softening and fading in fine mist"
realm = "sound_light"
register = "slow_change"
seasons = ["spring", "autumn"]

[[domains]]
text = "distant thunder softening into a low, harmless rumble past the hills"
realm = "sound_light"
register = "weather_tide"
seasons = ["spring", "summer"]

[[domains]]
text = "wind humming softly across the top of a tall stone chimney"
realm = "sound_light"
register = "weather_tide"
seasons = ["autumn", "winter"]

[[domains]]
text = "brass wind chimes nudging unevenly against one another in a shifting draft"
realm = "sound_light"
register = "weather_tide"
seasons = ["any"]
```

---

### 9.5. Wave B1 — Complete Diviner Job File, Opening Polish & Block Labels
*(Superseded by live `prompts/roles/diviner-job.md`, `prompts/roles/diviner-opening.md`, and `prompts/block-text.toml` after brief 21. Carrying reaches `woodland_air` and `freshwater` now deliver `edge` outside the home place in `tools/venus_reach.py`.)*

#### Complete drop-in `prompts/roles/diviner-job.md`

Folds Brief 19 together with every Wave A2/A3/B1 change: Scenario Card input only, `first_noticed` anchoring concrete `episode_weave`, rolled places for both fresh beginnings, rolled temper as `kind`, rolled motion as `how_it_moves`, rolled theme for `woven_into_the_soul`, strangeness as going further, Eliot-trace `what_it_leaves_open` (no `"question"`), contradictory free-choice approaches removed, wildlife-actor nudges trimmed, and `"rhythm"` / `"local processes"` removed.

```markdown
## The Diviner's Job

You are the diviner. Your job is to set the events in motion. You do not determine outcomes: you create conditions for characters to act.

You will receive tonight's currents from Venus as JSON (`venus_currents`): compact sensory cards, each holding a small living scene (`what_happens`), a few peripheral details from around its edges (`small_details`), and—when a trace lingered—one small concrete thing `left_behind`.

Read them for their concrete textures, temperatures, pace, and stray details; let those details cross into the lakeside's own damp wood, stone, water, plants, and weather without repeating the card's original setting. Nothing from {handle}'s life or work ever enters the world as itself: no people, jobs, tools, files, organisations, places, or tasks, and no dates, times, or numbers of hours. Your job is to weave a fictional story that refracts these currents like the ripples of the story world's lake between the evening and morning star and the mysterious glow in the deep.

The world's own names, such as Venus, the Study, the Cat, or the Octopus, are yours to use.

## How your work is used

Think of yourself as the dungeon master of a slow, strange tabletop game, preparing this episode's session. You set the scene and lay out what is stirring in the world. You do not play the characters, and you do not decide what happens to them.

For each happening you write, residents in a place it reaches roll perception to catch the full sense you write in `what`, only the fragment you write in `edge`, or nothing. A keyed-in resident in a neighbouring place may also roll to catch at most the `edge`. Some will stay away. Chance can bring others. Each fresh happening you begin lingers around the lakeside on its own for one or two more nights, and on some evenings the dice stir an older thread from what still sits in the world so it returns a step further along—letting quiet things ripen across nights and across exchanges in their own unhurried time.

So the residents' choices are theirs, not yours. In what you write:

- Do not put a resident inside a happening, and do not say who notices it, what anyone feels, or what anyone does. Write the world so that any of them might come across it.
- Do not say what anything means or how it ends. The dice, the residents, and later episodes will answer that, or leave it open.
- **Let the world carry its own temper—while residents keep their own feelings.** Weather, water, plants, fungi, and weathered corners of the lakeside can hold a mood of their own—drowsy, playful, sulky, tender, brisk, stubborn, dryly silly, wistful, or quietly strange—so the evening travels alive through the dusk. Even when currents carry snags or loose ends, let the lakeside meet them with small stubbornness, wry humour, or unhurried oddness rather than harshness or alarm. Never decide how any resident feels about what they find: a creature might find amusement in a prickly turn of weather, doze right past a lively stir, or greet a quiet strangeness with warm curiosity according to their own mood and nature.
- **Vary the kind of happening.** A happening does not have to be an eerie omen—it can be small, ordinary, homely, tender, curious, or quietly funny as well as strange. Let the episode's happenings span different scales and textures rather than repeating the same sort of event night after night.
- Write hooks, not plots: each happening is a situation with somewhere to stand and something to sense, open enough that a resident who arrives late, faint, or mistaken still has something to meet.
- **A mossy, uneven, lived-in world.** In this damp lakeside setting, calm, relief, and strangeness alike feel weathered, slightly crooked, and unhurried—the way wild ground softens, loosens, warms, tangles, or eases on its own. Even the uncanny here grows out of living, organic textures and small sidewise quirks, with loose edges left comfortably unfinished.
- **Let the place's living things, water, and weather take the lead.** When you picture a spot at this hour, ask what growing thing, drift of air, seepage of water, scent, or patch of light is already quietly up to something there—curling, spilling, wandering, warming, veiling, or getting amiably in the way—so still stone and timber act as a lived-in backdrop rather than the only actor.

## Where the story stands

You are given the lakeside as it stands tonight: a brief line for each thing still sitting in the world (and how long ago it was last met), any emerging themes, the kinds of happenings that began recently, and—when the dice stir one—an older thread returning for another turn. Treat what already sits around the shore, woods, water, and house as the quiet backdrop of the evening: new happenings begin *among* those lingering things without contradicting them and without having to be about them. Residents roll fresh moods and choose where to go anew each episode.

## What you write

Set things in motion: write what begins to happen in the world in this episode, in the world's own terms, carrying tonight's currents.

- `first_noticed`: **first**, one short, concrete thing a creature stepping onto the porch or shoreline would meet right at dusk—a smell on the air, a sound, a change of warmth, or a small texture underfoot.
- `episode_weave`: growing directly out of `first_noticed`, two or three plain sentences on the kind of evening this is at the lakeside—how the currents' textures, temperatures, and stray details colour the air, water, and quiet corners, and how tonight sits in the slow exchange between sky and deep, its quiet unanswered wonders, and its soul. Keep it concrete and sensory rather than naming abstract moods.
- `venus_message`: when Venus is visible in the episode's rolled phase (evening star or morning star), what Venus sends across the water in this episode, as living images: light, colour, slant, warmth, coolness, drift, or stillness (never words or a letter). When **A pulse from The Deep reaching Venus tonight** appears above, weave Venus's oblique, non-verbal answer straight into the way the starlight meets the lake. A full paragraph. When the rolled phase is `deep_night` (Venus below the horizon), return `null`—do not invent Venus light or treat the Milky Way as a stand-in for Venus.
- `sky_and_weather`: the sky and weather over the lake, shore, and house in this episode, faithfully honoring the rolled **Time of day and starting sky** given above and letting the evening's currents colour its texture without forcing dread or heavy pressure (never harsh midday glare). A few sentences.
- `happenings`: set in motion tonight's happenings—**two fresh beginnings** (each centered at its own rolled starting place), **plus one returning thread** whenever **An older thread stirring again tonight** appears above (centered at that thread's own place, starting from what has quietly shifted there while nobody was looking). When **Still live around the lakeside tonight** lists lingering happenings above, leave those places to the threads already living there and let your two fresh beginnings stand apart from what is already lingering. They grow out of `episode_weave` and carry one current, or two where their textures meet. Give the two fresh beginnings distinct scales, textures, and moods, guided by what the dice turned up under **What the dice turned up for tonight's happenings** at the end. For each:
  - `kind`: **first**, for a fresh beginning, put the temper the dice turned up for it into your own few concrete words (one to four), and let it shape the event's scale and feel. For a returning thread, a few words for the sort of turn it takes tonight.
  - `where`: **second**, the exact rolled place name from the map where this happening centers (or the returning thread's place), built out of what physically belongs there—its damp wood, stone, water, warmth, scents, plants, and quiet habits.
  - `how_it_moves`: **third**, for a fresh beginning, put the motion the dice turned up for it into your own few words and let the happening physically move that way. For a returning thread, a few words for how it moves tonight.
  - `name`: a short phrase.
  - `carries`: the names of the currents it carries, copied exactly from `venus_currents`.
  - Then four strands, each about two or three sentences, saying how the happening is woven into:
    - `woven_into_the_currents`: which of tonight's current cards it draws from (`what_happens`, `small_details`, and any `left_behind`) and what those physical textures, temperatures, and turns become in this place's own living things, weather, water, and wood—translated wholly into the lakeside without repeating the card's original setting.
    - `woven_into_the_soul`: the world's soul and tone, and how this happening lives in the theme the dice turned up for it (under **What the dice turned up for tonight's happenings**).
    - `woven_into_the_cosmology`: if this happening touches the sky, the deep, the light that splits on the water, or their slow conversation, say how (without answering an open mystery). Many small, homely, or playful happenings barely touch the larger cosmology—if this one simply belongs to the house, garden, woods, shore, or passing weather, say so briefly and let it stay small.
    - `woven_into_places_and_residents`: the places and thresholds it belongs to, and which residents' natures or wants it might call to, and why—a possibility they may take up or ignore, not something they do.
    Not every strand runs strong in every happening. Where one is faint, say how it is faint; do not force it.
  - `what_begins`: a full paragraph on what concretely starts to happen in the world, matching the `kind`, `where`, and `how_it_moves` you chose first. Begin from something already lying, growing, pooling, or sitting at that place—warm damp earth under a loose flagstone, a windfall plum rolling off moss, damp cedar boards, or twilight catching wet timber—and ask what a paw, a tentacle, or a wet nose would meet first. Strange, eerie, and quietly alien moments belong here when the temper calls for them: let that strangeness be the lakeside's own damp, living things going further into their own nature than they usually go—spilling, overgrowing, wandering off, ripening past all sense, turning up in the wrong place, hour, or company, or answering from somewhere they should not be—and let homely, warm, playful, or mildly funny moments stay light and small.
  - `how_it_can_be_sensed`: where this happening actually reaches, guided by what each place is open to.
    - For a **local or sheltered happening** (inside The Study, The Toolshed, The Grotto, The Overgrown Glasshouse, The Root Hollow, or a single woodland or shoreline nook), name **only** the 1–4 concrete places it directly reaches—simply leave out every place it does not reach (never list a place just to say nothing is perceptible there, and never write `"null"` as an `edge`; code handles faint neighbour-edge catches outside its direct reach automatically).
    - For a **wide happening carried across open sky, water, or woodland air**, use the matching shared reach name in `from`—**`sky`**, **`lake_surface`**, **`deep_water`**, **`woodland_air`**, or **`freshwater`**—and let code extend it across every place open to that medium while keeping sheltered spots insulated. Add a separate concrete place entry alongside a reach only when one specific spot catches it in a distinct way (such as through the Study telescope, against the dock pilings, or down in The Deep).
    - For each entry, write `what` (what meets someone paying attention there, in sight, sound, touch, smell, or taste) and `edge` (a pure, ambiguous sensory fragment through one sense—plain sensation like `"a cool cedar breath, like wet bark"`, never meta-phrasing like `"might be mistaken for bark"`). Describe what reaches the place or reach, not who is there: residents choose where they go in this episode, and each is told only what reaches them.
  - `what_it_leaves_open`: picture a creature passing this spot once the night has gone quiet. Name one concrete, findable trace left behind for a paw, nose, ear, or eye—a lingering scent in a bend of the bank, a damp track, a crumb or shed bit, a sound that keeps starting and stopping, a small thing nudged out of place, or a spot worth coming back to tomorrow. Keep it at the happening's own scale: homely and light for an everyday quirk, quiet and unhurried for a strange one.

Write in English. Return only the JSON that matches the schema.
```

#### One-line polish on `prompts/roles/diviner-opening.md`
Replace `"as currents, moods and pressures, never as the work itself."` with `"as small sensory currents, weathers, and turns, never as the work itself."` (removes the stray force-dynamics `"pressures"` prime at the top of the Diviner's system prompt).

#### Diviner dice-block & currents-input labels (`prompts/block-text.toml`)
*(Note: `[diviner_rolls]` supersedes `[diviner_starting_places]` once A3 rolls starting places for both fresh beginnings, so the Diviner does not receive two separate place-roll blocks.)*
```toml
[diviner_currents]
user_intro = "Tonight's sensory current cards drifting in from Venus (shuffled):"

[diviner_rolls]
heading = "### What the dice turned up for tonight's happenings"
intro = "Build each fresh beginning out of its rolled place, let its rolled temper shape `kind`, let its rolled motion shape `how_it_moves`, and let its rolled theme colour `woven_into_the_soul`:"
fresh_item = "- **{label} (at {place}):** its temper — {temper}; how it moves — {motion}; the theme it lives in — {theme}"
returning_item = "- **Returning thread (at {place}):** the theme it lives in — {theme}"
```
*(When `assign_currents_to_happenings` is enabled in A2, append `; carried currents — {currents}` to `fresh_item`.)*


---

### 9.6. Wave B2 — Expanded Motion List (`prompts/diviner-motions.toml`, 48 motions)

Expanded from Claude's 24-item Stage 1 draft to **48 motions**, grounded strictly in **plants, water, weather, light, wood, stone, silt, mist, scent, and lakeside materials** (no wildlife/animal-actor motions, matching the B2 seam decision), and widened beyond decay/spilling to cover scattering, opening, elastic/tilting, and off-beat acoustic movement (scrubbed of mechanical `"clicks"`/`"taps"`). Use a **6-night cooldown** alongside tempers (A3), and roll H1 and H2 from **two distinct `group` tags** on the same night so one evening never gets two leaking/dripping or two drifting motions together.

```toml
# Rolled motions (`how_it_moves`) for the Diviner's fresh beginnings.
# Grounded in plants, water, weather, light, wood, stone, silt, mist, and lakeside materials.
# Groups: loosen_spill (14) | drift_scatter (12) | grow_open (10) | elastic_acoustic (12)

# ---- Loosening, spilling & softening (14) ----
[[motions]]
text = "spills over: brims past its edge and runs off somewhere it was never meant to go"
group = "loosen_spill"

[[motions]]
text = "sags: droops, slumps, or goes comfortably soft under its own weight"
group = "loosen_spill"

[[motions]]
text = "drips away: thins out and slips off one slow drop at a time"
group = "loosen_spill"

[[motions]]
text = "leaks: seeps quietly through a small seam or crack it did not know it had"
group = "loosen_spill"

[[motions]]
text = "fogs over: clouds, blurs, or mists itself soft around the edges"
group = "loosen_spill"

[[motions]]
text = "crumbles: breaks apart into dry crumbs, pale flakes, or soft grit"
group = "loosen_spill"

[[motions]]
text = "unravels: comes loose thread by thread or strand by strand"
group = "loosen_spill"

[[motions]]
text = "sheds: drops a dry husk, thin rind, papery skin, or outer flake"
group = "loosen_spill"

[[motions]]
text = "rots sweetly: softens, bruises, and smells richer and cider-sweet by the hour"
group = "loosen_spill"

[[motions]]
text = "sinks in: eases slowly downward into mud, moss, soft silt, or water"
group = "loosen_spill"

[[motions]]
text = "puddles: loses its upright shape and spreads flat into a quiet pool"
group = "loosen_spill"

[[motions]]
text = "thins out: fades, stretches sheer, or leaves only a faint pale ghost of itself"
group = "loosen_spill"

[[motions]]
text = "tips over: leans a hair too far and topples gently onto its side"
group = "loosen_spill"

[[motions]]
text = "gets stuck halfway: starts somewhere earnestly and stops partway, lopsided"
group = "loosen_spill"

# ---- Scattering, drifting & wandering (12) ----
[[motions]]
text = "wanders off: drifts away from where it usually sits, a little at a time"
group = "drift_scatter"

[[motions]]
text = "scatters: breaks apart and goes off every which way without a plan"
group = "drift_scatter"

[[motions]]
text = "drifts loose: slips its anchor and floats off wherever the draft or water takes it"
group = "drift_scatter"

[[motions]]
text = "goes missing: was sitting right here at dusk and is not now, leaving only its faint hollow"
group = "drift_scatter"

[[motions]]
text = "rolls sideways: sets off downhill or across a tilt and keeps rolling past where it ought to stop"
group = "drift_scatter"

[[motions]]
text = "gets swept sideways: lifted by an unexpected draft or eddy and set down a few paces off"
group = "drift_scatter"

[[motions]]
text = "tangles: knots itself casually up with whatever twigs, grass, or loose threads sit nearby"
group = "drift_scatter"

[[motions]]
text = "clings and rides: catches lightly on a drifting leaf, floating petal, or passing ripple"
group = "drift_scatter"

[[motions]]
text = "blows inside out: flips open backwards in a mild gust or eddy"
group = "drift_scatter"

[[motions]]
text = "splits in two: parts down the middle into two smaller, slightly crooked halves"
group = "drift_scatter"

[[motions]]
text = "strays across a sill: crosses a threshold, lip, or bank onto ground it never usually visits"
group = "drift_scatter"

[[motions]]
text = "trades places: swaps spots with an ordinary neighbour while nobody is watching"
group = "drift_scatter"

# ---- Growing, plumping & opening (10) ----
[[motions]]
text = "blooms open: unfolds, splits its bud, or opens wider than the hour usually allows"
group = "grow_open"

[[motions]]
text = "swells: plumps, puffs up, or rises noticeably bigger than it ought to be"
group = "grow_open"

[[motions]]
text = "sprouts: pushes up a fresh green shoot or pale cap where nothing grew at noon"
group = "grow_open"

[[motions]]
text = "uncurls: loosens out of a tight spiral or fold, stretch by unhurried stretch"
group = "grow_open"

[[motions]]
text = "bubbles up: sends small, irregular pockets of air or warmth rising from underneath"
group = "grow_open"

[[motions]]
text = "puffs out: fills briefly with air, fluff, or spore-mist and loosens softly back down"
group = "grow_open"

[[motions]]
text = "creeps across: inches slowly over stone, bark, or boards like warm shade or ivy"
group = "grow_open"

[[motions]]
text = "warms from inside: radiates a cozy, unexpected pocket of heat into the cool air around it"
group = "grow_open"

[[motions]]
text = "curls inward: rolls its edges gently shut like a damp fern frond or drying petal"
group = "grow_open"

[[motions]]
text = "peels back: curls up a corner or dry rind to show something fresher underneath"
group = "grow_open"

# ---- Playful, elastic, tilting & acoustic (12) ----
[[motions]]
text = "hushes the air: cushions nearby sound until the space right around it feels wrapped in moss"
group = "elastic_acoustic"

[[motions]]
text = "skips: bounces in short, uneven little jumps across stone, ripples, or boards"
group = "elastic_acoustic"

[[motions]]
text = "bobs and dips: rides buoyant on water or air, dipping briefly under and popping straight back up"
group = "elastic_acoustic"

[[motions]]
text = "wobbles: rocks lazily on an uneven base, refusing to settle flat"
group = "elastic_acoustic"

[[motions]]
text = "springs back: bends out of the way when nudged and snaps lightly upright again"
group = "elastic_acoustic"

[[motions]]
text = "scuds: slides swiftly across a damp or smooth surface in brief gusts and comes to rest"
group = "elastic_acoustic"

[[motions]]
text = "winks in and out: shows a brief edge, sheen, or bead of light, then slips back under shadow or water"
group = "elastic_acoustic"

[[motions]]
text = "spins lazily: turns slow, crooked circles in one spot without going anywhere"
group = "elastic_acoustic"

[[motions]]
text = "warbles off-beat: knocks, patters, or hums in a crooked, stop-and-start little cadence that never quite keeps time"
group = "elastic_acoustic"

[[motions]]
text = "answers late: echoes back a soft sound or warm ripple a beat or two behind what nudged it"
group = "elastic_acoustic"

[[motions]]
text = "leans back: pushes softly against whatever brushed it—a bough, ripple, or cushion of air returning the touch"
group = "elastic_acoustic"

[[motions]]
text = "shivers loose: gives one brief tremble that shakes off dust, drops, petals, or dew"
group = "elastic_acoustic"
```

---

### 9.7. Sky Weather Expansion (6 → 14)

Eight additional phase-neutral sensory weathers (audited to fit all 6 `time_of_day` phases including `deep_night` when Venus is below the horizon), adding lively non-storm wind (`brisk_gusts`) and spatial map contrast (`low_water_fog`) alongside the six quiet shifts. Extend `roll_episode_sky` anti-repeat from 1 night (`previous_weather`) to **2–3 nights** (`recent_weathers`), and update `tests/test_section19.py` line 59 when adding these keys.

**Add to `rules/dice.toml` under `[sky_weather]`:**
```toml
thin_high_haze = 2
fine_drizzle = 2
still_mild_air = 2
drifting_cloud_ribbons = 2
silver_dew_chill = 2
warm_woodland_draft = 2
brisk_gusts = 2
low_water_fog = 2
```

**Add to `prompts/block-text.toml` under `[episode_sky]`:**
```toml
weather_thin_high_haze = "Thin high haze — a pale, sheer veil high overhead that rings the brightest stars and horizon light in soft haloes, while the air down by the water stays dry and still."
weather_fine_drizzle = "Fine, silent drizzle — rain too light to patter loudly, hanging as a cool silver dampness on moss, fur, eaves, and dark water."
weather_still_mild_air = "Still, mild air — hushed, unhurried air holding lingering warmth along the flagstones, clover, and sheltered walls, with barely a ripple on the lake."
weather_drifting_cloud_ribbons = "Drifting cloud ribbons — loose, ragged wisps of pale cloud sliding past the stars, letting bright patches and soft shadows trade places across the water."
weather_silver_dew_chill = "Cool silver dew — sharp, windless chill beading clear drops onto grass blades, rail wood, and cobwebs, making every sheltered nook feel twice as warm."
weather_warm_woodland_draft = "Warm woodland draft — slow, uneven puffs of pine- and earth-scented air wandering out from the trees across the porch and shore."
weather_brisk_gusts = "Brisk, shifting gusts — lively, harmless puffs of wind combing the pines, tossing dry leaves and cones across stone, and slapping quick chop against the pilings."
weather_low_water_fog = "Low lake fog — a thick, pale blanket hugging the water's surface, dock, and reeds while the headland bluff and upper canopy sit clear under sharp stars."
```

---

### 9.8. Wave B1 — Audited & Expanded Temper List (`prompts/diviner-tempers.toml`, 44 tempers)

Replaces the 32-item draft in `pilot6-tuning-plan.md` §9.3. Audited to:
1. **Scrub sticky trigger words** Gemma echoed verbatim (`solemnity`, `solemn`, `fizzy`) and mechanical/geometric pulls (`rhythm`, `exact`, `precise`).
2. **Bypass wildlife actors** (*a passing wild creature or growing thing* → *a quiet bit of growing life*; *bashful retreat* framed around local things/shadows/ripples rather than animals).
3. **Rebalance the quiet/hushed skew** (~40% of the old 32) into **4 equal groups of 11** (`warm_homely`, `playful_wry`, `quiet_lush`, `strange_sensory`). Roll H1 and H2 from **two distinct `group` tags** on the same night, with a **6-night cooldown** (A3).

```toml
# Rolled tempers (`kind`) for the Diviner's fresh beginnings — 44 entries.
# Groups (11 each): warm_homely | playful_wry | quiet_lush | strange_sensory

# ---- Warm, homely & companionable (11) ----
[[tempers]]
text = "an ordinary homely quirk: something that belongs to the place slipping slightly out of its usual habit"
group = "warm_homely"

[[tempers]]
text = "a pocket of warmth or comfort: an unexpected patch of ease, softness, or lingering warmth to sink into"
group = "warm_homely"

[[tempers]]
text = "a tender small shelter: a tucked-in nook or soft cover that feels briefly private, safe, and made for curling up"
group = "warm_homely"

[[tempers]]
text = "a wistful leftover: a weathered, half-forgotten trace of an earlier season or passerby, gentle and slightly bittersweet"
group = "warm_homely"

[[tempers]]
text = "an easy-company draw: something gentle and roomy enough that creatures meeting beside it naturally fall into quiet parallel noticing"
group = "warm_homely"

[[tempers]]
text = "a soft, lived-in mess: harmless scatter—shed bits, drifted scraps, stirred silt, or tumbled odds and ends—making the place feel warmly untidy"
group = "warm_homely"

[[tempers]]
text = "a clean, solitary breather: a wide, uncluttered stretch where nothing asks for attention and being alone feels easy"
group = "warm_homely"

[[tempers]]
text = "a small windfall: something pleasant, useful, or faintly sweet drifting right into reach by sheer luck"
group = "warm_homely"

[[tempers]]
text = "a quiet tenderness: something small looking briefly fragile, sheltering, or gently leaned against another thing, inviting soft handling"
group = "warm_homely"

[[tempers]]
text = "a small generous abundance: slightly too much of one ordinary local good thing—softness, drift, scent, or shelter—spilling gently over"
group = "warm_homely"

[[tempers]]
text = "an accidental little hospitality: water, warmth, shade, or moss arranging an unexpectedly welcoming perch where none usually sits"
group = "warm_homely"

# ---- Playful, wry & lively (11) ----
[[tempers]]
text = "a small comic snag: a harmless, faintly ridiculous tangle or hitch with no real stakes"
group = "playful_wry"

[[tempers]]
text = "a mild nuisance: something slightly stubborn, in the way, or fidgety—annoying enough to notice, harmless enough to laugh at"
group = "playful_wry"

[[tempers]]
text = "a playful invitation: something bobbing, skittering, or answering back as if daring a passing creature to poke at it"
group = "playful_wry"

[[tempers]]
text = "a harmless bluff: something that looks grand or dramatic for half a breath before turning out to be tiny and completely ordinary"
group = "playful_wry"

[[tempers]]
text = "a dry, understated absurdity: one small local thing behaving with deadpan seriousness while making no practical sense at all"
group = "playful_wry"

[[tempers]]
text = "a stray, accidental tune: a soft unintentional melody or gentle clatter made by ordinary local things dripping, rustling, or knocking together"
group = "playful_wry"

[[tempers]]
text = "a small everyday mix-up: a tiny, low-stakes oddity—something nudged out of place, half-done, or swapped with no grand meaning behind it"
group = "playful_wry"

[[tempers]]
text = "a stubborn little knot: something wedged, oddly balanced, or tucked just out of easy reach that rewards patience or sideways cleverness"
group = "playful_wry"

[[tempers]]
text = "a sudden buoyancy: a bright, lifting lightness—float, scatter, rising bubbles, or sudden breeze—that makes the spot feel briefly weightless"
group = "playful_wry"

[[tempers]]
text = "a bashful retreat: a small glint, ripple, or half-seen stir slipping politely out of sight the moment attention turns its way, leaving a funny little trace"
group = "playful_wry"

[[tempers]]
text = "a mild bit of showing off: an ordinary plant, puddle, or dusk sheen flashing unexpectedly bright or vivid for no audience in particular"
group = "playful_wry"

# ---- Quiet, lush & dusk-lit (11) ----
[[tempers]]
text = "a quiet bit of growing life: moss, shoot, fungus, or bud quietly up to something unhurried and alive on its own schedule"
group = "quiet_lush"

[[tempers]]
text = "a brief, unasked-for beauty: a small passing loveliness of colour, sheen, or stillness that expects nothing back"
group = "quiet_lush"

[[tempers]]
text = "a drowsy lull: a heavy-lidded hush where everything slows down and invites resting rather than investigating"
group = "quiet_lush"

[[tempers]]
text = "a brisk refreshment: a clean wash of coolness, crisp scent, or fresh movement that wakes the senses without startling them"
group = "quiet_lush"

[[tempers]]
text = "a gothy dusk flourish: something darkly lush, velvety, or faintly uncanny—beautiful in a shadowy, nocturnal way without malice"
group = "quiet_lush"

[[tempers]]
text = "a slow, patient unfolding: something unhurriedly shifting right in front of anyone willing to stay still long enough to watch"
group = "quiet_lush"

[[tempers]]
text = "a deep, unhurried hush: a cool, roomy quiet—old and wide as deep water or weathered stone—without any edge of threat"
group = "quiet_lush"

[[tempers]]
text = "a quiet weariness: something drooping, spent, or settling down after its own long stretch, asking only gentle company or none"
group = "quiet_lush"

[[tempers]]
text = "a velvety nocturnal gleam: rich colour, dark wet sheen, or muted twilight shimmer waking up only once the light drops low"
group = "quiet_lush"

[[tempers]]
text = "a lingering afterglow: the warm echo of something that already finished—scent, heat, or soft sheen holding on long after the cause moved on"
group = "quiet_lush"

[[tempers]]
text = "a half-remembered familiarity: a scent, temperature, or hush that feels oddly like another season or an earlier dusk without saying why"
group = "quiet_lush"

# ---- Strange, tactile & off-kilter (11) ----
[[tempers]]
text = "a found curio: a small, unfamiliar thing turned up where it was not before, ready to be nudged, sniffed, or kept"
group = "strange_sensory"

[[tempers]]
text = "a quiet strangeness: something subtly off-kilter and dusk-lit that asks no alarm and offers no explanation"
group = "strange_sensory"

[[tempers]]
text = "a tactile curiosity: an unusual texture—velvety, slick, springy, crumbly, or cool—begging to be touched or tested"
group = "strange_sensory"

[[tempers]]
text = "a quietly alien lushness: a brief organic oddness—colour, bloom, vapour, or drift—that feels as though it wandered in from a stranger sky or deep, calm and untroubled"
group = "strange_sensory"

[[tempers]]
text = "a crooked near-echo: two local things answering one another slightly off-angle or out of step, charmingly askew"
group = "strange_sensory"

[[tempers]]
text = "a stray souvenir from the wrong hour: a touch of dawn dew at dusk, noon warmth at midnight, or autumn scent in green leaves"
group = "strange_sensory"

[[tempers]]
text = "a sudden sideways stillness: one small patch of air, water, or leaves going curiously calm while everything beside it keeps moving"
group = "strange_sensory"

[[tempers]]
text = "a secret warmth inside something cool: an ordinary cold surface—stone, silt, bark, or water—hiding a surprising mild pocket underneath"
group = "strange_sensory"

[[tempers]]
text = "a faint mischievous echo: a small sound, scent, or ripple turning up a few paces away from where it ought to have started"
group = "strange_sensory"

[[tempers]]
text = "a double-take detail: something that looks completely ordinary on first glance and only reveals its odd little twist if you linger"
group = "strange_sensory"

[[tempers]]
text = "a gentle refusal of habit: one small local thing quietly doing the opposite of its usual trick—floating when it sinks, cooling when it warms, staying dry in damp air"
group = "strange_sensory"
```

---

### 9.9. Wave B4 — World Pass 1 `revive` Operation & Revival Retry Wording

#### 1. `prompts/roles/chronicler-record-world.md` edits
- **Line 3 warm-up (while touching the file):** replace `"stillness, rhythm, weight"` with `"stillness, warmth, scent"` (strips a stray `"rhythm"` / `"weight"` prime).
- **Output rules intro:** update ``Return `set_aside`, `world_entries` (`append`, `revise`, `fade`), ...`` to ``Return `set_aside`, `world_entries` (`append`, `revise`, `revive`, `fade`), ...``
- **Add right after the `world_entries.revise` bullet:**
  ```markdown
  - **`world_entries.revive`:** `{"id": "<faded entry id>", "gone_in": "a_few_nights|until_changed", "text": "...", "where": [...], "experiences": [...]}` — use this when a retry points out that a proposed `append` matches an earlier lakeside entry that had faded, so a thing that quieted down and came back on a later dusk wakes its earlier line rather than starting a duplicate. Leave `revive` empty (`[]`) unless a faded entry genuinely returned tonight.
  ```
- **Fictional illustration JSON:** add `"revive":[]` beside `"fade":[]`.

#### 2. `prompts/block-text.toml` (under `[world_passes]`)
For A1 when a proposed `world_entries.append` matches a **faded** entry at the same place (or sharing the same named object/resident), naming the full offending text and faded entry verbatim and showing the exact `revive` path:

```toml
near_duplicate_faded_append = "Your proposed append ({new}) is very close to an earlier lakeside entry that had faded ({close}). When something that quieted down returns on a later dusk, wake that earlier line with `world_entries.revive` (`\"id\": \"{faded_id}\"`, with `gone_in`, updated past-tense `text`, `where`, and tonight's `experiences`) instead of adding a new `append`. Keep a separate `append` only if tonight brought something genuinely different—and if so, include `differs_from` naming `{faded_id}` and one brief physical distinction."
```

---

### 9.10. Wave B5 — Wandering at Openings (`resident-evening.md`, `narrator-navigation.md`, `block-text.toml`, `world/` hints)

#### 1. Complete drop-in `prompts/roles/resident-evening.md`
*(Uses the live `where_i_go` schema key—not `where`—and offers wandering past the edge alongside staying put or visiting a known spot.)*

```markdown
Choose where you want to go as this episode begins from what you know and sense, and describe what you want to do from your mood, any active conditions, the visible sky and lake, who you saw head out before you, and your own instincts. You may stay where you are, go to any place you already know, or wander past the edge of what you know—following a stray scent, sound, draft, or mood in a direction from a spot you know without deciding what waits there. A quiet episode is a whole episode.

Return JSON with:

- `where_i_go`: where you want to go, in your own words—either a place you know, or a wandering direction past the edge (for instance, slipping past the garden trees toward a warm curl of steam, or drifting beyond the reeds along a cool current) without naming a place you have not discovered yet.
- `my_opening`: what you are doing there as this episode begins and why there (or which way you set off wandering and what draws your nose, ears, or paws), in first-person voice. A paragraph.
- `parting_gesture`: optional (`null` if you stay put where you are or slip off quietly without showing anyone anything). When you head out to a different place—or wander past the edge—and leave a brief visible gesture, sound, posture, or shift of body for anyone nearby, write one short sentence describing strictly what they could visibly see or hear—non-verbal and grounded in your body, without explaining what it means.
```

#### 2. Complete drop-in `prompts/roles/narrator-navigation.md`
*(Superseded by live `prompts/roles/narrator-navigation.md` and `tools/venus_navigation.py`: code lists `reachable_places`, the Narrator returns `on_the_lakeside`, `left_behind`, and `fitting_places`, dice pick, and off-map replies go to `tools/venus_taken_up.py` instead of a `null` hold.)*
*(Updates the live navigation prompt so a deliberate wander steps the resident cleanly into an adjacent unknown place their body can reach, rather than snapping them back to their origin because their destination is "uncertain".)*

```markdown
You are the Narrator, interpreting a resident's intention in the world. The map below is authoritative and private to you; the resident has only their own understanding.

- **When the resident names or aims for a known spot:** decide where the intention can take them, or leave them at their current place if the destination is unreachable or truly ambiguous. Do not turn a guess into certainty, invent an unseen route, or decide the resident's next action. A resident may be mistaken about where a place lies. An ordinary quiet choice is enough; do not force a dramatic obstacle.
- **When the resident deliberately wanders past the edge of what they know:** follow the direction, border, scent, sound, or mood they described (and any unnamed hint that drew them) from their starting spot or from the known edge they stepped past, and land them cleanly in one adjacent place on the authoritative map that fits that drift and that their body can naturally reach—respecting dry-footed and aquatic limits (never placing a land creature underwater in The Deep, or an aquatic-only creature onto dry land). Let the arrival stay quiet and unhurried; discovering a neighbouring corner of the lakeside is simply stepping into it.

For an opening with no known previous position, use the intention and the resident's own map to locate the opening when possible. If the physical place cannot be determined, return `null` for `resolved_place` so the episode can be held rather than guessed. For a supporting resident whose whereabouts already set their physical place, begin from that location.

Return the canonical `resolved_place` for code and an explanation in `reason` for the private record. Do not send either field to the resident as if it were their knowledge.

Return only valid JSON matching the schema.
```

#### 3. `prompts/block-text.toml` updates (under `[evening]`)
Polishes `places_glimpse_heading` so `"wander"` belongs clearly to Option A (past the edge) rather than known glimpses, and adds the Option B sensory-hint labels:

```toml
places_glimpse_heading = "**A couple of familiar spots calling faintly from elsewhere tonight (stay where you are, drift over to one of these, go anywhere else you know, or wander past the edge):**"
wandering_hint_heading = "**Drifting faintly from somewhere just beyond the edges you know (unnamed—follow it if your mood pulls you to wander past the edge, or leave it be):**"
wandering_hint_item = "- From just beyond **{from_place}**: {hint}"
```

#### 4. Per-place unnamed sensory hints (staged privately in `world/`)
- Ready-to-paste `wandering_hints = [...]` (3 unnamed sensory hooks for each of the 18 places = 54 hooks) are staged privately in `world/worldbuilding/pilot7-wandering-hints-draft.md` for `world/worldbuilding/places.toml`—keeping all place-specific story lore strictly inside `world/`, never in `machinery/`.
- Code finds unknown neighbours of the resident's `known_places` filtered by their natural habitat horizon (so the Cat never receives underwater `The Deep` hints, and the Jellyfish/Anglerfish never receive topside hints), rolls an occasional draw (default 1 in 2 nights when eligible unknown neighbours exist), and renders one unnamed hook with `wandering_hint_item`.
