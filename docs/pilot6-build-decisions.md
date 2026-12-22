# Pilot 6 Build Decisions & Test Log

Living decision record for turning Pilot 6 test findings into the Pilot 7 build. Future agents should read this alongside [pilot6-tuning-plan.md](pilot6-tuning-plan.md) and [gemma-tuning-guide.md](gemma-tuning-guide.md).

**Status:** **Finalized** — all 6 decision topics locked in and ready for staged test & build handoff (Claude/Codex/Gemini). **Revised 2026-12-21 by Claude's review (§5), agreed with the Human; the Diviner reply-order question (§5.2) is still under discussion.** Where §5 and the sections above disagree, §5 governs.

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

> **Claude's reading of `p6-divvar4` (added 2026-12-21, from `private/readings/variety-trials-reading.md`):** taking out Layer 1 removed the one literal `work[]` leak but did **not** change the shape (things still arrange, settle, layer, sync and pulse), and the machine still arrived through the currents themselves (*"a larger, invisible machine"*, *"like a failing connection"*, *"electrical charge"*). Nothing was lost, so cutting Layer 1 stands. The shed-skin telling came through just as vividly under the old prompt, so it is not evidence for Brief 19. Brief 19's one consistent signal is The Study: 0 of 10 happenings against 2 of 10 (and 0 against 1 in round 1), which is small.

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
   - *(Revised, §5.4: run Path C first; re-run Path A with the cleaned settings rather than reusing `p6-divvar4`; B and C share identical world-side rolls; pin places to the original saved history.)*
   - Compare against a fresh Path A run to pick Path A, Path B, Path C, or a combo (note: if Path C or a much lighter Step 2 wins, Layer 1 code can be archived for Controlled Drift).
3. **Test elevated, schema-first Diviner rolls (~10 min per arm):**
   - Give `sensory_doorway`, `temper`, `approach` (fixing the conflicting free-choice approaches line in `diviner-job.md`), and `world`/`begins_from` core task instructions and early JSON schema fields.
   - *(Revised, §5.3 and §5.5: the rolled temper becomes the `kind`; the individual `approach` arm may be skipped if the approaches list is made concrete first.)* Test individually first (evaluating the concrete-vs-abstract hypothesis fairly on `approach`), then test a **2-cue orthogonal combination** (live-play target).
   - Keep an eye on `episode_weave` (first field in Diviner schema) in case it still locks in heavy/structural tone before happenings are drafted. *(Revised, §5.2: no longer only a watch item; it gets a trial arm with the strand fixes.)*

### Stage 2 — Agreed Code, Prompt & Sheet Changes Before Pilot 7
1. **Adopt Brief 19 (`diviner-job.md`)** into live `prompts/roles/diviner-job.md` (with `"rhythm"` completely removed, including line 52) + wire the winning Topic 2/3 Diviner input boundary and schema-first roll(s).
2. **Fix `tools/venus_carry.py` `link_entries()` bug (`p6-a2b` Ep 4):** Exclude entries already linked to carried/returning happenings, prefer newly created current-episode entries for new happenings, and include `what_begins` alongside `sensed_text` for embedding tie-breaks. *(Also clean up the minor Ep-1-only parting-gesture quirk if cheap.)*
3. **Tune world-entry dedup (`config.toml` / `tools/venus_world_passes.py`):** *(Revised, §5.9: calibrate the thresholds on earlier runs first, and log what each retry produced.)* Keep active entries only; lower log-only `note_threshold` to `0.72` for ongoing monitoring; set same-place retry threshold to `0.83` (keep different-place retry at `0.88`).
4. **Update developing-note promotion (Option B + C):** Reorder `promote` ahead of `append_experience` in both resident and world developing-note schemas (safe: code already executes `append_experience` before `promote`), and show a calm review cue at `promote` *only* when an already-ready note exists. Leave `relationship_updates` notes as-is.
5. **Add wandering to Openings (Options A + B):** Keep 2 known-place glimpses, add an explicit "wander past the edge" option (Narrator resolves destination), and occasionally roll an unnamed sensory hint from a neighbouring unknown place. *(Revised, §5.8: then an openings-only replay, as in `p6-b2g`, before Pilot 7.)*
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

