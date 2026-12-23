# Pilot 6 Tuning Plan & Handoff

**Status:** Finalized from close readings of the 5-episode Pilot 6 run (`private/pilot/pilot6`, `gemma4:26b`, commits `d2d13a3` → `c23049c`, with §24 active from Episode 2), incorporating Claude's 2026-12-19 review (`R1`–`R4`) and owner design decisions. These workstreams are built on `main`; further work moved to [pilot7-build-plan.md](pilot7-build-plan.md).

**Related docs:** [gemma-tuning-guide.md](gemma-tuning-guide.md) · [post-pilot-tuning-plan.md](post-pilot-tuning-plan.md) · [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md)

**Role split:**
- **Gemini:** All Gemma-facing language (prompts, block labels, retry cues, and character-sheet prose), written in the world's damp, dusk-lit, quietly strange—and occasionally dryly silly—voice, saying what to reach for rather than priming worn words or scrubbing cosmic/gothy atmosphere.
- **Claude & Codex:** Code, schema ordering, context assembly, mechanical guards, tests, and selective replays.

---

## 1. What Pilot 6 Confirmed & Guiding Philosophy

### Working well (keep intact)
- **Multinatural refraction:** One physical event genuinely became distinct felt realities across the cast (e.g., Episode 5's settling bluff heard as the house singing, a horizon heartbeat, a giant jumping in the shallows, and a sleeping chest in the deep).
- **World impermanence & presence check (§24):** Active `world_entries` stayed bounded (`3 → 5 → 5 → 5 → 5`), 3 entries faded cleanly (mist via 2-night code fade, creek stones after linger grace, duplicate Study light folded back in), 0 resident-body leaks entered `world_entries`, and all 6 presence checks were accurate with 0 false confirmations.
- **Open mysteries & non-binary framing:** 2 active mysteries at Episode 5 (0 either/or forks), and the mist mystery faded alongside the mist.
- **Resident developing notes & promotions:** 12 started, 8 extended via `append_experience`, 3 quieted, and 3 real multi-episode promotions (`world_hunch` → lived belief with uncertainty intact; `emergent_traits` → sheet).
- **Emotional register & holding rolls:** Holding checks dropped from `46` (Pilot 5) to `3`; non-distress conditions (`fond`, `sated`, `at_ease`, `absorbed`, `warmed`, `charmed`, `giddy`, `emboldened`) surfaced organically; both natural-1 mishaps landed as genuine comedy without triggering alarm.
- **Shared reaches & rolled starting places:** 5/5 rolled starting places landed; reaches expanded cleanly while keeping sheltered zones insulated and The Deep edge-only.
- **Contained growth repairs (already merged):** Both Episode 2 (Octopus bad attachment index) and Episode 5 (Inkblob stray `related_residents` tag) bookkeeping drops are already fixed and tested in `c23049c` and `3f28703` (671 tests passing).

### Guiding philosophy for Pilot 6 fixes: strip back before stacking on
Empirical takeaway from Pilot 6 (now recorded in [gemma-tuning-guide.md](gemma-tuning-guide.md)): **`gemma4:26b` is fairly deterministic and fills every prominent box put in front of it.** Rather than layering more negative prose rules or heavy gating machinery:
1. **Fix gravity wells at their earliest upstream source** (especially `venus-currents.md` and what the Diviner sees of the world record).
2. **Strip back or make optional any box that forces unwanted tone or action** (such as mandatory 5-sentence `unresolved` tension paragraphs or an unnecessary `answers_deep_signal` boolean).
3. **Make remaining boxes safe to fill** (put softer buckets ahead of standing fields; let code silently ignore harmless fills when inapplicable).
4. **Say what to reach for instead of quoting what to avoid** (keep `"never"` for true privacy and canon boundaries; use strictly invented, non-Pilot-6 illustrations so replays test real generalization).
5. **Never overcorrect against cosmic/gothy strangeness**—that belongs to the world's seed; the goal is *wider range*, not flattening the world into plain pastoral weather.

---

## 2. Agreed Workstreams & Handoff Specs

### P6-1. Upstream Tone & Currents (`prompts/venus-currents.md`)

**Diagnosis:** The "heavy, rhythmic, tectonic weight" monoculture across Pilot 6—and the Study monitor magnet—started in `venus-currents.md`. Requiring every current to carry a 5+ sentence `unresolved` paragraph about *"what remains tense... what it will press against next"* forced even smooth completions and breakthroughs into looming weight, while literal equipment/screen imagery pulled the Diviner straight back to the Study monitor every night. The design intention is that real day-to-day variety on the host PC should naturally supply tonal variety through the currents.

**Code / Schema changes (Claude/Codex):**
- In `tools/venus_currents.py` schema for `venus_currents[]`:
  - Make `unresolved` optional (`string | null`) and keep the key name `unresolved` for compatibility with downstream readers.
  - Fix `tools/venus_currents.py` line 223 where current fields are joined with `str()`: join only fields that hold text (`c.get(k) or ""`) so a `null` `unresolved` never becomes the literal word `"None"` in checks.
  - Have `check()` in `tools/venus_currents.py` flag equipment/screen/machine words for the human reviewer (log-only diagnostic flag, no retry).
  - Test currents + Diviner on saved days before deciding whether D1b is needed (see Fallback F1).

**Gemma-facing prompt draft (`prompts/venus-currents.md` — replace `## Layer 2: Venus's currents`):**

```markdown
## Layer 2: Venus's currents (`venus_currents`)

Venus's currents are the patterns of the day as Venus would sense them from far away: weathers, drifts, reliefs, curiosities, snags, and movements—not tasks, and not all cut from the same cloth. Feel how the day actually moved through a living body and through weather: what quickened, loosened, snagged, warmed, wandered, sparked with small amusement, or went quiet, and what the air felt like just after. When the day was spent in quiet desk work, translate the *doing* of it—reaching, sorting, waiting, picking burrs out of a sleeve, being interrupted, or setting something down cleanly—into living, sensory movement.

Write 3 to 5 currents, the strongest first. For each:

- `name`: let this come from the lived feel of that stretch of the day—a short, unmistakable phrase a close friend would use that would not quite fit any other day (for example, *"picking burrs out of a sleeve"*, *"a clear sill after rain"*, or *"waiting on a stuck latch"*).
- `description`: a paragraph of four to six sentences giving the current's real texture, tempo, temperature, and direction—how it felt from inside a body and how it moved across the hours. Draw freely from the whole living, sensory world: cool breeze, bright air, warm sunlight on boards, slack water, crispness, scatter, gentle humour, quiet ease, steady absorption, tangling, or slow pull—whatever truly belonged to this day.
- `strength`: one or two sentences saying how this current stood against the others: which it overrode, sat beside, or gave way to. Say only what the description has not already said.
- `intensity`: one word summing up that strength: `faint`, `steady`, or `strong`.
- `movement`: two or three sentences tracing the current through the day's actual events, told without names: what set it going, how it turned or eased, and where it stood when the day ended.
- `unresolved`: optional (`string` or `null`). If this current genuinely left something open, tender, curious, or still pulling at the day's end, write one to three concrete sentences on what is still hanging in the air. If the current simply landed, finished, or drifted off cleanly, return `null`.
- `from_work`: the labels of the pieces of work it comes from.
- `item_ids`: the items it draws on.

Keep the currents private and lived-in: never name people, places, institutions, organisations, projects, products, tools, files, or job titles, and never give times, dates, or numbers of hours. Do not tell a story and do not invent characters: the currents describe the felt shape of the day, nothing else.
```

---

### P6-2. Diviner Record Trim, Returning Threads & `active_deep_signal` Handoff

**Diagnosis:**
1. **Triple reinforcement of a favourite thread (Claude's trace):** What the Chronicler writes about a happening comes back to the Diviner simultaneously as a standing entry, an open mystery, and three nights of full-paragraph recaps (9 of 11 recapped round scenes in Ep 5 were in The Study).
2. **Unanswered `active_deep_signal`:** Code *did* deliver `### Unanswered signal from The Deep` to the Diviner in Episodes 4 and 5 (`venus_visible: true`), but the reply cue was buried inside `venus_message` prose, and Pass 2 had no clean signal from code that Venus had received it that night.

**Code / Schema changes (Claude/Codex):**
1. **Give the Diviner less of the record (`tools/venus_context.py`, `_gen_diviner_story_so_far` — agreed 2026-12-19):**
   - **Keep:** one short line per standing world entry (so happenings do not contradict the lakeside), the waiting deep signal (when applicable), `emerging_themes` (kept for now, as none has formed yet), and the recent-kinds list.
   - **Stop sending to the Diviner:** the `Earlier nights` digests (happening paragraphs and round scenes) and the full `open_mysteries` list. Drop `prior-diviner-*` framing blocks from `diviner.system` if no prior Diviner prose reaches the Diviner anymore.
   - **Keep full record elsewhere:** The Narrator, both Chronicler passes, and the log-only Diviner continuity check continue receiving the full record (rendered separately for the continuity check).
   - Keep the 1-night place rest in Fallback **F2** unless this + P6-1 + P6-6 fail to break the Study lock.
2. **Dice bring old threads back (`rules/dice.toml`, `tools/venus_dice.py`, `tools/venus_diviner.py` — agreed 2026-12-19):**
   - From Episode 2 onward, roll whether an older thread stirs tonight (starting rate: **1 night in 2**).
   - When it stirs, pick **one** item from active `world_entries` and `open_mysteries`, weighted toward those unseen longest and never the thread that stirred last night, and hand it to the Diviner as the episode's returning thread at that thread's own place.
   - *(Watch note: P6-6 sends more offstage shifts to `a_few_nights`, so some will fade before the dice pick them; watch in Stage A2/D whether enough standing threads remain for the returning-thread roll.)*
3. **Exact happening count per night (`tools/venus_diviner.py` — agreed 2026-12-19):**
   - **2 new happenings** per night (one at the rolled starting place, one wherever the weave leads), **plus 1 returning thread** on nights the dice stir one (`minItems` / `maxItems` set to `2` or `3` in the Diviner schema accordingly). Happenings still live from earlier nights are added by code and do not count here (P6-8).
   - Update `happening_count` validation in `tools/venus_diviner.py` (currently flags fewer than 3) to expect the night's exact count (`2` or `3`).
4. **Answer the Deep with no new field (Claude R2 — adopted):**
   - Do **not** add an `answers_deep_signal` boolean to the Diviner schema (code already knows when a signal is waiting and Venus is visible).
   - When `active_deep_signal` is waiting **and** `venus_visible: true` (with an optional dice roll if Venus should sometimes stay silent, leaving the signal waiting), code places the signal block directly beside the `venus_message` cue in the Diviner prompt. On nights when no signal is waiting or Venus is below the horizon (`deep_night`), neither block appears.
   - Code then tells World Pass 2 (`chronicler.growth.world`) explicitly that the waiting deep signal reached Venus tonight alongside `venus_message`, so Pass 2 clears `active_signal_for_diviner` to `null` and—if the Anglerfish was away—records a brief luminous image of Venus's oblique reply in `pending_reply_for_away_anglerfish`.

**Gemma-facing prompt drafts:**

1. **`prompts/roles/diviner-job.md` — *How your work is used* & *Where the story stands* (aligned to the trimmed Diviner record):**
   ```markdown
   ## Where the story stands

   You are given the lakeside as it stands tonight: a brief line for each thing still sitting in the world (and how long ago it was last met), any emerging themes, the kinds of happenings that began recently, and—when the dice stir one—an older thread returning for another turn. Treat what already sits around the shore, woods, water, and house as the quiet backdrop of the evening: new happenings begin *among* those lingering things without contradicting them and without having to be about them. Residents roll fresh moods and choose where to go anew each episode.
   ```

2. **`prompts/block-text.toml` (`[diviner_story]` / `[diviner_returning_thread]`) — labels for the returning thread and deep signal beside `venus_message`:**
   ```toml
   [diviner_story]
   world_entries = "### What still sits around the lakeside tonight"
   emerging_themes = "### Emerging themes"
   deep_signal_for_venus = "### A pulse from The Deep reaching Venus tonight\n{signal}\nLet Venus's light in `venus_message` lean toward or obliquely answer this deep pulse tonight—through colour, slant, warmth, or cadence hitting the water, without words and without settling the mystery."

   [diviner_returning_thread]
   heading = "### An older thread stirring again tonight"
   intro = "Time has passed around this thread where nobody was watching. Give it one happening at **{place}**, beginning from what it has quietly become since—moved on a step, and concrete enough that a creature who never met it before can still walk right into it:"
   item = "- {thread}"
   ```

3. **`prompts/roles/diviner-job.md` — `venus_message` & `happenings` (R1b + R2 + agreed 2-or-3 count):**
   ```markdown
   - `venus_message`: when Venus is visible in the episode's rolled phase (evening star or morning star), what Venus sends across the water in this episode, as living images: light, colour, slant, warmth, coolness, drift, or stillness (never words or a letter). When **A pulse from The Deep reaching Venus tonight** appears above, weave Venus's oblique, non-verbal answer straight into the way the starlight meets the lake. A full paragraph. When the rolled phase is `deep_night` (Venus below the horizon), return `null`—do not invent Venus light or treat the Milky Way as a stand-in for Venus.
   ```
   *(For the complete final `happenings` bullet—integrating P6-2, P6-8 carried happenings, and Brief 16—see §6.2 below.)*
   Under `what_begins` (R1b — tactile, positive, zero quoted machine clichés):
   ```markdown
     - `what_begins`: a full paragraph on what concretely starts to happen in the world, matching the `kind` and `where` you chose first. Begin from something already lying, growing, pooling, or living at that place—a row of snails all turned uphill, warm damp earth under a loose flagstone, a windfall plum rolling off moss, or twilight catching wet timber—and ask what a paw, a tentacle, or a wet nose would meet first. Strange, eerie, and quietly alien moments belong here when the kind calls for them: let that strangeness be the lakeside's own damp, organic things doing what they do not usually do, and let homely, warm, playful, or mildly funny moments stay light and small.
   ```

4. **`prompts/roles/chronicler-growth-world.md` — `deep_signal_update` bullet (R2):**
   ```markdown
   - **`deep_signal_update`**: Always return the **complete** values that should remain after this episode (`active_signal_for_diviner` and `pending_reply_for_away_anglerfish`, each a string or `null`). Carry forward any unanswered signal or waiting reply—never clear one merely to match an empty example. When code notes that a waiting deep signal reached Venus tonight and `venus_message` leaned toward it, clear `active_signal_for_diviner` to `null`—and if the Anglerfish was away tonight, set `pending_reply_for_away_anglerfish` to a brief, luminous image of how Venus's light answered across the water so it waits for them in The Deep on their return. (Applied only on final confirmation.)
   ```

---

### P6-3. Resident Voices, Visual Canon & Pronouns

**Diagnosis:**
1. **Pronouns:** None of the six `resident-*.md` files mention `they`/`them`/`their` for other creatures. Residents wrote `"it"` in journals, which propagated into character sheets and stochastically into Episode 2's Storyteller (`24` `it`/`its`).
2. **Inkblob visual canon drift:** `# Note: Inkblob is smooth, dark velvet-indigo liquid ink with pale capsule eyes—no emitted light or glow.` was a `#` TOML comment in `world/worldbuilding/characters/inkblob.toml`—stripped by `tomllib` so no model ever saw it. Brief relational mimicry of a companion's shimmer is interesting *only* while it stays a fleeting reflection rather than mutating into permanent self-emitted violet light.
3. **Voice range:** Existing character voices in `world/worldbuilding/characters/*.toml` are strong; most of the Pilot 6 convergence came from upstream currents and Study repetition. Lightly enhancing Jellyfish (poetic-form drifting and gentle detachment) and Anglerfish (deeply poetic, cosmic minimalism with empty space and wide non-visual awareness)—using positive, evocative wording per R1e—widens voice range without overwriting the seed.

**Gemma-facing drafts:**

1. **`machinery/prompts/roles/resident-part.md` (add pronoun line, leading positively per R1e):**
   ```markdown
   **Others in this world.** Speak of every other creature you meet or think of as singular `they`/`them`/`their` (never `it`/`its`).
   ```

2. **Character-sheet wording updates (staged privately in `world/worldbuilding/pilot6-sheet-drafts.md` to keep story/character prose out of `machinery/`):**
   - **`inkblob.toml`:** Move the dark velvet-indigo substance baseline out of its `# Note:` TOML comment into the opening live entry of `[body].form_vocabulary` (no code change required), leading positively with dark ink that borrows colour or shimmer only as fleeting relational reflection while beside another creature, with no self-emitted glow.
   - **`cat.toml`:** Clarify solid near-black shadow coat from ears to paws (keeping pale cream-rose strictly on the eyes).
   - **`jellyfish.toml`:** Preserve and lightly strengthen the poetic-form framework—drifting line breaks, short airy stanzas, luminous, dreamy, slightly detached, letting words float and let go.
   - **`anglerfish.toml`:** Preserve deeply poetic, cosmic imagery carried through minimalism—saying one spare, luminous thing and letting the dark water answer in the empty space around it, from a wide non-visual awareness.

---

### P6-4. Relationships, Sheet Rigidity, Schema Order & Monitoring

**Diagnosis:**
- Recording a choreographed Episode 1 tableau inside `regard` and repeating variations of it across `ways` locked Octopus and Inkblob into re-enacting the same Study floor merge across Episodes 1–3.
- Having `world_knowledge` precede `developing_notes` in Resident Growth's root JSON schema caused first-night impressions to land in `world_knowledge` as `"can"` laws before reaching `world_hunch`.
- Putting `append_experience` ahead of `start` deepened notes well, *but* caused two edge cases: hallucinating a note ID when `active_notes == []` (Ep 5 Inkblob Attempt 1) and grafting an unrelated companion's beat onto an existing `relationship_updates` note (Ep 5 Octopus `note-002`).
- In Resident Record, Ep 2 Inkblob both extended entry 1 via `revise` and repeated the same Ep 2 sentences in `arc.append`.

**Code / Schema changes (Claude/Codex):**
1. **Reorder Resident Growth root JSON schema (`tools/venus_chronicler_drafts.py` / `tools/venus_chronicler.py`):** Put `developing_notes` right after `set_aside`, **ahead of** `world_knowledge`, `known_places`, `relationship_updates`, `emergent_traits`, and `form_vocabulary`.
2. **Guard `relationship_updates` note extensions (`tools/venus_developing_notes.py`):** If `developing_notes.append_experience` targets an existing `relationship_updates` note whose `related_residents` were *not* present/crossed paths with this resident in tonight's episode, drop that stray extension as a soft adjustment (matching `3f28703`'s safe-box philosophy) so unrelated companions' scenes never get grafted onto the wrong bond.
3. **Lightweight code-side deduplication on `arc` and `ways`:**
   - On `resident.record` (`arc`): drop or reject an `arc.append` whose normalized text is already a substring of (or near-identical to) an `arc.revise` submitted in the same draft.
   - On `relationship_updates.*.ways_append`: keep existing exact-duplicate rejection and measure near-duplicate `ways` in `venus_measures.py` first to see whether narrowed prompting + retry wording cures it (see Fallback **F4** for semantic deduplication, a dedicated sink bucket, or stripping `ways` from active prompts).
4. **Surface new monitoring flags in `venus_measures.py`:**
   - Flag any `developing_notes.append_experience` attempted when active notes were empty (hallucinated note ID).
   - Flag any `relationship_updates` note extension referencing a resident absent from that episode.
   - List all `eligible to review for promotion` notes (world and resident) with their episode counts so reviewers see what matured and what stayed developing.
   - Keep recency labels hidden from residents until Stage C confirms clean `attach_experience` counts after these fixes.

**Gemma-facing prompt drafts:**

1. **`prompts/block-text.toml` — out-of-range attachment retry wording (Claude's open item from `pilot6.md`):**
   Add one clear contrast sentence to the numbered-target attachment error message:
   > To add a brand-new line, use `ways_append` (or `append`); `ways_attach_experience` (and `attach_experience`) only pins tonight's moment onto an existing numbered line (1–{count}).

2. **`prompts/roles/chronicler-growth-resident.md` — positive narrowing of `regard` & `ways` (R1e), and prompt order aligned to `developing_notes` before `world_knowledge`:**
   - **`regard` bullet:**
     > `regard`: Leave `regard: null` by default unless {name}'s overall feeling toward this resident genuinely shifted—one warm or tense night does not require rewriting `regard`. When their view truly changes (or on a meaningful first meeting), write `regard` as **one or two plain, grounded sentences** capturing how {name} would feel seeing that creature come round the corner tomorrow—preserving what still matters from their shared history and leaving room for mixed feelings, written in **second person (`you`/`your`, never `I`/`me`/`my`)** and calling the other resident **`they`/`them`/`their` (never `it`/`its`)**. Leave `relationship_updates` without an empty entry when `regard` is `null` and no `ways` apply for someone not yet on {name}'s sheet.
   - **`ways` bullet:**
     > `ways_append`, `ways_attach_experience`, `ways_revise`, `ways_remove`: genuinely **distinct** angles of how {name} has met, played with, read, or steadied this resident—written in **second person (`you`/`your`)** and **past tense** as brief lived moments {name} can lean on or break from (e.g., *"You eased a length back and matched their slow pulse until they drifted closer"*). When tonight echoed an existing numbered way of meeting, pin tonight's moment onto that line with `ways_attach_experience`—or park it in `set_aside` (`passing_one_off`)—so each numbered line stays a distinct kind of meeting.
   - **Move `developing_notes` ahead of `world_knowledge`** (matching the reordered JSON schema), and add one line under `developing_notes.append_experience`:
     > Extend a `relationship_updates` note only on a night when {name} actually crossed paths with that named resident—when tonight involved a different companion, leave that note quietly alone.

3. **`prompts/roles/chronicler-record-resident.md` — one-line anti-overlap cue under `Output rules`:**
   > Place each of tonight's moments in one spot only—either woven into an existing entry with `arc.revise` or added fresh with `arc.append`, not both.

---

### P6-5. Breaking the Study Gravity Well & Opening Mobility

**Diagnosis:** Housemates spent 14 of 15 nights in The Study (and 0 residents visited any of the 12 new map zones). Contributing factors:
1. Upstream Study monitor loop (addressed in P6-1, P6-2, P6-6).
2. **Phantom departures (verified in `tools/venus_narrator.py`):** `seen_departures()` checks whether `watcher_origin` can see `leaver`'s `origin` (`last_physical_place`), **but never checks whether `dest == origin`**. As a result, 12 of 13 recorded parting gestures in Pilot 6 came from housemates who started in The Study and *stayed* in The Study—firing `narrator.parting` and handing later choosers `"headed toward The Study"` cues that pulled them right back in.
3. **Discoverability on Opening:** Residents see a flat list of 9–10 place names while their recent journals and `what_lingers` are steeped in The Study's sensory detail.

**Design call on Catching / perception weights (decided: keep `rules/dice.toml` as-is):**
- Do **not** shift Catching thresholds (`full_at = 14`, `edge_at = 8`, `neighbour_modifier = -4`) or supporting-cast `calling_multiplier = 2` globally. Those numbers gave Pilot 6 real misses, genuine edge fragments in The Deep, and asymmetric partial knowledge without starving play; raising perception odds across the board would collapse quiet non-events and make every round chase plot hooks.
- Likewise, keep **pre-Opening edge sensing** in Fallback **F3a** rather than building it upfront—and note a map constraint: `The Study`'s *only* direct neighbour is `The Porch`, so pre-Opening edge sensing from The Study alone would pull housemates mainly toward Porch/Sky/Lake happenings rather than inland zones (Orchard, Glasshouse, Creek, Warm Spring), unless paired with a place glimpse or occasional outdoor starting origins.

**Code / Mechanical changes (Claude/Codex — staged per R3):**
1. **First — fix phantom departures (`tools/venus_narrator.py`, `seen_departures()`):** Skip any earlier chooser whose `dest == origin` (they stayed put rather than leaving)—neither listing them in `shown_leavers` nor running `narrator.parting`. Run **Stage B2** (Openings-only replay) right after this single fix so we can see its isolated effect.
2. **Second (only if Stage B2 shows housemates still staying put — R3) — plain random place glimpse on Opening (`tools/venus_context.py` / `tools/venus_dice.py`):**
   - Pick **1–2 random places** from the resident's `known_places` outside `last_physical_place` and render one concrete sensory line per place from `seed.md` §5 right in the Opening prompt. Re-run Stage B2.
   - Bring in mood-weighted place picks *only* if plain random glimpses feel off-character for a resident's rolled mood.

**Gemma-facing prompt drafts:**

1. **`prompts/roles/resident-evening.md` — clarify `parting_gesture` is only for actually leaving:**
   ```markdown
   - `parting_gesture`: optional (`null` if you stay put where you are or slip off quietly without showing anyone anything). When you head out to a different place and leave a brief visible gesture, sound, posture, or shift of body for anyone nearby, write one short sentence describing strictly what they could visibly see or hear—non-verbal and grounded in your body, without explaining what it means.
   ```
2. **`prompts/block-text.toml` (`[evening]` — place glimpse label, used only if Stage B2 triggers step 2):**
   ```toml
   places_glimpse_heading = "**A couple of familiar spots calling faintly from outside this room tonight (stay where you are, wander to one of these, or go anywhere else you know):**"
   places_glimpse_item = "- **{place}:** {glimpse}"
   ```

---

### P6-6. World Pass 1 (`until_changed` Boundary) & World Pass 2 (`open_mysteries`)

**Diagnosis:**
- World Pass 1 classified the Study monitor's flickering light/hum (`we-003`) as `until_changed` because the monitor itself is a physical object—bypassing G6 code fading and the §24 presence check, causing 5 straight Study monitor nights and the Ep 3 `we-003`/`we-006` duplication.
- Unvisited offstage happenings landed in `until_changed`; letting gentle unvisited shifts linger as `a_few_nights` keeps unvisited places from calcifying unless a tangible object or structural change stays behind.
- World Pass 2 `open_mysteries` accumulated multi-clause inspection questions (*"what is the purpose of... organized complexity?"*).

**Gemma-facing prompt drafts (revised per R1c & R4 — strictly invented non-Pilot-6 examples, zero quoted inspection jargon):**

1. **`prompts/roles/chronicler-record-world.md` — sharpen `a_few_nights` vs. `until_changed` (`gone_in` bullets, R1c):**
   ```markdown
   - **Ask one plain question of what changed** (not of the object it happened to): *if someone walked past at noon on a still, ordinary day, would they still find that change sitting there?*
     - **`a_few_nights`**: anything that needs the dusk, the sound, the light, or the strange mood to be there at all—a hum, a lantern or pane flickering oddly, a shifting sheen on water or glass, a hovering residue, a drifting pattern, a persistent mist, or a quiet offstage shift in air or sound. When an undamaged fixture or familiar object behaves strangely—like a gate that sighs when nobody touches it, or a brass lantern ticking out of time—the change is the *behaviour*, so it belongs in `a_few_nights`. These last while something keeps meeting them and otherwise fade naturally after unseen nights.
     - **`until_changed`**: a real, tangible mark or object that would still be plainly sitting there in ordinary noon daylight—a gate off its hinge, a cracked saucer on the bench, a newly washed-up curio resting on the boards, a potted shoot—or an object carried away by a resident, or an explicit promise between creatures. Stays until a later event mends, moves, or closes it. If a newly settled object also hums or glows, record only the tangible object as `until_changed`, and track any lingering light or sound separately as `a_few_nights`. For an unvisited offstage happening, lean toward `a_few_nights` unless an unmistakable object or lasting mark would still sit there at noon. A creature's body, posture, or momentary contact between creatures belongs in `set_aside` under `resident_body`, never in `world_entries`.
   ```

2. **`prompts/roles/chronicler-growth-world.md` — draw the question out from the twilight moment (`open_mysteries` bullet, R4):**
   ```markdown
   - **`open_mysteries`** (`append`, `revise`, `fade`): Small or strange wonders still hanging in the dusk after tonight—an uncanny stillness, an odd kinship between starlight, water, and shore, a washed-up curio that does not quite fit, or a quiet correspondence nobody has untangled yet. Imagine someone walking home along the shore after tonight: what one question are they still turning over about the thing they actually saw, heard, or touched? Put that single, plain present-tense wondering in `question`—grounded in damp, tactile lakeside detail (for example, *"Why do the snails only climb the north side of the pilings?"* or *"Where does the pale light go once the porch lantern dims?"*). Leave `open_mysteries` empty when nothing genuinely remains unexplained. When tonight shifts an existing numbered mystery, imagine passing that same spot again knowing a little more: what do you wonder **now**? Rewrite **that single mystery** with `revise` (`"replace": [n]`, targeting one number alone) so the new wondering takes the old one's place as a single fresh question. Use `fade` (`{"index": 2, "experiences": [...]}`) whenever a mystery has spent itself—especially when the phenomenon vanished, was superseded, or its underlying `world_entry` appears under `### World entries faded this episode`.
   ```

3. **`prompts/block-text.toml` (`[world_passes].mystery_revise_single_target`) — fix wording when `replace` is empty (`[]`) as well as multi-target:**
   ```toml
   mystery_revise_single_target = "Your `open_mysteries.revise` entry ({text}) needs exactly one number in `replace` (you sent {replace}). Each `open_mysteries.revise` tends one mystery at a time from `## Current numbered open_mysteries`: put a single number in `replace` (such as `[1]`) for the mystery tonight deepened, let the other questions stay open as they are, and use `open_mysteries.fade` on its own only if another mystery has genuinely spent itself."
   ```

---

### P6-7. Light Storyteller Polish (`prompts/roles/chronicler-story-job.md`)

**Decision:** Keep the Storyteller as a single call for now—do not split into multi-call choreography since the Storyteller will be retooled for multinatural storytelling later. Apply a light positive craft polish (R1d) with zero quoted thesis clichés.

**Gemma-facing prompt draft (`prompts/roles/chronicler-story-job.md` — refine line 14):**
```markdown
- **Live inside the sensory scenes from first line to last.** Use `episode_weave` only as quiet background for the evening's weather—open straight into the dusk and a creature already in the middle of something, letting the weather show in what it touches (damp wood, mist on fur, ripples under planks). If an unvisited happening belongs in the story, let it pass by as one brief, concrete image at the point in the night where it belongs. End on the last thing someone there sees, hears, or feels as the lakeside settles.
```

---

### P6-8. Happenings Stay Live for a Second Night

*(Added by Claude at the Human's request, 2026-12-19, after Gemini's finalized draft. The Human's decision: two new happenings a night, each lingering at least one more episode, maybe two. Points marked † are Claude's defaults for how to do that.)*

**Why:** the map grew to 18 places, and residents need more reasons to go out. Today nothing a resident can meet carries over. The turn `lingers into the next night` only gives the matching world entry one extra night before it fades, and every happening a resident can catch is new that night. A happening someone met last night and can go back to is a stronger pull than a brand-new one, because residents choose where to go before they catch anything.

**Code / Schema changes (Claude/Codex):**
1. **Carry-over, in code, with no extra model call.** Before the narrator starts, code adds the carried happenings to the night's happenings beside the Diviner's. Each resumes from how it ended: its last `sensed_by_place` text and places from the saved `episode.json`, or the Diviner's original if nobody met it.
2. **How long:**
   - **Every new happening stays live for one more night**, whatever its last turn was. One that ended on `fades` comes back `edge_only`. †
   - **A second extra night is rolled (1 in 2)** and is certain if it rolled `lingers into the next night`. It ends early if it rolls `fades` or `becomes ordinary` on its first extra night. †
   - Two extra nights at most. Returning threads do not linger by this rule. †
3. **New happenings start somewhere else.** †  The rolled starting place, and the Diviner's `where` choices for the two new happenings, leave out places that hold a live carried happening. This spreads the pulls across the map, and The Study cannot start a new happening while its last one is still going.
4. **At most six live happenings a night** (`MAX_HAPPENINGS`): usually four or five, and six when both second nights are rolled. Roll for a returning thread (P6-2) only when four or fewer are already live, and never pick a thread that is still live. †
5. **Keep one identity.** The narrator currently renumbers every happening by tonight's episode and refuses repeated names. A carried happening keeps its original ID and name; if the Diviner reuses that name, handle the clash without stopping the run. Residents' memories and continuing views should link to the same ID across nights.
6. **Do not count it as new.** Leave carried happenings out of the recent-kinds list, the starting-place cooldown and the Diviner's happening count.
7. **World record:** tell World Pass 1 which standing entry a carried happening belongs to, so it confirms or revises that entry and does not write a second one (the Episode 3 `we-003`/`we-006` problem). Its entry should not fade while it is live.

**Gemma-facing prompt drafts (P6-8):**

1. **Narrator — beside *Happenings stirring* (`prompts/block-text.toml` + `prompts/roles/narrator-job.md`):**
   ```toml
   [narrator_carried]
   heading = "### Still lingering from an earlier night"
   intro = "These happenings were already stirring around the lakeside last night and remain live where they settled. Play each one as something that has lived in its place through the hours between—recognisable to any creature who met it before, slightly weathered or shifted by time passing, and clear enough that a newcomer can walk right into it fresh:"
   item = "- **{name}** ({place}, carried from Episode {from_episode}{note}): {what}"
   edge_only_note = "; faded to its faint edge"
   ```
   Line for `prompts/roles/narrator-job.md` (beside *Happenings stirring*):
   ```markdown
   - **Carried happenings:** Some happenings listed tonight were already lingering from an earlier episode. Let each one feel like a presence that has sat in its place through the hours between—familiar enough that a returning creature recognises it, subtly settled or shifted since last night, and concrete enough that someone meeting it for the first time steps cleanly into the moment.
   ```

2. **Diviner — carried happenings already live tonight (`prompts/block-text.toml` + `prompts/roles/diviner-job.md`):**
   ```toml
   [diviner_carried]
   heading = "### Still live around the lakeside tonight (lingering from earlier nights)"
   intro = "These happenings are already stirring in their places tonight and continue moving through the dusk on their own, so they do not count toward your two fresh beginnings. Set your fresh happenings in other corners of the map and give them their own distinct feel, scale, and sensory texture:"
   item = "- **{name}** ({where}): {summary}"
   ```
   *(The `prompts/roles/diviner-job.md` `happenings` sentence referencing this block is folded into the complete final `happenings` bullet in §6.2 below.)*

3. **World Pass 1 — carried happening linked to its standing entry (`prompts/block-text.toml` + `prompts/roles/chronicler-record-world.md`):**
   ```toml
   # Under [world_passes]
   carried_happenings_heading = "### Still lingering from earlier nights (already in your numbered list)"
   carried_happenings_intro = "Each happening below is the same lakeside thing continuing from an earlier dusk, already resting in `## What the world holds now` under its numbered line. If tonight changed how it sits, looks, or behaves, update that numbered line with `world_entries.revise`—or leave it quietly as it is if it held steady—so the same thing stays on one line:"
   carried_happenings_item = "- **{name}** ({place}, lingering from Episode {from_episode}) -> numbered line #{index}"
   carried_happenings_unlinked = "- **{name}** ({place}, lingering from Episode {from_episode}) -> no numbered line yet"
   ```
   *(See §6.5 for the combined `chronicler-record-world.md` sentence covering both carried happenings and returning threads.)*

**Watch for:** nights that feel crowded, or run much longer than about 75 minutes; residents chasing every happening and losing quiet nights; a carried Study happening keeping housemates indoors.

---

## 3. Staged Verification Sequence

Test cheaply in stages before running a full multi-night Pilot 7 (per [gemma-tuning-guide.md](gemma-tuning-guide.md) §3):

1. **Stage A — Currents, Diviner and world record, cheapest first** *(GPU estimates from Pilot 6 call times)*:
   - **A1. Currents only (about 20 minutes):** rewrite the currents for the five saved days (Dec 4–8) and read them beside the originals. Check for wider register, no screens or machines, and endings that are allowed to settle (`unresolved: null` where fitting). If these are not right, stop here; nothing downstream needs the GPU yet.
   - **A2. Diviner and world record with no residents (about 25–30 minutes for five nights):** a small new replay (Claude/Codex). Reuse A1's currents. Each night runs the Diviner → code-rolled closing turns → presence check and both world passes, and the updated record goes to the next night's Diviner. Residents, narrator and Storyteller are skipped; every happening goes through the existing unattended route. This is the one cheap way to test the Diviner ↔ record loop: `venus_replay.py diviner` rebuilds Pilot 6's own saved, Study-heavy record before every night, so it would show the Diviner the old loop whatever we change.
   - Run A2 at the live Diviner temperature (the replay command defaults to `0.5`; the Diviner's own default is `0.8`), and with the same dice seeds as Pilot 6.
   - Check that there are two new happenings a night plus the returning thread when rolled, that happenings spread across places, textures differ from night to night, returning threads are continued rather than restarted, each new happening stays live for one or two more nights without a duplicate world entry (P6-8), no new happening starts where one is still live, and Venus answers the waiting signal. Start A2 with Episode 3's `active_deep_signal` in place for the two visible-Venus nights that follow, since no Anglerfish will be there to send one.
   - **Limit:** no residents means no round scenes or resident-driven changes to the record. It can show the loop is still there, or looks broken without residents; only Stage D confirms it.
   - **Decision gate:** If Diviner happenings are still predominantly eerie/structural despite lighter currents, surface **Fallback F1 (D1b rolled happening grain)** to the owner before moving on. If The Study still draws a happening every night, surface **Fallback F2 (1-night place cooldown)**. If happenings contradict the world or feel disconnected from it, surface **Fallback F9**. If currents lose character without machine words, surface **Fallback F10**.
2. **Stage B — Isolated World Chronicler replay (`--passes world` over Pilot 6 Episodes 1–5; about 15 minutes):**
   - Verify `we-003` (monitor flicker) routes to `a_few_nights`, no Ep 3 duplication occurs, offstage shifts stay appropriately impermanent, and `open_mysteries` stay single short lakeside questions.
   - **Decision gate:** If a light/hum/fixture behaviour still lands in `until_changed`, surface **Fallback F5 (`until_changed` verification check)**.
3. **Stage B2 — Openings only (about 2 minutes a night):** replay just the three housemates' Opening turns from the saved pre-episode states of Pilot 6 (a small new replay), first with phantom departures (`dest == origin`) removed alone. Add the plain random 1–2 known-place glimpse and replay B2 again only if they still stay put (R3). Their saved journals are still Study-heavy, so treat staying put as weak evidence and leaving as good evidence.
4. **Stage B3 — One night with carried happenings (about 30–35 minutes):** extend `venus_replay.py narrate` to carry Pilot 6 Episode 1's happenings into Episode 2, and play that one night. Read whether carried happenings feel continued and a little changed, whether anyone goes back to one, and whether the night feels full or crowded (P6-8).
   - **Decision gate:** If the night feels crowded, surface **Fallback F11**.
5. **Stage C — Isolated Resident Growth replay (`--passes resident` over Pilot 6 Episodes 1–5; about 90 minutes):**
   - Verify `developing_notes`-first schema routing reduces direct `world_knowledge` `"can"` laws, narrowed `regard`/`ways` prevent choreographed lock-in and near-duplicate `ways`, stray cross-resident note extensions are caught, and zero replies drop.
   - **Decision gate:** If `ways` still lock play into repeated tableaus or duplicate heavily, surface **Fallback F4**.
6. **Stage D — Fresh 3–5 episode closed-loop pilot (Pilot 7), last because of its cost (about 75 minutes a night):**
   - Start with three nights and read them before running more.
   - Only a fresh closed loop fully tests Opening mobility (whether residents leave The Study and explore the 18-place map), Inkblob's visual canon (dark ink with fleeting relational shimmer only), Jellyfish/Anglerfish voice separation, pronoun consistency (`they`/`them` from `resident-part.md`), and whether `world_developing_notes` promote naturally when a vivid 3+ episode motif forms.
   - **Decision gates:** Check Fallbacks **F2**, **F3**, **F6**, **F7**, **F8**, and **F11** against close reading of the fresh transcripts.

---

## 4. Fallback Registry (Re-Surface to the Owner on Failed Tests)

> **Instruction for any agent evaluating a replay or pilot test:** Do **not** silently improvise new mechanics if a primary fix above falls short, and do **not** let these ideas get buried in history. Whenever a verification check in §3 hits one of the triggers below, **explicitly re-surface the matching fallback(s) to the owner** for a go/no-go call.

| ID | Failure Trigger (Observed in Close Reading) | Fallback Option(s) to Re-Surface to Owner |
|---|---|---|
| **F1** | **Tonal monoculture / narrow happening range persists** after P6-1 (`venus-currents.md`) + P6-2 record trim (Diviner still generates mostly eerie/heavy/structural happenings). | **Build D1b (light code-rolled happening grain):** Roll 1 texture/flavor cue for *one* happening per episode (leaving the rest free)—e.g., *ordinary homely quirk / passing wild creature or plant detail / small comic snag / pocket of warmth or comfort / found curio / quiet strangeness*. |
| **F2** | **The Study (or any one place) still hosts a new Diviner happening 3+ nights in a row, or has one live every night once carry-over is counted (P6-8),** after P6-1 + P6-2 record trim + P6-6 (`we-003` as `a_few_nights`). | **1-night place rest cooldown (Claude's fallback):** After a place starts a new happening two nights running, exclude it from starting a *new* happening for one night (existing entries remain and residents can still visit; trade-off: an active thread pauses for a night). |
| **F3** | **Housemates still default to The Study on Openings** (rarely or never visiting the other 17 zones) even after suppressing phantom departures + random/mood-tinted place glimpse (P6-5). | Re-surface options to choose from or combine: **(a) Pre-Opening edge sensing:** let residents roll Catching (optionally with a small edge boost) for a faint sensory edge of tonight's happenings *before* choosing where to go—noting that `The Study` only directly borders `The Porch`, so inland zones still need reach cues or occasional outdoor starting origins; **(b) Follow-the-leader dice roll:** roll whether a later chooser follows a departing housemate vs. wandering independently; **(c) Enrich outdoor place pulls** in `world/worldbuilding/seed.md` §5 so each outdoor zone carries a stronger resident-specific hook. |
| **F4** | **Relationship `ways` still lock characters into one repeated tableau** (e.g., Octopus/Inkblob re-enacting the same merge every night) or keep accumulating near-duplicates after P6-4 narrowing + retry hint. | Re-surface three options: **(a) Code-side semantic/overlap deduplication** on `ways_append` (using local CPU embeddings or overlap threshold); **(b) Dedicated `set_aside` sink bucket** (e.g., `already_covered_way`) in Resident Growth so repeated beats have an explicit home; **(c) Strip back `ways` from active round prompts** (or retire `ways` altogether) and rely on narrowed `regard` + `closeness` + RAG memory recall. |
| **F5** | **Transient lights, hums, or odd fixture behaviour still get classified as `until_changed`** in World Pass 1 after P6-6 wording. | **Narrow `until_changed` verification check (code or low-temp call):** Before committing an `until_changed` append, run a narrow binary check (*"Would this still be visibly altered in ordinary noon daylight if all strange light and sound stopped?"*), auto-downgrading `"no"` to `a_few_nights`. |
| **F6** | **World `world_developing_notes` repeatedly accumulate 3–4+ distinct episodes of a vivid, coherent motif without ever promoting** to `emerging_themes`. | **Reorder `world_developing_notes` schema** (`promote` ahead of `append_experience`) or add a brief per-eligible-note review prompt when a note crosses 3 episodes. |
| **F7** | **Inkblob still drifts into permanent self-emitted violet light** (or other visual-canon drifts persist) after moving Inkblob's baseline out of the TOML comment into live `[body]` text. | Surface **(a) Stronger physical-canon reminder in `[turn_recap]`** or **(b) Lightweight continuity/visual check** flagging emitted light on Inkblob outside an active shared exchange (keeping temporary relational reflection intact). |
| **F8** | **Storyteller still flips stochastically to `it`/`its`** across a multi-creature episode even after adding `they`/`them` to `resident-part.md`. | **Lightweight code-side pronoun check & retry on `chronicler.story`:** If `it`/`its` clearly outnumbers `they`/`them`/`their` on a multi-creature episode, trigger one bounded retry reminding the Storyteller to use singular `they`/`them`/`their` for every creature. |
| **F9** | **Happenings contradict standing world conditions, or feel cut off from the story,** after the Diviner is given less of the record (P6-2). | **Separate integration call:** a second, narrow call reads the drafted happenings beside the fuller record and adjusts details to fit. It may not change a happening's place or kind, so it cannot pull everything back to a favourite thread. |
| **F10** | **Currents lose real character once screens and machines are unnamed** (P6-1), or those textures still have only the Study monitor to land on. | **Give the world more places for those textures to land** (the Human's idea): a few non-Study things that hum, tick, glow, tangle or mend. Creative content for `world/`, written by the Human and Gemini. |
| **F11** | **Nights feel crowded, run much longer, or lose their quiet moments** once happenings carry over (P6-8). | **Thin the live set:** drop the rolled second extra night first, then lower the nightly limit from six to four. |

---

## 5. Resolution of Claude's 2026-12-19 Review Notes

All five review points from Claude's code-and-pilot check are folded directly into §2–§4 above:
- **R1 (`R1a`–`R1e`, say what to reach for):** Removed quoted worn clichés (`bedrock`, `gears`, `organized complexity`, `reinforced readiness`, etc.) and Pilot 6's own examples from `venus-currents.md`, `diviner-job.md`, `chronicler-record-world.md`, `chronicler-story-job.md`, `chronicler-growth-resident.md`, and `world/worldbuilding/pilot6-sheet-drafts.md`, replacing them with positive sensory framing and strictly invented lakeside illustrations.
- **R2 (no `answers_deep_signal` boolean):** Dropped the extra schema field; code places the waiting signal directly beside `venus_message` when Venus is visible and informs World Pass 2 when the signal reached Venus tonight.
- **R3 (staged Opening mobility):** Stage B2 tests the `seen_departures` (`dest == origin`) fix alone first, adding plain random 1–2 known-place glimpses only if housemates still stay put, and mood weighting only if random picks feel off.
- **R4 (`open_mysteries` from the twilight moment):** Reframed `open_mysteries` and `revise` around someone walking home along the shore turning over one fresh wondering—removing prescribed syntax shapes and quoted inspection nouns.
- **Code note (`venus_currents.py` line 223):** Added the `c.get(k) or ""` guard to P6-1's engineering spec alongside the log-only `check()` flag for equipment/machine words.

---

## 6. Wording Additions (Brief 16)

Fills the wording gaps identified against the build branch (`private/gemini-brief-16-pilot6-wording-gaps.md`). Prompt files are untouched here so the build branch can paste these in cleanly.

### 6.1. World Pass 2: Notice that the waiting pulse reached Venus tonight

- **File:** `prompts/block-text.toml` (under `[world_passes]`)
- **Keys:** `signal_delivered`, `signal_delivered_anglerfish_away` (new; covers the same-night new-pulse case inside `signal_delivered`, so no third key is needed)
- **Final text:**
  ```toml
  signal_delivered = "The waiting pulse from The Deep reached Venus tonight:\n- **Pulse from The Deep:** {signal}\n- **Venus's light tonight:** {venus_message}\nBecause this waiting pulse has now met Venus's light across the water, clear it from `active_signal_for_diviner` (`null`)—unless the Anglerfish was present tonight and sent a fresh pulse of their own upward into the dark, in which case carry that new pulse forward in `active_signal_for_diviner` instead."
  signal_delivered_anglerfish_away = "The Anglerfish was away from The Deep tonight and did not catch Venus's answer for themselves: leave a brief, luminous image of how Venus's light leaned toward or answered their pulse in `pending_reply_for_away_anglerfish` so it waits for them in the dark water when they return."
  ```

### 6.2. `prompts/roles/diviner-job.md`: Align stale lines & complete `happenings` bullet

- **File:** `prompts/roles/diviner-job.md`
- **2a — Under `## How your work is used`:**
  - *Replaces:* `The world's standing record comes back to you as "Where the story stands" alongside recent happenings and their recorded outward outcomes, so a happening you begin can grow over several episodes or across exchanges within one episode.`
  - *Final text:*
    ```markdown
    Each fresh happening you begin lingers around the lakeside on its own for one or two more nights, and on some evenings the dice stir an older thread from what still sits in the world so it returns a step further along—letting quiet things ripen across nights and across exchanges in their own unhurried time.
    ```
- **2b — Under `episode_weave`:**
  - *Replaces:* `How does this episode sit in the world's slow conversation between the sky and the deep, its open mysteries, its soul?`
  - *Final text (keeps the seed's sense of mystery without pointing at a missing list):*
    ```markdown
    How does this episode sit in the world's slow conversation between the sky and the deep, its quiet unanswered wonders, and its soul?
    ```
- **2c — Under `## The Diviner's Job` (opening paragraph):**
  - *Replaces:* `(the day's patterns as Venus sensed them: forces and weathers, each with its texture, strength, movement and what it left unresolved)`
  - *Final text:*
    ```markdown
    (the day's patterns as Venus sensed them: weathers, drifts, reliefs, snags, and turns, each with its feel, pull, arc, and—when something stayed hanging in the air—what it left unresolved)
    ```
- **2d — Under `woven_into_the_currents`:**
  - *Replaces:* `what of the currents it takes up (their weight, their movement, what they left unresolved, the way two of them meet)`
  - *Final text:*
    ```markdown
    what of the currents it takes up (their feel, tempo, arc, the way two of them meet, and anything still hanging in the air when a current left something unresolved)
    ```
- **Complete final `happenings` bullet (restores the `episode_weave` connection and `"For each:"` lead-in, and integrates P6-8 carried happenings):**
  - *Replaces:* the `happenings` intro bullet in `prompts/roles/diviner-job.md` (superseding the earlier partial draft in P6-2 / P6-8)
  - *Final text:*
    ```markdown
    - `happenings`: set in motion tonight's happenings—**two fresh beginnings** (one centered at the rolled starting place, and one in another open spot wherever the evening's weave leads), **plus one returning thread** whenever **An older thread stirring again tonight** appears above (centered at that thread's own place, starting from what has quietly shifted there while nobody was looking). When **Still live around the lakeside tonight** lists lingering happenings above, leave those places to the threads already living there and let your two fresh beginnings stand apart from what is already lingering. They grow out of `episode_weave`: where the weave finds currents meeting, let at least one happening carry that meeting. A happening can carry one current, or two or more where they meet, rub against each other, or pull apart. Give the two fresh beginnings distinct places, distinct small creature-scale stirrings, and distinct moods, so a reader would never guess they came from the same evening. Allegory is one way to carry a current; others are inversion (the current turned inside out), displacement (felt somewhere unexpected, by something unexpected), an echo across a threshold, or an odd small absence. Let this episode's happenings take different approaches. For each:
    ```

### 6.3. Rolled starting place label

- **File:** `prompts/block-text.toml` (under `[diviner_starting_places]`)
- **Keys:** `one`, `many` (replaces existing keys so `one` matches the exact 2-fresh-happenings + carried-places rule, and `many` stays consistent)
- **Final text:**
  ```toml
  [diviner_starting_places]
  one = "This episode's dice rolled **{place}** as a starting place. Begin exactly one of your two fresh happenings at **{place}**—growing what starts out of what actually lives and sits there (its damp wood, stone, water, warmth, scents, small creatures, and quiet habits), and letting `how_it_can_be_sensed` reach only the places that would genuinely catch it. Begin your second fresh happening in a different corner of the map where nothing from an earlier night is already lingering, wherever the weave leads."
  many = "This episode's dice rolled these starting places: {places}. Begin one fresh happening in each—growing what starts out of what actually lives and sits there, and letting `how_it_can_be_sensed` reach only the places that would genuinely catch it. Any remaining fresh happening begins in a different corner of the map where nothing from an earlier night is already lingering, wherever the weave leads."
  ```

### 6.4. Returning thread grown from an open mystery

- **File:** `prompts/block-text.toml` (under `[diviner_returning_thread]`)
- **Key:** `item_mystery` (added alongside `item`, so a world entry uses `item` and an open mystery uses `item_mystery` without inviting Gemma to solve the question)
- **Final text:**
  ```toml
  item_mystery = "- **Open wondering:** {thread} *(Leave this question unanswered—stir one fresh odd lakeside detail, quirk, or quiet shift around it so the wondering moves a step further along and stays open.)*"
  ```

### 6.5. World Pass 1: Returning thread linked to its standing entry

- **File 1:** `prompts/block-text.toml` (under `[world_passes]`)
- **Keys:** `returning_thread_heading`, `returning_thread_intro`, `returning_thread_item` (new)
- **Final text:**
  ```toml
  returning_thread_heading = "### An older thread that stirred again tonight (already in your numbered list)"
  returning_thread_intro = "This happening woke something already resting in `## What the world holds now` under its numbered line. If tonight changed how it sits, looks, or behaves, update that numbered line with `world_entries.revise`—or leave it quietly as it is if nothing changed—so the same thing stays on one line:"
  returning_thread_item = "- **{name}** ({place}) -> numbered line #{index}"
  ```
- **File 2:** `prompts/roles/chronicler-record-world.md` (under *Revise shifted entries rather than duplicating them*)
- **Replaces:** the P6-8 carried-happenings sentence so one sentence covers both carried happenings and returning threads
- **Final text:**
  ```markdown
  When `### Still lingering from earlier nights` or `### An older thread that stirred again tonight` ties a happening to an existing numbered line, treat it as that same lakeside thing met again on a later dusk—update that numbered line if tonight changed how it sits or behaves, or leave it quietly as it is if it held steady, rather than starting a second line for it.
  ```

### 6.6. Resident-stage confirmations (`6a`–`6c`)

- **6a — `prompts/roles/chronicler-growth-resident.md` (closing `**Before you write:**` paragraph):**
  - *Replaces:* `**Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)**. Glance first at any lived (non-baseline) sheet lines tonight echoed (`attach_experience`), unsettled (`revise`), or outgrew (`remove`), leaving starting home facts alone unless home itself changed. Then scan `## Your private active developing notes` first—if tonight touches an existing wondering, bond, or budding habit, deepen it with `append_experience` before starting a new note, and use `promote` only when an eligible note's full trail genuinely holds together. Park built-in species startles and passing one-offs in `set_aside`; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.`
  - *Final text (notes before standing sheet lines, matching the reordered schema, with single `"first"`):*
    ```markdown
    **Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)** and calling other creatures `they`/`them`/`their`. Tuck familiar reflexes from {name}'s starting sheet and passing one-offs into `set_aside`, then scan `## Your private active developing notes`—deepen any living wondering, bond, or budding habit tonight touched with `append_experience` (extending a `relationship_updates` note only when {name} crossed paths with that companion tonight) before starting a fresh note, and use `promote` only when an eligible note's full trail genuinely holds together. Next, glance at any lived (non-baseline) sheet lines tonight echoed (`attach_experience`), unsettled (`revise`), or outgrew (`remove`), leaving starting home facts alone unless home itself changed; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.
    ```
- **6b — `prompts/roles/chronicler-growth-resident.md` empty example JSON:** Confirmed—no objection to reordering the empty JSON to `set_aside`, `developing_notes`, `world_knowledge`, `known_places`, `relationship_updates`, `emergent_traits`, `form_vocabulary`, then the lookups.
- **6c — `prompts/venus-currents.md` final line:** Confirmed—no objection to keeping `Write in English. Return only the JSON that matches the schema.` as the closing line after Layer 2.

## 7. Currents Register and Unlinked Carried Happenings (Brief 17, drafted by Claude)

**Status.** Gemini was out of reach, so the Human asked Claude to draft this wording, matching the voice Gemini has been building. **Flagged for Gemini to review** if the test readings say it still needs honing. Brief 17 (`machinery/private/gemini-brief-17-currents-register.md`) holds the reasoning and examples.

**The Human's diagnosis (2026-12-20).** The aim is emotional range, not less weight: weight is welcome in its many senses. The register is an artistic choice the system makes, not a truth about the Human's days. `the_life_around_the_work` restated the whole goal sheet every day "without necessarily considering how my activities actually fit into specific themes." Machine words matter only through their effect downstream: fewer Study-bound happenings.

### 7.1. Structure (code)

- `the_life_around_the_work` moves after `work` in the currents schema, so it is written once the day's own work is laid out. The handoff to the Diviner follows the same order: `day_summary`, `work`, `the_life_around_the_work`, `venus_currents`.
- Carried happenings with no numbered line get their own World Pass 1 section, instead of sitting under the heading that says each one is already in the list. (In replay `p6-a2`, Episode 2 held: Gemma put the unlinked snagged silt onto the violet border's line #1 and faded #1 in the same draft, twice.)

### 7.2. `prompts/venus-currents.md`

Opening, second paragraph:

   ```markdown
   Write as that friend would tell it: warmly, plainly and attentively, noticing what the day was like to live through—its absorbed stretches and its fiddly ones, its small pleasures and its snags alike. This is a friend's telling, not a report: say what happened and what it meant in the plain, homely words you would use across a kitchen table.
   ```

`background` bullet:

   ```markdown
   - `background`: from the planning system {handle} keeps: their goals (what they are reaching for, the circumstances and barriers, what would count as resolved), their projects (each with its parent project, the goals it serves and notes on what it is), their strategies, and the current focus period. Keep it at hand as you read the items: it tells you what a piece of work belongs to, and which of {handle}'s longer reaches a day's doings happen to brush against.
   ```

Layer 1 bullets:

   ```markdown
   - `why_it_matters`: a paragraph on what this piece of work is for and what it meant to {handle} on this particular day, and where the day leaves it. Look up its project and goal in `background` to see where it belongs, and bring in a wider circumstance only where this day's items actually touch it: a small errand can simply be a small errand, and a bit of play can simply be play. If nothing in `background` touches this work, say so plainly and do not invent a larger purpose for it.
   - `what_it_felt_like`: a few sentences on the texture of doing it, based on what the items show: absorbed or scattered, playful or dogged, quick back-and-forth or long patient waiting, the small pleasure of something finally looking right or the itch of something that will not.
   ```

The former *First: the life around the work* section is replaced by this section, placed after Layer 1:

   ```markdown
   ## Then: the life this day touched (`the_life_around_the_work`)

   Once the day's work is laid out, step back and tell where this particular day sat inside {handle}'s wider life. Start from the pieces of work you have just described and follow each one outward only as far as it really reaches: which of the goals in `background` it brushed against, what it moved along or set down, and what is waiting on it. A day of tinkering may touch little beyond the pleasure of tinkering; a day spent on an application may reach a great deal further. Let the length follow the day—a few sentences when it stayed close to home, more where it truly reached into the larger questions—and leave the goals it never touched resting where they are.
   ```

Layer 2, desk-work paragraph and a new paragraph after it:

   ```markdown
   When the day was spent in quiet desk work, translate the *doing* of it—reaching, sorting, waiting, picking burrs out of a sleeve, being interrupted, or setting something down cleanly—into living, sensory movement. Where a hum, a click, a tangle or a mend comes through, let it belong to something living or homely that a creature at the lakeside could put a paw on, rather than to the work's own equipment.

   How the day feels from Venus is Venus's own reading, felt from across the water: the items tell what happened, not what weather it has to be. The same afternoon of sorting might come across as burr-picking, as a game of patience, or as a slow, contented pleasure, depending on how it moved; let each day find its own temper, so that a week of currents reads like a week of different weathers rather than one long season. Heaviness can belong among them—heavy as wet wool, as a sleeping cat, as a held breath—alongside the light, the silly, and the tender.
   ```

### 7.3. `prompts/roles/diviner-job.md`

   ```markdown
   You will receive a reading of one day on Venus, the PC, as JSON. It has three parts: `day_summary` and `work` (a plain account of the day), `the_life_around_the_work` (where the day touched {handle}'s wider life), and `venus_currents` (the day's patterns as Venus sensed them: weathers, drifts, reliefs, snags, and turns, each with its feel, pull, arc, and—when something stayed hanging in the air—what it left unresolved).
   ```

and "why they weigh what they do" becomes "why they feel the way they do".

### 7.4. `prompts/block-text.toml` under `[world_passes]`

   ```toml
   carried_happenings_unlinked = "- **{name}** ({place}, lingering from Episode {from_episode})"
   carried_unlinked_heading = "### Still lingering, but not yet in your numbered list"
   carried_unlinked_intro = "These happenings were already stirring around the lakeside on an earlier dusk but never found a line of their own in `## What the world holds now`. If one still sits in the world tonight, give it a fresh line with `world_entries.append`; if it has thinned away to nothing, let it pass unrecorded. Each keeps to itself rather than borrowing another happening's numbered line:"
   ```

### 7.5 Place glimpse heading (drafted by Claude, flagged for Gemini review)

Stage B2 after the departure fix: the housemates still chose the Study in 14 of 15 Openings, so the plain place glimpse (P6-5 step 2) is built. The heading drafted above said "outside this room", which reads wrongly for a resident who wakes on the Porch or at the Dock. It now reads:

```toml
places_glimpse_heading = "**A couple of familiar spots calling faintly from elsewhere tonight (stay where you are, wander to one of these, or go anywhere else you know):**"
```

Each glimpse is one clause, picked by code, from that place's seed §5 description (the overview sentence left out), from a generator of its own so the night's dice stay as they were.

### 7.6 Currents: copied pictures taken out (drafted by Claude, flagged for Gemini review)

In the A1b replay Gemma reused the prompt's own pictures almost word for word ("picking burrs out of a sleeve", "waiting on a stuck latch", "felt like wet wool"), and the latch then spread into the Diviner's happenings. The wider-life paragraph also quoted the goals' titles from `background` ("'Builder practice'", "material survival"). Changes in `prompts/venus-currents.md`:

- The desk-work list drops "picking burrs out of a sleeve" for "fiddling".
- "burr-picking, as a game of patience" becomes "a chore, as a game".
- "heavy as wet wool, as a sleeping cat, as a held breath" becomes "in whichever of its senses this day carried it—a weight that drags, one that settles warmly, one that waits".
- The `name` bullet's three quoted examples are replaced by: "a small, particular picture of this day's own, the kind a friend only reaches for after hearing how it actually went."
- The wider-life section ends: "Tell it in your own plain words, as a friend would, rather than by the titles the goals carry in `background`."

## 8. Loose Threads (kept here so none is lost)

Each line says what it waits on. Strike an item through, with a word on how it ended, rather than deleting it.

**Waiting on the 2026-12-20 runs**
- ~~Diviner structure for metaphor and feeling range: four trials (world corners, first-pictures sink, F1 temper roll, min-p sampling), read against the clean `full` baseline. Decide what to adopt, then build it properly with tests. (Read: none adopted on its own. See the reading sheet's overview and the felt-only trial below.)~~ Superseded by Pilot 7's metaphor-in-steps and rolled temper, motion, theme, and starting-place cues (built on `main`).
- ~~Place glimpse (Stage B2 rerun)~~ Done: the housemates chose the Study 4 of 15 times (14 before), 8 went to a glimpsed place, each with its own reason. The Human is happy with it; mood weighting not needed.
- ~~Part-level containment for Chronicler replies (Codex): review the parts and dependency table before merging. Codex's elevated Windows sandbox times out on start ("timed out after 15000ms connecting runner pipe-in"), most likely because this session runs over SSH, where the sandbox's separate accounts cannot reach a desktop session. The unelevated sandbox refuses to run because it cannot enforce the deny-read rules, rightly. Retest Codex from a session on venus's desktop. Meanwhile the Human agreed to build this one with a Claude subagent.~~ Built (Claude subagent), committed on pilot6-build; run the real-world suite after main fast-forwards.
- ~~Currents without copied pictures (§7.6): needs one currents replay (~18 min) to read.~~ Read (p6-a1c): names turned more mechanical in one run; the Human does not mind either side.
- ~~Second round of trials (agreed with the Human): a rolled telling for each current (variety where the metaphor is chosen), then the Diviner on those currents; and rolled approaches (allegory, inversion, displacement, echo, absence) for the two fresh happenings.~~ Done 2026-12-21; read in `private/readings/variety-trials-reading.md` (point 7). Tellings reach the currents about half the time, but any building picture left in tonight's currents gets acted out; new motion reached the lake only where none survived (night 3).
- ~~**Next, proposed and awaiting the Human:** a felt-only trial. The Diviner gets each current's feeling (tempo, warmth, weight, ease, arc, what was left hanging) without its descriptions or names; the pictures come from the world (a rolled seed corner or sensory doorway, and a concrete F1 temper for one happening). About 35 minutes of GPU time.~~ Tried and dropped (`pilot7-build-plan.md` §1c).
- ~~Gemini brief 18 (`private/gemini-brief-18-variety-lists.md`): expand the three lists (tellings, approaches, tempers) in dedicated passes.~~ Completed in §9, then expanded and superseded in Pilot 7 (`prompts/diviner-tempers.toml`, `prompts/diviner-motions.toml`, `prompts/metaphor-domains.toml`).

**Noticed, not yet fixed**
- ~~World Pass 1 sometimes appends a new entry for something already in the list instead of revising it (B replay, Night 4: a second Study entry beside the monitor entry it was revising; the Dock mass faded and re-appended).~~ Dedup thresholds and `revive` for faded entries built in Pilot 7 A1/B4.
- ~~First-night parting gestures describe leaving while everyone arrives at the same place. Affects only a world's very first night (no starting place yet); low priority.~~ Fixed (`opening_for_continuation` in `tools/venus_navigation.py`).

**Watch in Pilot 7**
- No developing note was promoted in five nights of Stage C.
- ~~The world growth schema still offers `open_mysteries.attach_experience`, which nothing reads or applies~~ Removed from the schema and the parts table. Pilot 6 used it once (night 3, pinning the Octopus and Inkblob's dance onto mystery 1), and that entry was silently lost. A mystery can still carry a night's moment through `revise`. Next chronicle replay exercises it.
- Dropped growth replies (F4), if part-level containment is not enough. Watch the next runs' `contained_failures` for "partly contained" rows.
- Inkblob's colour line in `form_vocabulary` (F7).

**Wording flagged for Gemini review**
- ~~§7 (currents register, unlinked carried happenings), §7.5 (glimpse heading), §7.6 (copied pictures), the seed's new phenomena sentences~~: reviewed by Gemini (two polishes to `prompts/venus-currents.md`, one to the Dock in `seed.md`; see §9.6). Still open for any trial wording adopted later.

**Before Pilot 7**
- ~~Update `docs/gemma-tuning-guide.md` with what the variety trials taught (sinks rehearse rather than divert; min-p at 1.1 and a different starting place leave the shape unchanged; rolled tempers land only when concrete; whatever tellings, approaches and the feeling rewrite show), and record how the system is tuned now.~~ Covered in the Brief 44 doc update.
- ~~Update README, this plan's status, and the handoff note.~~ Covered in the Brief 44 doc update.

**Process notes**
- Long GPU runs start as a detached process logging to `private/logs/`, so a dropped SSH connection does not end them.
- `venus-claude` polish (default to resuming the same conversation unless its Claude is still running; name a copy loudly) passed to a Claude on the Mac.

**Open, for the Human**
- ~~Which phenomena candidates go into the seed~~ All agreed and stranger items folded into `seed.md` §5 and the sky section (drafted by Claude, reviewed by Gemini).
- Emerging themes as a further promotion step (the Human's idea): a theme that holds across many nights could become something new in the world (a place, a newcomer, a role, a rare happening). World Pass 2 already has `world_proposals` (new_place, newcomer_sheet, rare_happening, happening_turn), but nothing links a proposal to a mature theme. The Human declined a nudge note in the pilot review page; it is held as a parked task in Controlled Drift (Keyboard pet project).
- ~~Gemini's proposed fourth list, sensory doorways (§9.4): try it as a rolled trial once the tellings and approaches trials are read.~~ Tried and dropped as a main cue (`pilot7-build-plan.md` §1c).
- ~~Whether to keep an embedding novelty log (how close each new happening is to recent ones; log and read only).~~ Built as log-only (`[diviner] novelty_recent_episodes` in `config.toml`).
- Geometry and steering research (KV-cache detection, control vectors): captured in Controlled Drift as a parked task, not yet linked to a project (no keyboard-pet project there yet); the Human's Liberation Labs notes from the Mac.
- Pushing `machinery/`: agreed, but the repo has no remote yet, and tracked files hold the Human's first name (tests), a server name (config, a tool docstring) and her email in every commit. Decide the GitHub repo name and visibility, and whether to scrub first.
- Old worktrees from earlier sessions under `private/`.

---

## 9. Rolled Variety Lists (Brief 18) & Gemini Review Sign-Off

Completed against `machinery/private/gemini-brief-18-variety-lists.md` (2026-12-20). Ready for Claude to paste verbatim into the rolled variety trials.

### 9.1. Tellings for the currents (`prompts/venus-currents.md`) — 34 entries

- as weather passing over open water: how the air builds, shifts, clears, or leaves the surface behind
- as a draft wandering indoors: slipping under edges, stirring loose things, cooling one spot, vanishing
- as water finding its way: trickling, pooling, spilling over a lip, or seeping out of sight
- as a tide turning in the dark: drawing back to uncover what lay beneath, pausing slack, creeping in again
- as dew gathering on a cool surface: fine beads collecting slowly until one slips and clears a track
- as a small animal's evening: foraging, freezing to listen, basking, bristling, or curling back into cover
- as birds crossing a dusk sky: wheeling, scattering, banking together, or dropping one by one into the trees
- as a creature shedding an old skin: feeling tight and prickly, wriggling loose, resting soft in the new
- as a beetle's stubborn detour: climbing right over what could be gone around, pausing to wave its feelers, wandering off satisfied anyway
- as a garden through a turning season: sowing, waiting on damp soil, thinning out, or a sudden stray bloom
- as moss taking hold on rough stone: spreading unhurriedly, softening sharp corners, drinking in damp
- as seeds riding a mild breeze: scattering without a plan, catching in odd corners, some settling and some drifting on
- as a bough bending under rain: bearing quiet weight, bowing low, springing lightly back once the load slips off
- as something steeped or simmered at a hearth: warming slowly, catching at the rim, tasting as it goes, cooling into its flavour
- as dough left to rise in a quiet corner: resting untouched, swelling in its own time, knocked back and shaped again
- as a midnight snack cobbled together from leftovers: improvising happily, finding an unexpected pairing, leaving a few crumbs behind
- as fruit ripening on a cool sill: sweetening slowly, softening in one spot, drawing quiet attention
- as a household chore and the room after it: the small fuss of doing, a pause halfway through, the settled ease once it is put down
- as cloth being mended by hand: finding where it wore thin, drawing loose edges together, leaving the stitch softly visible
- as untangling a knotted skein: loosening one loop gently, making it worse for a minute, then pulling clean through
- as rummaging through an old coat or satchel: turning up forgotten odds and ends, keeping what still fits, letting the rest go
- as a game played with whoever happened to be near: inventing the rules mid-way, taking turns, getting delightfully sidetracked
- as a small, dignified mishap: tripping over nothing, pretending it was meant to happen, and quietly straightening up
- as hide-and-seek with no one keeping score: ducking out of view, waiting in amused stillness, popping up somewhere unexpected
- as a walk with turns, stiles, and puddles: detouring around mud, pausing to lean on a wall, coming home by another lane
- as a song finding its footing: its tempo, a clumsy stumble, a stretch that hums along, and where the last note hangs
- as a quiet conversation across a table: who leaned in, who went off on a tangent, who went companionably silent
- as an echo answering across water: what comes back fainter, what comes back altered, what never answers at all
- as drifting toward sleep and blinking back awake: sinking soft, catching on a stray thought, finally letting go
- as eyes adjusting to a dim room: seeing nothing at first, then shapes, then small glints you had not expected
- as carrying something awkward in both arms: shifting the grip, propping it up, setting it down with a puff of relief
- as a daydream drifting off-course: wandering away from the errand, catching a strange bright detail, returning pleasantly unhurried
- as a letter written, folded, and left to wait: choosing plain words, crossing one out, leaving it for someone else to pick up
- as twilight changing the colour of familiar things: ordinary shapes turning velvety, odd glints waking up, shadows stretching long and friendly

### 9.2. Approaches for the Diviner's fresh happenings (`prompts/roles/diviner-job.md`) — 32 entries

- allegory: the current told straight as a small, concrete happening in the place's own things
- inversion: the current turned inside out—hurry becoming hush, strain becoming ease, holding fast becoming letting go
- displacement: the current felt somewhere unexpected, by whatever ordinarily lives or sits there
- echo across a threshold: the current answered softly from the far side of a surface, water-line, wall, or edge
- an odd small absence: something familiar quietly missing from where it usually sits, leaving its shaped hush behind
- the aftermath: not the current itself, only the damp trace, lingering warmth, or scatter left once it has already passed
- a quiet rehearsal: the current tried out gently at half-strength, starting and pausing as if testing the air or water
- in miniature: a wide current shrunk down to the scale of a single droplet, pebble, leaf, or paw-width
- grown oversize: a tiny passing itch or whim from the day expanded until it fills a whole corner, clearing, or basin
- a misdelivery: the current arriving addressed to the wrong corner of the lakeside, slightly puzzled to find itself there
- a leftover: the stray scraps or shavings of the current—the minor byproduct nobody meant to keep—resting on its own
- a late arrival: the current turning up drowsy and behind schedule, out of step with the rest of the evening
- a polite interruption: the current breaking off mid-beat when something ordinary and local cuts quietly across it
- a small offering: the current presenting itself as a modest, unasked-for comfort or curiosity left within easy reach
- an earnest mimicry: something ordinary at this place trying—slightly clumsily—to imitate the current's shape or tempo
- a quiet refusal: one small local thing stubbornly declining to go along with the current's push
- two currents colliding: two of today's currents brushing against each other in one spot and making an unexpected third texture
- a borrowed season: the current slipping into the warmth, chill, scent, or feel of a different time of year altogether
- a decoy: the current announcing itself lightly in one sense while its real, softer pull hides in another
- a gentle parody: the current played back in a faintly crooked, absurd, or dryly comic key
- a stray side-effect: leaving the main sweep of the current alone and following only one odd minor detail it brushed past
- a pause held too long: the breath right before or right after the current turns, stretched wide enough to step inside
- a small trade: the place giving up one familiar minor habit for the night in exchange for the current's texture
- the underside: turning the current over to show the quiet, unlooked-at half that sat beneath the visible day
- a scattering: a tightly held current loosening its grip and drifting apart into separate, harmless little pieces
- a mishearing: the place catching only half of the current—as if muffled through water or wall—and making its own charmingly crooked sense of it
- a sense-swap: a bustling or visual current arriving purely as warmth, scent, weight, or hush—or a quiet one turning unexpectedly vivid
- a truce: two rubbing or competing edges of the current laying their friction down to rest side by side
- a mirror-skew: the current reflected back slightly reversed, doubled, or bent as if seen through uneven dark water
- a soft hand-off: the current passing lazily from one ordinary thing in the place to the next, changing a little each time
- an unlikely pairing: two ordinary things in the place that rarely have business together temporarily caught up with one another
- an unfinished errand: something set halfway along by the current and simply left where it stopped, waiting to see if anyone notices

### 9.3. Tempers for one happening a night (fallback F1) — 32 entries

- an ordinary homely quirk: something that belongs to the place slipping slightly out of its usual habit
- a passing wild creature or growing thing: something small, alive, and busy about its own unhurried business
- a small comic snag: a harmless, faintly ridiculous tangle or hitch with no real stakes
- a pocket of warmth or comfort: an unexpected patch of ease, softness, or lingering warmth to sink into
- a found curio: a small, unfamiliar thing turned up where it was not before, ready to be nudged, sniffed, or kept
- a quiet strangeness: something subtly off-kilter and dusk-lit that asks no alarm and offers no explanation
- a brief, unasked-for beauty: a small passing loveliness of colour, sheen, or stillness that expects nothing back
- a mild nuisance: something slightly stubborn, in the way, or fidgety—annoying enough to notice, harmless enough to laugh at
- a drowsy lull: a heavy-lidded hush where everything slows down and invites resting rather than investigating
- a playful invitation: something bobbing, skittering, or answering back as if daring a passing creature to poke at it
- a harmless bluff: something that looks grand or portentous for half a breath before turning out to be tiny and completely ordinary
- a dry, understated absurdity: one small detail behaving with complete solemnity while making no practical sense
- a tactile curiosity: an unusual texture—velvety, slick, springy, crumbly, or cool—begging to be touched or tested
- a stray, accidental tune: a soft unintentional melody or gentle clatter made by ordinary local things tapping, dripping, or knocking together
- a tender small shelter: a tucked-in nook or soft cover that feels briefly private, safe, and made for curling up
- a wistful leftover: a weathered, half-forgotten trace of an earlier season or passerby, gentle and slightly bittersweet
- a brisk refreshment: a clean wash of coolness, crisp scent, or fresh movement that wakes the senses without startling them
- a gothy dusk flourish: something darkly lush, velvety, or faintly uncanny—beautiful in a shadowy, nocturnal way without malice
- a quietly alien marvel: a brief detail that feels as though it wandered in from a different sky or deep entirely, calm and untroubled
- a small everyday mix-up: a tiny, low-stakes oddity—something nudged out of place, half-done, or swapped with no grand meaning behind it
- an easy-company draw: something gentle and roomy enough that creatures meeting beside it naturally fall into quiet parallel noticing
- a stubborn little knot: something wedged, oddly balanced, or tucked just out of easy reach that rewards patience or sideways cleverness
- a sudden lightness: a fizzy, buoyant shift—lift, scatter, bubbles, or bright glint—that makes the place feel briefly weightless
- a slow, patient unfolding: something unhurriedly shifting right in front of anyone willing to stay still long enough to watch
- a soft, lived-in mess: harmless scatter—shed bits, drifted scraps, stirred silt, or tumbled odds and ends—making the place feel warmly untidy
- a clean, solitary breather: a wide, uncluttered space where nothing asks for attention and being alone feels easy
- a deep, solemn hush: a weighty, unhurried quiet—old and cool as deep water or weathered stone—without any edge of threat
- a quiet weariness: something drooping, spent, or settling down after its own long stretch, asking only gentle company or none
- a small windfall: something pleasant, useful, or faintly sweet drifting right into reach by sheer luck
- a bashful retreat: something small and half-seen ducking politely out of sight the moment attention turns its way, leaving a funny little trace
- a quiet tenderness: something small looking briefly fragile, sheltering, or gently leaned against another thing, inviting soft handling
- a small generous abundance: slightly too much of one ordinary local good thing—softness, drift, scent, or shelter—spilling gently over

### 9.4. Proposed fourth list: Sensory doorways for a happening (`prompts/roles/diviner-job.md`) — 30 entries

**Where it sits:** Rolled by code for one fresh happening per night (or one distinct doorway for each fresh happening) and handed to the Diviner as what a creature's body meets first in `what_begins` and `how_it_can_be_sensed`. Breaks Gemma's glowing-light / low-hum default without adding schema fields or extra calls, and keeps sight as one sense among many from The Deep to The Toolshed.

- a patch of unexpected warmth: felt first against skin, fur, paw, or limb before anything is seen
- a clean pocket of coolness: a crisp drop in temperature that sharpens the air or water around you
- a warm-and-cool boundary: two distinct temperatures sitting right beside one another with a clear edge between them
- a faint earthy or mineral tang: a quiet taste or scent rising from damp stone, silt, bark, or soil
- a sweet or green trace on the drift: a mild, pleasant smell of plant, sap, fruit, or moss carried from nearby
- a clean tang of shifting weather or fresh water: the crisp scent or taste of rain, thaw, or a fresh seep arriving before anything shows
- a sudden hush: ordinary background noises dropping away for a beat until the quiet itself feels noticeable
- a soft muffling: nearby sounds and edges turning velvety and cushioned, as if wrapped in moss or mist
- a tiny, uneven tap or click: a small dry or hollow sound that pauses whenever you lean closer
- a light rustle or graze: the soft sound and brush of small things shifting past one another
- a resonant hollowness: an ordinary surface answering a small nudge with a deeper, fuller tone than expected
- a faint tremor underfoot or under-body: a tiny vibration felt through boards, rock, branch, or silt rather than heard
- a gentle tug or push: a mild drift of air or water leaning sideways against your balance
- a brief buoyancy or lightness: a pleasant easing of weight—fur lifting, water holding higher, footing turning springy
- an unexpected texture on first touch: something velvety, slick, crumbly, or springy right where a paw, nose, or tentacle lands
- a soft, harmless cling: something lightly catching at fur, whisker, or filament without ever trapping it
- fine dampness beading on the surface: tiny cool drops gathering out of nowhere on skin, coat, wood, or stone
- a faint static prickle: a curious, non-alarming tickle along whiskers, gills, fur, or edges
- a slow, lazy sway: small loose things around you leaning gently together in an unhurried lean
- a sudden stillness in what usually moves: ripples, fronds, drafts, or drifting kelp pausing flat all at once
- a fine scatter drifting downward: tiny harmless specks—drops, petals, needles, or silt-flakes—settling from above
- a slow, buoyant rising: stray bubbles, fluff, motes, or tiny bits floating upward against expectation
- a small, unhurried trail: a faint track of dampness, scent, warmth, or disturbed silt leading a few paces onward
- a sudden pocket of clarity: dim air or cloudy water turning unusually clear and sharp for a span
- a tiny peripheral stir: something small moving only at the edge of notice, going still the moment you look straight at it
- a dull, skewed reflection: a pale mirror-glint on water, glass, or wet surface showing something slightly askew
- a deepening shadow: a patch of darkness that looks softer, thicker, or oddly shaped beside its neighbours
- a muted wash of stray colour: a faint tint—rose, moss, amber, indigo, or teal—resting gently where it does not usually sit
- a single pinpoint glint: one tiny bead of caught twilight or deep-glow winking once and waiting
- a gentle sense of roominess: the air or water feeling subtly wider, looser, and less crowded around you

### 9.5. Pruning notes (dropped candidates)

- **Gravity-well triggers:** Dropped *balancing small stones* and *roots working around a buried stone* (List 1), *a gathering* and *a shared secret* (List 2), and *a soft, odd radiance* (List 3), plus *"rhythm"* and *"humming"* from List 3's sound entry—to avoid pulling Gemma back into neat alignments, heavy-stone strain, synchronized correspondence, or light/hum defaults.
- **Place-locked items:** Dropped *a smoky or resinous drift* (fails in The Deep) and generalized *condensation on cool glass* → *dew gathering on a cool surface* so it doesn't pull toward The Study window.
- **Overlapping near-duplicates:** Consolidated *sorting a jar*, *rearranging a shelf*, and *fussing over a nest* into *a household chore* and *rummaging through an old coat or satchel*; dropped *a counterweight* (overlapped *inversion*), *a stray souvenir* (overlapped List 3's *found curio*), *a clumsy bit of slapstick* (overlapped *a small comic snag*), and *a mischievous echo* (overlapped *a playful invitation*, replaced with *a small windfall*).

### 9.6. Gemini sign-off on §7, §7.5, §7.6 & `seed.md` phenomena

- **Applied polishes:**
  - `prompts/venus-currents.md` (Layer 2): removed the stray lakeside-creature reference (`"that a creature at the lakeside could put a paw on"` → `"something living, weathered, or homely—wood, water, cloth, small wild things, or weather"`) and tightened the repeated `"friend"` in the `name` bullet.
  - `world/worldbuilding/seed.md` (§5, The Dock): smoothed `"plays, held to an ear, the weather from somewhere else"` → `"plays weather from somewhere else when held close"`.
- **Approved as written:** §7.3 (`prompts/roles/diviner-job.md`), §7.4 (`prompts/block-text.toml` `carried_unlinked_*`), §7.5 (`places_glimpse_heading`), and the rest of the new `seed.md` §4–§5 phenomena.
