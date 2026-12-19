# Post-Pilot Tuning Plan (Following 5-Episode Stage 6 Pilot)

**Status:** Drafted from the 5-episode `multinatural` Stage 6 pilot (`pilot5`, `gemma4:26b`, CPU-pinned `nomic-embed-text` RAG, commits `ef0f907` → `2612a53`). Ready for the Human to confirm execution order (staged one-at-a-time vs. bundled, with the World Chronicler replay experiment running in parallel).

**Related docs:** [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) · [diviner-continuity-and-multinaturalism-plan.md](diviner-continuity-and-multinaturalism-plan.md) · [resident-growth-design.md](resident-growth-design.md) · [mechanics-plan.md](mechanics-plan.md)

---

## 1. What the 5-Episode Pilot Confirmed

- **Machinery & continuity:** All 5 sequential episodes completed with zero chronicler holds (after the `1a7cdb3` reliability fixes), zero first-contact fallbacks, and clean Episode 1 scroll-out at Episode 5 (Episode 5's Diviner received Episodes 2–4 digests while Episode 1's standing world entry and RAG memories still reached play).
- **Prompt-example copy-through:** Dropped to **0 hits** across all 5 episodes after `ef0f907`.
- **World entry volume:** `world_entries` stayed under the 15-entry soft guide (`1 → 6 → 9 → 10 → 12` active, `7` revisions, `3` fades/merges).
- **Character voices & quiet-note RAG:** All 6 resident voices were clearly distinct on the page, and recall-linked quiet-note previews rendered cleanly when quiet notes existed.
- **Continuity checks (`log_only`):** Across 4 Diviner checks and 5 Narrator checks, only 1 candidate fired total (a false positive against a legitimate multinatural beat in Episode 4). **Decision:** keep `diviner_conflict_policy` and `narrator_conflict_policy` on `"log_only"`.

> **Claude review note on §1:**
> - *Voices:* the residents perceive different things, but they describe them in a shared vocabulary. Across resident replies, "rhythm" appears about once every 150 words and "heavy" about once every 120. The Octopus has narrowed to one register (mathematical / structural / lattice / "the geometry of the morning"), and residents repeat their own phrases from one episode to the next (see P3, D4).
> - *Checks:* one candidate in nine checks does not mean continuity held. The pilot's real continuity problems are things neither check looks for: held rolls narrated as reactions (a code job, C1), the stale `we-004`, and contradictory active entries `we-001`/`we-007` (Track D).

---

## 2. Agreed Tuning Tracks

### Track 0 — Code & Wiring Fixes *(handled separately by the Human / Codex)*
1. **Stop leaking Diviner happening titles to residents:** Remove `{happening}` from `_append_continuing_views` (`tools/venus_context.py` + `prompts/block-text.toml`) so residents never receive internal Diviner titles (e.g., `"The Sorting of the Silver Silt"` leaked into a journal and developing note).
   - *Status (Claude review):* the continuing-views line is fixed in `907d5e4`. A second path remains: the exchange line `focus = "**What you are both (or all) looking at together:** {focus}."` (`prompts/block-text.toml:160`) still sends the title (e.g. "…looking at together: The Static in the Mist"). See C2.
