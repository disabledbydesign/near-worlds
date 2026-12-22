# Multinatural Storyteller — Design & Implementation Plan

**Status:** Design agreed with the Human (2026-12-21). **Not yet built.** Written down well ahead of implementation; see **Pre-Implementation Research (exact-assembly)** below before coding begins.

**Related docs:** [story-machinery.md](story-machinery.md) · [storyteller-craft-research.md](storyteller-craft-research.md) · [diviner-continuity-and-multinaturalism-plan.md](diviner-continuity-and-multinaturalism-plan.md) · [gemma-tuning-guide.md](gemma-tuning-guide.md) · [pilot7-build-plan.md](pilot7-build-plan.md)

---

## 1. Goal & Motivation

Redesign the Storyteller from a single-episode, omniscient third-person summary (`chronicler.story`) into a **perspectival, multi-episode literary weaver** built for a multinatural world (the Human's 2026-12-15 idea in [story-machinery.md](story-machinery.md)):

1. **One resident's reality at a time, rotating across episodes:** Each installment inhabits **one resident's sealed world** in **close first person (`I`)**, written in that creature's own voice, cadence, and sensory horizon. It never collapses divergent multinatural realities into a single neutral narrator and never leaks another creature's private thoughts, journals, or unseen happenings.
2. **Build around verbatim resident output ("copy-paste, not retype"):** Close reading of `pilot6` showed that residents' raw turn outputs and journals are already vivid, distinct, and deeply embodied—whereas the old omniscient Storyteller flattened every voice into generic summary prose. Code extracts verbatim resident passages into a flat, ID-referenced **Passage Bank**, and the Storyteller weaves **1–2 unhurried paragraphs** around those passages by ID rather than reauthoring them from scratch. Light copy-editing (fixing a companion `"It"` → `"they"`, smoothing a seam, trimming a redundant status clause) is welcome; **flattening or paraphrasing away a resident's voice is what the machinery prevents.**
3. **Multi-episode catch-up with deliberate revisits:** Starting at Episode 3 (`start_at_episode = 3`, configurable), each POV turn picks up right after that resident's last account (`last_pov_episode + 1 .. current_episode`). Supporting and rarer residents accumulate active episodes until they reach `min_untold = 2` (configurable), while ultra-rare Deep visitors like the Anglerfish can attach a short closing **Deep Coda** vignette immediately after an active appearance while still below `min_untold`. A lightweight **Storyteller Ledger** plus code-computed `happening_id` and co-presence overlaps tell the Curator what readers already saw, so an earlier shared scene is replayed **only when seeing it through this resident's vantage adds something new or is needed for the reader to follow narrative continuity**.
4. **Structured multi-pass craft for `gemma4:26b`:** Assume Gemma will produce rushed, superficial prose if asked to narrate a multi-episode arc in one shot. Break the work into focused passes:
   - **Pass 1 — Curator & Scene Planner** (with resident-scoped `lookup_episodes`)
   - **Pass 2 — Dedicated Per-Scene Weaver** (1 call per scene, writing only the weave around that scene's chosen passage IDs)
   - **Pass 3 — Seam, Depth & Light-Edit Polish + Ledger Metadata** (toggleable for clean A/B testing on `pilot6`)
5. **Dedicated episode output directory & Storyboard boundary:** Write finished installments to `<episodes_dir>/NNNN-<pov>-<slug>/` (`story.md` + structured `story.json` with segment provenance and POV/place/happening metadata), landing automatically in `private/pilot/<name>/world/episodes/` during pilots and `world/episodes/` in canon. Keep 240×135 GIF staging strictly in a separate future **Storyboard agent** so pixel-art constraints never dilute prose craft.

---

## 2. Pre-Implementation Research Required

> [!IMPORTANT]
> **Research exact-assembly before building the splicer:** Check the separate exact-assembly tooling (not yet reviewed in this workspace) for deterministic copy-pasting, passage-splicing, or light-edit verification utilities that can be adapted here (respecting `AGENTS.md`: check licences if applicable and keep unrelated project details/local paths out of this repository). See also the companion research synthesis and Semantic Scholar follow-ups in [storyteller-craft-research.md](storyteller-craft-research.md).

---

## 3. Empirical Diagnosis from `pilot6` (What the Storyteller Actually Needs to Do)

Inspecting full archived resident records in `pilot6` (`ledger.json` → `continuity.residents.<id>.episodes[]`) established what the raw outputs already provide and the six concrete jobs raw outputs cannot do alone:

**Already strong in raw outputs (do not reauthor or flatten):**
- Distinct embodied voice (`cat`'s clipped agility, `jellyfish`'s luminous lyricism, `inkblob`'s liquid vulnerability, `octopus`'s mineral method).
- Rich sensory interiority (`my_opening`, `how_i_read_it`, `why`, `journal.entry`, `journal.what_lingers`).
- Concrete physical gestures—both the resident's own (`what_i_do`) and visible companion movements (`exchange.what_they_did`).
- Compact size once cleaned: raw `resident_episode_transcript` runs 65–137 KB/episode only because it embeds the 30 KB system prompt and turn recaps; stripping prompt boilerplate yields **~4–7 KB (~1,000–1,800 tokens) per episode**, so a 3-episode catch-up is only ~4–5K tokens.

**Six concrete jobs the Storyteller must perform beyond raw resident output:**
1. **Prune turn-loop redundancy.** Raw play repeats mood/condition scaffolding across Opening and consecutive rounds, echoes `what_i_do` inside `outcome`, and retells the episode again in `journal`.
2. **Reconcile intention (`what_i_do`) with dice resolution (`outcome` and `holding_reaction`).** `what_i_do` is an attempt before dice roll; when a roll misses, goes partway, or a failed Holding check triggers a sudden bodily jolt, the Storyteller must fold attempt + actual result into one continuous lived beat rather than pasting both verbatim.
3. **Unify four incompatible grammatical registers inside one resident's transcript:**
   - Live resident turns (`my_opening`, `how_i_read_it`, `why`, `what_i_do`, `meanwhile`): **1st-person present** (`I`)
   - Narrator body-translated `notices`: **impersonal sensory present**
   - Narrator `exchange.what_they_did`: **3rd-person present/past**
   - Narrator `outcome` & `resident_happening_views`: **2nd-person present** (`You`)
   - Resident `journal`: **1st-person past** (`I`)
4. **Stage setting, sky/weather, companions' visible movements, and cross-episode time passage** by drawing directly on the Narrator's sealed outputs for that resident alongside existing resident context blocks (`places_for_resident`, `character_known_others`, `sky_weather`, `departures_seen`, `room_events`).
5. **Curate across episodes & handle multinatural revisits** using the Storyteller Ledger and deterministic overlap flags.
6. **Light copy-editing & canon hygiene** (e.g., smoothing pronoun slips like `"It"` → `"they"` for other creatures, ensuring non-verbal boundaries, keeping dates/clock times/meta words out).

---

## 4. Agreed Design Decisions

1. **Person & voice:** Close first person (`I`) written in the POV resident's own `[personality].voice` and sensory horizon, keeping live present-tense turns in present-tense action scenes and placing past-tense `journal` passages naturally in quiet retrospective closing/reflection scenes (avoiding tense clashes mid-paragraph).
2. **Copy-paste + narrow light copy-editing (anti-flattening, not rigid absolutism):**
   - Models place verbatim resident passages via `{"kind": "quote", "passage_id": "..."}` so Python splices exact original text by default.
   - Narrow, surgical copy-edits on a quoted passage (such as changing a companion pronoun `"It"` → `"they"`, adjusting a single opening word/punctuation mark at a seam, or dropping a duplicated mood sentence) are permitted through an explicit, structured `quote_edits` field (`[{"passage_id", "find", "replace", "why"}]`)—**logged beside the original text in `story.json`** and bounded by code (e.g., max edit ratio / exact substring `find` match) so Gemma can edit cleanly without ever being able to paraphrase or flatten a whole passage.
3. **POV rotation, `start_at_episode`, `min_untold`, and Anglerfish Deep Coda:**
   - **Code selects POV deterministically** (never an LLM selector, avoiding `gemma4:26b`'s character gravity wells).
   - **`start_at_episode = 3`** (editable in `config.toml`): Episodes 1–2 accumulate silently in `ledger.json`, so Installment 1 begins at Episode 3 with multi-episode arcs ready immediately.
   - **`min_untold = 2`** (editable in `config.toml`): Supporting/rarer residents (`axolotl`, `jellyfish`, `anglerfish`, newcomers) become eligible once they have at least `min_untold` untold active episodes and are active in the current episode.
   - **Fairness across core, frequent supporting, and rare supporting cast:** Because a supporting resident can occasionally appear every episode (in `pilot6`, Axolotl appeared 5/5 episodes while Jellyfish appeared 2/5 and Anglerfish 1/5), supporting residents must **not** unconditionally cut ahead of the core trio every 2 nights. Instead, rotation balances `prior_installments` fairly (everyone eligible with fewer turns goes before anyone takes another turn), with core-first opening on ties and a **rare-window boost** only for genuinely infrequent visitors (active in `< 50%` of episodes since their last POV, like Jellyfish at Ep 5) when they are active right now and `>= min_untold`.
   - **Anglerfish Deep Coda (`coda_enabled = true`, `coda_residents = ["anglerfish"]`):** When a coda resident is active in the current episode and still below `min_untold`, attach a short 1-scene Deep vignette after a clean divider at the end of that episode's installment (marking that episode told so it isn't repeated). Toggleable off to wait for `min_untold` instead.
4. **Mode-aware framing (`multinatural` vs. `situated_knowledge`):** Both modes share the same rotating single-resident close-first-person architecture, with mode-specific guidance isolated in conditional context blocks (`storyteller-mode-multinatural.md` vs. `storyteller-mode-situated-knowledge.md`, never hardcoded inside shared weave prompts) so mode switches between episodes stay clean and coherent.
5. **Replay / revisit rule:** Replay an earlier moment already shown through another resident's POV **only when** (a) seeing it from this resident's vantage adds something new (a multinatural divergence, misreading, or unseen feeling), **or** (b) it is needed for the reader to follow this resident's narrative continuity. Otherwise compress to a brief bridge or skip.
6. **Adapting craft from the old `chronicler-story-job.md`:** Archive `prompts/roles/chronicler-story-job.md` (keeping read-only compatibility in `venus_replay.py` and `review_pilot.py` for saved `pilot5`/`pilot6` runs), while carrying forward what worked:
   - Unhurried, tactile quiet short fiction; crossing physically into a place's light, water, temperature, and solitude when changing settings.
   - Strict cause-and-effect order (an action caused by a sound follows that sound) and exact physical gestures on the page.
   - Keeping Venus, the Deep glow, and open mysteries strange and unsettled (neither villains nor simple guides).
   - Ending on the last concrete thing the creature sees, hears, or feels as the lakeside settles.
   - Dropping omniscient multi-room jumping, offstage unvisited happenings, single-shot 7–11 paragraph compression, and quoted banned clichés (per `gemma-tuning-guide.md`).
7. **Storyboard / GIF separation & zero-cost per-scene metadata:** Leave GIF beat selection and staging to a separate future Storyboard agent; the Storyteller emits only prose + clean structured metadata (`title`, `pov_resident`, `episodes_covered`, `places_visited`, `happenings_shown`, `reader_summary`, `perspective_mode`, plus **per-scene** `{episode, place, time_of_day, sky_weather, mood, companions}` computed directly by code in `story.json` to bridge smoothly into `world/visual-kit/catalog.json`).
8. **Craft refinements from [storyteller-craft-research.md](storyteller-craft-research.md):**
   - **Shared outward hinge (`outward_hinge`):** Record one recognizable concrete outward cue on each `happenings_shown` entry (from `room_events`, `what_they_did`, or `sky_weather`) so when a later POV revisits the same moment, Pass 2 drops that hinge naturally onto the page—letting the reader *feel* the multinatural collision without clunky flashback labels.
   - **Explicit dusk-to-dusk thresholds:** Code flags `new_episode_threshold = true` whenever consecutive scenes cross into a later episode, signaling Pass 2's `lead_in` to cross into the new sky/light/temperature and using `* * *` between episodes vs. a plain blank line within one episode.
   - **Selective journal residue & quiet-arc grace:** Treat `journal` passages as selective interior residue (often just `what_lingers` or a single paragraph that voices something live turns didn't), not automatic episode recaps—and explicitly welcome 1–2 scene quiet vignettes (and Genette-style *iterative* bridges across calm nights) as complete installments (`seed.md` §7).
   - **Anti-drift microscopic Pass 3 & title memory:** Pass 3 never does holistic "make it better" polishing (which triggers LLM-on-LLM stylistic drift); it performs strictly targeted seam, anti-wrap-up, and pronoun checks, and sees the last ~5 installment titles to avoid repetitive title templates.

---

## 5. Architecture Overview

```mermaid
flowchart TD
    LED["ledger.json<br/>continuity.residents[pov].episodes[]<br/>+ storyteller ledger"] --> SCHED["POV Scheduler (Python)<br/>start_at_episode=3, min_untold=2<br/>Core round-robin + Supporting queue"]
    SCHED -->|"ep < start_at_episode"| SKIP["No installment yet<br/>(world & resident canon apply normally)"]
    SCHED -->|"chosen POV + untold eps"| BANK["Passage Bank & Overlap Builder (Python)<br/>Strips prompt boilerplate -> ~1.5K tok/ep<br/>Flat passage_ids + Narrator context + dice flags<br/>+ deterministic happening_id / exchange overlaps"]

    BANK --> P1["Pass 1: storyteller.curate<br/>Curator & Scene Planner<br/>(resident-scoped lookup_episodes loop)<br/>Decides full_scene / brief_bridge / skip<br/>Selects ordered verbatim_ids per scene"]
    P1 -->|"2-5 scenes + ordered verbatim_ids"| P2["Pass 2: storyteller.weave<br/>1 dedicated call per scene<br/>Code pre-places verbatim anchors;<br/>model fills optional 1-2 paragraph weave slots"]
    P2 -->|"deterministic Python splice"| SPLICE["Code Splicer & Validator<br/>Injects exact verbatim text into skeleton<br/>Verifies non-empty weaves, no dates/meta"]
    SPLICE --> P3["Pass 3: storyteller.polish (toggleable)<br/>Refines weave seams/depth + optional narrow<br/>diff-logged quote_edits (pronouns/seam only)<br/>Outputs title + reader_summary + happenings_shown"]
    P3 --> CODA["Optional Deep Coda (Anglerfish)<br/>1-scene weave+quote vignette if active & below min_untold"]
    CODA --> OUT["Save Installment<br/>episodes/NNNN-pov-slug/story.md + story.json<br/>+ update ledger['storyteller']<br/>+ save all prompts/replies in chronicler/"]
```

---

## 6. Detailed Technical Specifications

### 6.1 Configuration (`config.toml` & `tools/config.py`)

Add `[storyteller]` to `config.toml` and a validated `storyteller_settings()` helper to `tools/config.py`:

```toml
# Rotating single-resident POV Storyteller (tools/venus_storyteller.py).
[storyteller]
start_at_episode = 3
min_untold = 2
core_residents = ["cat", "octopus", "inkblob"]
coda_enabled = true
coda_residents = ["anglerfish"]
polish_pass = true
recent_ledger_installments = 4
max_lookup_rounds = 2
# Maximum fraction of characters a narrow quote_edit may alter in one passage (prevents flattening).
max_quote_edit_ratio = 0.20
```

### 6.2 Storyteller Ledger (`ledger.json["storyteller"]`)

Initialized lazily when absent so existing ledgers remain valid:

```json
{
  "next_installment": 1,
  "last_pov_episode": {
    "cat": 0,
    "octopus": 0,
    "inkblob": 0
  },
  "core_turn_order": ["cat", "octopus", "inkblob"],
  "installments": [
    {
      "installment": 1,
      "episode": 3,
      "pov_resident": "cat",
      "pov_name": "The Cat",
      "episodes_covered": [1, 2, 3],
      "lookup_episodes_used": [],
      "title": "Moths Under the Varnish",
      "folder": "0001-cat-moths-under-the-varnish",
      "perspective_mode": "multinatural",
      "places_visited": ["The Study", "The Porch"],
      "companions_seen": ["inkblob", "octopus"],
      "happenings_shown": [
        {
          "happening_id": "episode-001/happening-3",
          "name": "the flickering glow",
          "outward_hinge": "Uneven glints pulsing across the Study windowsill beside the potted seedling.",
          "how_it_appeared": "Sharp needles of light on the windowsill, like moths trapped under varnish."
        }
      ],
      "reader_summary": "Two to three plain sentences summarizing what this installment showed the reader from The Cat's vantage.",
      "coda": null
    }
  ]
}
```

### 6.3 Core Module (`tools/venus_storyteller.py`)

#### A. Deterministic POV Scheduler (`select_pov`)
1. If `episode_num < settings["start_at_episode"]`: return `None`.
2. For each known resident, compute:
   - `untold` = episode numbers `e` in `continuity.residents[rid].episodes` with `e > last_pov_episode.get(rid, 0)` (excluding episodes already told in a Coda).
   - `prior_count` = number of full POV installments this resident has already had.
   - `presence_rate` = `len(untold) / max(1, episode_num - last_pov_episode.get(rid, 0))` (distinguishes genuinely rare visitors like Jellyfish at `2/5 = 0.40` from frequent visitors like Axolotl at `5/5 = 1.0`).
3. **Eligible pool:** Residents **active in `episode_num`** with `len(untold) >= settings["min_untold"]`. (If none qualify, fall back to active `core_residents` with non-empty `untold`.)
4. **Fair selection (prevents frequent supporting cast from starving the core trio):**
   - **Rare-window check:** If an eligible non-core resident has `presence_rate < 0.50` AND `prior_count <= min(prior_count among active eligible core residents)`, select them while their rare active window is open (tie-break: lowest `prior_count` → earliest untold episode → slug).
   - **Otherwise fair balance:** Rank eligible active residents by `(prior_count ascending, -len(untold), is_not_core, core_turn_order_index, slug)` and rotate chosen core residents to the back of `core_turn_order`.
   - *Trace on `pilot6` (Eps 1–5):* Ep 1–2 skipped → **Ep 3: Cat** (`[1..3]`, core-first tie-break over Axolotl) + **Anglerfish Ep 3 Deep Coda** → **Ep 4: Octopus** (`[1..4]`) → **Ep 5: Jellyfish** (`[2, 5]`, rare window `0.40 < 0.50`, 0 prior) → (on a hypothetical Ep 6–7: Inkblob, then Axolotl, before anyone takes a 2nd turn).
5. **Deep Coda check:** If `coda_enabled`, check whether any resident in `coda_residents` (not already selected as main POV) is **active in `episode_num`**, has `1 <= len(untold) < settings["min_untold"]`, and has not yet been shown for `episode_num`. If so, schedule a 1-scene closing coda vignette and update their `last_pov_episode` upon success.

#### B. Sealed Passage Bank, Narrator Context & Archive Compatibility (`build_passage_bank`)
Reads **strictly** from `continuity.residents[pov_id].episodes` (and current episode's roll outcomes for `pov_id` only), stripping all prompt boilerplate.

**Where each supporting field comes from (verified against `pilot6` `ledger.json`):**
- **Going forward (additive, backward-compatible):** `_resident_history_record` snapshots a compact structured `storyteller_facts` block on each new resident episode record in `ledger.json` (sky/phase, `departures_seen` + `parting_gestures`, per-round `place_perceived`, `holding_reaction`, roll-interrupted flags, local `room_events`, and structured exchange beats).
- **Backward compatibility for saved pilots (`pilot5`/`pilot6`):** When `storyteller_facts` is absent on an older archived episode, `build_passage_bank` parses the already-archived Narrator lines directly from `resident_episode_transcript` (`opening.input`, `round.input`, `exchange.input`, `outcome`, `notices`, `journal`), pulls resident-safe sky/phase fields (`time_of_day`, `sky_weather`, `venus_visible`, `venus_message`) from `continuity.world.episodes[ep].details.divination`, and reads current-episode roll flags from `episode.json` if present—so `pilot6` replays work immediately without any ledger migration.

- **Other agents' blocks reused (single source of truth):**
  - `resident.system` blocks (`character_self`, `character_personality` including `[personality].voice`, `character_body_vocab`, `character_known_others`, `resident_story_so_far`, `seed_vibe_tone`, `seed_tone_guardrails`, `places_for_resident` / `places_for_anglerfish`, `seed_lakeside_environment`, `seed_sky_deep_conversation`, `resident_mode_*`)
  - `narrator` outputs for `pov_id` (`first_contact` notices, `exchange` visible gestures, `resolve` outcomes/`holding_reaction`/`room_events`/`resident_happening_views`, `parting` gestures, `navigation` perceived places)
  - Resident-safe sky/phase fields only (never `episode_weave`, host-PC `carries`, unseen happenings, or other residents' inner lives)

- **Flat Passage Bank (`passages: dict[str, Passage]`):**
  - `ep{N}-open` — `my_opening` (`tense="present"`, `kind="opening"`)
  - `ep{N}-r{R}-read-{K}` — `how_i_read_it`; `ep{N}-r{R}-felt-{K}` — `why` (`tense="present"`)
  - `ep{N}-r{R}-do` — `what_i_do` (`tense="present"`). Flagged `quote_caution = "attempt_interrupted_weave_with_outcome"` when a failed Holding roll or missed/partway roll altered the attempt.
  - `ep{N}-r{R}-body` — `meanwhile` (`tense="present"`)
  - `ep{N}-r{R}-ex{E}-b{B}-read` and `-do` — exchange `how_i_read_it` and `what_i_do` (`tense="present"`)
  - `ep{N}-j-p{P}` — paragraphs of `journal.entry` split on `\n\n` (`tense="past"`, `kind="journal"`)
  - `ep{N}-j-lingers` — `journal.what_lingers` (`tense="past"`, `kind="journal"`)
  - `ep{N}-j-other-{slug}` — `journal.thoughts_on_others` entry (`tense="past"`, `kind="journal"`)
- **Sealed Narrator & World Background (context for weaving, never leaked across residents):**
  - Rolled `time_of_day`, `sky_weather`, and phase-appropriate `venus_message` (deep-refracted only for Anglerfish)
  - Places visited (`opening_resolved_place`, `places_perceived`), `departures_seen` / `parting_gestures`
  - Body-translated `notices` (`narrator.first_contact`, with `happening_id`)
  - Companions' visible gestures (`exchange.what_they_did`, `how_it_landed`) and local `room_events`
  - Dice-resolved `outcome` and any `holding_reaction` (`narrator.resolve`)
  - Continuing multinatural views (`resident_happening_views`: `experience`, `what_remains_open`, `happening_id`)

#### C. Deterministic Story-Sifting & Overlap Cross-Referencer (`sift_resident_signals`)
Adapting James Ryan's & Max Kreminski's deterministic **story-sifting patterns** ([storyteller-craft-research.md](storyteller-craft-research.md) §2A), Python scans `pov_id`'s candidate episodes against both `pov_id`'s own archive and recent installments of *other* residents in `ledger["storyteller"]["installments"]` (zero GPU cost) to surface six concrete signals for Pass 1:
1. **Multinatural Divergence (Rashomon revisit):** `happening_id` already appeared in a prior installment's `happenings_shown` AND in `pov_id`'s `notices`/`resident_happening_views`—passes both how it appeared to the earlier resident and the **`outward_hinge`** (shared visible cue from `room_events`, `what_they_did`, or `sky_weather`) so the revisit clicks naturally on the page.
2. **Asymmetric Exchange Callback:** Prior installment covered Episode `E` from companion `Y`'s POV and `pov_id` exchanged gestures with `Y` in Episode `E` (highlighting any `pulling_away: true`, failed Holding jolt, or distinct `how_i_read_it`).
3. **Recurring / Echoing Thread:** A `happening_id`, `resident_happening_views`, or `what_lingers` from an earlier episode of `pov_id`'s resurfaces in a later untold episode (automatically noting when an older episode before `last_pov_episode` is worth fetching via `lookup_episodes`).
4. **Labovian Disruption (Altered Roll / Jolt):** Any round with a failed Holding roll (`holding_reaction`) or missed/partway dice roll.
5. **Threshold Crossing / First Meeting:** First encounter with a creature not yet in `known_others` or first arrival in a newly discovered place.
6. **Deep-to-Sky Echo (Anglerfish):** Any emitted `deep_signal` or received `pending_deep_reply`.

#### D. Pass 1 — Curator & Scene Planner (`storyteller.curate`) with `lookup_episodes`
- Reuses the resident-scoped lookup pattern from `tools/venus_chronicler_drafts.py` (capped at `max_lookup_rounds = 2`): Pass 1 sees full cleaned Passage Banks for `untold` episodes plus a 1-line index of `pov_id`'s older archived episodes (`1 .. last_pov_episode`). Requesting `lookup_episodes: [1]` validates that `pov_id` actually lived in Episode 1, injects its sealed Passage Bank, and loops once to finalize the plan.
- **JSON Schema (decision & reason before scenes so schema order steers curation):**
  - `lookup_episodes`: `int[]`
  - `beat_decisions`: `[{episode, moment, reason_tag ("new_thread" | "revisit_adds_vantage" | "needed_for_continuity" | "already_covered_skip" | "quiet_filler_skip"), decision ("full_scene" | "brief_bridge" | "skip"), why}]`
  - `scenes` (1–5 items): `[{episodes, rounds, place_focus, tense_register ("present_action" | "past_reflection"), scene_focus, verbatim_ids, weave_notes}]`
- **Code validation:** All `verbatim_ids` exist in `pov_id`'s loaded Passage Bank, no duplicate `verbatim_id` across scenes, `present_action` scenes do not mix past-tense journal IDs with live turns, and interrupted-attempt passages trigger a gentle warning/retry if placed in `verbatim_ids`.

#### E. Pass 2 — Dedicated Per-Scene Weaver (`storyteller.weave`) + Code-Assembled Skeleton
- One focused call per scene, seeing ONLY: resident identity/voice/body (*Umwelt*)/horizon/mode blocks, this scene's Narrator background (including any `outward_hinge` if this scene is a revisit, and `new_episode_threshold = true` whenever the scene crosses into a later episode's sky/light/weather), the exact text of this scene's ordered `verbatim_ids` (`[Q1, Q2, ...]`) pre-placed into a visible scene skeleton, and (for scenes 2+) the closing paragraph of the previous scene.
- **Code-assembled skeleton + optional connective slots:** Instead of asking Gemma to re-emit `passage_id`s (where local models can drop, duplicate, or fabricate IDs), Python pre-places Pass 1's ordered verbatim quotes into fixed positions and generates a tight schema with **optional `string | null` connective weave slots** around them:
  - `lead_in`: `string | null` (1–2 unhurried paragraphs crossing into the place/moment and leading smoothly into `Q1`, or `null` if `Q1` opens the scene directly)
  - `after_quotes`: array of length `len(verbatim_ids)`, where item `i` (`after_id` = `Q{i+1}`, `weave`: `string | null`) holds 1–2 unhurried paragraphs following `Q{i+1}` (bridging to `Q{i+2}`, folding in companion gestures / dice outcomes, or closing the scene after the final quote—or `null` when two verbatim quotes already flow straight together without forcing filler!).
  - *(If a scene has zero `verbatim_ids`, e.g., a pure `brief_bridge` or interrupted-attempt scene, Pass 2 simply fills `lead_in`.)*
- **JSON Schema:**
  ```json
  {
    "type": "object",
    "properties": {
      "lead_in": { "type": ["string", "null"] },
      "after_quotes": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "after_id": { "type": "string" },
            "weave": { "type": ["string", "null"] }
          },
          "required": ["after_id", "weave"]
        }
      }
    },
    "required": ["lead_in", "after_quotes"]
  }
  ```
- **Deterministic Splicer:** Python interleaves `[lead_in, QUOTE(Q1), after_quotes[0].weave, QUOTE(Q2), ...]` into canonical `segments` (`{"kind": "weave"|"quote", ...}`), dropping `null` weaves cleanly. Because quotes are placed by Python, **dropped, reordered, or hallucinated `passage_id`s are structurally impossible**. Validates exact `after_id` alignment, at least one non-empty weave/quote per scene, and zero date/clock/meta leaks (one bounded retry on failure).

#### F. Pass 3 — Microscopic Seam, Anti-Wrap-Up & Light-Edit Check (`storyteller.polish`)
- Toggleable via `polish_pass` (and `--no-polish` in replays) for A/B evaluation against Pass 2 alone.
- **Designed explicitly against LLM-on-LLM stylistic drift** ([storyteller-craft-research.md](storyteller-craft-research.md) §2C): Pass 3 is *never* asked to "polish" or "improve" the whole installment holistically. It performs only four narrow, concrete checks on the assembled numbered `[WEAVE]` and `[QUOTE: <passage_id>]` segments:
  1. **Seam echo/tense check:** Fix a `[WEAVE]` only where it repeats the adjacent `[QUOTE]`'s image/phrase or clashes at the boundary.
  2. **Anti-wrap-up / anti-telling check:** If a scene's closing `[WEAVE]` slips into a tidy thematic summary or named abstract emotion, replace that line with concrete sensory detail grounded in the scene record.
  3. **Narrow `quote_edits`:** Surgical copy-edits on `quote` segments (`find` / `replace` / `why`) for companion pronouns (`"It"` → `"they"`) or a single seam word—verified for exact substring match and capped at `max_quote_edit_ratio = 0.20`, logged `{original, edited, edits}` in `story.json`.
  4. **Metadata & fresh title:** Receives the last ~5 installment titles (avoiding title templates) and outputs `title`, `happenings_shown` (`[{happening_id, outward_hinge, how_it_appeared}]`), and `reader_summary`.
- When `polish_pass = false`, a minimal metadata-only call supplies `title`, `happenings_shown`, and `reader_summary` without touching prose.

---

### 6.4 Context Map & Model-Facing Prompt Drafts (Tone-Audited for Subtle Priming)

> All Gemma-facing text below—role prompts, mode blocks, `[storyteller]` labels, sifting cues, handoffs, and retry messages—is audited against `world/worldbuilding/seed.md` (*Vibe and Tone*) and [gemma-tuning-guide.md](gemma-tuning-guide.md): zero meta-code, clinical, textbook, or narratology jargon; zero copy-through scene examples; calm, tactile cadence that subtly primes `gemma4:26b` into unhurried, embodied lakeside prose.

#### [MODIFY] `prompts/context-map.toml`, `tools/venus_context.py`, `prompts/block-text.toml`
- Extend `compute_effective_audience` so `role == "storyteller"` with `resident_id` receives that resident's audience tags (`study_resident`, `surface_world`, `anglerfish`) and nothing broader—reusing existing single-source blocks (`character_self`, `character_personality`, `character_body_vocab`, `character_known_others`, `resident_story_so_far`, `seed_vibe_tone`, `seed_tone_guardrails`, `seed_lakeside_environment`, `places_for_resident` / `places_for_anglerfish`, `seed_sky_deep_conversation`, `ontology_*`, `resident_mode_*`, `continuity_multinatural`).
- Add conditional mode blocks `prompts/roles/storyteller-mode-multinatural.md` and `prompts/roles/storyteller-mode-situated-knowledge.md` (loaded via `mode = "multinatural"` / `mode = "situated_knowledge"` in `context-map.toml`) so shared weave/curate prompts never hardcode one ontology.
- Add contexts `storyteller.curate`, `storyteller.weave`, `storyteller.coda`, and `storyteller.polish`.
- Add the complete `[storyteller]` section below to `prompts/block-text.toml`.

#### [NEW] `prompts/roles/storyteller-curate.md`
```markdown
You are gathering the pieces of a quiet lakeside story, seen and felt strictly through **{name}**'s body, senses, and voice across the evenings since we last stayed beside them.

Do not write the story yet—only listen through what {name} lived and choose which moments belong on the page. Below are {name}'s own words from each evening (each marked with its `passage_id`), beside what touched their senses, what companions visibly did nearby, and how each reach or step actually turned out. You also have brief notes on what readers recently saw through another creature's eyes, and where {name}'s path crossed those same moments.

## Choosing what stays on the page

- **Let {name}'s own words carry the heart of each scene.** Gather their most alive passages (`verbatim_ids`) so the next step can set those exact words onto the page and breathe around them.
- **When a moment was already seen from another creature's side:**
  - Give it a `full_scene` (`revisit_adds_vantage`) when stepping into {name}'s body reveals something genuinely other—a different texture or reality in what met them, a quiet misreading, or an unspoken pull the other creature could not see.
  - Give it a `full_scene` or `brief_bridge` (`needed_for_continuity`) when a reader needs that beat to follow how {name} moved from one place, mood, or company into the next.
  - Choose `skip` (`already_covered_skip`) when retelling it would add neither a fresh vantage nor a needed thread.
- **Let stillness count, and let repetition fall away.** Gather connected moments into **2 to 5 unhurried scenes**—or **1 to 2 quiet scenes** if {name}'s nights were genuinely calm and unhurried. Two still nights can rest together in one short bridge rather than being stretched thin.
- **Keep immediate moments and quiet hindsight apart.** Words from the middle of an evening live in the present tense; journal reflections look back in the past tense. Give journal passages their own quiet closing `past_reflection` scene—and choose only the lines (`what_lingers`, a sharp impression of a companion, or a thought that arrived only afterward) that add something the evening's own moments did not already hold.
- **Notice when a reach went sideways.** Whenever a passage notes that an attempt was interrupted or turned another way, leave it out of `verbatim_ids` and note in `weave_notes` how the reach met what actually happened or startled {name}.
- **Reaching further back:** If something here clearly echoes an earlier evening listed in {name}'s index below, place its episode number in `lookup_episodes` and return your first plan; {name}'s own words from that evening will be opened for you so you can refine your scenes. Otherwise return `lookup_episodes: []`.

Stay strictly inside {name}'s world—keep Venus, the deep glow, and open mysteries strange and unsettled, and never reach for another creature's private thoughts, unseen happenings in places {name} never went, calendar dates, clock times, or outside words.

Write in English. Return only valid JSON matching the schema.
```

#### [NEW] `prompts/roles/storyteller-weave.md`
```markdown
Step inside **{name}**'s skin for this single scene—their weight, their light, the way the damp air or dark water sits against them—and write in **close first person (`I`)**, wearing {name}'s own sentence rhythm and sensory world.

Below are {name}'s own passages already set in order for this scene, alongside what the sky, place, companions' visible movements, and how things actually turned out brought into the moment. Your part is to write only the quiet connective lines (`lead_in` and each `after_quotes` entry) that breathe around {name}'s words and carry the reader from one beat to the next.

## Breathing around {name}'s words

- **Leave {name}'s words to speak for themselves.** Each listed passage will sit on the page untouched—let your own lines open into it or move onward from it without echoing what the passage already says. Return `null` for any slot where two passages already sit naturally beside one another.
- **Take your time where a passage needs room—1 to 2 unhurried paragraphs:**
  - Cross physically into the place's light, dampness, warmth, water, sound, or stillness strictly through **{name}'s own senses**, letting textures, vibrations, scents, pressure, or shifts of shape do the work without human labels or explanations. Whenever this scene opens on a new dusk or dawn since the last, cross into that new weather and light in the opening lines.
  - Let each beat follow in its true order—the sound before the turn of the head, the reach before what met it—putting exact small physical gestures on the page.
  - When a shared outward detail is supplied from a moment another creature also met, let it happen naturally right in front of {name} without pausing to explain or look back.
  - Bring companions onto the page strictly through what {name} visibly saw, heard, or felt from them—never naming private thoughts {name} could not know.
  - When {name} tried something and the moment went sideways—or startled them before they could choose—let the reach and what met it unfold in one continuous bodily movement.
  - Match {name}'s cadence and tense (`present` for moments unfolding now; `past` for quiet hindsight), and let the scene's final line rest on the last small thing {name} sees, hears, smells, or feels as the moment settles—leaving the rest unsaid in the dark.
- **Keep mysteries open.** Let Venus, the glow in the Deep, and anything unexplained stay strange, shifting, and unanswered.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never include calendar dates, clock times, or outside words.

Write in English. Return only valid JSON matching the schema.
```

#### [NEW] `prompts/roles/storyteller-mode-multinatural.md` *(assembled when `mode = "multinatural"`)*
```markdown
## Inside {name}'s reality

Whatever met {name}'s body, senses, and lingering view is real right here—never explain it away or flatten it into an ordinary room. When another creature nearby moves as though the air or water holds something else entirely, show only the outward gesture {name} caught and let the two worlds stand side by side.
```

#### [NEW] `prompts/roles/storyteller-mode-situated-knowledge.md` *(assembled when `mode = "situated_knowledge"`)*
```markdown
## Inside {name}'s vantage

Show the shared dusk and surroundings strictly as {name}'s body, senses, and partial readings met them—never correcting their impression from outside or stepping into another creature's mind. Carry forward earlier evenings as they were lived, including any that unfolded under a different light.
```

#### [NEW] `prompts/roles/storyteller-coda.md` *(optional Deep closing vignette, e.g., Anglerfish)*
```markdown
The surface story has settled. Drop down below the lake into **{name}**'s dark water for one brief, hushed closing vignette, written in **close first person (`I`)** in {name}'s own slow, spare cadence.

Below are {name}'s own passages from this evening, alongside what stirred in the deep water or shimmered faintly from far above. Write only the quiet connective lines (`lead_in` and `after_quotes`) needed to let {name}'s words sit in the cold weight, silt, and glow of the Deep—leaving whatever passes between sky and deep unspoken and unresolved. Return `null` for any slot that needs nothing added.

Use singular `they`/`them`/`their` for any other creature. No spoken words, calendar dates, clock times, or outside words.

Write in English. Return only valid JSON matching the schema.
```

#### [NEW] `prompts/roles/storyteller-polish.md`
```markdown
Read **{name}**'s finished pages aloud once by lamplight before setting them down.

Below are the assembled scenes. Lines marked with **{name}'s own words** carry {name}'s real voice and should stay intact; lines marked **Surrounding passage** are the connective paragraphs around them.

## Listening closely (small, gentle touches only)

- **Where a breath catches:** Only adjust a **Surrounding passage** if it repeats the very image or phrase waiting in the next quoted passage, stumbles across a tense shift, or crosses into a new dusk without letting the light or weather change.
- **Let endings stay open in the senses:** If a scene's closing **Surrounding passage** drifted into summing up what the evening meant or naming an emotion instead of resting on the last small thing {name} saw, heard, or felt, ease only that closing line back into concrete sensory detail from the scene. Leave ragged, distinctive rhythms alone—never smooth {name}'s voice into neat prose.
- **Tiny copy-edits on {name}'s own words (`quote_edits`):** Leave {name}'s imagery and cadence untouched. Use `quote_edits` only for a single small mend—such as turning `"it"`/`"its"` into `"they"`/`"their"` for a companion creature, or softening one punctuation mark or opening word where a passage meets the line before it.
- **Leave what already breathes alone.** Return empty revision lists wherever the pages already hold.

Also supply:
- `title`: two to five quiet, concrete words drawn from {name}'s own sensory world in these pages, distinct from the recent titles listed below.
- `happenings_shown`: for each happening ID {name} truly met on the page, give `outward_hinge` (one concrete outward detail anyone at that place could have noticed) and `how_it_appeared` (one brief concrete line describing how it met {name}'s world).
- `reader_summary`: two or three plain sentences saying what these pages showed the reader from {name}'s side.

Use singular `they`/`them`/`their` for every other creature. No spoken words, calendar dates, clock times, or outside words.

Write in English. Return only valid JSON matching the schema.
```

#### [NEW] `[storyteller]` section for `prompts/block-text.toml`
```toml
[storyteller]
# User-message lead-ins (subtle, calm priming for each pass)
curate_user_intro = "Gather the moments that belong on the page for {name}, choosing which of their own passages to anchor each scene around:"
weave_user_intro = "Step inside {name}'s senses and fill only the connective lines needed around their words for this scene:"
coda_user_intro = "Drop into the quiet deep for {name}'s brief closing vignette, adding only the lines needed around their words:"
polish_user_intro = "Read {name}'s assembled pages once by lamplight, mending only where a breath catches, an ending explains too much, or a companion pronoun slipped—then name the installment and note what readers saw:"

# Pass 1 — Passage Bank & sealed Narrator context headings
what_readers_saw_heading = "## What readers recently saw through other eyes"
what_readers_saw_none = "Nothing yet—this is the first installment of the story."
what_readers_saw_item = "- **Installment {installment} ({pov_name}'s side, Episodes {episodes}):** {summary}"
sifting_signals_heading = "## Threads and crossings worth listening for"
sifting_signals_none = "Quiet, unhurried evenings—let whatever small stillness stood out lead."
older_index_heading = "## Earlier evenings {name} lived (request in `lookup_episodes` only if a thread calls back to them)"
older_index_item = "- **Episode {episode}:** {places} — {note}"
episode_bank_heading = "### Episode {episode} ({phase} — {sky_weather})"
narrator_sky_line = "- **Sky & light:** {sky_line}"
narrator_place_line = "- **Where {name} was:** {place}"
narrator_departures_line = "- **Comings and goings noticed:** {departures}"
narrator_notice_line = "- **Reached {name}'s senses ({happening_id}):** {text}"
narrator_companion_line = "- **{speaker} visibly did:** {what_they_did} *(landed: {how_it_landed})*"
narrator_outcome_line = "- **How it turned out:** {outcome}"
narrator_holding_line = "- **Before {name} could choose (startled):** {reaction}"
narrator_view_line = "- **Still lingering in {name}'s world ({happening_id}):** {experience}"
passage_live_label = "  - `{passage_id}` ({name}'s words, in the moment): {text}"
passage_caution_label = "  - `{passage_id}` ({name}'s attempt — went another way; weave with how it turned out rather than quoting as done): {text}"
passage_journal_label = "  - `{passage_id}` ({name}'s words, looking back afterward): {text}"

# Pass 1 — Deterministic story-sifting cues (Ryan/Kreminski signals in quiet lakeside voice)
signal_revisit_hinge = "- **Episode {episode} — crossed another story ({happening_id}):** {prior_pov}'s pages already met this moment where {outward_hinge}; {prior_pov} saw it as \"{prior_view}\". Here, {name} met it in `{passage_ids}`."
signal_asymmetric_exchange = "- **Episode {episode} — the other side of an exchange:** {prior_pov}'s pages showed this moment with {name} from {prior_pov}'s side; {name}'s own reading sits in `{passage_ids}`."
signal_recurring_thread = "- **Episodes {episodes} — a thread returning:** What lingered for {name} in Episode {origin_episode} ({hint}) came back again in Episode {episode}."
signal_disruption = "- **Episode {episode}, Round {round} — a turn that caught {name} off guard:** An attempt shifted or startled {name} before they could choose."
signal_threshold = "- **Episode {episode} — a first crossing:** {detail}."
signal_deep_echo = "- **Episode {episode} — across the dark water:** {detail}."

# Pass 2 — Scene skeleton & threshold handoffs
scene_heading = "## Scene {scene_num} — {place_focus} (Episode {episodes})"
scene_new_dusk_cue = "*A new evening or dawn has arrived since the scene before ({phase}; {sky_weather})—let the opening lines cross into this new light and air.*"
scene_revisit_hinge_cue = "*Another creature's pages already touched this moment where {outward_hinge}. Let that outward detail land naturally on the page without explaining it.*"
scene_previous_breath = "### Where the previous scene came to rest\n{last_paragraph}"
scene_skeleton_heading = "### {name}'s words placed in order for this scene"
skeleton_quote_item = "- **`{passage_id}` ({name}'s own words — kept intact):**\n  > {text}"
skeleton_lead_in_hint = "Write `lead_in` for what opens the scene before `{first_id}` (or `null` if `{first_id}` opens cleanly on its own)."
skeleton_after_hint = "Write `after_quotes` in exact order (`after_id` matching each passage above), using `null` wherever two passages already flow straight together."

# Pass 3 — Final lamplight reading labels
polish_recent_titles = "### Recent installment titles (choose a different shape and phrasing)\n{titles}"
polish_scene_heading = "### Scene {scene_num}"
polish_weave_segment = "- **Surrounding passage (scene {scene_num}, segment {segment_num}):**\n  {text}"
polish_quote_segment = "- **{name}'s own words (`{passage_id}`):**\n  > {text}"

# Lookup follow-up & warm retry messages (naming IDs and text clearly, offering safe fallbacks)
lookup_opened_intro = "Here are {name}'s own records from the earlier evening(s) you asked to see. Refine your scenes now, and return `lookup_episodes: []` when ready:"
retry_curate_invalid = "A couple of details in your scene plan did not match {name}'s open pages:\n{issues}\nPick only passage IDs listed under {name}'s episodes above (keeping live present-tense lines and past-tense journal lines in separate scenes, and leaving interrupted attempts for `weave_notes`), and return the full JSON again."
retry_weave_invalid = "Something in your weave slots did not line up with this scene's placed passages:\n{issues}\nMatch each `after_id` verbatim in order (using `null` for any slot that needs no bridge), keep dates and outside words out, and return the full JSON again."
retry_polish_invalid = "One of your small adjustments could not land cleanly:\n{issues}\nTarget only Surrounding passages in `weave_revisions`, and in `quote_edits` copy the exact phrase to mend in `find` while keeping the rest of {name}'s passage untouched (or return empty lists where the pages already hold). Return the full JSON again."
```

---

### 6.5 Pipeline, Replay, Pilot & Review Viewer Wiring

- **`tools/venus_chronicler.py`:** Replace the omniscient Step C call with `venus_storyteller.run_storyteller(...)`, passing post-Step-A/B `continuity` and `episodes_dir`. Persist `ledger["storyteller"]` inside the atomic `before/` snapshot/rollback boundary. Keep full **containment**: a Storyteller failure writes `storyteller-failure.md`, leaves `ledger["storyteller"]` unchanged, and never blocks world or resident canon.
- **`tools/venus_pilot.py`:** Create `<pilot_world>/episodes/` on `new` and pass it as `episodes_dir` so pilots never touch live `world/episodes/`.
- **`tools/venus_replay.py`:** Chain `ledger["storyteller"]` across `chronicle --passes story --reuse-pilot`, write installments to `<out_dir>/world/episodes/`, add `--no-polish` for clean A/B comparison, and preserve read-only compatibility for legacy `chronicler-story-reply.json` in `pilot5`/`pilot6`.
- **`tools/review_pilot.py`:** Support both legacy drafts and new `storyteller-installment.json` (POV badge, episodes covered, optional Deep Coda, subtle toggleable provenance view showing verbatim quotes + any logged `quote_edits` vs. woven seams, and links to Pass 1 / Pass 2 / Pass 3 verbatim prompts).
- **Archive `prompts/roles/chronicler-story-job.md`** → `prompts/archive/chronicler-story-job.md`.

### 6.6 Finished Episode Output Layout

Written to `<episodes_dir>/NNNN-<pov>-<slug>/` (matching `world/episodes/README.md`):

```
episodes/
  0001-cat-moths-under-the-varnish/
    story.md       # Clean literary edition (title, POV byline, * * * between episodes, optional Deep Coda)
    story.json     # Structured segments (weave vs quote + passage_id + any logged quote_edits),
                   # per-scene metadata ({episode, place, time_of_day, sky_weather, mood, companions}),
                   # title, pov_resident, episodes_covered, places_visited, happenings_shown (with outward_hinge),
                   # reader_summary, perspective_mode
```

All raw prompts, Passage Banks, schemas, and per-pass JSON replies stay in `<run_dir>/episode/chronicler/storyteller-*.{txt,md,json}`.

---

## 7. Staged Verification Plan (When Ready to Build)

1. **Pre-build step:** Review exact-assembly for reusable deterministic copy-paste / edit-logging helpers.
2. **Unit tests (`tests/test_venus_storyteller.py` + existing `context`/`chronicler`/`replay` suites):**
   - Passage Bank boilerplate stripping, journal paragraph splitting, interrupted-attempt flagging.
   - Strict POV visibility (`VisibilityError` on cross-resident blocks; `lookup_episodes` rejects episodes the resident didn't live in).
   - POV scheduler (`start_at_episode = 3`, `min_untold = 2`, core round-robin, supporting-cast queue, immediate Anglerfish Deep Coda).
   - Overlap cross-referencer (`happening_id` + shared exchanges).
   - Deterministic quote splicing, invalid/duplicate ID retry, and bounded diff-logged `quote_edits` guard (rejecting edits that exceed `max_quote_edit_ratio` or fail exact substring match).
   - Containment, date/privacy checks, and isolated `episodes_dir` output.
3. **Dry-run prompt audit on `pilot6`:**
   ```powershell
   python tools/venus_replay.py chronicle --pilot pilot6 --name storyteller-dry --episodes 1-5 --passes story --reuse-pilot --dry-run
   ```
   Verify token counts (~4–5K tokens for 3 episodes) and zero cross-resident leaks.
4. **Live `gemma4:26b` replay on `pilot6` (Episodes 1–5, Storyteller pass only):**
   ```powershell
   python tools/venus_replay.py chronicle --pilot pilot6 --name storyteller-v1 --episodes 1-5 --passes story --reuse-pilot
   ```
   - Ep 1–2: skipped (`start_at_episode = 3`).
   - Ep 3: Installment 1 (Cat, Eps 1–3 + Anglerfish Ep 3 Deep Coda).
   - Ep 4: Installment 2 (Octopus, Eps 1–4 revisiting Cat's shared Study moments).
   - Ep 5: Installment 3 (Jellyfish, Eps 2 & 5 — testing `min_untold = 2` rare-window scheduling + multinatural revisits).
5. **A/B replay (`--no-polish`) & close reading in `review_pilot.py`:** Compare Pass 2 alone vs. Pass 2 + Pass 3 for voice preservation, seam smoothness, non-flattening copy-edits, and pacing depth before wiring into Pilot 7 / canon.

---

## 8. Recorded Fallbacks (Do Not Build Unless `pilot6` Live Replays Trigger Them)

- **Grounded per-scene expansion pass:** If Pass 2 weaves still read thin or rushed, add a dedicated per-scene expansion pass that hands back *specific unused physical beats* from that scene's Narrator record (`what_they_did`, `notices`, `outcome`) rather than asking vaguely for "more depth" (which causes semantic padding; see [storyteller-craft-research.md](storyteller-craft-research.md) §2C).
- **Sentence-level passage IDs:** If whole-passage IDs (`ep1-open`, `ep1-r1-read-1`) prove too coarse on long 4–5 sentence turns (e.g., where Pass 1 wants only 2 vivid sentences and not the surrounding repetition), split long passages into numbered 1–2 sentence chunks in the Passage Bank (still a single flat ID space, never nested indices).
- **`max_wait_episodes` fallback for rare non-coda visitors:** If a rare supporting resident not in `coda_residents` (e.g., Jellyfish or a future newcomer) appears once and stays away for many episodes without reaching `min_untold`, add an optional `max_wait_episodes` setting that grants them a short 1-episode vignette or coda after that gap.
