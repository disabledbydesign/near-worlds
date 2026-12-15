# Diviner Continuity, World Memory, and Multinatural Perspectivism — Implementation Plan

**Status:** Implementation-ready for the pilot. The consistency model in §1.0 is accepted by the Human for the pilot ("let's try it"). Build in the stage order of §4, testing each stage before the next. The resident-facing wording in §3.4 is a draft the Human may still edit. Items in §5 are deliberately not built yet.

**Preserved Codex planning drafts (verbatim originals for diffing and drift checks):**
- [multinaturalism-plan-diviner-continuity-and-memory.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-diviner-continuity-and-memory.md)
- [multinaturalism-plan-detailed-implementation-and-data-contracts.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-detailed-implementation-and-data-contracts.md)
- [multinaturalism-plan-world-growth-prompt-and-JSON-plan.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-world-growth-prompt-and-JSON-plan.md)
- [multinaturalism-plan-verbatim-proposed-prompt-changes.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-verbatim-proposed-prompt-changes.md)
- [multinaturalism-plan-shared-wording-semantic-search-and-mode-blocks.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-shared-wording-semantic-search-and-mode-blocks.md)

**Hypotheses carried in from Phase 1 (`gemma4:26b` Resident Chronicler rehearsals — 1 episode, 4 residents; treat as hypotheses to track across the 5-episode pilot):**
1. **Lean prompts paired with Ollama's `format=schema`:** Trimming `chronicler-growth-resident.md` by ~75% (47 KB → 12 KB) achieved clean validation and stronger voice, *while remembering the limits of `format=schema`*: Ollama enforces only JSON shape while decoding; models never read schema descriptions, cross-field / input-dependent rules (supplied IDs, original 1-based numbering, Inkblob-only fields, no revise+remove collision) must remain stated plainly in the prompt and validated in code, and unit tests stub the model so only live rehearsals verify compliance and voice.
2. **Guard against form-filling (overfilling):** `gemma4:26b` tends to populate fields when given many boxes in one pass (e.g., turning a single-episode sound into a general `"X can happen"` rule). Splitting World Chronicling into two focused sequential passes (`World Record` → `World Growth`) is expected to reduce this; counting entries per field in the pilot will show whether it does.
3. **Avoid copy-through examples:** Prompt examples must stay in-world in tone without pairing named residents with fixed perceptions of specific lake features (otherwise the model parrots those lines across episodes). The pilot scans outputs for distinctive phrases from prompt examples.
4. **Gentle preview verification:** Verification exists so the model can confirm its edits landed as intended and catch accidental inventions or premature rules *without* sanding off voice, slant, or open mystery — and explicitly reminds the model never to repeat already-staged changes.

---

## 1. Agreed Architecture

### 1.0 How the world stays consistent (the root design)

**What consistency means.** The Human's definition: an accidental inconsistency is a later account that overlooks something the story established, in the relevant relationship and circumstances, with no change or uncertainty making room for the difference. Differences between residents are not inconsistencies. So consistency means **not forgetting what was established, for whom and where**. It does not mean agreeing on one truth.

**Every established thing is kept by whoever holds it. There is no master record of everything.**
- **World-level things** live in the world record (`world_entries`), attached to a place, a reach (like the sky) or a resident who carries them. These are what the Diviner set in motion, outward events, traces nobody witnessed, and the condition of places and the sky.
- **Each resident's established reality** lives in that resident's own records: memories, arc, `[world].knowledge`, known places, relationships and continuing views. This covers what they met, what it is for them, what they know and their relationships. These records already exist.
- **What passes between residents**, such as a leap, a sudden silence or a gesture, is world-level in its outward form. Each resident keeps their own version of it.
- **A reality made together** is held by each of the residents involved, in their own records, naming the other. It is joint because both hold it, not because a third party declares it.

**Where consistency is kept:**
- **The Diviner** reads the world record and writes world-level beginnings. It never says what anything is for a particular resident, so it cannot contradict a resident's world.
- **The narrator, at contact.** This is where the world meets the residents, so this is where consistency is actually enforced. The narrator reads the scene's world entries and, for each resident present, that resident's established records (§2.5). It tells each resident only what reaches their senses, and resolves what follows within what that resident has established.
- **The chroniclers, after the episode.** The world record pass updates world-level things from outward events only. The resident chroniclers update each resident's records from what that resident lived. Nobody merges the two.
- **The checks (log-only).** At the Diviner, against the world record. At the narrator, against the world record and, for each resident, only that resident's own records. No check compares one resident's world against another's.

**How the two modes differ:**
- **Situated knowledge.** The material situation is shared, so the world record is the authority on material state. Residents' records hold their experiences and readings, which can be partial or wrong. A resident who believes the lantern is whole when the world record says it is cracked is not an inconsistency: they may not know.
- **Multinatural.** Each resident's established reality is materially real for them. The narrator resolves inside it, bound by the outward events that crossed between residents. Realities can change, but **change comes through something happening (an event, a relationship, a resident's own reading), never through the machinery losing track.** That is the working test for "fluid but not free-floating".

**A resident forgetting is not the machinery losing track.** A resident may forget, misremember or stop thinking about something; that is part of who they are, and it belongs to the story. The machinery losing track means a consequence that was recorded stops reaching the calls that need it, so a later episode contradicts it by accident. The design guards against the second, never the first: a resident's records keep what they lived even when the resident does not recall it, and the narrator can still let a resident forget.

### 1.1 Perspectival Story Engine (`multinatural` / `situated_knowledge`)
- The story engine supports two perspective settings, chosen explicitly when starting a new story and snapshotted onto every completed episode:
  - **`multinatural` (default for the Human's keyboard story):** Residents' bodies, senses, histories, and relationships shape materially divergent, fluid realities that can meet through objects, gestures, and outward consequences. Metaphors felt deeply enough can edge into literal objects or material possibilities; borrowing another creature's shape or rhythm (including the Inkblob's mimicry, discovered organically through play rather than told upfront) can open that creature's way of experiencing reality while keeping their private memories private.
  - **`situated_knowledge` (fallback mode):** Residents retain embodied, situated vantage points, distinct voices, and partial interpretations while acting within a shared material situation.
- **Mode switching:** Only at an episode boundary, forward-only, preserving all prior history and consequences. Show the Human an explanation and require explicit confirmation; an in-progress episode keeps its captured setting until completion.
  - **Open views across a switch (`multinatural` → `situated_knowledge`):** Any active continuing views and residents' own records carry forward as that resident's personal experience/reading of a now-shared material situation; the Narrator resolves new rounds in `situated_knowledge` without opening new divergent material realities.
- **Where the mode lives:** `config.toml` `[story] perspective_mode = "multinatural"` (validated: `multinatural` or `situated_knowledge`; anything else is an error). Each `episode.json` and each ledger continuity record snapshots the mode. If the configured mode differs from the last completed episode's, the runner, narrator and chronicler refuse to start, print the forward-only explanation, and continue only with `--confirm-mode-change`.
- **Documentation credit:** Update `machinery/README.md` to introduce the project as a perspectival story engine, crediting **Donna Haraway** (*Situated Knowledges*) and **Eduardo Viveiros de Castro** (*Cosmological Deixis and Amerindian Perspectivism*) while describing this project's artistic adaptation (many kinds of felt relationship, not predation alone; felt, multisensory experience rather than sight first).
- **Prompt activation:** Model prompts include one concise conceptual nod to *perspectivism and multinaturalism* while keeping Viveiros de Castro's textbook examples (bird, worm, cutlery, jaguar, "social skin") strictly out of model prompts.

