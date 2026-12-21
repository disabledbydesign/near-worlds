# Pilot 6 Build Decisions & Test Log

Living decision record for turning Pilot 6 test findings into the Pilot 7 build. Future agents should read this alongside [pilot6-tuning-plan.md](pilot6-tuning-plan.md) and [gemma-tuning-guide.md](gemma-tuning-guide.md).

**Status:** **Finalized** — all 6 decision topics locked in and ready for staged test & build handoff (Claude/Codex/Gemini).

---

## 1. Chronological Map of Recent Gemma Tests (Pilot 6 Tuning)

All replays below used `gemma4:26b` on the five saved Pilot 6 days (Episodes 1–5) unless noted.

### A. Upstream Currents Tests (`venus_currents.py`)

| Replay | Commit | What was tested | Result |
|---|---|---|---|
| `p6-a1` | `04277dd` | P6-1 first pass: `unresolved` made optional (`null` allowed), wider register prompt. | More endings settled cleanly and names got homelier, but every day still read in one heavy effort/building register because `the_life_around_the_work` came first and restated the full goal sheet every day. |
| `p6-a1-split` | *(probe)* | Writing Layer 2 (`venus_currents`) in a separate model call from Layer 1 (`work`). | Reduced machine words, **did not** change the heavy building register; kept single-call structure. |
| `p6-a1b` | `25a416d` | Brief 17 (§7): moved `the_life_around_the_work` after `work`, grounded it in what the day actually touched, framed currents as Venus's own reading. | Better grounding, **but** Gemma copied the prompt's own example pictures verbatim (*"picking burrs out of a sleeve"*, *"waiting on a stuck latch"*, *"wet wool"*) and quoted goal titles from `background`. |
| `p6-a1c` | `1e413f5` | §7.6 fix (`f7c865c`) + Gemini's Brief 18 review polish (`1e413f5`): removed copyable example pictures from `venus-currents.md` and asked for plain words instead of goal titles. | Stopped the copied prompt clichés; names ran slightly more mechanical on one run. **Note:** Most Diviner variety trials below ran on `p6-a1b` currents, *not* `p6-a1c`. |
| `p6-a1-lens` | `dd4d4db` | **Rolled creative-writing "tellings" applied upstream on the Currents step** (using Gemini's §9.1 list, *after* `f7c865c` & `1e413f5`). Code rolled one telling per current (e.g., *a household chore*, *shedding a skin*, *seeping water*, *simmering at a hearth*). | Tellings came through in about half the currents. On build-heavy days, the strongest current still slipped back into construction framing (*"The Deepening Foundation"*, *"The slow, structural mend"*). |

### B. Diviner Variety Trials (`venus_diviner.py`)

All Diviner trials below (except `p6-divvar4`) sent the entire Step-2 JSON in the Diviner's `user` message: `day_summary`, the literal `work[]` array, `the_life_around_the_work`, and `venus_currents`.

| Replay / Variant | Commit | Currents Input Used | Where the lever sat | What it tested | Result |
|---|---|---|---|---|---|
| `p6-divvar` (`full`, `felt`, `none`, `sink`, `reorder`, `both`) | `25a416d` | `p6-a1b` | Diviner prompt/schema | Early structural probes: stripping/reordering Diviner fields, adding a `left_on_venus` sink. | Baseline reference; did not break the settling/ordering/pulsing pattern. |
| `p6-divvar2/world` | `f7c865c` | `p6-a1b` | **Diviner** | Code rolled a concrete clause from `seed.md` §5 at a second place, and required `begins_from`. | Produced two of the freshest images when the seed clause floated/sounded (glowing dandelion seed; ringing pinecones), but most nights still acted out the currents' clicking/settling pictures. |
| `p6-divvar2/firsts` | `f7c865c` | `p6-a1b` | **Diviner** | A "first-pictures sink": Gemma listed 2–3 obvious images first, then was asked to go elsewhere. | **Failed:** Gemma rehearsed its own first pictures and wrote the exact same events anyway. |
| `p6-divvar2/flavour` | `f7c865c` | `p6-a1b` | **Diviner** | Fallback F1 (draft list): code rolled a **temper** for the rolled place's happening (e.g., *found curio*, *pocket of warmth*, *passing wild creature*). | Concrete states landed partly (*found curio*, *pocket of warmth*); others got overridden by the currents' clicking/settling pictures. |
| `p6-divvar2/minp` | `f7c865c` | `p6-a1b` | **Diviner** | Sampling only: `temperature = 1.1`, `min_p = 0.05`. | No structural change; same clicking, settling, and Study monitor leaks. |
| `p6-divvar2/feeling` | `1e413f5` | `p6-a1b` | **Diviner** | Brief 19 rewrite (`prompts-feeling/roles/diviner-job.md`): let the world carry a mood, removed `"rhythm"` and named-negative neat-order wording, invited living things/weather to act. | Brought in living actors (fungi, bark, wind), **but** they still performed the currents' ordering/pulsing motions (fungi pulsing in organized streams, needles in parallel lines). |
| `p6-divvar3/approach` | `1e413f5` | `p6-a1b` | **Diviner** | Rolled **approaches** from Gemini's §9.2 list for each fresh happening (e.g., *a small trade*, *a soft hand-off*, *an unfinished errand*). | **Mostly ignored** when the approach was an abstract maneuver (*small trade*, *soft hand-off*, *borrowed season*, *grown oversize*). The one concrete state (*unfinished errand* → half-tilted fallen plum) landed well. |
| `p6-divvar3/lensdiv` (`tellings`) | `83a72de` | **`p6-a1-lens`** *(post-`f7c865c` & `1e413f5`)* | **Currents (upstream)** → unchanged Diviner | Tested whether changing the metaphor *upstream* in `venus_currents` changed the Diviner's happenings. | **Diagnostic breakthrough:** Where no building/construction phrase survived in the currents (Night 3), genuinely new motion reached the lake (a plum sinking in spider silk; a rope snagged on reeds). Whenever any construction phrase survived—or leaked from literal `work[]` (like Night 1's visual-border work)—the Diviner snapped back to ordering/tightening or literal visual echoes. |
| `p6-divvar4` (`currents-only` & `currents-only-feeling`) | *(latest)* | **`p6-a1-lens`** *(Layer 1 stripped)* | **Diviner input boundary** (`venus_currents` only; old prompt vs. Brief 19 `feeling`) | Re-ran `p6-a1-lens` into the Diviner with `day_summary`, `work[]`, and `the_life_around_the_work` removed (no elevated schema-first rolls yet). | **Clear partial win + smoking gun:** (1) Stripping Layer 1 killed direct `work[]` leaks (Night 1's violet-border leak vanished), and Brief 19 (`currents-only-feeling`) dropped Study monitor happenings to **0/10** (vs. 2/10 on old prompt) and let Night 2's *shedding a skin* telling come through vividly (peeling dry ivy revealing bright green shoots in the Glasshouse). (2) **However**, `p6-a1-lens`'s `venus_currents` still carried `from_work` labels, literal software phrasing, and building metaphors (*"Deepening Foundation"*, *"structural mend"*), so Gemma still snapped back to *"mathematical precision"*, *"Anchoring of Stones"*, and *"structured accumulation"* on Nights 1, 3, 4, and 5. |

### C. Other Post-Pilot-6 Stage Tests (Downstream Engine)

| Replay | Commit | Stage / What was tested | Result |
|---|---|---|---|
| `p6-a2` / `p6-a2b` | `cebbcfa` / `25a416d` | **Stage A2:** 5-night no-resident loop (Diviner → closing turns → presence check → World Pass 1 & 2 → next Diviner), using `p6-a1b` currents and carried happenings. | `p6-a2` caught an unlinked carried-happening bug (fixed in `25a416d`). `p6-a2b` completed 5/5 nights and Venus answered the Deep signal cleanly; happenings spread across places, but kept the clicking/settling shape and Ep 4–5 showed unlinked new appends leading to duplicates (`we-009`/`we-010`). |
| `p6-b` | `25a416d` | **Stage B:** Isolated World Pass 1 & 2 replay over Pilot 6 Episodes 1–5. | `world_entries` stayed bounded (`3→5→5→7→6`), `open_mysteries` stayed at 3 with 0 either/or forks, `set_aside` routed resident bodies and weather cleanly. Watch items: occasional duplicate append beside a revision, `wnote-001` reached 4 eps with 0 promotions, and active entries flagged present tense. |
| `p6-b2` → `p6-b2g` | `25a416d` → `aefc17b` | **Stage B2:** Openings-only replay. First removing phantom departures alone (`p6-b2`), then adding 2 random known-place glimpses (`p6-b2g`). | Removing phantom departures alone left housemates in The Study 14/15 times. Adding plain place glimpses dropped Study openings to **4/15**, with **8/15** choosing a glimpsed place for grounded, in-character reasons. **Agreed win.** |
| `p6-b3` | `25a416d` | **Stage B3:** 1-night narrate replay carrying Pilot 6 Ep 1's happenings into Ep 2 (6 live happenings total). | Completed cleanly (`2011s` / ~33.5 min for narration alone with 4 active residents); fired 25 Catching rolls across 3 rounds (up to 4 in Round 1 for one resident). Raises crowding/runtime question (Fallback F11). |
| `p6-c` | `25a416d` | **Stage C:** Isolated Resident Growth replay over Pilot 6 Episodes 1–5. | **5/5 episodes applied with 0 dropped replies** (before part-level containment even landed). Watch items: 0 developing-note promotions despite 8 resident notes at 2–4 distinct episodes; one near-duplicate `ways` pair (`octopus` with `cat`). |

---

## 2. Already Resolved & Dropped from Decision Queue

Verified in recent replays/commits and no longer needing build decisions:
- **Phantom departures & Study Opening lock:** Fixed (`f3237cc`, `8aa615c`, `aefc17b`); `p6-b2g` dropped Study openings from 14/15 to 4/15 using 2 random known-place glimpses.
- **Currents `unresolved` optional & wider life grounded in the day:** Fixed (`04277dd`, `25a416d`); `unresolved` allows `null` and prompt wording is already softened (*"open, tender, curious, or still pulling"*), though the JSON key name remains `unresolved` for compatibility (flag to revisit if the key name still pulls toward tension).
- **Prompt-copied clichés & goal-title quoting in Currents:** Fixed (`f7c865c`, `1e413f5`; verified in `p6-a1c`).
- **Monitor flicker & transient phenomena fading (`a_few_nights` vs. `until_changed`):** Verified in `p6-b` (active entries bounded at 6).
- **`open_mysteries` single-question framing & unused `attach_experience` field:** Verified in `p6-b` (3 clean questions, 0 either/or forks) and schema cleaned up (`011ba67`).
- **Venus answering the Anglerfish's `active_deep_signal`:** Verified in `p6-a2b`.
- **Unlinked carried happenings section in World Pass 1:** Fixed (`25a416d`; resolved the `p6-a2` Ep 2 hold).
- **Whole-reply drops in Resident Growth:** `p6-c` had 0/5 drops, and part-level containment (`abae4ea`) now drops only the failing part.

### Agreed Early Additions (Not Waiting on Later Topics)
- **Fix remaining mechanical bugs in this build:**
  1. Investigate and fix the `p6-a2b` Episode 4 bug where newly appended entries (`we-007`, `we-008`) failed to link back to their happenings, causing Episode 5 to duplicate them (`we-009`, `we-010`).
  2. Clean up the minor Episode-1-only parting-gesture quirk (where first-night openings have no prior place yet) if cheap.
- **Add "wandering" as a viable Opening option (for organic place discovery):** **Agreed** to keep known-place glimpses at 2 (or 2–3) and include **both** Option A (an explicit wandering choice where the resident wanders in a direction/mood and the Narrator resolves where they land) and Option B (occasionally rolling an unnamed sensory hint from a neighbouring unknown place so curiosity has a physical hook).
- **Parallel trial queued (Claude orchestrator):** Re-run Diviner on existing `p6-a1-lens` (`tellings`) currents **without** `day_summary`, `work[]`, or `the_life_around_the_work` (~10 min GPU time), so results are ready when we decide Topic 2.

## 3. Build Decisions Queue (Worked One at a Time)

### Decision 2 (Topic 3 — Agreed) — Rolled Variety Lists & Interrupting Gemma's Neat-Ordering Pull
- **Status:** **Agreed** (ready for staged test & build).
- **Decisions locked in:**
  1. **Adopt Brief 19 (`prompts-feeling/roles/diviner-job.md`) as the Diviner prompt baseline**—cutting `"rhythm"` completely (including swapping out line 52's `"a rhythmic tapping, like rain"` example), removing named-negative neat-order wording and its eeriness licence, letting the world carry its own temper, and inviting living things and weather to act. Test it without `work[]` as well.
  2. **Elevate all rolled variety mechanisms (`temper`, `approach`, `sensory_doorway`, `world`/`begins_from`) into core, schema-first parts of the Diviner task** with clear instructions and no contradictory free-choice prose.
  3. **Test cleanly before judging:** Test the elevated cues individually first (so we can fairly evaluate the concrete-vs-abstract hypothesis on `approach`), then run a combination test pairing **2 orthogonal cues** (working target for live play—e.g., a sensory entry paired with a temper or approach—so cues combine generatively without colliding or overloading Gemma).
  4. **Expand Sensory Doorways (§9.4) into a longer, rich list** (or 2-part sense × contrast pool) so it stays generative rather than repeating a short list.
  5. **Hold `tellings` (§9.1) until the no-`work[]` Diviner test finishes.**
  6. **Watch `episode_weave`:** Keep flagged for future agents (and in `gemma-tuning-guide.md`) as a possible intervention point (soften, reorder after `happenings`, or remove) if it keeps locking in heavy/structural tone before happenings are drafted.

### Decision 1 (Topic 2 — Agreed) — Diviner Input Boundary, "Felt-Only" & Venus's Specificity
- **Status:** **Agreed** (comparison test plan locked in).
- **Decisions locked in:**
  1. **Cut all three Layer-1 fields (`day_summary`, `work[]`, `the_life_around_the_work`) AND `from_work` from the Diviner's input** so literal software/tool/goal prose cannot leak into happenings. *(Confirmed by `p6-divvar4`: stripping Layer 1 killed direct `work[]` leaks and, paired with Brief 19, dropped Study happenings to 0/10; `from_work` and literal software/building phrases still inside `venus_currents` drove the remaining ordering/settling.)*
  2. **Randomize the order of `venus_currents` passed to the Diviner AND drop the `intensity` (`faint`/`steady`/`strong`) category from the Diviner's input** (and optionally from Currents output as well), so smaller quirky side-currents get equal footing instead of losing to the biggest coding block; remain open to having code assign specific currents to happenings as a mechanical boost.
  3. **Clear split of where creative rolls live:**
     - **Upstream (Currents, Step 2):** `Tellings` (§9.1) — lenses for reading a real-world day without construction metaphors.
     - **Downstream (Diviner, Step 3):** Schema-first `Sensory Doorways` (§9.4, expanded list), `Tempers` (§9.3), `Approaches` (§9.2), and `Seed Corners` (`world`) — lakeside physical/story moves.
     - Combinations of upstream + downstream remain open depending on test results.
  4. **Comparison test matrix (all using cleaned-up Brief 19 `diviner-job.md` with `"rhythm"` removed, and all stripping Layer 1 from the Diviner):**
     - **Path A (`tellings` without Layer 1, ~10 min):** Reuse saved `p6-a1-lens` currents (shuffled order) → Diviner.
     - **Path B (`felt-only`, ~25–30 min):** Step 2 outputs stripped felt-shape currents (temper/texture, turning-point arc, how currents meet, optional `unresolved`; no object metaphors) → Diviner.
     - **Path C (`control`, ~10 min):** Lightweight control with no detailed `work[]`/`venus_currents` (just `late_night`, sky/place, and world-side rolls) to test whether detailed PC digestion actually adds distinct day-specific richness over a world-led baseline.
     - **Elevated Topic 3 arms (~10 min each):** Test schema-first `Sensory Doorway`, `Temper`, and `Approach` individually, then one 2-cue orthogonal combo on the winning upstream input.
  5. **Layer 1 / Step 1–2 simplification note:** Layer 1 was built strictly for the story engine (not as a separate personal journal); if Path C or a much lighter currents step wins, the richer Layer-1 code can be archived/reused for Controlled Drift rather than burning tokens in this pipeline.

### Decision 3 (Topic 4 — Agreed) — Carried Happenings Cap, Pacing & Linking Bug (P6-8 / Fallback F11)
- **Status:** **Agreed.**
- **Resolved from `p6-b3` vs. Pilot 6 Ep 2:**
  - Pilot 6 Ep 2 (normal, 3 happenings, 5 active residents): **39 Catching rolls, 24 hits, 4 exchanges**.
  - `p6-b3` Ep 2 (carried, 6 happenings, 4 active residents): **25 Catching rolls, 19 hits, 3 exchanges**, narration runtime **33.5 min (`2011s`)**—normal runtime, calm outdoor nights; the Study noise was strictly a synthetic double-Study splice artifact (impossible in live P6-8).
- **Decisions locked in:**
  1. **Keep current P6-8 carry-over defaults for Pilot 7** (Option A: 2 fresh happenings/night, 1 extra night guaranteed, 2nd extra night on `lingers into the next night` or 50% coin flip, cap 6).
  2. **Keep Option B / Fallback F11 recorded** if live Pilot 7 ever feels crowded: drop the 50% second-night coin flip first (2nd extra night only on `lingers`, ~4 live happenings/night), then lower the cap from 6 → 4 if needed.
  3. **Fix the `p6-a2b` Ep 4 linking bug in `tools/venus_carry.py` `link_entries()`:** (a) exclude entries already claimed by carried/returning happenings (`we-005` vs. `we-007`), (b) prefer entries newly created in the current episode over older entries at the same place (`we-002` vs. `we-008`), and (c) include `what_begins` alongside `sensed_text` when embeddings break a tie.

### Decision 4 (Topic 5 — Agreed) — Chroniclers & Resident Growth (Dedup, Developing-Note Promotions, `ways`, Pass 1 Tense)
- **Status:** **Agreed.**
- **Facts verified from `p6-b`, `p6-c`, and live `nomic-embed-text` measurements:**
  - `we-003` vs. `we-009` (true duplicate Study monitor, same place): **`0.856`**.
  - `we-010` vs. `we-012` (distinct things at The Dock—dark mass eddies vs. vibrating mooring rope, same place): **`0.804`**.
  - `we-005` vs. `we-010` (faded vs. re-appended Dock dark mass, same place): **`0.749`**.
  - Highest **different-place** pair across all 12 entries: **`0.688`**.
  - Verified in code (`tools/venus_developing_notes.py` lines 257–281): `append_experience` always executes before `promote` regardless of JSON key order.
- **Decisions locked in:**
  1. **World dedup:** Active entries only; lower **log-only `note_threshold` to `0.72`** (monitoring whether thresholds hold over time with zero cross-place noise) and set **same-place retry threshold to `0.83`** (keeping different-place retry at `0.88`) so true same-place duplicates like `we-003`/`we-009` trigger a retry asking Pass 1 to revise or distinguish, without false-flagging distinct entries like `we-010`/`we-012` (`0.804`).
  2. **Developing-note promotions:** Do **Option B + C** (reorder `promote` ahead of `append_experience` in schema + show a calm review cue only when an already-ready note exists). Keep `relationship_updates` notes as-is (no `promote` needed—relationships already update directly via `regard`/`ways`). Record **Fallback F6b** (a dedicated narrow promotion call triggered only when a ready note exists) if Pilot 7 still under-promotes.
  3. **Near-duplicate `ways` (F4) & Pass 1 tense:** Track across further tests; no code changes now.

### Decision 5 (Topic 6 — Agreed) — Pre-Pilot-7 Housekeeping & Release Prep
- **Status:** **Agreed.**
- **Decisions locked in:**
  1. **Octopus character sheet ("intervals / counting"):** Leave untouched for now; keep noted as a potential piece to revisit only if rhythm/arrangement pull still persists after Topics 2 & 3 land.
  2. **Embedding novelty log for happenings:** **Add (log-only).** Log semantic closeness of new happenings against recent nights so it can help point reviewers toward repetitive nights for close reading (never a retry or hard block).
  3. **Emerging themes → `world_proposals`:** Keep parked until `world_developing_notes` promote reliably into `emerging_themes` in a live multi-episode run.
  4. **Docs refresh:** After Topic 2+3 trials conclude, confirm/update [gemma-tuning-guide.md](gemma-tuning-guide.md) (including the provisional schema-first rolled-cue insight and concrete-vs-abstract hypothesis), and refresh `README.md` and `pilot6-tuning-plan.md` status before Pilot 7.
  5. **Pilot 7 launch sequence:** Run cheap Topic 2+3 trials → land agreed code/prompt/sheet items → run **3 fresh closed-loop nights of Pilot 7** first and close-read before deciding on Nights 4–5.
  6. **GitHub remote & temp cleanup:** Does not block the build plan. Setting up a **private** GitHub repo for `machinery/` (to ease cross-machine work) is fine now; defer scrubbing personal metadata/commit history until ever making it public. Tidy old temp worktrees under `private/` when convenient.

---

## 4. Ordered Build & Test Handoff Checklist (For Future Agents)

### Stage 1 — Cheap Diviner Variety Trials (Topics 2 & 3)
*(All arms use Brief 19 `prompts-feeling/roles/diviner-job.md` with line 52's `"rhythmic tapping"` example replaced, and strip `day_summary`, `work[]`, `the_life_around_the_work`, `from_work`, and `intensity` from the Diviner's input, with `venus_currents` order shuffled.)*
1. **Expand Sensory Doorways (§9.4)** into a longer, rich generative list (or 2-part sense × contrast pool) in the world's voice.
2. **Run upstream comparison (5 nights each, Diviner-only):**
   - **Path B (`felt-only`, ~25–30 min):** Step 2 emits stripped felt-shape currents (emotional temper/texture, turning-point arc, how currents meet, optional `unresolved`; no object metaphors, shuffled order, no `intensity`).
   - **Path C (`control`, ~10 min):** Lightweight control with no detailed `work[]`/`venus_currents` (just `late_night` + rolled sky/place).
   - Compare against `p6-divvar4/currents-only-feeling` (Path A baseline) to pick Path A, Path B, Path C, or a combo (note: if Path C or a much lighter Step 2 wins, Layer 1 code can be archived for Controlled Drift).
3. **Test elevated, schema-first Diviner rolls (~10 min per arm):**
   - Give `sensory_doorway`, `temper`, `approach` (fixing the conflicting free-choice approaches line in `diviner-job.md`), and `world`/`begins_from` core task instructions and early JSON schema fields.
   - Test individually first (evaluating the concrete-vs-abstract hypothesis fairly on `approach`), then test a **2-cue orthogonal combination** (live-play target).
   - Keep an eye on `episode_weave` (first field in Diviner schema) in case it still locks in heavy/structural tone before happenings are drafted.

### Stage 2 — Agreed Code, Prompt & Sheet Changes Before Pilot 7
1. **Adopt Brief 19 (`diviner-job.md`)** into live `prompts/roles/diviner-job.md` (with `"rhythm"` completely removed, including line 52) + wire the winning Topic 2/3 Diviner input boundary and schema-first roll(s).
2. **Fix `tools/venus_carry.py` `link_entries()` bug (`p6-a2b` Ep 4):** Exclude entries already linked to carried/returning happenings, prefer newly created current-episode entries for new happenings, and include `what_begins` alongside `sensed_text` for embedding tie-breaks. *(Also clean up the minor Ep-1-only parting-gesture quirk if cheap.)*
3. **Tune world-entry dedup (`config.toml` / `tools/venus_world_passes.py`):** Keep active entries only; lower log-only `note_threshold` to `0.72` for ongoing monitoring; set same-place retry threshold to `0.83` (keep different-place retry at `0.88`).
4. **Update developing-note promotion (Option B + C):** Reorder `promote` ahead of `append_experience` in both resident and world developing-note schemas (safe: code already executes `append_experience` before `promote`), and show a calm review cue at `promote` *only* when an already-ready note exists. Leave `relationship_updates` notes as-is.
5. **Add wandering to Openings (Options A + B):** Keep 2 known-place glimpses, add an explicit "wander past the edge" option (Narrator resolves destination), and occasionally roll an unnamed sensory hint from a neighbouring unknown place.
6. **Add log-only embedding novelty diagnostic** for new happenings across recent nights.
7. **Apply staged character-sheet polishes** from `world/worldbuilding/pilot6-sheet-drafts.md` (Inkblob dark-ink baseline out of TOML comment, Cat solid shadow coat, Jellyfish/Anglerfish voice polishes). Leave Octopus sheet untouched for now.

### Stage 3 — Docs & Pilot 7
1. Confirm/update [gemma-tuning-guide.md](gemma-tuning-guide.md) with Stage 1's verified lessons; update `README.md` and `pilot6-tuning-plan.md` status.
2. Run **3 fresh closed-loop nights of Pilot 7** and close-read before running Nights 4–5.

### Recorded Fallbacks (Do Not Build Unless Pilot 7 Triggers Them)
- **Fallback F11 (Carried happenings crowding):** Drop the 50% second-night coin flip first (2nd extra night only on `lingers into the next night`), then lower live cap from 6 → 4.
- **Fallback F6b (Developing-note promotion stall):** Add a separate, narrow promotion call triggered *only* when a resident or world has a ready note.
- **Fallback F4 (`ways` near-duplication):** Add an `already_covered_way` sink in `set_aside` if near-duplicate `ways` recur outside The Study.
- **Watch items:** `episode_weave` tone lock-in; Octopus `"intervals"` pull; Pass 1 present-perfect tense (`has/have`).