2. **Duplicate-entry guard on sheet `revise`:** Reject or retry a `revise` whose replacement text duplicates an untouched entry in the same list (catches off-by-one overwrites like Inkblob's `replace: [4]` overwriting `shyness or vulnerability`).
3. **Normalize supporting-cast opening locations:** Display canonical `resolved_place` in transcript roll summaries and paths when a supporting resident writes prose in `where_i_go`.

---

### Track A — Prompt & Narrative Tuning *(Prompt-Only, Applied — Pending Live Spot-Checks)*

Each item below is a focused prompt change with a clear verification signal. Per the Human's direction, we can test these one at a time or bundle Track A together after approving the exact wording.

#### A1. Storyteller Pronoun Convention (`prompts/roles/chronicler-story-job.md`)
- **Finding:** Episodes drifted between `it/its` (Ep 1, 3, 4, 5) and `they/their` (Ep 2), caused partly by line 11 of `chronicler-story-job.md` using `it/its` while line 10 uses `they/their`.
- **Change:** Standardize line 11 to `they/their` and add an explicit rule: **use singular `they/them/their` consistently for all creatures across the episode.**
- **Verify:** Replay Storyteller on 1–2 saved `pilot5` episodes; confirm consistent `they/them/their` throughout.

#### A2. Diviner Emotional Framing (`prompts/roles/diviner-job.md`)
- **Finding:** Across `pilot5`, troubleshooting days turned into uniformly sharp, anxious crises even when residents rolled calm, playful, curious, or contemplative starting moods—pulling residents (especially the Inkblob) away from curiosity and mimicry.
- **Artistic decision:** **Sever the PC user's emotional tone from prescribing the episodes' emotional weather.** As a general rule of thumb, the Diviner sets concrete sensory conditions and strangeness in motion, and **emotion belongs to the residents**.
- **Explicitly deferred:** Do **not** restrict tech/diagnostic/structural vocabulary yet (the Human will review the raw `pilot5` texts first; given the PC-anchored cosmology, some of that vocabulary may be welcome).
- **Change:** Add a concise rule in `diviner-job.md` (under *So the residents' choices are theirs* / *What you write*) instructing the Diviner to describe happenings in sensory, physical, neutral-strange terms without prescribing dread, anxiety, urgency, or crisis—letting residents meet the same phenomenon with curiosity, play, stillness, or wariness according to their own moods and natures. *(Secondary check: review whether `venus_message` needs a slightly firmer nudge to answer an unanswered Anglerfish `deep_signal` within 1–2 episodes.)*
- **Verify:** Re-run Diviner on 2–3 saved `pilot5` `day-on-venus.json` readings (including a heavy troubleshooting day) and compare emotional framing before vs. after.
- **Claude review note:** A2 changes the *emotional weather*, not the *kind* of happening. Every real divination so far, 14 of them from 29 Nov to 15 Dec, has only strange or uncanny happenings, never small, ordinary, warm or funny ones. Variety is handled separately in D1.

#### A3. Holding Check Frequency (`prompts/roles/narrator-judge.md`)
- **Finding:** Across 5 episodes, the Narrator Judge called **46 Holding (nerve) rolls** (~9.2/episode), of which **20 failed (`43.5%`)** into involuntary startle reactions—repeatedly snapping calm/playful/curious residents back into panic.
- **Decision:** **Leave `rules/dice.toml` `[holding] target = 10` untouched for now**; tune *when* the Judge calls for a Holding check.
- **Change:** Tighten `holding_checks` in `narrator-judge.md` (line 13): currently `"something sudden, eerie, or startling"` triggers on almost any eerie lakeside happening. Revise to reserve `holding_checks` for genuinely sharp, sudden, overwhelming, or acutely startling moments—explicitly stating that ordinary curiosity, slow strangeness, ambient hums, or mild eeriness do **not** call for a Holding check, and `[]` is normal for most rounds.
- **Verify:** Replay `narrator.judge` on saved `pilot5` rounds; target a sharp drop in routine holding checks while preserving genuine startle moments.
- **Code fallback (Claude review), if the prompt change doesn't move the numbers:** code limits who can be given a holding check. For example, it allows one only for a resident who caught the happening in full this round, or only when the happening's rolled turn this round is a sharp one (to be decided with D2). The Judge still names the check; code drops the ineligible ones and logs them.

#### A4. Narrator First-Contact Translation (`prompts/roles/narrator-first-contact.md`)
- **Finding:** Mostly clean (0 fallbacks, strong sensory differentiation), with occasional emotional adjectives (`"frantic"`) or pre-triggering of a resident's alarm tell inside the notice (`"quiver and bead into tiny, frantic spheres"`). Physical interaction between a phenomenon and the body's surface is good; emotional interpretation belongs to the resident.
- **Change (lighter wording agreed by the Human):** Extend line 8 (`Add no meaning, feeling, interpretation, or chosen action`) without a rigid ban-list: stay with how the phenomenon physically meets or touches the body, leaving the creature's emotional state and reaction for the resident to shape.
- **Verify:** Replay `narrator.first_contact` on Ep 5 R1 (Inkblob) and Ep 2 R1 (Cat).

#### A5. Narrator Continuing Views (`prompts/shared/narrator-resolve-views-multinatural.md`)
- **Finding:** Two issues in `resident_happening_views`:
  1. `what_remains_open` frequently copied the Diviner's hidden `what_it_leaves_open` verbatim into residents' next-round prompts—handing residents concepts/places they never perceived (e.g., asking the Inkblob indoors about porch mist, or about light `"documenting a failure"` when it only heard a hum).
  2. On several episodes (notably Ep 1 R1→R3), the Narrator returned views every round but copied Round 1's wording verbatim instead of updating them as actions unfolded.
- **Change:** Specify that:
  - `what_remains_open` must be written strictly from **what this resident themselves sensed and wondered** (never copy or paraphrase the Diviner's `what_it_leaves_open`, and never mention anything outside their senses; use `null` if no question arose for them).
  - When a resident's action or a round's shift changes or settles their encounter, update `experience` (or close with `"status": "end"`) rather than repeating an earlier round's text unchanged.
- **Verify:** Replay `narrator.resolve` on Ep 2 R1 and Ep 1 R1–R3; confirm zero Diviner-question leakage and responsive round-to-round evolution.

---

### Track B — World Chronicler A/B/C Replay Results & Chosen Design *(Experiment Complete — V2 Selected)*

- **Original finding:** Even though Pass 2 (`chronicler.growth.world`) received Pass 1's staged `world_entries` as read-only context, it restated 9 of 10 `world_entries` as `open_mysteries`—likely because `open_mysteries` was its only active box on Ep 1–2 while `emerging_themes` was banned. Meanwhile, `emerging_themes` stayed `0` across Episodes 3, 4, and 5.
- **A/B/C replay results on saved `pilot5` Episodes 1–5** (`gemma4:26b`, `num_ctx=65536`, identical ontology/seed/outward slices):

  | Variant | Ep Completed | Time/ep | `world_entries` | `open_mysteries` | `world_developing_notes` | `emerging_themes` | B-additions check |
  |---|---|---|---|---|---|---|---|
  | **`pilot5` baseline** *(2-pass, no dev notes)* | 5/5 | ~172s | 12 (3 faded) | 10 *(9/10 duplicated `world_entries`)* | — | **0** | Multiple either/or binaries; mysteries never closed; `we-001`/`we-007` contradictory |
  | **V1: `single_pass`** *(1-pass, no Ep 1–2 ban)* | 5/5 | ~118s | 14 (1 faded, 8 rev) | **13** *(copied every Diviner `what_it_leaves_open`)* | — | **0** | **10/13** either/or binaries; still duplicated; never produced a theme |
  | **V2: `two_pass_devnotes`** *(2-pass + append-centered `world_developing_notes`)* | 4/5 *(Pass 1 Ep 5 cited scrolled-out `episode-001`)* | ~200s | 16 (2 faded) | **3** *(ZERO Pass-1 duplication on Ep 2–4)* | **2 notes (`wnote-001`, `wnote-002`), BOTH grew `ep1→ep2→ep3→ep4`, BOTH quieted on Ep 4** | **1** *(promoted Ep 4, citing `ep2/ep3/ep4`)* | Only **1/3** either/or binary; mystery #3 consolidated Ep 2 pebbles via `revise`; Pass 1 updated `we-001`/`we-004` text on revise, though still appended `we-009` and froze `we-008` |
  | **V3: `single_pass_devnotes`** *(Both)* | 2/5 *(Ep 3 index-5 dup in `world_entries.revise`)* | ~100s | 5 (1 faded) | 5 | **1 note grew `ep1→ep2`** | 0 *(stopped Ep 3)* | Faster, but still inflated `open_mysteries` (`5` in 2 eps) and tripped on `world_entries` indexing while juggling all 5 boxes |

- **Decision (agreed with the Human): Ship Variant 2 (`two_pass_devnotes`) with four concrete fixes:**
  1. **Keep two sequential world passes** (`chronicler.record.world` → `chronicler.growth.world`) and add append-centered **`world_developing_notes`** (`start`, `append_experience`, `set_status`) to Pass 2 (`tools/venus_world_passes.py`, `ledger.json` `world_state.world_developing_notes`).
  2. **Remove the Episode 1–2 ban on `emerging_themes`:** Replace `FIRST_THEME_EPISODE = 3` with an **evidence-count rule** — `emerging_themes` is always open, promoted from `world_developing_notes` once a thread has accumulated **3+ distinct episodes** (citing 3+ distinct episode IDs in `experiences`, using `lookup_episodes` if an older episode has scrolled out, and quieting the promoted note via `set_status`).
  3. **Add `fade` to `open_mysteries` (addresses P1):** Allow Pass 2 to fade spent or superseded mysteries (e.g., when a phenomenon faded without trace or its underlying `world_entry` faded) alongside tightening `open_mysteries` against either/or binaries.
  4. **Tighten `emerging_themes` voice (`prompts/roles/chronicler-growth-world.md`):** V2's promoted theme slipped into essay-abstraction (*"The negotiation between structural integrity and surface aesthetics."*). Add explicit tactile-lakeside voice guidance and a concrete fictional illustration for `emerging_themes` so promoted motifs stay grounded in sensory imagery rather than essay nouns. *(Voice tweak applied ahead of schema wiring; full V2 `world_developing_notes` prompt update lands with the code implementation.)*
  5. **Scroll-out citation reminder:** V2's Ep 5 Pass 1 held because it cited scrolled-out `episode-001` without requesting it in `lookup_episodes`; remind both world passes to cite only supplied authorized IDs (or request older ones via `lookup_episodes` first).

---

### Track C — Append-Centered Resident `developing_notes` Redesign *(Directly Validated by Track B)*

- **Finding:** Across all 21 resident chronicler runs in `pilot5`, residents created 29 developing notes and quieted 5, **but never once added a new episode's experience or updated text on an existing note** (every `revise` was status-only, e.g. `{"id": "note-001", "status": "quiet"}`). No developing note visibly matured across episodes and got promoted to the character sheet.
- **Root cause confirmed by Track B:** Bundling status changes, text rewrites, and `experiences_append` under one `revise` operation hid experience-appending from `gemma4:26b`. As soon as Track B's V2 and V3 exposed `start` / `append_experience` / `set_status` as separate, explicit operations with examples, `gemma4:26b` used `append_experience` on **every single episode** (building 4-episode trajectories and promoting cleanly on Ep 4).
- **Proposed redesign (`tools/venus_developing_notes.py`, `tools/venus_chronicler_drafts.py`, `prompts/roles/chronicler-growth-resident.md`):**
  - Replace `{append, revise}` with **distinct, prominent append-centered operations** (removing freeform text `revise` so notes preserve their lived trajectory; mirrors Track B's `world_developing_notes`):
    - `start` (new developing note): `{text, related_fields, related_residents, experiences_append}`
    - `append_experience` (deepen an existing active or read quiet note with new episode evidence): `{id, experiences_append: [{episode_id, experience}], optional related_fields / related_residents}` — keeps original note text + full chronological trajectory of experiences!
    - `set_status` (quiet a promoted/spent note, or reactivate a quiet note read in full via `search_quiet_notes`): `{id, status: "quiet" | "active"}`
  - **Promotion workflow in prompt:** Explicitly guide the Growth Chronicler to check `lookup_episodes` on a note's cited episodes before promoting it onto the character sheet (`emergent_traits`, `relationship_updates`), and then quiet the note via `set_status`. *(`world_knowledge` removed from this list: the Human decided world knowledge does not use developing notes; see Track D, D-ii.5.)*
  - **Prompt examples:** Include explicit side-by-side examples of `start`, `append_experience`, and `set_status` (quiet) so experience-appending has equal prominence to starting a new note.
- **Verify:** Unit tests in `tests/test_venus_developing_notes.py` + `tests/test_growth_integration.py`, followed by live replay of Resident Growth Chroniclers across `pilot5` Episodes 1–5 (measuring multi-episode note extensions, `lookup_episodes` calls before promotion, and real sheet promotions).
- **Decision on narrow `correct` op (settled):** Skip `correct` for now and keep `developing_notes` strictly to the 3-op set (`start`, `append_experience`, `set_status`), matching Track B V2 so text-rewriting cannot compete with `append_experience`. Same-episode slips already use `withdraw_staged_changes` during preview check, and older misworded private notes can be quieted and restarted. Revisit only if replays show stuck misworded notes.

---

### Track D — Dedicated Inquiry Session *(Focused Investigation; additions and tests below)*

- **Generalizing & freezing one-time states (`gemma4:26b` tendency):**
  - Observed in `pilot5` as `we-004` (*"The Octopus and the Inkblob have become a single, heavy knot..."* from Ep 2 persisting as active world state through Ep 5 even after they separated), and earlier in Phase 1 rehearsals as `"X can happen"` rules from single episodes.
  - Because this has been a sticky model-level tendency rather than a one-line prompt typo, treat it as its own focused inquiry (inspecting Pass 1's inputs/prompts on Ep 2–5, testing whether separating *places/objects/phenomena* from *resident-carried items/commitments* or adding an explicit "still true at episode end?" check cures it). *Taken up in the additions below: the separation as G6's two kinds, the check as G5.*
- **Track B clue (important!):** In Track B's V2 replay (`two_pass_devnotes`), Pass 2 explicitly wrote in `wnote-002` on Episode 3: *"The Octopus and Inkblob have uncoupled their heavy knot, though they remain near the seedling..."* — **from the exact same outward episode slice** where Pass 1 still left `we-008` ("single, heavy knot") frozen in `world_entries`. This shows `gemma4:26b` *can* perceive that a transient physical arrangement ended; the freezing is tied to how Pass 1 treats `world_entries` (retaining/appending rather than re-checking whether an earlier state still holds) rather than an inability to read the change.
- **Extensions (Claude review; the Human agreed to extend the checks):**
  - `we-004` is two residents' *bodies*. A candidate cure is for Pass 1 to understand that residents' bodies and their arrangement are not world objects, while what a resident does *to* the world can be recorded. (Gemini writes the wording.) *Settled (the Human, 2026-12-16). Carried into G6.*
  - **Contradictory active entries:** `we-001` (the reeds "stand rigid") and `we-007` (the reeds "sway in perfect, synchronized arcs") are both active after Episode 5. `we-001` collected Episode 2–3 experiences through `revise`, but its text still describes Episode 1. Revising adds experiences without updating the entry's text. The same "still true at episode end?" check should cover this case: when a revised thread's state has changed, the entry text changes too, or the older entry fades into the newer one. *G5 below is the concrete form of this check.*
  - Both checks remain active for the Track D inquiry and verification pilot.

#### Track D additions: generalization review *(Claude, 2026-12-16)*

A separate Claude review took this track as its slice. Everything below adds to the findings and checks above; nothing above is replaced. It covers both the world chroniclers and the resident chroniclers, as one fix.

Status marks are as in §4: *agreed*, *proposed*, *open*. Gemini writes all new prompt wording. Phrases quoted below are pilot output or illustrate the shape of a record. They are not prompt text.

#### D-i. What else the pilot shows

- **"X can happen" on sheets, in the exact form the prompt warns against.** The growth prompt says never to promote "X can happen" from one occasion into `world_knowledge`. In Ep 2 the Cat's `world.knowledge` gained *"The lake can shatter into a wall of violet light…"*, citing only `episode-002`. In Ep 4 the Inkblob's gained *"A restless, electric hum can leave behind…"*, citing only `episode-004`. The watch item in `mechanics-plan.md` ("Record and knowledge framing") found the same in earlier Axolotl probes.
- **Every emergent trait is an if-then rule.** All 7 traits added in the pilot have the form "When X, you Y": the Inkblob's 4 and one each for the Cat, the Axolotl and the Anglerfish. After five nights the Inkblob has a set of reaction rules.
- **Every world entry is in the present tense, with no age.** All 12 active entries after Ep 5 are written as present conditions ("the reeds *sway*", "a patch *has become* a lightless void", "silt *is being assembled*"). None reads as something that happened on a particular night.
- **The Diviner builds on frozen entries** *(observed)*. Ep 3's divination includes "The Calibration of the Reeds", which continues the reeds entries. Ep 5's divination refers to "the silver strand weaving through the Study", taken from the strand entry Ep 4 left. The chronicler then sees the phenomenon again and confirms it. Each frozen entry is reinforced every episode.

#### D-ii. Why it happens

1. **Each field asks for a generalization.** Fields called `world_knowledge`, `emergent_traits` and "what the world holds now" can only hold general statements, and a trait naturally takes the form "When X, you Y". The record prompt describes its own job as "distilling", which means abstracting. The prompts then forbid the generalizations their own fields call for. Gemma follows the fields.
2. **Keeping is the default, and only fading takes work.** Adding an entry is free. Fading needs a judgment that it "has genuinely spent itself". The Pass 1 prompt also says never to drop an entry merely because this episode didn't mention it. That rule exists for a good reason: a cracked lantern stays cracked. But it applies equally to a passing light, so entries only accumulate. **C3 is the mirror image:** the narrator clears carried-over resident conditions in Round 1, which is too soon. In both cases how long something lasts is decided by whichever model last touched it, not by what kind of thing it is.
3. **Present tense with no age reads as current fact** to every later reader, the Diviner included. This drives the feedback loop above.
4. **Naming the unwanted form may plant it** *(hypothesis; Test 1 checks it)*. Several prompts quote the very pattern they forbid. D5 already accepts the same principle for residents: "naming them tends to prime the model to use them more".
5. **Design context: immediate change is intended.** `resident-growth-design.md` allows "significant experiences to produce lasting changes immediately". It also lets world knowledge record beliefs and mistaken theories directly. So the Cat taking in the violet light at once is within the design. The problem is the *form*: a law of the lake, rather than something the Cat lived or now believes. The fixes below therefore mostly target form and how long things last, not gates.
   - **Decided (the Human, 2026-12-16): world knowledge does not use developing notes.** The docs disagreed. `resident-growth-design.md` says world knowledge does not use developing notes. `mechanics-plan.md` §5, the soft guides (8 world-knowledge notes) and the current growth prompt send single-episode world hunches to developing notes; in the pilot, 25 new notes were tagged `world_knowledge`. Notes had been tried as a way to avoid laws; the decision was instead to let later turns catch inconsistencies and mistaken beliefs (see D-ii.6). To do: remove `world_knowledge` from the note categories, the 8-note guide and the prompt line, as part of the Track C rework.
6. **A law can't be contradicted, so it is never revised.** The Human hoped variation in later episodes would prompt revisions. It didn't: across the pilot, `world_knowledge` had 6 additions, 0 revisions and 0 removals. "The lake *can* shatter into violet light" stays true however many nights pass without violet light. A "When X, you Y" trait is contradicted only if X happens again and the resident does something else. A line written as the resident's belief, or as what happened on a given night, gives a later episode something to disagree with.

#### D-iii. Where other parts of this doc already touch it

- **§1 review note:** names `we-004` and `we-001`/`we-007` as the real continuity problems.
- **Track B decision 3 and P1:** `open_mysteries.fade`; mysteries never close. **B-additions:** contradictory active entries; whether a revised entry's *text* reflects the current state. These are the world-side symptoms of D-ii.2 and are measured there.
- **Track C:** separate operations for developing notes and a promotion workflow. These make slow growth visible, but a promoted line can still be written as a rule. G1 and G7 cover that.
- **C3:** the opposite failure. Conditions vanish too soon, while world entries never leave (D-ii.2).
- **D2:** the turn "lingers past dawn" already proposes that dice decide whether a happening carries into the next episode. G6 builds on this.
- **P3 and D5:** residents repeating their own phrases, and how to measure it. G9 (more recalled memories) could add to repetition, and D5's measures are how to tell. P3(d) and D4 (sheet lines in plain words) also apply here. The Octopus's knowledge now holds a conclusion about Sky ↔ Deep ("a single, aligned frequency"), which is the same generalizing move applied to an open mystery. **D7** watches that this conclusion never reaches the Diviner as world fact.
- **Continuity checks** (`diviner-continuity-and-multinaturalism-plan.md` §3.10): the narrator check already finds exact passages that conflict with a resident's established records. G10 proposes a variant for sheets.

#### D-iv. Proposed fixes

- **G1. Chroniclers write in the past tense, except where present tense fits.** *(agreed, including the field list below; the Human left the field list to Claude)* Each record says what happened. Code supplies when (G6).
  - **Past tense:** `world_entries`, arc (already past tense), developing notes, `emergent_traits`, relationship `ways` *(added: prevents both P2 advice drift and D-i conditional scripts)*, the `experiences` attached to any change, and `world_knowledge` lines that record something that happened.
  - **Present tense where it fits:** `open_mysteries` (a question open now); `regard` (how the resident feels now); `known_places` spatial relationships (the Dock lies below the Porch); `deep_signal_update` (a signal still waiting); and `world_knowledge` lines about lasting facts of home (who shares the Study).
  - Gemini writes the wording for each prompt.
- **G2. Entries reach the Diviner with their age.** *(agreed)*
  - Code renders each world entry with how long ago it was last seen, from its newest `experiences` episode. For example: *left three nights ago*, or *last seen two nights ago*.
  - The narrator's scene entries carry the same age *(agreed; the Human left this to Claude)*. The narrator reads the same entries and would otherwise take them as present too.
  - Code computes the age. The words around it go in `prompts/block-text.toml`, and Gemini writes them.
- **G3. Remove quoted forbidden patterns from the prompts.** *(agreed as a one-variable test first: Test 1)* This covers lines that quote or name the form we don't want: "X can happen", "permanent law", and fixed-trait warnings. Only positive examples of the wanted form would remain. It is committed only if Test 1 shows it helps.
- **G4. The world record pass becomes a tide-line.** *(agreed to test: Test 2; Gemini writes)* Pass 1's role changes from archivist to the shore after the night: it records what the night washed up, knowing the next tide takes most of it. What stays is what is heavy enough to stay. The aim is an in-world identity that leans toward impermanence, instead of a list of rules against permanence. Tested alone before it is combined with G6.
  - **What it touches:** only Pass 1's opening role paragraph ("You are the world record Chronicler… you tend the single standing list of **what the world holds now**…"), and only by adding and revising in pieces. The tide-line identity is added. The "standing list of what the world holds now" framing is revised. The paragraph's purpose, that the Diviner and narrator don't lose track of what is there, stays. The Human's voice block (the second paragraph, "Write as an unhurried witness…") stays word for word.
- **G5. "Show the line" for kept entries.** *(agreed as a controlled test: Test 3)* This is a concrete form of the "still true at episode end?" check above.
  - For each active entry about a phenomenon or arrangement, Pass 1 either quotes a line from this episode's slice showing the entry still holds, or marks it *not shown*. A narrow separate call is a possible alternative.
  - Code checks that the quote appears word for word in the slice.
  - When the quoted line shows a changed state, Pass 1 rewrites that entry's text to the newest state, and the older text goes to its history. This gives one entry for the reeds instead of `we-001` and `we-007`.
  - *Not shown* doesn't delete anything. The entry keeps its last-seen age (G2), so later readers know it is old, and G6 decides when it fades.
  - It is a narrow question, which suits Gemma better than "has this spent itself?". The Track B clue above suggests Gemma can answer it.
- **G6. Record events, and let the kind of thing decide how long it lasts.** *(agreed; depends on G5, and on D2 for "lingers past dawn")*
  - **Two kinds of world entry,** developing the original idea above of separating places, objects and phenomena from resident-carried items and commitments. *Lasting changes* stay until an event changes them: a cracked pane, a moved object, an item a resident carries, a promise between creatures. This keeps the current rule against dropping unmentioned entries, for the cases it was written for. *Phenomena* stay only while they are seen again (G5), or while a happening's turn rolled "lingers past dawn" (D2). Otherwise code fades them after N nights unseen. Phenomena include lights, hums, voids and patterns on the water. Residents' bodies follow the settled cure above: they are not world objects at all.
  - **Kind comes before text.** The schema puts `kind` ahead of `text`. Ollama's schema-constrained output should fill properties in schema order (confirm in Test 4's raw replies), so the chronicler decides what sort of thing it is recording before it describes it. That may steer it away from writing a passing light as a standing condition. Whether Gemma can sort kinds reliably is unknown, which is why Test 4 measures it.
  - **Code supplies time and counts, not the prose.** Text says what happened, never "on the second night". Code renders when, from the entry's `experiences`: *last night*, *three nights ago*, *long ago*. This stays meaningful after hundreds of episodes.
  - **Who sorts and who fades:** the chronicler picks the kind; code does the fading. Nothing is erased: a faded entry keeps its history and its source episodes, as now.
  - **How phenomena fade** *(agreed: code; the Human left the model's part to Claude)*:
    - **The default:** code fades a phenomenon after 2 nights in which it isn't seen. The default is set in config.
    - **The model's part:** right after `kind`, it may shorten the span to one night for a phenomenon that is clearly passing. It cannot lengthen it. A phenomenon lasts longer only by being seen again (G5) or by the dice ("lingers past dawn", D2).
    - **Why only shorter:** the pilot's failure runs toward things staying too long. A model-set longer span would reopen the way back to frozen entries.
    - Test 4 compares a default of 1 night with a default of 2.
  - **What it gives the world:** impermanence becomes part of how the lake works, not an editorial rule. Phenomena are like weather. They last because something keeps meeting them. That is Claude's reading and is not in the seed, so whether the world works this way is for the Human to decide.
  - **Effect on continuity (§1.0):** nothing established is dropped. A cracked pane stays cracked. An entry from three nights ago reaches later calls labelled as three nights old. That removes false inconsistencies such as `we-004`, where the record itself contradicted the story.
  - **At 200 episodes:**
    - Phenomena stay bounded, because they fade, and so does the per-entry check in G5, which runs only on active phenomena.
    - History grows on disk only and is reached through lookups.
    - Lasting changes are the part that grows, because time never fades them. They leave when an event mends or removes them, or when consolidation folds them into a place's standing description (G11). If the Diviner's full list outgrows its context, relevance filtering is the next step, which §2.2 of the continuity plan already anticipates.
- **G7. Residents' learned traits.** *(agreed: try (a) first in Track C's resident replay; fall back to (b) only if (a) still reads as rules)* The Human wants residents to grow beyond their seeds.
  - **(a) Keep the fields, change the form** *(Claude recommends trying first)*. Standing lines record what the resident lived or believes rather than conditional rules. Code renders how often and how recently from each line's `experiences` (*four times; most recently two nights ago*), as in G6. Growth stays in context every episode, but it reads as history a creature can break from, not as a reaction it must perform. A line met many times becomes an earned pattern, which is fine.
  - **The per-line question:** for each sheet line, the growth chronicler asks whether tonight bore on it. If tonight confirmed it, it adds the experience. If tonight went differently, it revises the line. Otherwise it leaves the line alone. This gives the revisions D-ii.6 found missing a place to happen.
  - **(b) Cut `emergent_traits`.** Growth then lives in the arc, recall, relationship `ways` and `regard`. `form_vocabulary` stays in either case: the Inkblob has no real creature to model on, so its learned forms carry its body.
  - **(c)** Keep the fields as they are and rely on G1 and G3.
  - Suggested order: (a) first, then (b) only if (a) still reads as rules.
- **G8. Code limits on some standing fields.** *(agreed: no new gates for now. The tests' "sheet additions citing a single episode" measure watches for one-night lines piling up. If the verification pilot still shows that after the other fixes, revisit with those numbers.)*
  - **Already enforced in code:** `emerging_themes` needs 3+ distinct episodes (Track B). Closeness moves at most one step, stays within bounds and starts at 0 on a first meeting.
  - **Free by design to change at once after a significant event:** `world_knowledge`, `emergent_traits`, relationships, `known_places` and `form_vocabulary`.
  - Claude proposes no new gate. G1, G5–G7 address the form, which a gate can't. If the Human wants a gate on one more field, the Human chooses which. A lighter option is code flagging single-episode additions to standing fields in the episode report, without blocking them.
- **G9. Recall grows with the story.** *(agreed: built in, so nobody has to remember to raise it later)*
  - **Today:** `[embeddings] max_items = 3`, `max_chars = 1500`. No recorded reason was found for these numbers. The median memory is about 700 characters, so the budget usually holds two.
  - **Proposal:** code sets each resident's recall slots from how many nights they have lived. For example: start at 3, add one per 20 nights, up to 8. The character budget scales with the slots, for example 800 characters per slot. Config holds the start, the step and the cap. These numbers are first guesses for the Human to change.
  - **Why scale rather than raise now:** early on the store is small, so extra slots would mostly bring back the same few nights, which is repetition. Later the pool is large, and more slots draw on more varied nights, which is closer to theme. D5's per-resident measures show which it is.
- **G10. A contradiction check for sheets.** *(agreed; the Human's suggestion: covered by G7's per-line question, with the separate check only as a fallback)*
  - **Which check:** the docs hold two that look for contradictions. The likelier source is the other Claude review's "still true at episode end?" check (original Track D, above). For world entries it becomes G5. For sheet lines it is G7's per-line question, which is part of the agreed G7(a). So the main mechanism is already in place.
  - **Fallback, only if the G7(a) replay shows the per-line question missing disagreements:** a separate check modelled on the narrator continuity check, as described in the rest of this item.
  - The narrator continuity check (§3.10) finds exact passages that conflict with a resident's established records. It deliberately ignores mistaken beliefs, because during play a mistaken belief isn't an error.
  - A variant would run after the episode, for each resident. It looks for passages from tonight that disagree with a line on that resident's sheet, and hands them to the growth chronicler as leads, never as verdicts.
  - This is the outside half of G7's per-line question: the check finds the disagreement, and the chronicler decides whether the belief changes.
  - Like the existing checks, it is log-only at first.
- **G11. Consolidation as its own step.** *(agreed: the escalation version below)*
  - **Why:** in the pilot, adding came easily and the rest didn't:
    - `world_entries` grew from 1 to 12 active entries, with only 3 fades or merges.
    - `world_knowledge` got 6 additions and no revisions or removals.
    - Resident developing notes: 29 started, none extended (Track C).
    - The cap monitor only warns.
  - At 200 episodes, whatever grows (lasting changes, sheet lines, arcs) needs a deliberate path out.
  - **Today:** consolidation is a soft cue inside the regular pass, which already has many other jobs.
  - **Proposal:** keep today's consolidation cue in the regular pass. If a group stays over its soft guide for 3 episodes, when the cap monitor already warns, code runs a separate call whose only job is to consolidate that group. In the pilot no list reached its soft guide, so the cue was never tested. This tries what exists first and escalates only when the cue is ignored. A group is the lasting changes anchored to one place, or one field on one resident's sheet. The call folds overlapping entries together, keeping everything that still holds. Nothing leaves the history. The result is staged and verified like the other passes. Narrow single-job operations worked for Gemma in Track B, where separate operations got used and bundled ones didn't. Gemini writes the call's wording.
  - **Existing decision this changes:** "soft consolidation cues, never truncation" (continuity plan §2.2; `mechanics-plan.md` §5). The cue and the no-truncation rule both stay. The change is the added escalation call when the cap monitor's warning fires.
  - **Inkblob forms and place knowledge.** The escalation can fold descriptions of the same learned form, keeping every previous wording and its evidence. Regular growth revises forms one entry at a time. Each place has its own knowledge group, with a provisional guide of 15 entries (`[continuity].place_knowledge_soft_cap`). A fold stays within that place and a single kind and source of knowledge. The place name, ID, and other details stay intact. Exact duplicate spatial relationships are combined in code, with their source records retained. The form and place knowledge calls are enabled once Gemini's group rules are in `[consolidation]`.

#### D-v. Tests

Each test answers a question the Human can't answer without it. Each one runs once, alone, against the `pilot5` baseline. The winners are then combined. *(Baseline changed to a B+C replay of `pilot5`: see §4.5.)*

- **Test 1:** G3, forbidden patterns removed, nothing else changed.
- **Test 2:** G4, the tide-line role.
- **Test 3:** G5, show the line.
- **Test 4:** G6, events plus persistence by kind, comparing the world record at Ep 5 against the baseline's. It also checks whether Gemma sorts kinds correctly. Claude labels the kind of every `pilot5` world entry, including faded ones, and the Human checks those labels. The model's choices are then compared with them.
- G1 is agreed. Running it alone once is still worthwhile, because it is cheap and it sets a cleaner baseline for later combinations.
- **Harnesses:** world-side tests reuse Track B's replay harness on the five saved `pilot5` slices. Sheet-side tests (Test 1 and G7(a)) reuse Track C's resident growth replay. Neither touches canonical files.
- **Measures:**
  - Code, no model: lines in "can" form; conditional "When…, you…" lines; world entries written as present states (spaCy, shared with D5); entries still active at Ep 5 whose latest experience is 2+ episodes old; sheet additions citing a single episode; sheet lines revised or removed.
  - Plus a manual count of contradictory active entries, and the Human's read of the texts.
- **Limit:** replays reuse `pilot5`'s saved Diviner and narrator outputs, which were shaped by the old world record. They show what the chroniclers write, not whether the feedback loop breaks. Only a fresh multi-episode run shows that, which is the verification pilot in §3.

---

## 3. Recommended Execution Order

1. **Right away:**
   - Review & apply **Track A prompt tweaks** (A1 Storyteller pronouns, A2 Diviner emotional framing, A3 Judge holding checks, A4 lighter First-contact wording, A5 Continuing views) — plus any agreed §4 prompt items (`P2`, `D1a`, `D4`) the Human wants bundled.
   - Implement **Track B V2 (`two_pass_devnotes` + `open_mysteries.fade`)** and **Track C (append-centered resident `developing_notes`)** together (they share the same `start` / `append_experience` / `set_status` pattern).
2. **Next:**
   - Run the **Track D dedicated inquiry** on freezing/generalizing one-time states (`we-004` and contradictory active entries `we-001`/`we-007`), starting from the Track B clue that Pass 2 perceived the uncoupling Pass 1 missed.
     - *Track D additions (Claude, generalization review):* Tests 1–4, one variable at a time against the `pilot5` baseline, and the agreed G1 (past tense), G2 (entry age for the Diviner) and G9 (recall grows with the story). G10's fallback and any revisit of G8 come back to the Human with test results.
   - Land remaining §4 agreed code fixes (`C1`–`C4`) and any chosen design items (`D1`–`D6`).
     - *Claude note:* `C1`–`C3` depend on no open design question and can be built first, each tested alone (see §4.4).
3. **Then:**
   - Run a short verification pilot to confirm everything lands together cleanly before canonical `world/` migration.

---

## 4. Claude Review Additions (2026-12-16)

Findings from Claude's read of the `pilot5` run folders that the tracks above don't cover, with proposed fixes. They are sorted by the kind of change each needs:
- **Code:** Claude or Codex builds it; the Human reviews.
- **Prompt:** these entries describe the issue and the approach agreed with the Human. Gemini writes the actual new prompt wording; any quoted phrases below only illustrate the idea.
- **Design:** to be decided with the Human before anything is built.

Status marks: *agreed* (the Human said yes), *proposed* (not yet discussed), *open* (discussed, undecided).

### 4.1 Code

- **C1. Make holding rolls binding.** *(agreed)* 4 of 26 "held" rolls were narrated with an involuntary reaction anyway: all three in Ep 1 R3, plus the Octopus in Ep 2 R2. `narrator-resolve.md` already says `holding_reaction` is `null` unless the roll failed. The error carried into Ep 1's story summary ("the Cat's body reacted before it could choose"). All 20 failed rolls were narrated correctly. **Fix:** when the dice say `held`, code drops `holding_reaction` and logs it under `rejected_outcome_items`. When the dice say `reaction` and none was written, code logs that as well.
- **C2. Second title-leak path.** *(agreed)* The exchange line at `prompts/block-text.toml:160` still sends the Diviner's title as the shared focus. **Fix:** when an exchange's focus is a happening, show the listener's own most recent reading of it, or else drop the line. When the focus is "each other", keep it.
- **C3. Carried-over conditions cleared in Round 1.** *(agreed)* Every condition carried in from an earlier episode was cleared in Round 1 of the next. For example, all three of Ep 1's end conditions were cleared in Ep 2 R1. The resolve prompt lets the narrator clear any active condition with no cause, so `future_episodes` effectively means "until the next resolve". One result: the Inkblob shattered at the end of Ep 3 and opened Ep 4 "curious", with no trace of it. **Fix:** code protects conditions carried in from earlier episodes until their count runs out. The narrator may clear only conditions added during the current episode, and an attempt to clear a protected one is logged.
- **C4. Earlier choosers' destinations.** *(agreed; built as D6 Step 1 with place-or-direction)* Core housemates choosing later are told that earlier choosers went to "somewhere beyond your sight" (`tools/venus_narrator.py:802`). Drawn-in supporting residents, by contrast, are told their friends' real places (lines 818–822). As a result, openings say "the Octopus drifted away into the haze", and then the resident arrives in the same room (Ep 1, 2, 4). In Ep 4 the Cat concluded "the house feels too hollow" and went to the Porch alone, though the Inkblob was in the Study.
- **C5. Apply happening turns in code.** *(open; needs the D2 table)* Turns are rolled, but nothing defines their effect, so the narrator improvises:
  - In Ep 1 R1, "turns toward whoever approached" shrank the Static back to the Porch, away from the three residents pressed against the window, who then caught it only at −4 for two rounds.
  - "hides" produced five different results across the pilot: no change, sensing emptied, happening ended, happening moved to the Deep, and sensing spread to a new place.
  - "echoes" never added a place.

  **Fix:** once D2 is settled, code applies each turn's effect on where the happening can be sensed, and the narrator writes only the new sensory text.
- **C6. Small items.** *(proposed)*
  - The Judge proposed an exchange between residents in different places (Ep 5 R1), and it was dropped silently. Log it.
  - Extend Track 0 #3 (canonical place display) to core housemates as well: "The Study windowsill" appears as a starting place in the transcripts.
  - Duplicate happening updates (3 in the pilot) are already logged; no change needed.

### 4.2 Prompt

- **P1. Open mysteries.** *(agreed direction; Gemini writes the wording)*
  - 5 of 10 active mysteries restate a world entry.
  - Several are either/or framings: "natural atmospheric sharpening or a form of external monitoring"; "a permanent shift … or a passing aesthetic veil"; "a foundation being laid or a weight that will eventually crush…".
  - Mysteries never close. The Ep 1 Dock rhythm faded in Round 1, and only one resident ever caught its edge, yet it is still an open mystery after Ep 5.

  This fits inside Track B; see B-additions below.
- **P2. Relationship habits in the wrong voice.** *(applied in `prompts/roles/chronicler-growth-resident.md`)* Some `ways` on the Octopus's sheet read as advice ("…can help counter their agitation") or are in the first person ("Allowing my skin to go slack…"), on a sheet that speaks to the resident as "you". The growth prompt now states that a habit is what *you* actually do with them, written in second person (`you`/`your`).
- **P3. Self-imitation.** *(open; see D5)* Residents see their recent journals verbatim, and their phrases come back:
  - "The stillness is too loud" (Cat, Ep 3 → Ep 4)
  - "…was a lie" (Cat, Ep 4 → Ep 5)
  - a moth simile from the Cat in four of five episodes
  - "the geometry of the morning" (Octopus, ×3)

  Sheet lines promoted by the chronicler carry residents' own images into every later call (for example "…stutters and jumps like a wounded moth" in the Cat's `world.knowledge`). Prompt-level options:
  - (a) Show residents only "what lingered" from past journals, not the whole entry.
  - (b) Show fewer journals.
  - (c) The resident context makes clear that past journals are memories, not a voice to repeat.
  - (d) The growth chronicler writes sheet lines in plain words, not in the resident's own figures of speech.

  A measurement tool is in D5.
- **B-additions to the Track B rubric:**
  - Either/or framings among `open_mysteries`.
  - Mysteries that never close or fade.
  - Contradictory active `world_entries` (`we-001`/`we-007`).
  - Whether a revised entry's *text* reflects the thread's current state.

### 4.3 Design

- **D1. Variety in kinds of happening.** *(D1a agreed; D1b open)*
  - **Evidence:** all 14 real divinations to date share the same palette:
    - 29 Nov (×2)
    - baseline 1–2 Dec
    - rehearsal-b 1–2 Dec
    - stage6 10–12 Dec
    - `pilot5` 9–15 Dec

    Silt does something strange in 12 of 14. "Sorting" happenings appear three times (29 Nov "The Sorting of the Drift", 1 Dec "The Sorting of the Silt", 15 Dec "The Sorting of the Silver Silt"). The sky is a "heavy" twilight or indigo almost every time. Nearly every happening is strange or uncanny; none is clearly small, ordinary, warm or funny. Because this holds across different prompt versions and days, the sameness is not only `pilot5`'s run of similar work days.
  - **D1a (prompt wording applied in `prompts/roles/diviner-job.md`; digest-kinds code built 2026-12-17, Diviner replay pending):** the Diviner is now told plainly that a happening can be small, ordinary, homely, tender or funny as well as strange. Code still needs to pass the *kinds* of its own last few happenings (derived from the digests), so it can tell when it keeps reaching for the same one. This concerns the kind of *happening*, not residents' feelings, so it doesn't conflict with A2.
  - **D1b (open):** code rolls one open ingredient per episode, a *kind* given for one of the night's happenings, while the others stay free. The Human writes the list (for example: homely, comic, tender, wondrous, eerie, small and ordinary, grand), with no repeat of the last two episodes. The point is variety the Diviner can't drift away from, without dictating the plot.
  - **Recommendation:** run D1a alone as a Diviner-only replay over the saved `day-on-venus.json` readings (`pilot5` and the older days above), then repeat this palette scan. Add D1b only if the kinds still cluster. A few days sharing an undercurrent is fine; the risk is the same *kind* of event, week after week.
- **D2. A table of happening turns.** *(open; feeds C5)* The proposed starting table is below. Every line is a first guess for the Human to change.

  | Turn | Effect on where it can be sensed |
  |---|---|
  | hides | edge only, everywhere it reaches |
  | echoes | adds one neighbouring place |
  | turns toward whoever approached | adds the places of residents who engaged with it |
  | reveals | full sensing at its origin, plus a new detail |
  | fades | ends |
  | deepens | full sensing where it was edge only |
  | misleads | its sensed text reads as something else |
  | shifts | moves to one neighbouring place |
  | answers | the other side of Sky ↔ Deep is sensed |
  | lingers past dawn | stays active into the next episode as a trace |

  **Proposed randomness, which Claude recommends as enough for now:**
  - Code picks the target (which neighbour, for example) at random.
  - The same turn can't come up twice in a row for one happening. Ep 1 R2–R3 rolled "hides" twice running for both happenings, and Ep 3 R1 rolled "hides" for all three.
  - "turns toward whoever approached" is re-rolled when nobody engaged with the happening.

  - **Growing the list, without anyone having to remember.** The list of turns should grow the way the moth was meant to: as one *kind* among many. The Human won't remember to come back to it, so it can't be left for later. Two parts:
    1. **Now, while settling the D2 table:** decide the full starting list, not only effects for the current ten. Adding new turns is part of this conversation.
    2. **A standing channel:** the world chronicler can already make `world_proposals`. When an episode shows a way a happening changed that the list doesn't cover, the chronicler proposes a new turn. The proposal shows up in the Human's normal episode review, ready to accept or decline. Nobody has to remember; the proposals arrive on their own. (Gemini writes the proposal wording; code adds an accepted turn to `rules/dice.toml`.)
  - "lingers past dawn" needs a new name once episodes can happen at dawn (D3).
- **D3. Time of day.** *(agreed in principle; details open)*
  - **One source:** code sets one field per episode before the Diviner runs. Every context reads it: the Diviner gets it as a given and writes the sky to match; the narrator system prompt, resident inputs and the storyteller get the same line. The resident label "Venus (the morning/evening star)" becomes the episode's actual sky.
  - **Phases:** sunset, dusk, late evening, deep night, predawn, dawn.
  - **Venus by phase:** an evening star from sunset through late evening, low and setting by late evening. In real skies Venus never strays more than about 47° from the Sun, so it is below the horizon in deep night. It rises in predawn and fades at dawn.
  - **Deep night (the Human's decision):** keep it. Some episodes simply happen while Venus is not visible, and the world goes on knowing that this important part of its sky is sometimes just not there. The Milky Way is its own thing on those nights, not a stand-in for Venus.
  - **Milky Way:** best in full darkness, away from the Moon. When its bright core is highest depends on the season: around midnight in northern midsummer, nearer 3–4 am in spring. In this fictional world, deep night is when it shows.
  - **How the phase is chosen:** a dice roll weighted toward the evening phases, tilted toward deep night and predawn when the existing late-night flag is set (tired moods already follow that flag). **Do not** derive the phase from the times of the Human's PC activity: AGENTS.md keeps dates and times of the Human's activity out of `world/`, and a phase computed from those times would encode them into episode files.
- **D4. The Octopus's voice.** *(applied in `world/worldbuilding/characters/octopus.toml`)* Part of the fix is in its sheet voicing. "Methodical" currently comes out as mathematical vocabulary ("lattice", "structural", "mathematical certainty"). It could come out through its body instead: tasting with its suckers, texture, colour shifts, collecting and arranging things. Its growth also narrows the voice: the chronicler keeps promoting lattice and thrum conclusions onto its sheet (its `world.knowledge` now says the Venus light and the Deep thrum are "a single, aligned frequency"). That is a Track C concern too. Revised `[personality].voice` and `temperament` have been written with the Human and applied to `world/worldbuilding/characters/octopus.toml` (agreed stats tags left untouched for now).
- **D5. Measuring repeated wording.** *(direction agreed; thresholds open)* This can be measured sociolinguistically, and the same check should cover chronicler-written material, since sheet and world lines become standing context for every later call. Prefer existing libraries over building from scratch. `voice-check` is a model for the approach, but it would not be put in charge of the voice mechanic.
  - **Not all reuse is bad (the Human's point).** A moth that comes back a couple of times is a recurring poetic image; everything being like a moth is the problem. "Rhythm" is general enough to feel at home in this world and only becomes a problem at much higher counts. So there are two kinds of reuse, with different thresholds:
    - **Images**, meaning figurative comparisons: the thing a simile or metaphor compares to, such as the "moth" in "like a moth". A simile's comparison noun can be found with a parser (e.g. spaCy, MIT licence) as the noun after "like" / "as" / "as if" in a comparison. The threshold is low and counted per resident. An image may recur a couple of times across recent episodes, and coming back is welcome. Flag it when the same image is used for many different things, or appears in most episodes. An image that spreads across the whole cast is a flag too.
    - **Plain vocabulary**, words like "rhythm" and "heavy". The threshold is high and relative to general English (`wordfreq`). Flag only rates far above ordinary usage.
    - **Metaphors without "like"**, such as "…was a lie" or "the stillness is too loud", are caught by the phrase measure below.
    - **Fallback (the Human's):** if separating images from plain vocabulary proves unreliable, apply the image threshold to everything and accept some extra flags.
  - **Measure (code, cheap, no model):**
    - Per resident: repeated images (above), and 2–4-word phrases that recur across that resident's last N episodes and in their sheet.
    - Per resident: words overused relative to the rest of the cast (personal tics).
    - For everything: plain vocabulary overused relative to general English. Candidate libraries: `wordfreq` for the English baseline, spaCy for finding similes, `lexicalrichness` for diversity scores such as MTLD. Check their licences before use.
    - Report the counts after each episode, the way the pilot reports roll counts.
  - **Act:**
    - (a) A chronicler check: code flags a sheet or world line that reuses a worn phrase, and the line gets one retry asking for fresh words. Gemini writes the retry note.
    - (b) The P3 options for residents.
    - Do **not** list worn words in a resident's prompt, since naming them tends to prime the model to use them more.
  - **Not a fix:** Ollama's `repeat_penalty`, `presence_penalty` and `frequency_penalty` act within a single reply, not across episodes, and they can damage schema-constrained JSON.
  - **Worth reading:** phrase-banning samplers that backtrack during generation (e.g. the "antislop" work from the EQ-Bench author) need control of sampling that Ollama doesn't expose, so they are references rather than plug-ins. The Human's `voice-check` approach (profile, then linter) is a close model for the act layer.
- **D6. Drifting apart.** *(Step 1, place-or-direction and the parting gesture agreed; further options not proposed)* No role assesses residents' social needs, but part of the drift is caused by code (C4): the system told residents that the others had gone out of sight. Closeness also has no effect at the opening for core housemates; it only adds to rapport rolls and to supporting-cast draw-in.
  - **Step 1 (agreed): residents see departures.** Later choosers always notice an earlier one leaving. The exception is a resident who is engrossed: an absorbed mood (such as `hyperfixated`) or an active absorbed condition (such as `hyperfocused`). Only then does a perception roll decide whether they noticed.
  - **How much they learn about where (agreed):** what they could see from where they were, worked out by code from `places.toml`. If the destination is their own place or a neighbouring one, they get the place, in their own words for it: "You saw the Octopus slide off toward the Study". If it lies further away, they get only the direction of leaving: "out the door toward the lake", "down into the water". The direction is the first step of the route, again in their own words. No model call is needed.
  - **Parting gesture (agreed; its meaning stays undefined).** The opening reply gains an optional field for anything the resident shows the others as they go. Later choosers see it translated through the narrator like an exchange beat, at no extra call. The meaning of a gesture doesn't need to be defined: no one speaks, and each later chooser reads it in their own way. That is the same principle as first contact, where the reader's own reading establishes what something is. Gemini writes the field's wording.
  - **Further options, not proposed yet:**
    - A "missing" pull: code counts episodes since two close residents shared a place, and after N it adds a plain line to the opening, or a roll like draw-in.
    - Residents asking each other before choosing would need a turn loop before the opening.
  - **Recommendation:** first seen departures with place-or-direction, then the parting gesture. If they still separate afterwards, that is their choice, and possibly story.
- **D7. Watch items for the verification pilot.** *(no change proposed)*
  - **The Inkblob's "quiet, unexpected courage" never surfaced.** The Inkblob was always the most rattled one there. A2 and A3 may free room for it.
  - **A first-contact drift became record.** The Octopus's "crystalline light" was flagged by the narrator check and is now in its history. That is how log-only is meant to work; watch whether such drifts accumulate.
  - **Closeness never moved.** It stayed at +2 for every core pair all pilot, even after the shattering. The relationship `ways` changed instead, and that may be the right place for change.
  - **The Octopus's belief about Sky ↔ Deep.** Its knowledge now holds a conclusion about the conversation: the Venus light and the Deep thrum are one frequency. That is allowed as its own reading; watch that it never reaches the Diviner as world fact.
  - **Partial success narrated as failure.** One attempt rolled "partway, or at a price" but was written as a plain failure (Octopus, Ep 1 R1, counting intervals: "the pattern … escaping your grasp").

### 4.4 Where §4 stands (end of the 2026-12-16 session)

**Ready to build (code; nothing undecided blocks them):**
1. `C1` holding rolls binding.
2. `C2` exchange focus leak.
3. `C3` protect carried-over conditions.
4. `C4` + `D6` Step 1: departures seen, with place-or-direction from `places.toml` — plus `D6` parting gesture (wording drafted in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §5).
5. `D1a` digest-kinds input (wording drafted in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §6).
6. Track B V2 + `P1`, Track C + D-ii.5 (3-op `developing_notes`, no `correct` op), and Track D G1–G2 + Tests 1–4 (`G3`–`G6`, `G7(a)`, `G11`) — all prompt drafts ready in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md).

Each is built and tested alone, in the Human's staged way.

**Gemini wording status (complete):**
- `D4` Octopus sheet voicing: agreed with the Human and applied in `world/worldbuilding/characters/octopus.toml`.
- All `machinery/` prompt drafts (`P1` + Track B V2, `D2` turn proposals, `P3` options, `D5` chronicler retry note, `D6` parting-gesture field, `D1a` digest-kinds input, Track C + D-ii.5, and Track D `G1`–`G7(a)` + `G11`): staged in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md).

**Open for the Human:**
- `D1b`: decide after the `D1a` replay and palette rescan.
- `D2`: the full starting list of turns and their effects. This feeds `C5` and the `A3` code fallback.
- `D3`: the phase weights, and how far the late-night flag tilts them.
- `D5`: threshold numbers, set after a first measurement run on `pilot5`.
- Track D: G6–G8, G10 and G11, after the tests.
- `C6`: small items, not yet discussed.

### 4.5 Build-readiness decisions (the Human, 2026-12-17)

Added after Claude's build-readiness review. Nothing above is replaced; where a decision changes an earlier line, that line points here.

- **Test baseline:** Tests 1–4 and G7(a) run one variable at a time on top of a **B+C baseline**: Track B V2 and Track C are built first and replayed over `pilot5`, and each test is added alone on top of that replay. Reason: drafts §1 and §7 already rewrite lines that the G3 table (Test 1) edits. Gemini re-anchors the G3 table to the post-B/C prompt text. *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §7 & §8 G3.)*
- **D1a kinds:** the Diviner labels each happening it sets in motion with a short free-text `kind`. Code carries it into the world digest and lists the last few episodes' kinds back to the Diviner (drafts §6 labels). Gemini writes the field's wording. *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §6.)*
- **D6 Step 1, engrossed residents:** engrossed means the `hyperfixated` mood, or an active condition named in a list kept in `rules/dice.toml` (starting with `hyperfocused`). Whether an engrossed resident noticed a departure is rolled like an edge-strength Catching roll with the existing thresholds; no new numbers. The direction phrase ("headed {direction}") is filled by code from the resident's own name for the first place on the route; Gemini writes the words around it. *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §5 using `{first_place}`.)*
- **Measures libraries:** spaCy (MIT, with `en_core_web_sm`, MIT), `wordfreq` (Apache-2.0 code; word lists CC BY-SA 4.0, used locally only) and `lexicalrichness` (MIT) are installed for the D-v and D5 measures. No third-party code is copied into the repository.
- **Schema shape:** `world_developing_notes.start` uses `experiences_append`, matching the resident `developing_notes` code (the Track B harness used `experiences`; the B+C replay checks the change).
- **Replay harness:** the Track B harness moves into the repository as a shared replay tool (world passes and resident growth), writing verbatim inputs and outputs under `private/replays/`.

### 4.6 Track A live checks (Wave 1, 2026-12-17)

One sample per check, `gemma4:26b`, against `pilot5`. A1, A2 and A4 resend the exact saved input with only the Track A lines changed (`venus_replay.py swap`). A3 and A5 rerun the narrator for Episodes 1–2 with the saved divination and dice seed (`venus_replay.py narrate`). Verbatim inputs and replies are under `private/replays/`. These are counts and Claude's read; the Human's read of the texts decides.

| Item | Measure | pilot5 | After Track A |
|---|---|---|---|
| A1 Storyteller pronouns | it/its vs they/them/their, Ep 1 | 37 vs 2 | 5 vs 20 (the 5 are things) |
| | same, Ep 4 | 16 vs 0 | 2 vs 21 |
| A2 Diviner emotion | feeling words in what residents can sense (`what_begins`, `how_it_can_be_sensed`), Ep 1–5 | 6 | 6 ("frantic", "tension") |
| | feeling words per 1000 words, whole divination | 4.3 | 3.8 |
| A2/D1a kinds (prompt line only) | happenings about silt; Ep 5 names | 4 of 5 nights | 4 of 5 nights; Ep 5 names identical |
| A3 Judge holding checks | Ep 1 + Ep 2 | 17 (8 + 9) | 10 (5 + 5) |
| A4 First contact | emotion adjectives, Ep 5 R1 and Ep 2 R1 | "frantic" in both | none ("jagged", "sharp" remain, physical) |
| A5 Diviner-question leakage | `what_remains_open` sharing 5+ words with `what_it_leaves_open` | Ep 1: 0, Ep 2: 9 | 0, 0 |
| A5 copied views | narrator-written views identical to the previous round | Ep 1: 6 of 9, Ep 2: 5 of 13 | 2 of 8, 6 of 11 |

- **Worked:** A1, A4, A5 leakage.
- **Partly worked:** A3, with about 40% fewer holding checks; whether the remaining ones are genuine startles is the Human's read. A5 copying improved in Ep 1 but not in Ep 2.
- **Did not move:** A2. The Diviner's lines about leaving emotion to residents and varying the kind of happening had no measurable effect on the same day readings. D1a's code (the `kind` field and the list of recent kinds) is still to come in Wave 6.

### 4.7 Decisions after the B+C baseline (the Human, 2026-12-17)

- **Baseline:** `private/replays/bc-baseline` (commit `1437a0d`) is the baseline for Tests 1–4.
- **Traits need two episodes:** code rejects an `emergent_traits` append citing fewer than 2 distinct episodes. A first occurrence goes to `developing_notes`. This is tested alongside G7(a) in Wave 5; cutting `emergent_traits` (G7(b)) is the fallback. The cost is accepted: a highly significant single night can't become a trait at once, but it still lives in the arc, journals, recall and relationships. Recall that shows recurrence ("met this four times"), built by grouping similar memories in code, is noted as a possible later replacement for traits. Gemini words the prompt line (brief 4). *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §10.1.)*
- **Note promotion:** code marks notes that are ready to promote (3 distinct episodes for a world note to become a theme, 2 for a resident note to become a trait). A `promote` operation lets code carry the note's experiences over and quiet the note. A per-note promote/keep/quiet question is added only if promotion still doesn't happen. Gemini words the mark and the operation (brief 4). *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §10.2–10.3.)*
- **Diviner repetition:** the D5 repeated-wording measures and act layer, planned for residents and chroniclers, are extended to divinations across recent episodes (repeated images, repeated happening-name shapes such as "The Sorting of…"). This sits alongside D1a (Wave 6), D1b if kinds still cluster, and replacing the silt example in `diviner-job.md` (brief 4). *(Silt example replacement done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §10.4.)* Two further levers are kept on the table for after the measures: the Diviner borrowing the day reading's own images, and how strongly the world record's echo of past happenings weighs in the Diviner's input.
- **Seed restatement:** G7(a)'s measures also count new trait lines that restate a seed startle reflex.

### 4.8 Emotional register: decisions for this build, and future design work (the Human, 2026-12-17)

Source: `private/reviews/emotional-register.md` (a close reading of pilot5 from day reading to journal). The register narrows mainly through structure: fear is the only feeling with machinery (nerve rolls, startle tells on every sheet, distress conditions), moods arrive as bare words with no weight, and opening recall is searched with the sky's text.

- **The goal:** the narrator describes what the resident's body senses; the resident writes the reaction and the feeling. Rolls still have to bite.
- **In this build:**
  - **Narrator, body not reaction** (drafts §11.1, §11.2). For the open points the Human chose by the goal rather than the option: **1B**, where a failed holding roll gives the physical jolt that hit the body and the resident plays the involuntary reaction; and **2B**, where conditions can be feelings across the full range when grounded in what the resident expressed.
  - **A failed roll follows the mood (S1):** the roll still takes the choice away for a moment, the body moves before the resident decides, but its direction follows the resident's mood and nature (a playful cat pounces, a sleepy one doesn't wake). Startle stays one direction among several. Code supplies the mood; Gemini words it (brief 7). *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §12.1.)*
  - **Comedy stays comic (S-1):** a natural 1 is a harmless comic mishap on an action roll. It can't become another resident's nerve trigger, and a roll a resident holds leaves no trace of threat. *(Done in [post-pilot-prompt-drafts.md](post-pilot-prompt-drafts.md) §12.2.)*
  - **Opening recall uses the mood (S6):** the opening memory search includes the rolled mood as well as the sky.
  - **First contact sees sensing lines, not reaction lines (S2):** tested as an approach if the sheets allow it without rewriting them.
  - **Moods with weight and conditions beyond distress (S5, the Human, 2026-12-17; drafts §13):** each mood has a frame and a light good-at/poor-at (`prompts/moods.toml`) that the Judge can apply like a condition's; each resident has its own body tell for every mood (`[mood_tells]` in the character sheets, written by Gemini and approved by the Human); the mood holds unless something genuinely moves the resident; nine standing conditions beyond distress. *(Moved from future work below.)*
  - **Conditions keep one owner, the narrator (the Human, 2026-12-17).** The growth chronicler's route for setting conditions stays off, as `resident-map-and-conditions-design.md` intends ("The Chronicler does not generate a second set of conditions after the episode"). `fond`, `drawn_to` and `tickled` become narrator conditions carried by `future_episodes` (brief 9).
  - **Examples and cues that make room for the wider register (brief 9):** a pleasant condition example in place of "steadied", mixed room-event examples, a wider journal `what_lingers`, cues for when a pleasant condition fits, and a heading for the standing conditions.