### 1.2 The Diviner's Role, Inputs, and Visibility Boundary
- **No Curator pass.** The Diviner's job (`story-machinery.md`, steps 3–4) is translating Venus's day reading into happenings that begin in the world, writing hooks rather than plots, without knowing where residents are so the world moves on its own.
- **What the Diviner receives (pilot):**
  - the day reading (`day-on-venus.json`);
  - the World Seed (§1–7) as its toolbox;
  - `places.toml` reach map;
  - the active ontology block;
  - the world's standing record (prose-rendered `world_entries` — what the world holds now and where — plus `open_mysteries`, `emerging_themes`, `active_deep_signal`, and recent sanitized happenings with their recorded outward outcomes).
- **What the Diviner does *not* receive (pilot):** Residents' private journals or historical arcs. Reading their inner lives pulls the Diviner toward staging happenings around particular characters. Anything a resident did that changed the world reaches the Diviner through the world record. *(If the pilot shows happenings stop speaking to who the residents have become, adding arcs can be tested later as a clean A/B comparison.)*
- **No single author of realities.** If the narrator or a world chronicler decided what each resident's world *is*, one perspective would be authoring all of them: the singular perspective this design exists to avoid. So:
  - the narrator tells each resident only what reaches their senses (§1.4), and resolves what follows inside that resident's own reading;
  - each resident's reality lives in that resident's own records, kept by the resident chroniclers;
  - world chroniclers see only the outward world, as they do now (`build_world_chronicler_slice`): the sanitized divination, outward actions, exchanges, `room_events`, happening turns, unattended happenings and the Anglerfish's deep signal. They do **not** see translated notices, continuing views, `how_i_read_it`, `why` or journals;
  - world entries never record what something is for a particular resident; there are no per-resident accounts.

### 1.3 Single Merged World List & Two Sequential World Chronicler Passes
One unified world list — **what the world holds now (`world_entries`)** — replaces both Codex's `world_consistency` ledger and the legacy `threads_and_traces` list. End-of-episode World Chronicling runs as **two sequential passes** for maximum protection against overfilling:

| Order & Pass | Role & Temperature | Owns | Why sequential? |
|---|---|---|---|
| **Pass 1: `chronicler.record.world`** | World Record Chronicler (`temp = 0.4`, Human's World Record voice block + conditional multinatural clause) | `world_entries` (`append`, `revise`, `fade`) — what the world holds now and where (`place`, `reach`, `resident`, `unknown`, `[]`) + `lookup_episodes`, `withdraw_staged_changes` | Focused exclusively on careful, tactile accounting of what is concretely present in the world right now; small prompt (~5–6 KB) minimizes form-filling pressure. |
| **Pass 2: `chronicler.growth.world`** | World Growth Chronicler (`temp = 0.55`, Human's World Growth voice block) | `open_mysteries`, `emerging_themes`, `deep_signal_update`, `world_proposals` + `lookup_episodes`, `withdraw_staged_changes` (world developing notes deferred, §5) | Runs *after* Pass 1 and receives Pass 1's staged `world_entries`, so Pass 2 never duplicates concrete traces into `open_mysteries` and stays steeped in the Diviner's voice. |

- The deterministic episode history (§2.1) replaces the old per-episode prose `episode_record` and the world `arc` as world history.
- Both passes share the exact same underlying data shapes, so if a later pilot ever favors merging them, no schema migration is required.

### 1.4 Narrator First-Contact Translation
Currently, every resident at a place catches the Diviner's identical `what`/`edge` string (causing `"a quill on parchment"` to leak into the Cat's growth notes in Episode 1). Keep the Diviner's literary register intact, and insert **one batched Narrator translation call per round** after Catching rolls and before residents answer:
- **Level 1 (both modes, always):** Translate each caught `what`/`edge` strictly through the catching resident's real body and senses (keeping the same event, Diviner strangeness, and catch strength—an edge stays a fragment—while adding *no* meaning, feeling, or action).
- **Level 2 (`multinatural` mode): what the thing *is* comes from the resident, not the narrator.** The first-contact call never decides what anything is. Each resident reads what reached them in their own turn (`how_i_read_it`). In multinatural mode the narrator's resolve step treats that reading as the resident's reality, with dice still deciding what is uncertain; residents can still be mistaken. Realities meet through outward events without exposing either resident's view.
  - *Example (Episode 1's scratching at the Study window):* the Cat receives "a dry tick-tick at the glass, small and quick", reads it as something small and alive, and leaps. Resolved in the Cat's reality, a roll decides whether something tiny skitters off the sill. The Octopus receives "the pane hums faintly under its suckers, a fine even rasp", reads it as writing, and flashes a pattern back; a roll decides whether the rhythm answers. `room_events` carries only "a leap, sudden silence". Each keeps their own continuing view.
- Store **both** the Diviner's original `what`/`edge` and each resident's translated notice so the Storyteller's rotating point of view has both. Translated notices belong to that resident's records (memory record, transcript, resident history), not to the world chroniclers' slice.

### 1.5 Two-Point Log-Only Continuity Detection (Pilot)
Run a lightweight, log-only continuity detector in **two places** during the pilot so we can measure where actual continuity breaks arise:
1. **Post-Diviner draft** (before residents play)
2. **Post-Narrator resolve** (each round or episode end)

Both log candidate conflicts, passages, and cited source IDs into private diagnostics without forcing automatic rewrites until false positives and missed conflicts are reviewed. Each resident is checked only against the world record and their own records; no check compares one resident's world with another's.

```mermaid
flowchart TD
    DAY["day-on-venus.json<br/>+ World Seed §1–7 + places.toml"] --> DIV
    WL["world_entries (prose)<br/>+ open_mysteries, emerging_themes,<br/>active_deep_signal, recent happenings"] --> DIV

    DIV["Diviner (temp 0.8)<br/>episode_weave, venus_message,<br/>sky_and_weather, happenings"] --> DET1["Continuity Check 1<br/>(LOG-ONLY in pilot)"]
    DIV --> CATCH["Catching Rolls (Python dice)"]
    CATCH --> FC["Narrator First-Contact Translation<br/>(1 batched call/round:<br/>senses only, both modes)"]
    FC --> RES["Sealed Resident Turns<br/>(mode-aware resident block;<br/>private memories & journals)"]
    RES --> NR["Narrator Judge / Dice / Resolve<br/>(reads each resident's established records;<br/>multinatural: resolves inside each reading;<br/>views: omitted = unchanged, 'end' closes)"]
    NR --> DET2["Continuity Check 2<br/>(LOG-ONLY in pilot)"]

    NR --> ARCH["Versioned Episode Archive<br/>(sanitized divination, original + translated notices,<br/>outward outcomes, views, journals)"]
    ARCH -->|"outward world only"| WR["World Pass 1: chronicler.record.world<br/>Owns merged world_entries<br/>(text, where anchors)"]
    WR -->|"staged world_entries"| WG["World Pass 2: chronicler.growth.world<br/>Owns open_mysteries, emerging_themes,<br/>deep_signal, proposals"]
    ARCH -->|"resident's own slice"| RCH["Sealed Resident Chroniclers<br/>(Record → Growth; Phase 1 rebuilt)"]
```

---

## 2. Detailed Data Contracts & Engineering Specs

### 2.1 Episode History (extend the existing ledger), Privacy Boundary & Happening IDs

**Use what exists.** `world/story/state/ledger.json` already keeps a per-episode history. `continuity.world.episodes[].details` holds the sanitized world slice from `build_world_chronicler_slice`: divination strands, round summaries with happening turns, `room_events`, outward outcomes, and unnoticed happenings with closing turns. `continuity.residents[<id>].episodes[].details` holds each resident's journal and episode transcript. Both are written inside the existing `before/` snapshot and rollback boundary, and `_source_for_history` already strips `episode_weave` and checks for dates. Extend these records; do not build a second archive. Split them into per-episode files later only if ledger size becomes a problem.

Add to the history:
- **`perspective_mode`** on every world and resident episode record, and on `episode.json`.
- **Stable episode-scoped happening IDs.** Code assigns them in divination order when the episode starts: `episode-002/happening-1` and so on, stored as `id` on each happening in `episode.json`. Attach `happening_id` to catching details, notices, `happening_turns`, `happening_updates`, continuing views, memory records (add the ID as a tag beside the existing name slug) and the world slice's happenings.
- **Original and translated notices.** Each notice keeps `source_text` (the Diviner's `what` or `edge`) and `text` (the translation the resident received). Only the resident's own records hold them. The world slice stays as it is: which happenings were caught, not what anyone received.
- **Continuing views** (multinatural): per-round snapshots in `episode.json` (`rounds[].resident_happening_views`); final views go into each resident's history details and become memory records (`kind: "continuing"`, `visible_to: [resident]`).
- **Established records given to the narrator** (§2.5): per round in `episode.json` (`rounds[].established_by_resident`), for the narrator check.
- **The Diviner's window.** The Diviner sees the digests of the last `[continuity].recent_episodes` episodes (3). When an episode is about to leave that window, the world record pass is shown its digest beside the new episode, so anything that still matters can become a standing entry before it drops out of the Diviner's view.
- **A deterministic world digest.** `continuity.world.episodes[].text` is now made by code from the slice rather than written by a model: for each happening, its name, where, what began, whether anyone caught it, and its turns or closing turn, followed by the round `room_events`. This text is what the world passes' history rendering and `lookup_episodes` show.

**Privacy (unchanged rules, still enforced):** strip `carries`, `woven_into_the_currents`, `episode_weave` and all day-reading fields before any write, and reject dates, clock times and personal paths (`_check_story_dates`).

**Unattended happenings:** never invent an outcome. The slice records only the beginning and the closing turn.

**Legacy ledgers:** no canonical story state exists yet (`world/story/state/` is absent), so canon needs no migration. A rehearsal ledger in the old shape (string `threads_and_traces`, `world_arc`, model-written `episode_record`) is refused with a clear message; do not migrate it silently.

**Deferred:** a searchable world index (hybrid retrieval over the history). The pilot does not need one: world passes look up episodes by ID as now, and the checks read the world record and each resident's established records directly.

---

### 2.2 Merged World List (`world_entries`), Structured `places.toml` Reach & Prose Renderer
Owned exclusively by **World Pass 1 (`chronicler.record.world`)**, replacing both `world_consistency` and `threads_and_traces`. Each entry is stored as a numbered item in the world state with its source episode `perspective_mode` history preserved:

- **Entry shape:**
  - `text`: concise, concrete, tactile description in the world's voice.
  - `where`: array of zero or more anchors, each chosen from a code-supplied vocabulary:
    - `{"type": "place", "id": "The Dock"}` — validated against `places.toml` place names;
    - `{"type": "reach", "id": "sky"}` — validated against configured reach IDs in `places.toml`;
    - `{"type": "resident", "id": "cat"}` — validated against resident slugs (follows that resident wherever they go, e.g., a carried curio, or a promise between creatures anchored to each of them);
    - `{"type": "unknown", "id": "unknown"}` — location may exist but is unestablished (reported as unresolved, never matched to every place).
    - `[]` (empty array) — genuinely not tied to any location or bearer. These reach the Diviner only, never the narrator, so anything involving particular residents must be anchored to them instead.
  - `experiences`: nonempty array of `{"episode_id": "...", "experience": "..."}` citing supplied world-authorized episode IDs.
- **Storage:** `ledger.json` `world_state.world_entries`, a list of `{"id": "we-001", "text", "where", "experiences", "history"}`. Code assigns `id`; the model refers to entries by their supplied 1-based numbers as with other lists. `history` keeps earlier text and experiences on revise and the fading experiences on fade. `world_state.threads_and_traces` and `world_arc` are retired (see legacy ledgers, §2.1).
- **Operations:** `append`, `revise` (`replace: [1-based ints]`, full updated entry fields + new `experiences`), and `fade` (`{"index": 1-based int, "experiences": [...]}` when a trace/condition has spent itself; fading never erases its source episode).
- **Structured reach IDs in `world/worldbuilding/places.toml`:**
  Add short reach entries beside existing `open_to` prose (never parse `open_to` prose or infer reach from adjacency):
  ```toml
  [_reaches]
  sky = "the sky over the lake: Venus, weather, light"
  lake_surface = "the lake's surface"
  deep_water = "the dark water below the surface"

  ["The Study"]
  reaches = [{ id = "sky", quality = "through_window" }, { id = "lake_surface", quality = "distant" }]
  ["The Porch"]
  reaches = [{ id = "sky", quality = "direct" }, { id = "lake_surface", quality = "distant" }]
  ["The Forest"]
  reaches = [{ id = "sky", quality = "in_gaps" }, { id = "lake_surface", quality = "distant" }]
  ["The Dock"]
  reaches = [{ id = "sky", quality = "direct" }, { id = "lake_surface", quality = "direct" }]
  ["The Water's Surface"]
  reaches = [{ id = "sky", quality = "direct" }, { id = "lake_surface", quality = "direct" }, { id = "deep_water", quality = "looking_down" }]
  ["The Deep"]
  reaches = [{ id = "sky", quality = "refracted" }, { id = "lake_surface", quality = "from_below" }, { id = "deep_water", quality = "direct" }]
  ```
  These values translate the current `open_to` prose (add the `reaches` key inside each existing place table; the headings above are shorthand). They are a proposal for the Human to check, because `places.toml` lives in `world/`. Qualities: `direct`, `through_window`, `in_gaps`, `distant`, `looking_down`, `from_below`, `refracted`. Code expands `reach` anchors to every matching place (carrying the quality as context—candidate for Narrator attention, never automatic resident perception) and expands `resident` anchors to wherever that resident currently is. Any newly added place must supply its `reaches` list before reach-anchored entries can reach it.
- **Prose rendering (`render_world_entries_prose`):**
  - **Diviner:** Receives every active `world_entries` item rendered as clean lakeside prose (with its `where` places, reaches or bearer) — never raw JSON metadata. Revisit relevance-filtering only if the list outgrows comfortable context.
  - **Narrator:** Receives only entries anchored to the current episode's active places, those places' reaches, or active residents present.
  - World entries are context for the models, never code-enforced rules: an entry such as a fallen branch across a path does not add a movement check to the map.
- **Soft guides (carried over & extended — prompted consolidation cues, never truncation):**
  - `world_entries`: **15** (carries over from legacy `threads_and_traces`)
  - `open_mysteries`: **12**
  - `emerging_themes`: **8**
  - Resident guides unchanged (`world_knowledge` 25, `form_vocabulary` 25, `ways` 15, `emergent_traits` 15, `history_arc` 15; resident `developing_notes` 8 world / 8 traits / 3 per relationship).
  - Cap monitor tracks counts and warns after 3 active observations above a soft guide without reduction; hard stop on context overflow (`truncate=False`, `shift=False`) remains the safety backstop.

---

### 2.3 Two-Pass World Chronicler Contracts (Sequential: Record → Growth)
- **Shared rules for both passes:**
  - Unified per-item `experiences: [{episode_id, experience}]` contract (removing legacy `world_arc` and root `evidence`). Keep `chronicler.record.resident` on its lightweight `evidence: ["episode-001"]` list.
  - Both reuse `tools/venus_chronicler_drafts.py` `run_incremental_loop` (incremental staging, `withdraw_staged_changes`, explicit `"never repeat staged_changes"` error/prompt guardrail, `lookup_episodes`, gentle preview verification up to `[continuity].growth_verification_calls = 3`). If a pass has not confirmed within that limit, hold the episode and report it; never apply unconfirmed changes.
  - Both read **the outward world only** (§1.2): the existing world slice and the deterministic digests of earlier episodes. No translated notices, continuing views, `how_i_read_it` or journals.
  - Code changes: Pass 1 replaces the world `_record_continuity` call (which wrote `episode_record` and the world `arc`). Remove `world_arc` from `world_chronicler_schema`, `default_world_state`, `render_world_state_md`, `_quick_world_check` and the hardcoded growth instruction in `run_chronicler` ("The historical arc is already recorded separately…").
- **Pass 1 — `chronicler.record.world` JSON root:**
  `world_entries: {append, revise, fade}`, `lookup_episodes`, `withdraw_staged_changes`.
- **Pass 2 — `chronicler.growth.world` JSON root:**
  Runs immediately after Pass 1 confirms and receives Pass 1's staged `world_entries` preview as read-only context.
  `open_mysteries: {append, revise}`, `emerging_themes: {append, revise}`, `deep_signal_update: {active_signal_for_diviner, pending_reply_for_away_anglerfish}`, `world_proposals: [...]`, `lookup_episodes: [...]`, `withdraw_staged_changes: [...]`.
  - World developing notes are deferred (§5).
  - `emerging_themes` remains empty on Episodes 1–2 (3+ episodes required).
  - `deep_signal_update` applies only on final confirmation.

---

### 2.4 Diviner Context Budget, Hardware Reality & Two-Point Continuity Checks
- **Config (`config.toml` `[continuity]`):**
  ```toml
  [continuity]
  recent_episodes = 3
  growth_verification_calls = 3
  diviner_conflict_policy = "log_only"   # "log_only" (pilot default) or "reconsider"
  narrator_conflict_policy = "log_only"  # "log_only" (pilot default)
  ```
- **Hardware & context discipline:** On this machine (8 GB GPU / 48 GB RAM, 18 GB `gemma4:26b` mostly in system RAM), longer prompts directly increase latency and memory pressure even though `gemma4:26b` supports 256K. Keep current defaults (64K for Diviner/Narrator/Chroniclers, 32K for Currents/Residents), measure prompt tokens + runtime + RAM in the pilot before raising any `num_ctx`, and keep `truncate=False`, `shift=False` so an over-budget call fails loudly rather than silently dropping history.
- **Two-point log-only continuity checks:**
  1. **Post-Diviner check:** Compares candidate divination against active `world_entries` + relevant archived evidence (including historical `perspective_mode`). Logs `{"candidates": [{"draft_passage", "evidence_refs", "reason"}]}` to diagnostics without blocking or rewriting in `"log_only"` mode.
  2. **Post-Narrator check:** One call at episode end. It compares each round's resolved outcomes, `room_events` and views against that round's scene `world_entries` and, for each resident, only that resident's established records (`rounds[].established_by_resident`). Logs candidate flags to diagnostics in `"log_only"` mode so the pilot reveals whether continuity breaks happen more often in Diviner setups or Narrator resolutions.
  - Optional `"reconsider"` policy (`diviner-continuity-review.md` + attributed open-question fallback) stays documented and disabled by default until pilot logs justify turning it on.

---

### 2.5 Mode Selector, First-Contact Translation & `resident_happening_views`
- **Story-mode selector in `tools/venus_context.py`:** Add an explicit validated `mode` condition (`mode = "multinatural"` / `mode = "situated_knowledge"`) separate from audience `when` tags, threading `perspective_mode` cleanly into `diviner.system`, `narrator.system`, `narrator.first_contact`, `narrator.resolve`, `resident.system`, `chronicler.resident`, `chronicler.record.world`, `chronicler.growth.world`, and continuity checks without widening visibility. Implementation: a block reference may carry `mode = "..."` beside `when`; `assemble_context` takes `perspective_mode` (default from config), validates it, and skips non-matching blocks, logging them in `withheld` like `when` skips. Block placement:
  - `diviner.system`: `ontology-{mode}` before `diviner_job`; `diviner-multinatural` (multinatural only) after it.
  - `narrator.system`: `ontology-{mode}`, `continuity-multinatural` (multinatural only), `narrator-{mode}`, after `narrator_job`.
  - `resident.system`: `resident-mode-{mode}`, after `resident_part`.
  - `chronicler.resident`: the multinatural line (§3.4), multinatural only.
  - both world passes: `ontology-{mode}` and `continuity-multinatural` (multinatural only).
- **First-contact translation (`narrator.first_contact`):**
  - Runs once per round as a single batched Narrator call *after* deterministic Catching rolls and *before* residents take their turns (skipped if zero residents caught anything).
  - Receives for each catcher: their place, each caught happening's text (`what` for `full`, `edge` for `edge`), the catch strength, their `[body].physical_vocabulary` (or `form_vocabulary` for the Inkblob), and their perception `good_at` / `poor_at`. Nothing else: it renders senses, not realities, so it needs no records or views. It runs the same way in both modes.
  - Returns `{"translations": [{"resident", "happening", "strength", "text"}]}` — validated for 1-to-1 coverage of every catch; code delivers each resident strictly their own `text` and keeps both texts (§2.1). On a failed validation, retry once; if it still fails, deliver the Diviner's original text for the missing items and record them in `episode.json` `first_contact_fallbacks`, never silently. Memory records for perceived notices use the translated text.
- **Each resident's established records at contact (both modes):** the `narrator.resolve` input gains, for each active resident, `established`: the texts of the memories recalled for that resident this round (the `mem_rnd` result already computed for their turn), their `[world].knowledge`, and their active continuing views. This reuses the resident's own visibility-gated recall; no new retrieval. The narrator never passes these to another resident.
- **`resident_happening_views` (`multinatural` mode only, in `narrator.resolve`):**
  - Keyed by `(resident_slug, stable_happening_id)` (Narrator names active happening; code resolves unambiguously to its stable ID). Only residents who actually encountered that happening may hold an entry.
  - **Delta semantics (omitted = unchanged):**
    - `"status": "continue"` creates or updates that pair (`experience`: 1–3 sentences, 2nd person; `what_remains_open`: brief question or `null`).
    - `"status": "end"` (`experience: null`, `what_remains_open: null`) explicitly closes that pair.
    - **Leaving an active pair out carries it forward unchanged** (preventing accidental drops by local models).
  - Reject duplicate pairs, unknown/inactive IDs, unknown residents, and invalid null/status combinations. Save per-round snapshots in the episode archive.
  - Deliver each resident their own continuing views on the next round (a new section in `round_situation`) even without a new catching roll, and show final views in `journal_situation`. Keep `room_events` and `happening_updates.sensed_by_place` strictly for outward shared cues.

---

### 2.6 Structural Proposals (`world_proposals`)
- Until a typed, executable proposal payload format is designed and built (e.g., validated `places.toml` reach definitions or full character sheet fields), **all structural proposals remain episode-report-only** (logged in the episode report and durable audit without automatic application or Notepad/desktop popups that would interrupt unattended runs).
- Once typed payloads exist in a later stage, add the configurable `[world_proposals]` toggle (`review` / `notify` / `automatic`) and independent presentation channels.

---

## 3. Verbatim Proposed Prompt Drafts

> All prompts use `"this episode"` (never `"tonight"`), keep Viveiros de Castro's textbook examples out, avoid named-cast perception prescriptions that cause copy-through, and stay compact for `gemma4:26b`.

### 3.1 `machinery/prompts/shared/ontology-multinatural.md` *(Shared across Diviner, Narrator, World Record, World Growth when `mode = "multinatural"`)*

```markdown
## Relational, changing realities

Each resident encounters the world through their body, senses, history, and relationships. More than one resident's encounter may shape what unfolds. This world works through **perspectivism and multinaturalism**: there is no single, fixed nature sitting neutrally behind everyone's eyes—each creature's body and bonds are the surface through which their lived reality takes shape, and moving in another creature's bodily ways can open a glimpse of their perspectival vantage.

Two specific commitments guide how perspectivism lives in this lakeside world:

- **Many kinds of relationship:** Predator and prey is one relationship with a real material stake, but it is not the only kind or the main one. There are many kinds of felt relationships. Sharing in another creature's reality, taking part in it, or making one together with them, person to person, takes work and care: matching their rhythm, lingering beside them, taking on their bodily ways.
- **Felt experience:** What matters is residents' felt experience—embodied, emotional, and sensory, with sight one sense among many. Residents already attend to the world and write in metaphorical registers attuned to the sensory capabilities and common habits of their bodily natures: the Cat arches its back and hisses when frightened; the Octopus blanches. The Anglerfish knows nothing of the above world unless they are told about it by another resident.

The material reality is multiple and not one thing; it reflects residents' relationships to one another and to the world. That material reality is fluid but not free-floating: it is deeply grounded in residents' felt experience—embodied, emotional, and sensory. That does not mean residents' impressions or understandings are always "correct"—they can be mistaken and they can misinterpret things. Residents' perspectival worlds are not fixed: a material object or substance may be one thing at one time and another at a later point, and an event can change a resident's vantage.
```

### 3.2 `machinery/prompts/shared/continuity-multinatural.md` *(Shared across Narrator & World Chroniclers when `mode = "multinatural"`)*

```markdown
## Continuity across shifting realities

An accidental inconsistency is a later account that overlooks a consequence or experience the story has established in the relevant relationship and circumstances, with no change, uncertainty, or other development making room for the difference.

Different experiences of one encounter are not by themselves an inconsistency. A resident may encounter a material possibility another does not; a changing relationship or encounter may alter what becomes possible; an object may mediate a change; a metaphor may edge into material reality. An unresolved question, an unattended happening with no recorded outcome, and a resident's mistaken interpretation need not be settled into a single account.
```

### 3.3 `machinery/prompts/shared/ontology-situated-knowledge.md` *(Shared across Diviner, Narrator, World Record, World Growth when `mode = "situated_knowledge"`)*

```markdown
## Situated experiences

Each resident encounters and understands the world through their own body, senses, history, and relationships. The Cat arches its back and hisses when frightened; the Octopus blanches. The Anglerfish knows nothing of the above world unless they are told about it by another resident.

Based on their situated, embodied vantage points, residents may notice different things, interpret the same encounter differently, or remain uncertain. Their interpretations remain partial, and disagreement between them need not be resolved into one authoritative account. Let their actions and relationships affect what happens, while keeping the material situation shared.
```

### 3.4 Resident-Facing Mode Blocks & Journal / Resident Chronicler Nudges *(draft wording; the Human may edit)*

**`machinery/prompts/shared/resident-mode-multinatural.md`** *(assembled into `resident.system` when `mode = "multinatural"`)*:
```markdown
## How the world meets you

What reaches you reaches your body, and it is real as you meet it, though you can still mistake what it is. A creature beside you may meet the same moment as something else entirely, and their world can be just as real. You learn how it is for them only through what they show you, or by finding your way into it alongside them.
```

**`machinery/prompts/shared/resident-mode-situated-knowledge.md`** *(assembled into `resident.system` when `mode = "situated_knowledge"`)*:
```markdown
## How the world meets you

What reaches you reaches your body. Others may notice different things or read the same moment differently. You learn how it seemed to them only through what they show you.
```

- **`prompts/roles/resident-journal.md` addition:** One concise line under `thoughts_on_others` / `entry`: *"Notice how others seemed to meet the moment—what they acted as if they were seeing, hearing, or moving through."*
- **Multinatural Resident Chroniclers (`chronicler-record-resident.md` & `chronicler-growth-resident.md` conditional line when `mode = "multinatural"`):** *"What was real in {name}'s encounter belongs to {name}'s world—record it faithfully as theirs without correcting it against what another creature might have experienced."*
- **Inkblob:** Nothing extra in static prompts; mimicry's perspectival opening is discovered through play.

### 3.5 `machinery/prompts/roles/narrator-multinatural.md` & `narrator-situated-knowledge.md`

**`machinery/prompts/roles/narrator-multinatural.md`** *(assembled immediately after `ontology-multinatural.md` and `continuity-multinatural.md`)*:
```markdown
## Running multinatural encounters

A sensation, bodily response, memory, action, relationship, or comparison can shape material reality: there is no one nature, but rather residents' bodies and relationships are the surface through which their entangled realities take shape. The same happening or interaction can offer materially different possibilities to different residents. Let those possibilities emerge through their particular encounters, their felt experiences, their sensory registers, and the actions they choose. They may meet through an object, a gesture, or a consequence that reaches both residents. What a happening is may develop across rounds; do not force one explanation or turn an isolated moment into a permanent rule.

A resident may see a phenomenon in terms of or through comparison to their familiar world. You can take poetic license to treat the line between residents' symbols and metaphors and their in-world material reality as a site of play. At times, a metaphorical frame can become a literal object; at others, the perspectivist turn may be more subtle or take longer to develop. Have fun with it.

When the Inkblob takes on another resident's perspective through mimicry, it can experience that resident's way of being; let the Inkblob discover this through play (never announce it upfront), and keep the other resident's private memories strictly their own.

Resolve what happens using the residents' actual intentions, the authoritative map, and the supplied dice outcomes. A resident does not decide another resident's actions. Never give one resident another's private thoughts, journals, or memories—or their perspectival reality. Residents must learn to work within or share in one another's realities on their own. Tell each resident only what reaches their senses or is communicated to them. An outward consequence can reach another resident without revealing its author's private interpretation.

Each resident's own reading of what reached them is how the happening takes shape in their world. Resolve what follows inside that reading: its consequences are material for them, while the dice decide what is uncertain and a resident can still be mistaken. What each resident has already established (given with each resident) stays true for them unless something in this episode changes it: change comes through something happening, never through forgetting.

Carry each resident's continuing encounter forward in that resident's own outcome and `resident_happening_views`. Use the shared place update and `room_events` only for what belongs on those shared channels. Do not broadcast a private interpretation or a resident-specific possibility through a room event.
```

**`machinery/prompts/roles/narrator-situated-knowledge.md`** *(assembled immediately after `ontology-situated-knowledge.md`)*:
```markdown
## Running situated encounters

Resolve what happens using residents' actual intentions, the authoritative map, the world record, and the supplied dice outcomes. What each resident has already experienced (given with each resident) stays part of their history; their readings of the shared situation can be partial or mistaken. Never give one resident another's private thoughts, journals, or memories. Tell each resident only what reaches their senses or is communicated to them. An outward consequence can reach another resident without revealing its author's private interpretation.

An accidental inconsistency is a later account that overlooks a consequence or experience the story has established in the relevant relationship and circumstances, with no change, uncertainty, or other development making room for the difference. A resident's interpretation belongs to that resident and does not by itself establish a fact another resident knows. A shared material situation does not require resolving disagreement about its meaning. Preserve uncertainty and the history of prior episodes, including episodes created under multinatural mode.
```

### 3.6 `machinery/prompts/roles/narrator-first-contact.md` *(NEW, same in both modes)* & `narrator-resolve.md` Addition

**`machinery/prompts/roles/narrator-first-contact.md`:**
```markdown
Code has rolled Catching for each active resident. Before residents answer this round, translate each caught happening strictly through the body and senses of the resident who caught it.

## Rules for every translation
- **Keep the same event and the Diviner's quiet strangeness**, without replacing it with bland prose.
- **Keep the exact catch strength:** a `full` catch gives a clear sensory encounter; an `edge` catch stays a brief, ambiguous fragment through one sense.
- **Use only senses and references this creature's body actually has** (from their supplied body vocabulary and what they sense well or poorly). Never hand a creature human writing-desk similes or senses outside their body.
- **Do not say what it is.** Describe only what reaches the senses; what the thing is for this resident is theirs to find.
- **Add no meaning, feeling, interpretation, or chosen action.** Those belong strictly to the resident.
- **Keep horizons and privacy intact:** never reveal another resident's private reading or anything outside this resident's sensory reach.

Return only JSON matching the schema: `{"translations": [{"resident": "...", "happening": "...", "strength": "full|edge", "text": "..."}]}` with exactly one item per supplied catch.
```

**`machinery/prompts/roles/narrator-resolve.md` addition** *(inserted after `happening_updates`, before `scene_summary`, when `mode = "multinatural"`)*:
```markdown
- `resident_happening_views` *(multinatural mode)*: array of changes to resident-scoped continuing encounters (at most one per resident and active happening they have actually encountered; `[]` if none changed). Each object has:
  - `resident`: exact slug of an active resident who encountered the happening.
  - `happening`: exact name of that active happening.
  - `status`: `"continue"` to open or update this resident's live encounter, or `"end"` when it settles for them.
  - `experience`: when continuing, 1–3 sentences in second person describing their own continuing sensory and material encounter; `null` when ending.
  - `what_remains_open`: brief unresolved question or `null`.
  A continuing view you leave out carries forward unchanged; use `"status": "end"` to close one. Never expose another resident's private thoughts or journal here, and keep shared outward cues in `room_events` / `happening_updates`.
```

### 3.7 `machinery/prompts/roles/chronicler-record-world.md` *(World Pass 1 — Owns Merged `world_entries`, `temp = 0.4`)*

```markdown
You are the world record Chronicler. After an episode completes, you tend the single standing list of **what the world holds now** (`world_entries`) so the Diviner and Narrator carry forward concrete traces, changed places, lingering phenomena, commitments, and continuing threads without losing track of what is actually there.

Write as an unhurried witness belonging to this lakeside world, sharing the Diviner's sensory register—light, weather, water, damp surfaces, stillness, rhythm, weight, and outward movement—grounded strictly in what occurred. Let concrete physical details carry what happened across places, exchanges, and unseen happenings—what arrived, what shifted, what creatures visibly did, and what traces sat behind when the episode settled{multinatural_clause}. Avoid flat logbook summary, storytelling boilerplate ("the episode opens with"), or essay abstractions ("strained equilibrium," "shifting dynamics"), and keep quiet moments organic, weathered, and unhurried rather than neat. Record only what belongs to the world—never invent private thoughts or motives, never solve an open mystery, and never start a new happening.

*(Conditional `{multinatural_clause}` assembled only when `mode = "multinatural"`: `, while also recognizing that the material world itself may vary across residents' embodied perspectives`.)*

## What belongs in `world_entries`

You see this episode as it unfolded in the world (the Diviner's world-facing strands, outward actions, exchanges, room events, how each happening turned, and happenings no one caught), the episode that is about to pass out of the Diviner's recent view, and earlier world records you request.

Ask: what, if anything, happened that would cause an accidental inconsistency in a later episode if it were forgotten? A broken object, a changed place, something lingering in the sky, a promise between creatures, or a quiet happening no one caught may need to stay. When an older episode is leaving the Diviner's recent view, ask the same of it. You do **not** see what reached each resident or what they made of it: each resident's own experience is kept in their own records.

- **Record only what remains present or consequential**—a physical trace, altered object or place, lingering phenomenon, active commitment, or thread still resting in the world.
- **Keep passing weather passing.** A passing breeze, one-off mood, or ordinary settled action does not need a standing entry. Leave `world_entries` empty when an episode leaves nothing lasting behind.
- **Attach, don't map.** Attach each entry only to what it belongs to, using the exact IDs supplied: `place` for one place such as the Dock; `reach` for something sensed from many places, such as the sky; `resident` for something a creature carries or took on, which goes where they go (for a promise or anything else between creatures, attach it to each of them); `unknown` when it belongs somewhere the record doesn't say; `[]` when it is not tied to anywhere. Never list the places something can be sensed from: code works that out.
- **Keep it world-level.** Never write what something *is* for a particular resident, how they felt, or what they made of it. Never invent outcomes for unattended happenings.
- **Change comes through something happening.** Revise an entry when an episode changed it; fade it when it has spent itself. Never drop or contradict an entry merely because this episode did not mention it.
- **When the episode and an entry disagree.** If this episode's events seem to contradict an entry, do not erase either. A repair or cause that fits the story can explain the change; or it can become an open question or mystery for residents' consideration. Revise the entry to carry whichever fits.
- **Your part on the team:** A second World Growth pass runs right after you (reading your staged list) to tend `open_mysteries`, `emerging_themes`, `deep_signal_update` and `world_proposals`. Do not duplicate their work. No calendar dates, clock times, or computer/project words.

## Output rules (JSON)

The JSON schema is enforced automatically. Return `world_entries` (`append`, `revise`, `fade`), `lookup_episodes`, and `withdraw_staged_changes`. Code keeps untouched numbered entries automatically—never retype unchanged items, and always use **originally supplied 1-based list numbers**.

- **`world_entries.append`:** `{"text": "...", "where": [{"type": "place|reach|resident|unknown", "id": "..."}], "experiences": [{"episode_id": "...", "experience": "..."}]}`.
- **`world_entries.revise`:** Same fields plus `"replace": [1]` (or `[1, 3]` to weave overlapping entries together, especially when a soft consolidation cue appears).
- **`world_entries.fade`:** `{"index": 2, "experiences": [...]}` **only** when a trace or condition has genuinely spent itself (fading never erases its source episode).
- **`lookup_episodes` & `withdraw_staged_changes`:** Request earlier world-authorized episode IDs as needed; submit changes and lookups together. Code stages changes with IDs (`change-001`) and shows a preview. Never repeat already-staged edits; return empty lookup lists to review the preview, and all empty lists to confirm.

Fictional illustration of voice and shape (never copy IDs or details):
```json
{"world_entries":{"append":[{"text":"A hairline crack runs down the leeward glass of a hanging lantern, letting a thin pale sliver spill onto damp wood.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The outward archive recorded the lantern pane cracking in a sharp gust while no resident was outside."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
```

**Before you write:** Record only concrete traces and continuing conditions in tactile lakeside prose. Leave lists empty when nothing lasting remained.

Write in English. Return only valid JSON matching the schema.
```

### 3.8 `machinery/prompts/roles/chronicler-growth-world.md` *(World Pass 2 — Runs After World Record, `temp = 0.55`)*

```markdown
You are the world-growth Chronicler. You tend what stays open, recurring, or in motion across episodes: `open_mysteries`, `emerging_themes`, the signals passing between sky and deep, and rare structural proposals. You run immediately after the World Record pass and can see its staged `world_entries`—do not duplicate concrete traces or conditions it has already recorded.

Share the Diviner's sensory register—light, colour, water, damp wood, silt, rhythm, weight, temperature, movement, and thresholds—without taking on the Diviner's job of inventing new events. Ground every image in what actually unfolded or was left behind across episodes: a shift in how two threads touch, the exact shape of an unanswered signal or deepening question. Let concrete physical texture carry the weight and mood of what remains, rather than essay abstractions or neat binaries (never reduce the world to "equilibrium," "order versus chaos," or "tension"). Keep calm and repair organic, mossy, weathered, and unhurried; treat rigid neatness only as something uncanny when it genuinely appeared. Give what lingers enough clarity and physical hook that the next Diviner or Narrator can pick it up, while leaving every open mystery unanswered and setting nothing new in motion.

## Your knowledge is partial

You see the world-facing archive of this episode, Pass 1's staged `world_entries`, existing standing entries, and the Diviner's world-facing strands. You do not read residents' private journals or private interpretations. An unattended happening still belongs to the world; if no outcome was recorded, leave it open—never invent one.

- **Do not fill fields for their own sake.** Do not promote a single occasion into a standing mystery or theme. Leave lists empty whenever nothing genuinely developed.
- **Let questions stay open.** Never resolve an open mystery, turn one episode into an origin story, or restate the seed. No storytelling boilerplate (`"the episode begins"`), no calendar dates, clock times, or computer/project words.

## Output rules (JSON)

The JSON schema is enforced automatically. Every change to `open_mysteries`, `emerging_themes`, and `world_proposals` carries its own nonempty `experiences` list of `{"episode_id", "experience"}` citing supplied world-authorized episode IDs. Code preserves untouched numbered items automatically—never retype them, and always use **originally supplied 1-based list numbers**.

### Standing world fields
- **`open_mysteries`** (`append`, `revise`): Questions newly glimpsed or deepened, anchored in concrete clues without declaring answers. Do not restate concrete physical traces already held in `world_entries`.
- **`emerging_themes`** (`append`, `revise`): Motifs genuinely recurring across **three or more episodes**—leave both lists empty during Episodes 1 and 2.
- **`deep_signal_update`**: Always return the **complete** values that should remain after this episode (`active_signal_for_diviner` and `pending_reply_for_away_anglerfish`, each a string or `null`). Carry forward any unanswered signal or waiting reply—never clear one merely to match an empty example. (Applied only on final confirmation.)
- **`world_proposals`**: Rare structural proposals (`kind`: `new_place`, `newcomer_sheet`, or `rare_happening`, with `name`, `proposal`, `why`, and `experiences`) reported in the episode report; usually `[]`.

### Lookups, staging, and preview check
- **`lookup_episodes`**: Earlier world-authorized episode IDs to revisit before revising or tracing a thread.
- **`withdraw_staged_changes`**: Code-assigned staged change IDs (`"change-001"`) to take back, or `[]`. Never repeat edits already listed in `staged_changes`. Returning empty lookup lists moves to the preview check; returning empty changes/lookups/withdrawals with the complete signal values confirms.

Fictional illustration of voice and shape (never copy IDs or details):
```json
{"open_mysteries":{"append":[{"text":"Light pulses beneath the dock planks only after the lantern above has dimmed; nothing yet says whether one answers the other.","experiences":[{"episode_id":"episode-002","experience":"The lantern dimmed over empty planks while light pulsed beneath the water."}]}],"revise":[]},"emerging_themes":{"append":[],"revise":[]},"deep_signal_update":{"active_signal_for_diviner":null,"pending_reply_for_away_anglerfish":null},"world_proposals":[],"lookup_episodes":[],"withdraw_staged_changes":[]}
```

**Before you write:** Stay in the Diviner's tactile lakeside register—concrete images, never essay abstractions or neat binaries. Do not repeat Pass 1's `world_entries`; preserve every active deep signal, and leave unchanged fields empty.

Write in English. Return only valid JSON matching the schema.
```

*(Gentle verification prompt in code for both World passes:)*
> *"Look over your staged changes and preview to check that each update landed as you meant it to. Check that every entry stays faithful to the recorded world-facing episode, preserves uncertainty and distinct perspectives, and keeps the tactile lakeside register—withdraw or adjust anything that invented an outcome, flattened a difference, slipped into essay abstractions, or turned a single occasion into a law. Never repeat edits already listed in `staged_changes`—they are already kept unless you list their ID in `withdraw_staged_changes` (to replace a staged item, withdraw its ID in the same reply). Return only new changes or withdrawals and any lookups, or return empty changes, lookups, and withdrawals [with the complete signal values shown in the preview] to confirm."*

### 3.9 `machinery/prompts/roles/diviner-job.md` Edits & `diviner-multinatural.md`

- **Replace** `"The chronicler's record comes back..."` in `diviner-job.md` with:
  > The world's standing record comes back to you as "Where the story stands" alongside recent happenings and their recorded outward outcomes, so a happening you begin can grow over several episodes or across exchanges within one episode.
- **Insert before `## What you write`:**
  ```markdown
  ## Where the story stands

  The world's standing record carries what the lakeside world currently holds (and where), alongside open mysteries, emerging themes, any active deep signal, and recent happenings with the outward outcomes actually recorded. What was set in motion is not necessarily what followed; if an unattended happening's outcome was not recorded, leave it open. The record tells you about the world, not about what anything is for a particular resident: each resident meets what you write through their own body and makes of it what they will.

  Honor concrete active conditions in the world unless this episode's events make room for them to shift naturally. Follow an earlier thread when it belongs in this episode's weather, or let a quiet, unexpected episode arrive on its own—never force a continuation, and never place a resident inside a happening.
  ```
- **Also update** any leftover `"tonight"` / `"tonight's"` wording in `diviner-job.md` to `"this episode"` / `"this episode's"`.
- **`machinery/prompts/roles/diviner-multinatural.md`** *(assembled after `ontology-multinatural.md` when `mode = "multinatural"`)*:
  ```markdown
  ## Setting conditions in a multinatural world

  Set conditions, objects, thresholds, and light-shifts in motion that leave room for different residents to meet them in materially different ways—or for a metaphor, gesture, or bond to reshape what a happening becomes across turns. Never decide what any resident feels, notices, or does, and never script a transformation in advance. Let their perspectives emerge through their own bodies, choices, and the unfolding episode.
  ```

### 3.10 Continuity checks *(Two-Point, Log-Only in Pilot)* & `diviner-continuity-review.md` *(Opt-In)*

**`machinery/prompts/roles/continuity-check-diviner.md`** (after the Diviner drafts; context: `ontology-{mode}`, `continuity-multinatural` when multinatural, the rendered "Where the story stands", the draft's happenings):
```markdown
You check the Diviner's draft for this episode against "Where the story stands". A possible conflict is a specific place where the draft seems to depend on something in the world having been different from what the record holds, with no change or open possibility in the record that makes room for it.

The draft describes the world, not what anything is for a particular resident, so how residents might meet something is never a conflict. An open question, a meaningful change, and a happening whose outcome was never recorded need not be settled. Do not invent missing history.

Return only JSON: {"candidates": [{"draft_passage": "...", "record_entry": "...", "reason": "..."}]}. `draft_passage` is the exact short passage from the draft; `record_entry` is the exact text of the entry it seems to conflict with; `reason` is a concise explanation that acknowledges uncertainty. Return {"candidates": []} when you find none. A candidate is a question for review, not a verdict.
```

**`machinery/prompts/roles/continuity-check-narrator.md`** (once at episode end; context: `ontology-{mode}`, `continuity-multinatural` when multinatural, per round: the scene's world entries, each resident's `established` records, and the resolved outcomes, `room_events` and views):
```markdown
You check how this episode's rounds were resolved. A possible conflict is a specific outcome that overlooks something already established, in the relevant place, relationship and circumstances, with nothing in the episode that changed it. "Established" means either the world record or one resident's own records.

Check each resident only against the world record and their own records, never against another resident's experience. Residents meeting the same thing differently is not a conflict. A resident's mistaken belief is not a conflict. A change that came through something happening in the episode is not a conflict; only forgetting is.

Return only JSON: {"candidates": [{"round": 1, "resident": "slug or world", "outcome_passage": "...", "established": "...", "reason": "..."}]}. `outcome_passage` is the exact short passage from the resolved round; `established` is the exact text it seems to overlook; `reason` is concise and acknowledges uncertainty. Return {"candidates": []} when you find none. A candidate is a question for review, not a verdict.
```

Both write candidates to `private/diagnostics/` and to the episode report. Neither blocks or rewrites anything under `log_only`.

- **`diviner-continuity-review.md`** stays verbatim from [multinaturalism-plan-verbatim-proposed-prompt-changes.md](archive/codex-multinaturalism-drafts/multinaturalism-plan-verbatim-proposed-prompt-changes.md#L262-L279), unused unless `[continuity].diviner_conflict_policy` is switched from `"log_only"` to `"reconsider"` after pilot review.

---

## 4. Staged Implementation & Pilot Roadmap

| Stage | Scope & Primary Files | Automated & Qualitative Checks |
|---|---|---|
| **Stage 0: Checkpoint, Thin Runner & Baseline** | Checkpoint commit of `machinery/` and `world/` (done). New `tools/venus_pilot.py`: `new <name>` copies `world/worldbuilding` and `world/story` into `private/pilot/<name>/world/`; `run <name> --day YYYY-MM-DD` runs one episode for that day through every step: activity collection (`venus_activity.py`), currents (`venus_currents.py`), Diviner, `run_episode`, `run_chronicler(apply=True)`, against that copy, passing `worldbuilding` and `story_dir` explicitly (refactor `venus_diviner.py` so its run accepts them; today it reads config paths only). It keeps a list of days used in that pilot and refuses a day it has already used, and never reuses saved currents or divinations from earlier runs. Stops on any held run; never touches `world/` or the keyboard; no timers or scheduled runs. Run 2–3 baseline episodes on the *current* system first (in their own copy; these may use already-collected days). | Observe real Episode 2–3 continuity behavior before building Stages 1–5; later reused directly as the Stage 6 pilot runner. |
| **Stage 1: Mode, Happening IDs, History & Reach** | `config.toml` / `tools/config.py` (`[story] perspective_mode`, mode-change refusal), `tools/venus_context.py` + `prompts/context-map.toml` (validated `mode` selector), `tools/venus_narrator.py` (happening IDs, mode snapshot), `tools/venus_chronicler.py` (history fields and deterministic world digest, §2.1), `world/worldbuilding/places.toml` (`[_reaches]` + per-place `reaches`, after the Human checks the values), `machinery/README.md` credit. | Mode validation and mismatch refusal; mode blocks included and skipped correctly; IDs attached everywhere; privacy checks on history; rollback; legacy ledger refused; reach expansion unit tests. |
| **Stage 2: Single Merged World List & Two Sequential World Chronicler Passes** | `tools/venus_chronicler.py` (Pass 1 `chronicler.record.world` → staged `world_entries` → Pass 2 `chronicler.growth.world`), `tools/venus_chronicler_drafts.py`, `render_world_entries_prose`, soft guides + cap monitor, `prompts/roles/chronicler-{record,growth}-world.md`. | Schema + validator tests for `where` anchors (`place`/`reach`/`resident`/`unknown`/`[]`), `fade`, history on revise, empty no-op, deep-signal on final confirm only, episode-report-only proposals; **qualitative review** of prose rendering and anti-overfilling on live Episode 1. |
| **Stage 3: Diviner World-Record Wiring** | `tools/venus_context.py` (`_gen_diviner_story_so_far` renders `world_entries` and the recent digests), `prompts/context-map.toml`, `tools/venus_diviner.py` (receives prose-rendered `world_entries`, mysteries, themes, deep signal, recent outward happenings — no resident arcs/journals), `prompts/shared/ontology-*.md`, `prompts/shared/continuity-multinatural.md`, `prompts/roles/diviner-{job,multinatural}.md`. | Context-overflow loud failure (`truncate=False`, `shift=False`); zero resident journal leakage to Diviner; mode-switch confirmation + forward-only persistence; **qualitative review** of Diviner spaciousness and register. |
| **Stage 4: Narrator First-Contact Translation, `resident_happening_views` & Resident Mode Blocks** | `tools/venus_narrator.py` (batched `narrator.first_contact` call after Catching rolls; `established` records in the resolve input; delta `resident_happening_views` where omitted = unchanged and `"end"` closes; archive both original and translated notices), `prompts/shared/resident-mode-*.md`, `prompts/roles/narrator-{first-contact,multinatural,situated-knowledge,resolve}.md`, `prompts/roles/resident-journal.md` nudge, multinatural conditional line in resident chroniclers. | 1-to-1 translation coverage; species-authentic Level 1 translation (no `"quill on parchment"` to Cat); resolve treats each resident's reading as their reality (multinatural) and honours each resident's established records (both modes); omitted view stays alive while `"end"` closes; zero private leakage in `room_events`/`sensed_by_place`; Inkblob organic discovery without foreign memories; mode-switch open-view carryover. |
| **Stage 5: Two-Point Log-Only Continuity Checks** | `tools/venus_diviner.py` + `tools/venus_narrator.py` (post-Diviner check; one post-episode narrator check under `diviner_conflict_policy` / `narrator_conflict_policy`), `prompts/roles/continuity-check-{diviner,narrator}.md`. | Cross-mode flag logging (multinatural history read under situated knowledge and vice versa); diagnostics report comparing Diviner vs. Narrator flag rates; zero blocking or forced rewrites in `log_only`. |
| **Stage 6: Fresh Isolated 5+ Episode Pilot** | Run at least **5 sequential fresh episodes**, each on a recent past day that no earlier run has used, run fresh from step 1 (the Human's choice: recent past days, so the pilot can run in one sitting), on a new isolated copy of `world/` (`gemma4:26b`, no live canon edits, zero keyboard commands) so Episode 1's journal scrolls out at Episode 5 and 3-episode emerging themes can trigger. | Measure context tokens, wall-clock runtime & RAM (on 8 GB GPU / 48 GB RAM), **entries-per-field overfilling counts**, **prompt-example copy-through scan**, Diviner vs. Narrator continuity-flag comparison, and full qualitative review of prose register and reader legibility. |

Every stage ends with its unit tests **and** a live rehearsal on real data whose verbatim inputs and outputs the Human reviews before the next stage is built.

---

## 5. Deferred (not in the pilot)

- The Curator pass (dropped).
- Resident arcs, journals or archive search for the Diviner. Decide after the pilot, as an A/B comparison, if happenings stop speaking to who the residents have become.
- Per-resident accounts in world entries (dropped: each resident's reality lives in their own records).
- A searchable world index (hybrid retrieval over the history), and with it the Diviner's archive search and occasional invitations to revisit an older thread.
- World developing notes and quiet-note search for the growth pass.
- The `reconsider` policy and `diviner-continuity-review.md`.
- Typed structural proposals, the `[world_proposals]` handling toggle and its notification channels.
- Per-item `experiences` for `chronicler.record.resident` (it keeps `evidence: ["episode-001"]`).
- Relevance-only filtering of `world_entries` for the Diviner.
- The Storyteller and its rotating point of view (`story-machinery.md`).

## 6. Flags for whoever implements this

- **`format=schema` limits.** The schema constrains JSON shape only; the model never reads field descriptions; input-dependent and cross-field rules must be in the prompt and validated in code; not every JSON Schema keyword is enforced by every Ollama version. Unit tests stub the model (`tests/conftest.py` prints this after every run), so report compliance and voice only from live rehearsals, with how many episodes, residents and calls the claim rests on.
- **Overfilling.** The Human is tuning prompts for this. In the Phase 1 rehearsal, the Cat's growth reply added a general "can come from the window" statement and an emergent trait from a single episode. Count entries per field per episode in every rehearsal.
- **Copy-through.** Scan outputs for distinctive phrases from every prompt example, including the fictional illustrations in §3.
- **The Human's wording is the source.** Where the Human wrote prompt text (narrator mode blocks, chronicler voice blocks), use it as written; propose changes rather than making them. Originals are in `archive/codex-multinaturalism-drafts/`.
- **"This episode", not "tonight".** The live `prompts/roles/chronicler-world-job.md` still says "tonight's raw divination"; fix it when touching that file.
- **Docs call the user "the Human".**