---

## 5. Claude's Review and Agreed Revisions (2026-12-21)

Claude read this plan against the trial replays (all 75 saved divinations in `p6-divvar`–`p6-divvar4`, 150 happenings) and the reading sheet. The Human agreed to every point below except §5.2, which is still being discussed. Prompt wording for any item here is Gemini's to write; quoted phrases are illustrations only.

### 5.1 Stance: the currents are an interpretation, not the day

*(The Human's point, written down so it does not have to be made again.)* Turning building, troubleshooting or tidying into moods, themes and dynamics is an **interpretive move, not a neutral one**. The currents are signs; the day's activity is their referent. A building picture can be a real source of gravitational pull without being natural to the activity itself, since the same afternoon could be read as a chore, a game, a shedding or a simmer. Keeping sign and referent apart shows where we can intervene: at each place where an interpretation is made (the currents' wording, the Diviner's strands, the seed's themes), not by changing or hiding the day. Never describe a register as what the day "really was".

### 5.2 The Diviner's reply order and the woven strands (under discussion)

**Why the order is what it is.** `episode_weave` comes first, and each happening's four strands come before `what_begins`, **on purpose**: "so the day and the world shape the happening rather than sitting as one line among many" (`story-machinery.md`, the Diviner). Moving the strands after the scene would turn them into after-the-fact justification, which is close to deleting them. Claude's first suggestion to do that is withdrawn.

**What the strands actually do (150 happenings).** They are not equally to blame:

| Field | What it writes | Root of the pull | Proposed fix (order unchanged) |
|---|---|---|---|
| `episode_weave` | 16 of 75 weaves open with the prompt's own *"press together"*; it frames the currents as forces (*"drawn tight over a frame"*, *"a slow-moving gear"*). | The question asks where the currents "press together, rub, pull apart". These are force verbs, and Gemma answers in pressure, tension and structure. | Ask what kind of evening this day makes at the lakeside, with the currents meeting as the evening's own textures and moods, not as forces on each other. |
| `kind` | 34 of 150 kinds say "rhythm", 24 "structural", 22 "settling". | A free label written first commits to the shape. | The rolled temper becomes the `kind` (§5.3). |
| `woven_into_the_currents` | Restates the current's picture (*"the heavy, methodical pull of the foundation… a more permanent arrangement"*). | The prompt says "in the language of the currents", which asks Gemma to repeat the sign, not to interpret it (§5.1). | Ask for a translation: what this current's feel (tempo, warmth, ease, arc) becomes **in this place's own living things**. With felt-only input (Path B) there is also less picture to repeat. |
| `woven_into_the_soul` | Cites *Cataloguing Small Strangeness* in 51 of 150 happenings; *Companionship in Parallel* in 4. | Gemma picks the seed theme closest to sorting and anomalies, the one that sits nearest a building day. | Code rolls one or two seed themes for each happening to live in (the same structure as a rolled cue). Separately, for the Human: the seed's *Distance & Reflection* line names "window and screen". |
| `woven_into_the_cosmology` | Mostly says the happening stays small and earthly; a signal or pulse appears in 10 of 150. | Minor. | Leave as is. |
| `woven_into_places_and_residents` | Names the Octopus in 68 of 150 (*"who appreciates the methodical, tactile nature of the settling"*). | The Octopus sheet's counting and method (already a watch item). | Leave as is; keep watching. |

**Division of labour this proposes:** the world gives the noun, and the current gives the feel. The rolled world-side cue (temper as `kind`, a sensory doorway or seed corner after `where`) enters the reply before the strands, and the strands then weave the current's feel and a rolled theme into that seed before `what_begins` is written. The currents still steer and the happening is still woven into the world's themes; what changes is which interpretations Gemma reaches for. If the strand fixes do not move the shape, the next step to propose is merging the four strands into one shorter weave, not cutting weaving.

**Trial arm:** the strand fixes plus temper-as-`kind`, on the Path A inputs (~10 min), read beside a fresh Path A run.

**Agreed with the Human (2026-12-21): try all of it.** Running as `private/replays/p6-order/` (harness `private/trials/order/run_order.py`; wording drafted by Claude in the world's voice, flagged for Gemini review). Every arm uses the `p6-a1-lens` currents cut to `venus_currents` (shuffled, no `from_work`, `intensity` or `item_ids`), the Brief 19 job file told it receives only the currents, the rhythm-free `edge` example, and Pilot 6's original earlier divinations as history, so places and returning threads match across arms. Arms:
- `a0`: that cleaned baseline (the Path A re-run).
- `roll`: the bundle (the §5.2 weave, temper as `kind`, the currents strand as translation, §5.6 strangeness, §5.7 leaves-open, "window and screen" left out of the seed) plus one seed theme rolled per happening for the soul strand.
- `shuffle`: the bundle, with the seed's theme bullets shuffled each night and the soul strand unchanged.
- `far`: the bundle, with the soul strand leaning into the theme farthest from tonight's currents.

The bundle changes several things at once, so it can show whether the strands move the shape at all, not which fix did it. If it moves, unbundle next.

**Read (2026-12-21, `private/readings/order-trial-notes.md`).** The temper written first as `kind` shapes about 8 of 10 happenings, but the ordering shape recruits it (*a dry, understated absurdity* became pebbles in a row "placed by a very small, very serious architect"). Clear arranging or settling fell from about 7 of 10 (a0) to about 4–5 of 10 in each bundle arm: a real shift, not a cure. The weave lost "press together" but still carries the currents' building pictures. Only the rolled theme spreads the soul strand (*Cataloguing* in 4 of 10 for a0, shuffle and far; 1 for roll). The either/or endings are gone, replaced by a new groove ("A single, tiny X…" in about half). **Keep:** temper as `kind` (paired with a second, orthogonal roll, since range matters more than obedience), the weave question, the rolled theme, the walking-home framing (reworded so it does not always offer an object), and dropping "window and screen". **Next:** Path C, then a rolled **motion** arm (the ordering is a motion, and no roll touches motion yet), then Path B.

### 5.3 The rolled temper becomes the `kind`

The `kind` bullet currently quotes a menu of labels, which the guide warns turns into a label rotation with unchanged events (D1a). The rolled temper replaces the free `kind` rather than sitting beside it.

### 5.4 Trial order and confounds (Stage 1)

1. **Path C first.** It is the cheapest arm and the most informative: if a world-led night still settles and aligns, the shape lives in Gemma plus the prompt, and Path B alone will not fix it.
2. **Re-run Path A** with the cleaned prompt, shuffled currents, and no `from_work` or `intensity`. The old `currents-only-feeling` run had none of these changes.
3. **B and C get identical world-side rolls and seeds**, so they differ only in whether the felt-only currents are present.
4. **Pin the places**: give every arm the original saved history, because from night 2 onward each run's own history changed its place roll.
5. One sample per night: trust only large differences that repeat across nights.
6. **If Path C "wins", that is the Human's call**, not a cleanup step: dropping the PC's day from the Diviner changes what the pet is for. Add a second test beside variety, a **blind matching read**: the Human reads the Path B nights shuffled and tries to match each one to its day.

### 5.5 Felt-only fields and rolled lists

- Keep Path B's felt fields to small fixed choices (tempo, warmth, ease or snag, shape of the arc), because free text drifts to "steady, deliberate, methodical", which is the ordering shape in adjective form. Option to test: the feel weights which temper or sensory doorway the dice roll, so the day steers the dice. With current names gone, `carries` needs IDs, and the job file must stop promising three input parts.
- Concrete rolls land and abstract manoeuvres do not, and that is probably a real Gemma limit. **Human's choice pending:** either test `approach` individually, or (Claude's recommendation) have Gemini rewrite the approaches list now so each entry carries a concrete physical thing or state, and test it only within the rolls arms.

### 5.6 Strangeness without the pull toward order

`what_begins` defines strangeness as "organic things doing what they do not usually do". Nature's normal state is messy, so the easiest inversion is order (*"not a chaotic fall, but a structured accumulation"*). Gemini rewrites this so strangeness comes from the lakeside's own things going **further** into their nature, or turning up in the wrong place, time or company: excess, spill, overgrowth, wandering, ripening, too much of something, a thing answering from where it should not be. The strangeness stays; it no longer points at its opposite. Do not quote order or neatness to ban them.

### 5.7 `what_it_leaves_open`

The bullet quotes the fork it bans (*"Whether it is X or Y"*), and about 12 of the 20 happenings in `p6-divvar4` end in exactly that fork, mostly about settling (*"Will the light stabilize… or"*). Gemini rewrites it with the elicitation that cured `open_mysteries` (someone walking home along the shore, turning over one small thing they touched), with no quoted negative form.

### 5.8 Smaller items

- Adopt Brief 19 for its tone, not as a lever on the shape.
- Wandering Openings (Stage 2 item 5) gets an openings-only replay before Pilot 7.

### 5.9 Dedup thresholds: calibrate on earlier runs first

The 0.83 same-place retry threshold rests on three pairs. Before setting it, sweep the saved world records of earlier runs (Pilot 5, Pilot 6, and the world replays `s18-world`, `s22-world`, `s24-accept`, `test4-g6-*`, `p6-b`, `p6-a2b`). Embed every pair of active entries within each episode on the CPU (no GPU time), then read and label each pair above about 0.70 as same thing, related, or distinct, keeping same-place and cross-place pairs apart. Pick the log and retry thresholds from where the labels separate. Once the retry is live, log what each retry produced, in case Gemma starts merging distinct entries to satisfy it.

**Sweep done (2026-12-21).** 25 saved world records gave 1,104 pairs: each new entry against every entry created on an earlier night of the same record, including entries that had already faded. The 130 pairs at or above 0.70 were read and labelled (a Claude subagent labelled them; Claude spot-checked the edge calls). Script: `private/trials/dedup/sweep.py`. Pairs and labels: `private/trials/dedup/pairs.json` and `labels.json`.

- **Same place.** Every pair from 0.80 up is `same` or `related`, never `distinct`. The first distinct pair is at 0.792: the Study light strand against the silvered Study window, a pairing that recurs about a dozen times between 0.74 and 0.79. Plain restatements run down to about 0.80. Evolutions of one thing (the silt thrum becoming a stutter, then a hum swaying the reeds) run on below 0.70, and no threshold catches them.
- **Different places.** No pair at any score is `same`. The highest is 0.781, and it is distinct.
- **Faded entries come back.** 4 of the 5 restatements of a faded entry are plain re-appends (0.80–0.90). The live check compares only against active entries, so it can never see them.

**Recommended:**
- **Same-place retry: 0.80, not 0.83.** At 0.80 it catches 19 of the 27 `same` pairs and pushes 4 `related` ones to a retry, all traces sitting beside their cause, such as sparks left by the strand. A retry only asks the Chronicler to say how the new line differs (`differs_from`), so that cost is small. 0.83 misses four restatements between 0.79 and 0.83, and two pairs sit right on 0.831.
- **Different-place retry: 0.88**, as proposed. This sample contains no different-place duplicate to tune against.
- **Log-only note: 0.75, not 0.72.** 0.72 roughly doubles the log with distinct pairs and gains a single borderline restatement.
- **Faded entries: decided by the Human (2026-12-21): a return is a revival.** Include faded entries in the same-place check. When a new line comes close to a faded entry, the retry offers to wake that entry rather than add a second one, so a return is told as a return. (Retry wording for Gemini.)
- **Evolutions are not a threshold problem.** The silt thrum family produced 15 of the 27 `same` pairs. These are one phenomenon changing, which is the entry-revision path's job. Watch whether revision is offered when a same-place pair lands between 0.70 and 0.80.
- **The place anchor is unreliable for objects.** Two entries about the same terracotta pot were anchored to different places. Same-place should count shared objects or residents, not just the map place, before it decides which threshold applies.

### 5.10 Revised GPU queue (Stage 1)

| Order | Arm | Time |
|---|---|---|
| 1 | Path C (world-led control, same rolls as B) | ~10 min |
| 2 | Path A re-run (cleaned settings) | ~10 min |
| 3 | Strand fixes + temper as `kind` on Path A (§5.2) | ~10 min |
| 4 | Path B (felt-only; Step 2 re-run) | ~30 min |
| 5 | Sensory doorway, temper (and `approach` only if not made concrete first) | ~20–30 min |
| 6 | Two-cue combination on the winning input | ~10 min |

About 1.5 hours, plus the CPU-only dedup sweep. Wording for 3, 4, 5, 6 and §5.6–5.7 comes from Gemini first.

**As run (2026-12-21, the Human's go-ahead to run without checking in; Gemini reads the results and edits the Gemma-facing wording afterward).** Claude drafted the trial wording in the world's voice for Gemini to revise. The ordering trial (`p6-order`, §5.2) covered items 2–3. Stage 1 (`private/trials/stage1/run_stage1.py` → `private/replays/p6-stage1`) runs four arms. All of them keep the ordering trial's keepers (evening weave, temper as `kind`, translating currents strand, rolled theme, "window and screen" removed, walking-home ending reworded so it no longer offers only an object). The tempers and themes are the same draws as `p6-order/roll`:
- `a-door`: Path A currents plus temper, a rolled sensory doorway (a new `first_sensed` field, third after `where`) and theme.
- `c-door`: no currents, same rolls.
- `b-door`: felt-only currents (six fixed choices per current, read from the day's plain account), same rolls.
- `a-motion`: Path A plus temper, a rolled motion (a new `how_it_moves` field; 24 drafted motions that loosen rather than arrange), and theme.

**Stage 1 read (2026-12-21, Claude; full reading in `private/readings/stage1-trial-notes.md`, for Gemini to read too):**
- **The rolls and the place decide the happening; the currents only colour it.** Each night's happenings are nearly the same with currents, without them, and with felt-only ones.
- **Neat order persists without currents** (Path C: about 5–6 of 10, against about 6 for Path A). It is Gemma's way of rendering strangeness on the stony places' materials, but the currents still put building into the weave.
- **The rolled motion is the strongest lever so far.** Neat order fell to about 2 of 10, and the endings turned concrete. The doorway barely registered.
- **Path B adds nothing over Path C.** The felt input is flat, and the Diviner quotes it.
- **The walking-home ending brought back either/or forks** as "the question of whether…".
- **The world record itself carries the machinery** (the Study monitor entries).

**Recommended:** temper plus motion as the two cues, with the rolled theme kept; drop Path B and the doorway; reword the ending towards findable traces (Gemini). Still open: how the currents can reach *what happens*, not just its colour.

### 5.11 Wider days, and the metaphor made in steps (added 2026-12-21)

**Why.** The ordering trial showed the weave keeping the currents' building pictures. The Pilot 6 days were nearly all building and troubleshooting, so it is still open whether the pull comes from the days, from how step 2 reads them, or from Gemma. Rolled tellings were already tried (`p6-a1-lens`, the source of Path A). Told "as a tide turning" or "as cloth being mended", the currents still came out as *"The Deepening Foundation"* and *"The slow, structural mend"*: the telling changed the frame, not the material.

**The Human's idea (2026-12-21):** break the making of a good, less literal metaphor into steps, so the call that finds the picture never sees the work. Gemma conserves whatever material is in front of it. A picture-finding call that only receives how the day felt has no building nouns to conserve.

**Trial** (`private/trials/widedays/run_widedays.py` → `private/replays/p6-widedays`):
- **Days.** Five contrasting days, from a step-1 record of mid-November to mid-December with Drift read from SQLite on the remote server:
  1. theming a file manager and a clock
  2. a broken display cable, the PC hibernating, choosing a cursor
  3. application paperwork and security notes
  4. a wifi extender and a Windows port
  5. a Drift build day, for reference
- **Ways of making the currents**, each tried on every day:
  - `plain`: the live currents prompt.
  - `tell`: the live prompt plus rolled tellings.
  - (`staged`, a "how it felt" call first, was withdrawn before it ran: a model can hardly know how a day felt, so it would guess from the kind of work, which is the pull itself.)
- **Metaphor in steps (separate trial, the Human's idea):** the making of the metaphor is broken into calls: relations from the day, then a far vehicle chosen by a call that never sees the day, then the telling. Research, citations and the breakdown, for Gemini to extend and redesign: `docs/metaphor-craft-research.md`. Trial: `private/trials/metaphor/run_metaphor.py` → `private/replays/p6-metaphor`, arms `rel-roll` (rolled far domains) and `rel-free` (Gemma's own), on the same five days and through the same Diviner.
- **Diviner.** Each set goes to the Stage 1 `a-door` Diviner in Pilot 6's world, with places pinned, so only the day and the way its currents were made change.

**What to read for:**
- Do theming, hardware and paperwork days still come out as building?
- Do the step-by-step metaphors leave the work's domain while keeping the day's actual shape?
- Does the Diviner's shape follow?

**Wide days read (2026-12-21, Claude; `private/readings/widedays-trial-notes.md`):**
- **The pull is step 2's.** Machine pictures (*"well-oiled machine"*, *"ghost in the machine"*, *"electric hum"*), sewing (*"a needle catching on fine silk"*) and tidying (*"a settling of the dust"*) appear on theming, hardware and paperwork days alike.
- **The days change the colour, not the material.** The theming day brings neon colour and light.
- **Rolled tellings don't change the material:** *"Mending the digital seams"*, *"thickening of the foundations"*.
- **Step 2 also narrates the work outright:** *"a command wouldn't run"*, *"frayed edges of code"*, *"a confirmed IP address"*. Generic work words pass the no-names rule.
- **Downstream:** the weave takes the day's colour, and the happenings follow the rolls.

**Recommended:** stop step 2's currents narrating the work, whatever else changes (wording for Gemini); find the picture in a step that never sees the work (metaphor trial).

**Metaphor trial read (2026-12-21, Claude; `private/readings/metaphor-trial-notes.md`):**
- **`rel-roll` is the first change that moves the material.** The currents leave the work's domain, each day has its own pictures, and the Diviner's happenings take their substance from those pictures (the open question from Stage 1). Neat order falls to about 3 of 10.
- **`rel-free` collapses** onto the prompt's own words and onto a professional kitchen.
- **Fix before live use:**
  - the harness let the shape's ending line, with the Human's name, reach the telling directly
  - the shape call's patterns still carry work words
  - the register runs heavy
- **Next test:** metaphor currents with the rolled motion. The breakdown and wording go to Gemini (`docs/metaphor-craft-research.md`).

**Combined run (2026-12-21):**
- Metaphor currents (with the leak closed) plus the rolled motion: the two levers stack. The happenings take their material from the currents' pictures and move in the rolled direction (pebbles crumbling like dry bread, plums shedding their skins). Neat order is about 1 of 10.
- **Still open:**
  - endings: about half are still either/or forks
  - the weave's stock frame: "layered", "suspended", "tension" and "heavy" every night
- **Recommended direction, for Gemini's redesign and then a build:**
  - metaphor-in-steps currents with rolled far domains
  - Diviner cues: temper plus motion, plus the rolled theme
  - wording passes on the endings and the weave

**Next: `docs/pilot7-build-plan.md`** (Claude's draft, 2026-12-21, for Gemini to react to). It carries every result above into build waves, with a ledger of what was tested and its fate, so nothing found to work is left unbuilt.