- **Future design work (flagged, not in this build):** machinery for emotional range beyond fear. That means roles, rolls or processes for other kinds of emotional encounter, such as delight, tenderness, mischief, boredom and absorption; the non-distress conditions and moods with weight above are now in this build; and a looser shape for the Diviner's open questions plus non-suspense turns (S7, with D2). Evaluation reads mood fidelity and convergence in the texts (report §4); classifiers only point to passages.

### 4.9 Results of Tests 1–5 and the D1a replay (read 2026-12-18)

Each was read against the B+C baseline by close reading, not counts; reviews in `private/reviews/` (`test1-g3.md`, `test2-g4.md`, `test3-g5.md`, `test4-g6.md`, `test5-g7a.md`, `d1a-diviner.md`). Single samples at the live temperatures.

- **Test 1 (G3), not adopted:** removing quoted forbidden forms changed the surface only. Laws kept their shape without "can"; open hunches moved from notes onto sheets.
- **Test 2 (G4), not adopted alone:** the tide-line framing changed nothing that was kept. It belongs with G6, where code fading plays the tide.
- **Test 3 (G5):** gemma judges shown/not shown well, but every verified quote came from the Diviner's plan, quotes were stored as experiences, and one bad check held the episode.
- **Test 4 (G6 on G5):** the record read better than baseline at every point. The bodies rule worked (the knot was never written), kind labels matched the approved reference, and everything that faded should have. Code fixes (checks fail soft, whole quote in retries, duplicate appends rejected) were rerun at both fade spans. Results and follow-up are in §4.10.
- **Test 5 (G7(a) + two-episode traits + promote):** the two-episode rule changed the sheets in kind (no one-night habits, no seed restatements); notes returned as open questions. The per-line check never happened (likely because confirming means retyping a line), so the recency labels stayed at "met once". Open: an attach operation for sheet lines; a world-hunch tag for notes.
- **D1a replay:** labels varied but happenings did not; gentle starts were turned back by either-or `what_it_leaves_open` questions. `kind` now comes before `name`; brief 11 asks Gemini about `what_it_leaves_open`, "strangely" in `what_begins`, and the kind examples. A fair D1a test needs a fresh multi-night run where the Diviner sees its own record.
- **Code faults found and fixed on main:** retry errors now name reply items by their own text (an "append[7]" message had led to an unrelated entry being overwritten), and a revise that copies another active entry is rejected.

### 4.10 Follow-up to the fixed replays

- **Replay scope.** `chronicle --passes world --reuse bc-baseline` runs both world passes over saved play and restores the skipped groups' applied state from each matching episode. Run the resident group for a resident-sheet test. Include the storyteller when its response to changing world history is part of the test. Use only as many consecutive episodes as the change needs. State the passes and expected GPU time before starting a live replay.
- **G5 and G6.** Both fixed fade runs applied all five episodes. A rejected quote could become an explicit `not_shown` and leave the other edits intact. The two-night default gives a continuation another chance when a check misses it. The one-night sample lost the porch mist sooner and still kept the silver strand because it revised the line with current evidence. The replay uses a saved Diviner, so the loop from tonight's world record into tomorrow's divination still needs a fresh run.
- **World entry checks.** Sky-only phenomena are rejected. Lasting changes may have a sky anchor. The near-duplicate check compares a proposed append to active entries across locations, logging close matches for review. The retry threshold of 0.92 and log threshold of 0.82 are provisional. Gemini brief 12 covers kind labels, retry phrasing and the framing of earlier Diviner accounts.
- **G11.** Consolidation can fold descriptions of the same form and overlapping knowledge within one place under the Gemini rules in drafts §17. It keeps earlier wording and evidence and preserves the place's identity. Exact spatial duplicates can be folded without a model call. The existing 25-form soft guide and the provisional 15-line guide per place use the same three-observation restart rule.
- **Open G7(a) design.** The point of attaching evidence is to let a later meeting support, complicate or change the resident's standing line without requiring a rewrite just to mark the encounter. A sheet line should carry a concise belief, trait or way of relating. The episode references and experiences belong in the ledger. The G7(a) prototype already derives a count and last-seen label from this history. Before extending it, set a prompt budget for evidence shown automatically, keep the recent and contradictory examples that bear on the current decision within that budget, and use episode lookup for details. Active notes and world records also need this budget where they currently expand citations. Test with a long synthetic history to verify context size and source lookup, then read a short resident replay to see whether the evidence actually changes what the Chronicler keeps or revises. Reconsider showing recency labels to residents once that works.

### 4.11 Section 17 build handoff

The [Section 17 build](post-pilot-prompt-drafts.md#17-brief-12-pass-2--diviner-separation-promotion-review-read-framing-and-leak-triage-sinks-handoff-for-codex) landed on `main` through `post-pilot-resumed`. Build commit `efde2a3` includes the Brief 12 labels, separate Diviner openings in both world prompts, revised promotion and resident sheet guidance, and `set_aside` reporting. Verification covered a dry run over saved Pilot 5 play and both measures commands against existing replay archives. All 512 automated tests passed again with fake callers at `88edea7`, which requires an explicit `set_aside` list.

**Live World Chronicler replay.** Both world passes applied on saved Pilot 5 Episodes 1–3 (`private/replays/section17-world`, reusing `g5g6-fixed-fade2` for the other groups). The summaries logged ten `set_aside` items outside the standing ledger. Episode 2 still stored the residents' huddle as a lasting world change and as a developing note. Episode 3 extended the note. The new Episode 2 thrum entry scored 0.897 against the original thrum, above the 0.82 logging threshold and below the 0.92 retry threshold. Both entries were active at the end of Episode 2. The older entry faded in Episode 3 after two unseen nights. The sole confirmed `shown` check, in Episode 3, quoted a line found only in the Diviner's opening. The prompt separates the sources, while the quote check still accepts the opening as part of the episode slice. No world note reached the three-episode promotion review threshold in this slice.

**Live Resident Chronicler replay.** All three episodes applied with 13 resident record calls, 13 resident growth runs, and zero contained failures (`private/replays/section17-resident`, reusing `g5g6-fixed-fade2` for the world and storyteller groups). The summaries held 18 `set_aside` items outside the standing ledger, with nine familiar reflexes and nine passing moments. Axolotl's tail-whips in Episodes 2 and 3 both went into `familiar_seed_reflex`. No `emergent_traits` were added. Inkblob's boiling and beading was set aside as a familiar reflex in Episode 1, then cited in Episode 2 as the new experience on `note-001`. That note became eligible for promotion and stayed active after Episode 3. Section 18.1 adds a replay check for whether the evidence that advances a trait note supports an acquired shift.

Six of seven new `world_knowledge` lines were single-night `"can"` laws. Four Inkblob→Octopus `ways` accumulated in two nights, including near-duplicates. The Axolotl, Inkblob, and Octopus sheets used first person, and the Jellyfish used `it` or `its` for other residents. An empty `relationship_updates` item created a blank Axolotl→Jellyfish relationship. Sections 18.1 and 18.2 specify belief framing, past-tense `ways`, text-free evidence attachment, person and pronoun rules, and a guard against blank relationships.

**Further live checks (recommended verification sequence).**
1. **Quick Diviner check for Brief 11 (`venus_replay.py diviner`, ~4–6 min):** Replay Episode 1 plus 1–2 gentler `--extra-day` readings on the clean pre-Episode-1 world to verify whether Brief 11 (`9a5173d`: `kind`-first, terrestrial `woven_into_the_cosmology`, non-binary `what_it_leaves_open`) widens happening scale and register before queueing any multi-hour run.
2. **Targeted World Chronicler follow-ups (now agreed in §4.13 / drafts §18.5–18.6, ~9 min with `--passes world`):** Close-read findings from `section17-world` were folded into Section 18: tightened conceptual `resident` anchor scope, Pass 1 `set_aside` read-only handoff to Pass 2, `near_duplicate_threshold` lowered to `0.88`, two-level schema ordering (`set_aside` first at top level; `gone_in` first inside `world_entries`), and replacing brittle verbatim `entry_checks` with `world_entries.attach_experience`.
3. **Fresh multi-night verification pilot (3–5 episodes from Episode 1):** Once the quick checks above look green, run a clean multi-night pilot with Waves 5a–5f, `[mood_tells]`, Brief 11, and Section 17 active together—the only way to evaluate emotional range, mood fidelity, and the Diviner ↔ world-record loop on non-`pilot5` state. Include the storyteller when checking how changed world history carries into prose.

### Leak triage

Read examples in context before changing what a Chronicler keeps.

1. Use `set_aside` for this episode's passing moments and material that belongs to another role. These notes are diagnostic and live in the episode's Chronicler summary. Retire an existing standing entry with the field's fade, remove, or quiet operation.
2. Give a recurring, useful pattern an explicit bucket or field when the story needs to carry it forward. A resident's world hunch is one design candidate.
3. Change how the sheet is rendered when the entry belongs there and its phrasing makes it sound like a fixed law or script. Present the resident's past responses and impressions as experiences it can draw on in the next episode.

Both `venus_measures.py report` and `compare` list the recorded notes verbatim by Chronicler role and bucket.

> **Diagnostic flags only—never pass/fail proof.** `venus_measures.py` uses narrow pattern counts (regexes, verb-tense heuristics, word frequencies, and `set_aside` tallies) to *point a reviewer toward passages worth reading*. Never treat a lower count as proof that an underlying creative or continuity problem is fixed, and never tune prompts just to push a metric down: models routinely satisfy a surface count while keeping the real failure intact (for example, Test 1 dropped `"can"` counts while preserving the same rigid one-night laws without the word `"can"`). Likewise, a high `set_aside` count can mean genuine discoveries are being discarded, while a low count can mean leaks moved elsewhere. Close reading of the actual generated texts and full inputs/outputs always governs.

### 4.12 Landscape and variety in Diviner happenings *(map & prompts applied; Section 20 Python plumbing ready for Codex)*

**Why the original 6-place map narrowed happenings.** Looking at the original `world/worldbuilding/seed.md` §5 and `places.toml` alongside the saved samples (Pilot 5, the chained D1a replay, and the later temperature samples), two structural biases pushed the Diviner back toward light, mist, rhythm, and silt even when prompts asked for variety:

1. **Every place pointed at the same Sky ↔ Lake axis.** All six starting places declared both `sky` and `lake_surface` in `places.toml`, and every description ended by pointing back at Venus, lake reflections, or deep bioluminescence. Zero zones were shielded from the sky or decoupled from the lake.
2. **Sparse local, non-cosmic processes and cool/uncanny baseline.** Place descriptions offered few ordinary physical processes (acoustics, drafts, moving fresh water, clutter, scents, small wild life) and almost no warm, playful, or restful outdoor homes for the non-distress moods and conditions added in §4.8 (`warmed`, `at_ease`, `sated`, `playful`, `giddy`, `tickled`, `charmed`, `fond`, `sleepy`, `bored`). **The Forest** had only one Pilot 5 centered happening (along the Porch edge) and zero in the chained D1a replay or temperature samples.
3. **Diviner schema order (`gemma-tuning-guide.md`).** `where` sat after `name`, all four `woven_*` strands, and `what_begins` in `HAPPENING_FIELDS`, so Gemma committed to a lake/light happening before choosing a location.

#### Agreed design & work split (approved 2026-12-18)
- **Applied in `world/` (Gemini):**
  - Enriched all **6 existing places** with grounded local non-cosmic processes while preserving canonical landmarks and visual-kit sightlines (`world/visual-kit/guides/settings.md`).
  - Expanded the map to **18 connected zones** documented with a **Mermaid connected graph** in `world/worldbuilding/seed.md` §5 and 100% symmetric adjacency + deliberate reach regimes in `world/worldbuilding/places.toml`:
    - *Mysterious / Atmospheric / Headland-Lake:* `The Deep`, `The Water's Surface`, `The Grotto` (sky-shielded slate cavern connected to Headland Bluff, Forest, Dock, Water's Surface, and a cold submerged crevice to The Deep; `lake_surface` + `deep_water`, zero `sky` reach), `The Headland Bluff`.
    - *Everyday / Homely-Comic / Moving Water:* `The Study`, `The Porch`, `The Dock`, `The Toolshed` (`reaches = []`, zero sky or lake), `The Woodland Creek` (connected to Forest, Clover Meadow, Warm Spring, Fern Fen, Dock; `sky (in_gaps)` only).
    - *Warm / Playful / Restful / Forest-Adjacent:* `The Overgrown Glasshouse` (`sky (through_window)` only), `The Garden Terrace`, `The Old Orchard`, `The Clover Meadow`, `The Warm Spring`, `The Root Hollow` (`reaches = []`), `The Fern Fen` (connected directly to both Forest and Woodland Creek), `The Lichen Stones`.
  - Updated starting `known_places` in `cat.toml`, `octopus.toml`, `inkblob.toml`, and `axolotl.toml` (plus Axolotl `whereabouts`) so residents begin with their familiar ring and discover deeper zones organically; `jellyfish.toml` and `anglerfish.toml` remain strictly isolated (zero topside/inland leaks).
- **Applied in `machinery/prompts/` (Gemini):**
  - Updated `prompts/roles/diviner-job.md` (local/enclosed sensing scope and place-grounded `where` wording; moving `where` before `name` lands atomically with Codex's `HAPPENING_FIELDS` schema change in Section 20) and added `[diviner_starting_places]` in `prompts/block-text.toml`.
- **Handed off to Codex ([post-pilot-prompt-drafts.md §20](post-pilot-prompt-drafts.md#20-412--diviner-landscape-where-second-schema-order-and-pre-diviner-starting-place-dice-handoff-for-codex)):**
  - Pre-Diviner starting-location dice roll (`rules/dice.toml` `[starting_places]` with `count = 1`, `cooldown_episodes = 2`, `default_weight = 1`; `Dice.starting_places()`) — can build standalone after Section 18 or alongside Section 19's D3 pre-Diviner rolls.
  - `HAPPENING_FIELDS` order (`kind` → `where` → `name` ...) with `where` constrained to `enum: places`, `recent_starting_places()` ledger cooldown lookup, optional `diviner_starting_places` context block, `checks["rolled_places"]`, and `--worldbuilding` / `--rolled-places` / `--seed` flags on `venus_replay.py divine`.
  - Automated map integrity tests (1:1 `seed.md` ↔ `places.toml` sync, symmetric `neighbours`, BFS connectivity, reach validation, extended leak tests) plus dice/diviner/replay unit tests.

**Build status (2026-12-18):** Section 20 is built with Gemini's §21.2 budget sentence. It passes 614 tests with fake callers.
- Replay flags live on `venus_replay.py diviner` (there is no `divine` subcommand): `--worldbuilding`, `--rolled-places` and `--seed`.
- Phase and weather are rolled before starting places, so they match across variants.
- The rolled count is capped at six.
- The enriched six-place fixture is at `private/fixtures/enriched-6/`, built by `private/fixtures/build_enriched_6.py`.
- Known confound for the six-place variants: the Diviner job and the rolled-sky line name sheltered places from the 18-place map as examples (the Toolshed, the Grotto, the Overgrown Glasshouse, the Root Hollow).

#### Controlled 4-way replay matrix (for later live evaluation)
Once Section 20 lands, compare variants with `--worldbuilding` and `--rolled-places 0|1` on `venus_replay.py divine`. Use the same phase and starting weather for each matched episode across variants and verify those values in the replay diagnostics. Read the directly reached places as well as where each happening starts. Equivalent vantage points can share sensory text and keep their direct Catching opportunities.

1. **Baseline 6 places** (`pilot5` rebuilt world, `--rolled-places 0`).
2. **First test — Enriched 6 places alone** (changing only place descriptions via the saved 6-place enriched fixture, `--rolled-places 0`).
3. **Separate dice test on original 6 places** (`pilot5` rebuilt world, `--rolled-places 1`).
4. **Expanded 18-place map (`--rolled-places 0` vs `--rolled-places 1`)** — read where each happening centers, whether its physical action depends on that place's local materials/processes, how `how_it_can_be_sensed` travels through `places.toml` reaches, and whether emotional/register range widens beyond eerie suspense.

### 4.13 Section 18 Codex handoff, duration boundary, queued reviews, and run-readiness pointers

See [docs/gemma-tuning-guide.md](gemma-tuning-guide.md) for the consolidated empirical rules behind these changes, and [post-pilot-prompt-drafts.md §18](post-pilot-prompt-drafts.md#18-completing-brief-12-world_hunch--belief-framing-multinatural-situated-diviner-g7a-attach_experience--evidence-budget-and-pass-2-mysteries-handoff-for-codex) for all verbatim Gemma-facing prompt text.

#### Section 18 build scope (agreed, ready for Codex)
1. **Resident `world_hunch` note tag + `world_knowledge` belief framing + `ways` past-tense alignment (§18.1, completing Brief 12 §2):** Adds `"world_hunch"` to resident `developing_notes` `related_fields` (with 2-episode eligibility review into `world_knowledge` as a lived belief) and aligns the `world_knowledge` and `ways` field bullets with the past-tense rule.
2. **Text-free `attach_experience` for resident sheet lines + evidence prompt budget (§18.2, G7(a)):** Adds `attach_experience` / `ways_attach_experience` so confirming a line never requires retyping it; caps auto-shown inline experiences per entry (`[continuity] max_inline_experiences = 3` plus revision highlights, full trail kept on disk for `lookup_episodes`), verified with a 50-episode synthetic history test. Recency labels stay hidden from residents until a replay confirms counts move.
3. **Mode-switched situated framing for prior Diviner output (§18.3, completing Brief 12 §1):** Adds `prompts/shared/prior-diviner-multinatural.md` and `prior-diviner-situated-knowledge.md` to `diviner.system`, `narrator.system`, `chronicler.record.world`, and `chronicler.growth.world`.
4. **World Pass 2 recently-faded-entries feed + anti-purpose `open_mysteries` wording (§18.4):** Passes tonight's faded world entries (both Pass 1 fades and G6 code fades) into Pass 2 and steers mysteries away from 1-for-1 shadowing and assumed design/purpose.
5. **`section17-world` follow-ups, two-level schema order & `gone_in` physical-duration routing (§18.5):** Lowers `[world_entries] near_duplicate_threshold` from `0.92` to `0.88`, passes Pass 1's same-episode `set_aside` items read-only into Pass 2, tightens the `resident` anchor rule conceptually against resident bodies/contact, puts `set_aside` first at the top level across all three Chronicler schemas, adds verify-step `set_aside` deduplication guidance, and replaces Pass 1's `kind` + `fade_after_unseen` with entry-first `gone_in` (`seconds_or_minutes` | `by_dawn` | `a_few_nights` | `until_changed`)—auto-routing `seconds_or_minutes` and `by_dawn` appends into `set_aside` (`passing_moment`) because `section17-world` showed momentary window sheen and the Ep 2 knot still landing in `lasting_change` even with `set_aside` active.
6. **G5 Path B — replacing verbatim `entry_checks` with `world_entries.attach_experience` (§18.6):** Drops brittle verbatim substring quote checking from Pass 1 and replaces it with text-free `world_entries.attach_experience` (mirroring §18.2) so confirmations stay in the chronicler's own past-tense voice, unseen phenomena fade cleanly when left untouched, and raw Diviner `"begins to..."` sentences stop polluting world history.

**Build status (2026-12-18):** Section 18 is built with Gemini's §21.1 and §21.3–21.5 wording (Brief 13). It passes 537 tests with fake callers; live replays are queued. Some retries reuse wording already in the repo, as Brief 13 Part C confirmed:
- `gone_in` on a revise reuses the §18.5 `fade` sentence.
- A note mixing tags reuses §18.1's "never combine" words.
- `attach_experience` uses the shared numbered-target messages.

Live runs refuse to start while any `PENDING-GEMINI` placeholder remains in `prompts/`.

#### Physical duration vs. subjective salience (design boundary)
- **`gone_in` applies strictly to `world_entries` (World Pass 1).** World entries track whether a physical alteration or phenomenon is still sitting in the lakeside world on a later night.
- **Never apply physical-duration filtering to resident sheets or `developing_notes`.** A 3-second flash, startle, or unexpected kindness can vanish physically (`seconds_or_minutes` in Pass 1) while legitimately shifting a resident's `regard`, sparking a `world_hunch` or `relationship_updates` developing note, adding a lived belief in `world_knowledge`, updating `known_places`, or adding a learned shape to the Inkblob's `form_vocabulary`.
- **Lifecycle by layer:**
  - `world_entries`: physical persistence (`gone_in` → auto-`set_aside`, code-faded phenomenon, or `until_changed`).
  - Resident standing fields (`world_knowledge`, `known_places`, `regard`, `ways`, `form_vocabulary`): immediate subjective salience allowed even from one brief night—kept fluid by belief framing, past tense, §17.5 read framing, and `attach_experience`/`revise`/`remove`.
  - Resident `developing_notes` (`emergent_traits`, `world_hunch`, `relationship_updates`): recurrence across episodes (1 night starts a note; 2+ distinct episodes marks it eligible for review; never auto-expired by physical duration so a note from Ep 2 can wake back up on Ep 5).
  - World Pass 2 (`open_mysteries`, `world_developing_notes`, `emerging_themes`): story/motif recurrence (3+ episodes for themes; mysteries fade when spent or when their underlying `world_entry` fades, though a passing moment may still leave a wider open question).

#### Section 19 build scope (agreed, drafted in [post-pilot-prompt-drafts.md §19](post-pilot-prompt-drafts.md#19-wider-emotion-happening-turns-code-applied-turn-effects-time-of-day--rolled-sky-weather-and-small-narrator-cleanups-d2--c5--d3--c6--handoff-for-codex), ready for Codex)
- **§19.1 — D2 + C5 (wider-emotion happening turns + code-applied turn effects + G6 lingering wiring):** Expands `rules/dice.toml` `[turns]` to 16 turns (renaming `"lingers past dawn"` → `"lingers into the next night"`, adding `"offers itself"`, `"plays along"`, `"warms"`, `"becomes ordinary"`, `"gets in the way"`, `"is shared"`), prevents consecutive repeats on one happening, re-rolls resident-directed turns when unattended, enforces place-set / `edge_only` / `still_active` in code, and grants +1 unseen-night grace on G6 phenomena from lingering happenings. The `answers` turn uses the happening's established physical route. Test a local Forest happening and a lake-carried happening with the same origin.
- **§19.2 — D3 (time of day + rolled sky weather):** Rolls one episode phase (`sunset` → `dawn`, weighted toward evening and tilted toward `deep_night`/`predawn` by the existing late-night flag—never PC clock times) plus one anti-repeat starting sky weather before the Diviner runs, passes the same rolled sky/phase to the Diviner, Narrator, Residents, and Storyteller, and lets `venus_message` be `null` on `deep_night` episodes when Venus is below the horizon. *(Can be bundled cleanly with Section 20's pre-Diviner starting-place dice.)*
- **§19.3 — C6 (small narrator & transcript cleanups):** Logs dropped cross-place Judge exchange proposals (`rejected_judge_exchanges`) and displays canonical `resolved_place` for core housemates as well as supporting cast in transcript headers.

**Build status (2026-12-18):** Section 19 is built with Gemini's §21.6–21.8 wording and passes 594 tests with fake callers. Interpretations made in code:
- A turn that needs a destination is re-rolled when none qualifies.
- A resident-directed turn is re-rolled when nobody engaged with the happening (engaged means a positive Judge focus rating or an accepted exchange on it).
- `reveals` keeps the current places and restores full sensing at the origin.
- When the narrator leaves out a required place, code reuses that place's earlier sensing text, or the origin's `edge` text for a newly added place, and logs it in `rejected_happening_updates`.
- Linger grace goes to an `a_few_nights` entry whose place overlaps the lingering happening's final places.
- A mixed-place Judge exchange keeps its largest same-place group of two or more and logs the rest.

Replays of saved pilot5 episodes roll the phase and weather from the episode seed; the saved sky prose predates the roll, and the diagnostics say so.


#### Queued verification & post-pilot assessment checklist
1. **Section 18 selective replays (`venus_replay.py chronicle`):**
   - World passes (`--passes world --reuse bc-baseline --embed-world-entries`, Ep 1–5): verify `gone_in` sorts wakes/sparks/sheen into `seconds_or_minutes`/`by_dawn`, keeps pebbles/seedling in `until_changed`, keeps the knot out via tightened `resident` anchors, uses `attach_experience` cleanly without false confirmations of absent entries, checks `0.88` near-duplicate threshold, and confirms Pass 2 fades spent mysteries when shown Pass 1's fades and `set_aside`.
   - Resident passes (`--passes resident --reuse bc-baseline`, Ep 1–5): verify `world_hunch` routing, `attach_experience` advancing recency counts off `"met once"`, and `familiar_seed_reflex` routing. Compare a familiar reflex alone with one that accompanies a concrete acquired shift. Check whether the latter supplies the evidence that advances a trait note. Run a synthetic Episode 6 probe with a genuine two-episode habit note to verify resident `promote`.
2. **Fresh multi-night closed-loop pilot (3–5 sequential episodes, live Diviner + Narrator + Chroniclers):** Tests the real feedback loops that saved-output replays cannot observe (Diviner ↔ World Record loop, Brief 11 + Section 18 Diviner range, Wave 5 emotional-register play).
3. **Mandatory post-pilot review (agents must explicitly assess whether these deferred levers are still needed or can be closed):**
   - **D1b (code-rolled happening kind/ingredient):** Still needed if fresh multi-night Diviner runs with Brief 11 + Section 18 (+ map updates) continue producing mostly eerie happenings; close if range is healthy.
   - **Widening `prompts/venus-currents.md`:** Still needed if gentle/playful days still arrive at the Diviner framed heavily as strain/barriers; close if day readings reflect ease and play accurately.
   - **G5 Option B (separate narrow confirmation call for World Pass 1):** **Activated in [post-pilot-prompt-drafts.md §22](post-pilot-prompt-drafts.md#22-surgical-s18-world-fixes--narrow-world-presence-check-g5-option-b--real-question-mysteries-handoff-for-codex)** after `private/reviews/s18-world.md` showed World Pass 1 falsely confirming absent phenomena and even renewing ended ones (*"fell silent"*, *"subsided"*) via `world_entries.attach_experience`, dropping G6 code fades to 0. Paired in §22 with eliciting real questions structurally via `"question"` on Pass 2 `open_mysteries`. Keep Resident Growth's `attach_experience` (`s18-resident` Ep 1–3 showed 0 `"can"` laws, strong in-voice `world_hunch` routing, and clean pronoun/shell fixes).
- **Section 23 targeted polish ([post-pilot-prompt-drafts.md §23](post-pilot-prompt-drafts.md#23-targeted-s18-resident--s20-diviner-fixes-handoff-for-codex)):** Follow-up handoff from `s18-resident` (Ep 1–3) and `s20-m1` / `s20-m4` Ep 1: (1) code-driven shared reach expansion across `places.toml` (`sky`, `lake_surface`, `deep_water`, `woodland_air`, `freshwater`) in Diviner + Narrator (with edge-only protection for `The Deep` and automatic stripping of `"nothing is perceptible"` / `"edge": "null"` placeholder rows), (2) structural + prompt protection keeping `world_knowledge.attach_experience` off untouched starting home facts, (3) schema + prompt reordering of `developing_notes` (`append_experience` before `start`) in both Resident and World Growth so threads deepen instead of splitting, and (4) `weather_clear_crisp` + non-binary `what_it_leaves_open` Diviner wording.
   - **Showing recency labels to residents:** Re-evaluate only if Section 18's resident replay proves `attach_experience` reliably moves counts off `"met once"`.

#### Run-readiness pointers (before live canonical episodes)
- **Controlled Drift reader:** Verified live (`9cae029` UTF-8 pipe fix; 452/452 tasks returned with change dates). Blocker closed.
- **Canonical resident-map migration:** Conservative preview generated for all 6 canonical `world/` character sheets in `private/resident-map-migration-preview/REVIEW.md` (place names only; ready for owner review + `--apply` before any real `--apply` episode).
- **Windows AC idle sleep:** Verified currently set to 10 minutes (`600s`) on AC. Run `powercfg /change standby-timeout-ac 0` during long unattended Ollama runs (restore `... 10` afterward)—or add an optional `SetThreadExecutionState` keep-awake guard in `tools/venus_pilot.py`.
