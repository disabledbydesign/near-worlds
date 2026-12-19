# Post-Pilot Prompting Drafts

**Status:** Drafted by Gemini against [post-pilot-tuning-plan.md](post-pilot-tuning-plan.md) (including §4.5 build-readiness items, Briefs 2–10, and Brief 11 Diviner range updates for `diviner-job.md`) for staged implementation and testing. Ready for the build agent to apply piece by piece alongside the corresponding code changes or isolated test harnesses.

*(Note: `D4` — Octopus character-sheet voicing — is creative material belonging to `world/` and has been applied directly to `world/worldbuilding/characters/octopus.toml` rather than stored here.)*

---

## Quick Index

| Item | Target file(s) in `machinery/` | Status in plan |
|---|---|---|
| **1. P1 + Track B V2** | `prompts/roles/chronicler-growth-world.md`, `prompts/block-text.toml` | Agreed (V2 selected) |
| **2. D2 — Turn proposals** | `prompts/roles/chronicler-growth-world.md`, `prompts/block-text.toml` | Agreed channel (turns table open) |
| **3. P3 — Self-imitation options** | `prompts/block-text.toml`, `prompts/roles/resident-how-night-goes.md`, `prompts/roles/chronicler-growth-resident.md` | Open options (a, c, d) |
| **4. D5 — Chronicler retry note** | `prompts/block-text.toml` | Direction agreed |
| **5. D6 — Parting-gesture field** | `prompts/roles/resident-evening.md`, `prompts/block-text.toml`, `prompts/roles/narrator-exchange.md` | Agreed |
| **6. D1a — Happening `kind` & digest-kinds** | `prompts/roles/diviner-job.md`, `prompts/block-text.toml` | Agreed (§4.5); code pending |
| **7. Track C + D-ii.5** | `prompts/roles/chronicler-growth-resident.md` | Agreed (3-op only; no `correct` op) |
| **8. Track D — G1, G2, G3, G4, G5, G6, G7(a), G11** | World & resident chronicler prompts, `prompts/block-text.toml`, Test 1–4 slices | G1–G2, G11 agreed; G3–G6 Tests 1–4; G7(a) in Track C replay |
| **9. C3 — Carried-in conditions** | `prompts/roles/narrator-resolve.md`, `tools/venus_context.py` | Agreed (C3 code built; narrator marker pending) |
| **10. §4.7 — 2-ep traits, note `promote`, Diviner silt** | `prompts/roles/chronicler-growth-resident.md`, `prompts/roles/chronicler-growth-world.md`, `prompts/roles/diviner-job.md`, `prompts/block-text.toml` | Agreed (§4.7 / Brief 4) |
| **11. Narrator: body, not reaction** | `prompts/roles/narrator-resolve.md`, `prompts/shared/narrator-resolve-views-multinatural.md`, *(optional `block-text.toml`)* | Agreed core + 2 open choices (Brief 5; 1B + 2B selected) |
| **12. S1 holding follows mood, S-1 comedy, Brief 6 fixes** | `prompts/block-text.toml`, `prompts/roles/narrator-judge.md`, `prompts/roles/narrator-job.md`, `prompts/roles/narrator-resolve.md`, `prompts/roles/chronicler-growth-resident.md` | Agreed (§4.8 / Briefs 6 & 7) |
| **13. Moods with weight, non-distress conditions, startle & `promote` cleanups** | `prompts/moods.toml`, `prompts/conditions.toml`, `prompts/block-text.toml`, `prompts/roles/resident-round.md`, `prompts/explain/dice.md`, `prompts/roles/resident-how-night-goes.md`, `prompts/roles/narrator-exchange.md`, `prompts/roles/chronicler-growth-*.md` | Built & merged (Brief 8) |
| **14. Wider-register examples, condition cues, standing-conditions heading** | `prompts/roles/narrator-resolve.md`, `prompts/roles/resident-journal.md`, `prompts/block-text.toml`, `prompts/conditions.toml` | Built (Brief 9) |
| **15. `emboldened` frame, merged G7(a), D1a `this episode`, G11 `[consolidation]`** | `prompts/conditions.toml`, `prompts/roles/chronicler-growth-resident.md`, `prompts/block-text.toml` | Brief 10 (merged G7(a) awaits replay read) |
| **16. Diviner range: `kind`, `woven_into_the_cosmology`, `what_begins`, `what_it_leaves_open`** | `prompts/roles/diviner-job.md` | Agreed (Brief 11) |
| **20. §4.12 — `where`-second Diviner schema, local sensing scope, & rolled starting-place dice** | `prompts/roles/diviner-job.md`, `prompts/block-text.toml`, `prompts/context-map.toml`, `rules/dice.toml`, `tools/venus_dice.py`, `tools/venus_diviner.py`, `tools/venus_context.py`, `tools/venus_pilot.py`, `tools/venus_replay.py` | Prompt wording applied; Python plumbing ready for Codex (can pair with §19 D3) |
| **21. Brief 13 — Section 18–20 wording gaps & Part A/B/C sign-off** | `prompts/roles/chronicler-growth-resident.md`, `prompts/roles/diviner-job.md`, `prompts/roles/chronicler-record-world.md`, `prompts/block-text.toml` | Ready for Codex (clears `PENDING-GEMINI` placeholders) |
| **24. Brief 15 — Presence check happenings visibility, positive `open_mysteries` elicitation, single-target mystery `revise`, & shared `reveals`** | `prompts/roles/chronicler-presence-world.md`, `prompts/roles/chronicler-growth-world.md`, `prompts/block-text.toml`, `tools/venus_context.py`, `tools/venus_world_passes.py` | Ready for Codex (handoff from `s22-world` Ep 1–3) |

---

## 1. P1 + Track B V2 (`chronicler-growth-world.md` & `block-text.toml`)

Covers **P1** (stop restating Pass 1 `world_entries`, avoid two-sided either/or framings without quoting forbidden templates, add `open_mysteries.fade`) alongside **Track B V2** (`world_developing_notes`, 3+ distinct episodes rule replacing the Episode 1–2 ban on `emerging_themes`, tactile lakeside theme example, and the scroll-out citation reminder).

### `prompts/roles/chronicler-growth-world.md` — replacement for `## Output rules (JSON)` & illustration

```markdown
## Output rules (JSON)

The JSON schema is enforced automatically. Every change to `open_mysteries`, `world_developing_notes`, `emerging_themes`, and `world_proposals` carries its own nonempty `experiences` (or `experiences_append`) list of `{"episode_id", "experience"}` citing **only** episode IDs currently supplied under authorized episodes. If an older episode has scrolled out of view and you need to cite it, request it in `lookup_episodes` first; once supplied, you may cite it. Code preserves untouched numbered items and active notes automatically—never retype them, and always use **originally supplied 1-based list numbers** (and supplied note IDs).

### Standing world fields
- **`open_mysteries`** (`append`, `revise`, `fade`): Unanswered questions newly glimpsed or deepened, anchored in concrete clues. Write each mystery in present tense as a single open question pointing at what remains unexplained—not a restatement of a physical trace already held in `world_entries`, and not a pair of competing explanations to pick between. When an episode deepens or shifts an existing numbered mystery, use `revise` on that number rather than appending a near-duplicate. Use `fade` (`{"index": 2, "experiences": [...]}`) when a mystery has clearly spent itself—for example, when a fleeting phenomenon vanished without leaving a thread, or when the underlying `world_entry` it hung on has faded.
- **`world_developing_notes`** (`start`, `append_experience`, `set_status`): Your working threads for recurring images, rhythms, or crossings that have not yet gathered three distinct episodes for `emerging_themes`.
  - `start`: `{"text": "...", "experiences_append": [{"episode_id": "...", "experience": "..."}]}` for a genuinely new recurring thread, written in past tense and concrete lakeside prose.
  - `append_experience`: `{"id": "<supplied-note-id>", "experiences_append": [{"episode_id": "...", "experience": "..."}]}` whenever this episode adds a new beat to an existing active note. Prefer extending an existing note over starting a near-duplicate.
  - `set_status`: `{"id": "<supplied-note-id>", "status": "quiet"}` to quiet an active note once it has been promoted into `emerging_themes` or has clearly run its course. (If an earlier thread ever returns later, start a fresh note with `start`.)
- **`emerging_themes`** (`append`, `revise`): Motifs genuinely recurring across **three or more distinct episodes**. This field is always open once a thread has earned at least three distinct episode IDs in `experiences` (typically after growing across episodes in `world_developing_notes`). Request any scrolled-out earlier episode via `lookup_episodes` before citing it, and quiet the promoted note with `set_status`. Write each theme as a concrete, tactile lakeside motif grounded in recurring images, materials, rhythms, or thresholds—lived sensory texture rather than abstract commentary. When an episode deepens an existing numbered theme, use `revise` on that number rather than appending a near-duplicate.
- **`deep_signal_update`**: Always return the **complete** values that should remain after this episode (`active_signal_for_diviner` and `pending_reply_for_away_anglerfish`, each a string or `null`). Carry forward any unanswered signal or waiting reply—never clear one merely to match an empty example. (Applied only on final confirmation.)
- **`world_proposals`**: Rare proposals reported in the episode report; usually `[]`. *(See §2 below for the `happening_turn` kind.)*
```

### Fictional illustrations (replaces lines 26–29 of `chronicler-growth-world.md`)

Starting a mystery and extending a developing note:
```json
{"open_mysteries":{"append":[{"text":"Pale light pulses beneath the dock planks only after the lantern above has dimmed, leaving what draws the two lights together unexplained.","experiences":[{"episode_id":"episode-002","experience":"The lantern dimmed over empty planks before a slow glow rose under the boards."}]}],"revise":[],"fade":[]},"world_developing_notes":{"start":[],"append_experience":[{"id":"<supplied-note-id>","experiences_append":[{"episode_id":"episode-002","experience":"Wet reeds bent shoreward at dusk even while the air stayed flat and still."}]}],"set_status":[]},"emerging_themes":{"append":[],"revise":[]},"deep_signal_update":{"active_signal_for_diviner":null,"pending_reply_for_away_anglerfish":null},"world_proposals":[],"lookup_episodes":[],"withdraw_staged_changes":[]}
```

Promoting a three-episode motif to `emerging_themes`, quieting its note, and fading a spent mystery:
```json
{"open_mysteries":{"append":[],"revise":[],"fade":[{"index":1,"experiences":[{"episode_id":"episode-004","experience":"The faint ringing on the porch rail had vanished without a trace over two quiet nights."}]}]},"world_developing_notes":{"start":[],"append_experience":[],"set_status":[{"id":"<supplied-note-id>","status":"quiet"}]},"emerging_themes":{"append":[{"text":"Shoreline water and indoor glass keep answering each other—damp reflections lingering on windowpanes long after the mist outside has drifted back toward the reeds.","experiences":[{"episode_id":"episode-001","experience":"Condensation traced faint ripples along the study glass while the dock lay under mist."},{"episode_id":"episode-003","experience":"The windowpane held a pale greenish sheen matching the glow beneath the planks."},{"episode_id":"episode-004","experience":"Beads of lake dew gathered inside the sill as the fog pulled off the water."}]}],"revise":[]},"deep_signal_update":{"active_signal_for_diviner":null,"pending_reply_for_away_anglerfish":null},"world_proposals":[],"lookup_episodes":[],"withdraw_staged_changes":[]}
```

### `prompts/block-text.toml` (`[world_passes]` additions/updates)

```toml
growth_request = "Tend the world's open mysteries, developing notes, emerging themes, signals, and proposals for Episode {episode} and return JSON."
world_developing_notes_heading = "## Current active `world_developing_notes`"
# Replace `themes_closed` (Episode 1-2 ban removed in V2) with:
themes_rule = "Promote a motif to `emerging_themes` only once it cites three or more distinct supplied episode IDs (request scrolled-out episodes in `lookup_episodes` first if needed)."
```

*(Also add the same one-line scroll-out citation reminder to `prompts/roles/chronicler-record-world.md` line 26: "Cite only episode IDs currently supplied under authorized episodes; request any scrolled-out earlier episode in `lookup_episodes` first before citing it.")*

---

## 2. D2 — Happening-Turn Proposals via `world_proposals`

For `prompts/roles/chronicler-growth-world.md` (line 20, once code adds `"happening_turn"` to `PROPOSAL_KINDS` in `tools/venus_world_passes.py` and displays the current turns list in Pass 2's input).

### Wording for `prompts/roles/chronicler-growth-world.md`

```markdown
- **`world_proposals`**: Rare structural proposals (`kind`: `new_place`, `newcomer_sheet`, `rare_happening`, or `happening_turn`, with `name`, `proposal`, `why`, and `experiences`) surfaced in the episode report for human review; usually `[]`.
  - Use `happening_turn` when an episode shows a happening shifting or behaving in a clear, repeatable way that the current turns table does not cover. Put a short present-tense verb phrase in `name` (matching the cadence of existing turns), describe in `proposal` how the happening changes and where it can be sensed when that turn is rolled, and explain in `why` what unfolded in this episode that calls for it.
```

### Fictional fragment for `world_proposals` (`happening_turn`)

Lead-in line (matching the cadence of the full-reply illustrations in `prompts/roles/chronicler-growth-world.md` while keeping clear that this is an item inside `world_proposals`):

````markdown
Proposing a new `happening_turn` (an entry inside `world_proposals`):
```json
{"kind":"happening_turn","name":"settles into an object","proposal":"Leaves the open air and clings to one nearby object at its current place, sensed only at close range until moved or disturbed.","why":"The pale static gathered onto the brass telescope barrel and stopped carrying across the porch, a shift none of the existing turns describe.","experiences":[{"episode_id":"episode-004","experience":"The static drew inward off the window glass and pooled around the telescope tube."}]}
```
````

### Companion `prompts/block-text.toml` label (`[world_passes]`)

```toml
turns_heading = "## Current happening turns (read-only)"
turns_intro = "The turns dice can currently roll for happenings. Propose a `happening_turn` in `world_proposals` only when this episode showed a distinct shift that none of these cover:"
```

---

## 3. P3 — Self-Imitation Options

Modular prompt-level options matching `post-pilot-tuning-plan.md` §4.2 P3 so any subset can be tested alongside the `D5` measurement tool. *(Option `(b)` is a config change in `[continuity].recent_episodes`, needing no prompt edit.)*

### Option (a) — Show only `what_lingers` from past journals (`prompts/block-text.toml`)

```toml
resident_recent_heading = "### What lingered from recent episodes"
resident_recent_item = "- **Episode {episode} (ending at {place}):** {what_lingers}"
resident_recent_item_no_lingers = "- **Episode {episode} (ending at {place}):** Quiet night; nothing particular lingered."
```

### Option (c) — Frame past journals & recalled memories as history, not phrasing to repeat

1. **`prompts/block-text.toml`** (`[state_render]` and `[memories]`):
```toml
[state_render]
resident_recent_intro = "These are your own memories of recent nights so you know what happened—meet this episode with fresh senses and let tonight's mood find its own words rather than echoing past phrasing."

[memories]
intro = "Earlier moments that come back to you right now (lived history to orient by, not wording to repeat):"
```

2. **`prompts/roles/resident-how-night-goes.md`** (one bullet under `**Rules of play:**`):
```markdown
- Let past journals and recalled memories orient you to what happened without repeating their turns of phrase—meet each new night with fresh senses and let tonight's mood find its own words.
```

3. **`prompts/block-text.toml`** (`[turn_recap]` checklist first bullet, tightening line 186):
```toml
checklist = "- Write freshly in {name}'s own sentence rhythm and sensory world, letting tonight's mood shape new phrasing rather than repeating earlier journals or echoing the weather's wording.\n- Filter your reading and impulse through your current mood and any active conditions above.\n- Lead with {name}'s real body, senses, and creature habits rather than defaulting to human gestures—and never use spoken words.\n- Describe what you set out to do directly without assuming the outcome (avoid stiff phrasing like 'I intend to...'), and never write what another creature thinks or does.\n- Return only valid JSON matching the fields below."
```

### Option (d) — Growth Chronicler writes sheet lines in plain words (`prompts/roles/chronicler-growth-resident.md`)

Add under `## Your knowledge is partial` (or `## How standing fields work`):

```markdown
- **Keep standing sheet lines in plain, direct words.** Stay inside {name}'s perspective and senses (`you`/`your`), but write `world_knowledge`, `emergent_traits`, and `relationship_updates` plainly—do not lift striking similes, pet phrases, or poetic metaphors out of {name}'s journal onto the sheet. Let a vivid image live in the episode where it was felt, so the sheet carries what {name} lived or believes without locking them into repeating the same phrase every night.
```

---

## 4. D5 — Chronicler Worn-Phrase Retry Note

When code's post-episode sociolinguistic check flags a staged/proposed sheet or world line for reusing an overused image or worn phrase, code asks for **one** targeted rewrite without changing the underlying facts or JSON schema.

### `prompts/block-text.toml` (`[chronicler]` additions)

```toml
# One-shot retry when code flags repeated phrasing in a newly written resident sheet line (D5).
worn_phrase_retry_resident = "One of your staged entries repeats wording that has come up often across recent episodes ({flagged_items}). Keep the exact memory, belief, or habit you recorded and stay in {name}'s voice (`you`/`your`), but rewrite that line in fresh, plain words drawn from what {name} actually sensed tonight. Withdraw the flagged change ID and submit its fresh replacement in the same reply, leaving your other staged changes untouched."

# One-shot retry when code flags repeated phrasing in a newly written world entry or world growth item (D5).
worn_phrase_retry_world = "One of your staged entries repeats wording that has come up often across recent episodes ({flagged_items}). Keep the exact observation and evidence intact, but rewrite that line in fresh, concrete lakeside language drawn directly from what occurred tonight. Withdraw the flagged change ID and submit its fresh replacement in the same reply, leaving your other staged changes untouched."
```

*(Where `{flagged_items}` is formatted by code as e.g. `change-002 (reused image "moth")` or `change-002 (repeated phrase "the stillness is too loud")`—naming the repeated phrase only in this single-line chronicler rewrite, never in resident play prompts.)*

---

## 5. D6 — Parting-Gesture Field & Seen-Departure Wording

### `prompts/roles/resident-evening.md` (updated Opening prompt)

```markdown
Choose where you want to go as this episode begins from what you know and sense, and describe what you want to do from your mood, any active conditions, the visible sky and lake, who you saw head out before you, and your own instincts. You can explore or follow an uncertain idea; you do not decide what you find. A quiet episode is a whole episode.

Return JSON with:

- `where_i_go`: where you want to go, in your own words.
- `my_opening`: what you are doing there as this episode begins and why there, in first-person voice. A paragraph.
- `parting_gesture`: optional (`null` if you slip off quietly without showing anyone anything). If you leave the others with a brief visible gesture, sound, posture, or shift of body as you go, write one short sentence describing strictly what someone nearby could visibly see or hear—non-verbal and grounded in your body, without explaining what it means.
```

### `prompts/block-text.toml` (`[evening]` updates for D6 Step 1 + parting gesture)

When the destination is the watcher's own place or a neighbouring one, code uses `leaver` / `leaver_with_gesture` with `{where}`. When the destination lies further away, code uses `leaver_direction` / `leaver_direction_with_gesture` with `{first_place}` (the watching resident's own name for the first place on the route the leaver took).

```toml
[evening]
leavers_heading = "**Before you chose, you noticed:**"
leaver = "- {who} headed toward {where}."
leaver_with_gesture = "- {who} headed toward {where}. As they went: {gesture}"
leaver_direction = "- {who} headed off in the direction of {first_place}."
leaver_direction_with_gesture = "- {who} headed off in the direction of {first_place}. As they went: {gesture}"
no_leavers = "**Before you chose:** No one else has left yet."
```

### Narrator input & translation cue for `parting_gesture` (`tools/venus_context.py` + `prompts/roles/narrator-exchange.md`)

When reusing `narrator.exchange` to translate an opening `parting_gesture`:
- **Replace** the exchange action label `**Speaker's outward intention (`what_i_do`):**` with:
  ```markdown
  **Opening parting gesture (`parting_gesture`, as they leave):** {gesture}
  ```
- **Omit** the `**Communication roll:**` line on parting-gesture calls. There is no roll for a parting gesture, and showing `clear housemate cue (no roll)` falsely frames an unmediated departure movement as a housemate communicative cue whose meaning landed cleanly.
- Keep the existing bullet in `prompts/roles/narrator-exchange.md`:
  ```markdown
  - When translating an opening `parting_gesture` (rather than a mid-episode exchange), describe strictly what the watcher visibly saw or heard as the other left, leaving whatever it might mean entirely to the watcher.
  ```

---

## 6. D1a — Happening `kind` Field & Digest-Kinds Input Wording

`prompts/roles/diviner-job.md` (line 22) already carries D1a's main prompt instruction (*"Vary the kind of happening..."*). Per §4.5, the Diviner tags each happening with a short free-text `kind`, which code saves in the world digest and feeds back inside `diviner_story_so_far`.

### `prompts/roles/diviner-job.md` — `kind` field under `happenings` (first position, before `name`; updated by §16 / Brief 11)

```markdown
  - `kind`: choose this **first** to shape what actually happens—a short free-text phrase (one to four words) naming the concrete sort of event, its scale, and its feel (not a label pasted on afterward, and not a resident's emotion). Coin whatever fits this episode's weave—a found curio, a pocket of warmth, a small comic mishap, a passing wild creature, a quiet bit of weather, a gentle domestic quirk, or an uncanny shift—rather than cycling through the same labels night after night.
```

### `prompts/block-text.toml` (`[diviner_story]` additions)

```toml
recent_kinds = "### Kinds of happenings recently set in motion"
recent_kinds_intro = "The kinds of happenings that began over the last few episodes—notice if the same kind keeps repeating, and let this episode span fresh scales and textures:"
recent_kinds_item = "- Episode {episode}: {kinds}"
```

### Optional half-sentence tie-in in `prompts/roles/diviner-job.md` (line 28)

Change:
> `...alongside open mysteries, emerging themes, any active deep signal, and recent happenings with the outward outcomes actually recorded.`

To:
> `...alongside open mysteries, emerging themes, any active deep signal, the kinds of happenings recently set in motion, and recent happenings with the outward outcomes actually recorded.`

---

## 7. Track C + D-ii.5 — Append-Centered Resident `developing_notes`

Applies two agreed changes to `prompts/roles/chronicler-growth-resident.md`:
1. **Track C:** Split `{append, revise}` into the 3-op set `start` / `append_experience` / `set_status` (skipping a separate `correct` op so text rewriting cannot compete with `append_experience`; same-episode slips use `withdraw_staged_changes` during preview check, and older notes can be quieted and restarted).
2. **D-ii.5:** Remove `world_knowledge` from `developing_notes` categories, remove the 8-note `world_knowledge` soft guide, and stop routing single-episode world observations to `developing_notes`.

*(Combine with Track D **G1**, **G3**, and **G7(a)** in §8 below when running Track C's resident replay.)*

### Replacement for `### Private Growth Chronicler notes (unseen by {name})` in `chronicler-growth-resident.md`

```markdown
### Private Growth Chronicler notes (unseen by {name})

- **`developing_notes`** (`start`, `append_experience`, `set_status`): Your private working notes for slow threads in {name}'s habits or relationships that are still taking shape across episodes. (`world_knowledge` does **not** use developing notes—record lasting discoveries or {name}'s lived beliefs directly on `world_knowledge`.) Code preserves untouched active notes and supplies them next episode.
  - `start`: `{text, related_fields, related_residents, experiences_append}` to begin a genuinely new thread, written in second person (`you`/`your`) and past tense from {name}'s perspective. `related_fields` chooses from `emergent_traits` and `relationship_updates`. Include at least one eligible slug in `related_residents` if and only if `relationship_updates` is listed (otherwise `[]`).
  - `append_experience`: `{id, experiences_append, optional related_fields, optional related_residents}` to add tonight's concrete experience to an existing active note (or a quiet note you already read in full via `search_quiet_notes`). Code keeps the note's original text and full chronological trail of experiences intact—prefer extending a living note over starting a duplicate.
  - `set_status`: `{id, status: "quiet" | "active"}` to quiet a note after promoting it or when its thread has run its course, or to reactivate a quiet note you read in full via `search_quiet_notes`.
  - **Only touch IDs actually listed under `## Your private active developing notes`** (or quiet notes you already read in full). If no notes are listed, leave `append_experience` and `set_status` empty.
  - **Promoting a mature note:** When a note has gathered enough lived episodes to belong on the sheet (`emergent_traits` or `relationship_updates`), call `lookup_episodes` on any earlier cited episodes that have scrolled out of view so you check the full trajectory before promoting, write the standing sheet entry, and quiet the note with `set_status`.
  - **Soft guides:** 8 `emergent_traits` notes and 3 per resident; if a soft-guide notice appears, review for notes ready to rest quietly.
```

### D-ii.5 updates to existing lines in `chronicler-growth-resident.md` (B+C baseline)

Apply these exact edits alongside the `developing_notes` block above so `world_knowledge` is removed from developing-note routing without confounding Test 1 (`G3`):

- **Line 11:**
  ```markdown
  - **Route tentative first-episode trait and relationship threads to `developing_notes`, not the sheet.** When a new habit or relationship shift is still taking shape, put it in `developing_notes` *instead of* `emergent_traits` or `closeness_delta`, and leave those standing fields unchanged.
  ```
- **Line 24 (`world_knowledge`):**
  ```markdown
  - **`world_knowledge`** (`append`, `revise`, `remove`): Specific lasting discoveries, recurring patterns, or {name}'s own settled private hunches—in {name}'s voice (`you`/`your`). Do **not** add a one-off sound, shadow, or passing weather as `"X can happen"`—leave `world_knowledge` empty instead. Use `remove` (`{index, experiences}`) only when an existing entry no longer fits (never remove or erase foundational baseline entries from {name}'s starting home).
  ```
- **Line 71 (`**Before you write:**`):**
  ```markdown
  **Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)**. Park tentative trait threads and ordinary relationship moments in `developing_notes` *instead of* `emergent_traits` or `closeness_delta`; never restate a base startle habit as an emergent trait; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.
  ```

### Equal-prominence JSON fragments for `developing_notes`

```markdown
- Starting a new developing note (`start`): `{"text":"You lingered after the overhead shimmer stalled twice, waiting to see whether a third pulse would follow—too early to tell whether you will keep watching for it.","related_fields":["emergent_traits"],"related_residents":[],"experiences_append":[{"episode_id":"episode-001","experience":"The pale shimmer stalled twice in the hush and you held still waiting for a third pulse."}]}`
- Extending an existing developing note (`append_experience`): `{"id":"<supplied-note-id>","experiences_append":[{"episode_id":"episode-002","experience":"You paused beside the sill again as the lantern light dipped, waiting to see if the rhythm returned."}]}`
- Quieting a promoted or spent note (`set_status`): `{"id":"<supplied-note-id>","status":"quiet"}`
```

---

## 8. Track D — Generalization Review Wording (`G1`–`G7(a)`, `G11`)

Structured so each test (`Test 1`–`Test 4`) can be run one variable at a time against the `pilot5` baseline, then combined cleanly.

---

### G1 — Past Tense (Except Where Present Tense Fits) *(Agreed)*

#### 1. `prompts/roles/chronicler-record-world.md`
Add under `## What belongs in world_entries`:
```markdown
- **Write in the past tense.** Record each `world_entries` item and each `experiences` note as what happened on that night, not as a timeless present state (code supplies how many nights ago it was last seen). Never write relative time words like "last night" or "on the second night" inside the prose.
```

Update the fictional JSON illustration (line 30) to model past tense:
```json
{"world_entries":{"append":[{"text":"A hairline crack split the leeward glass of the porch lantern, spilling a thin pale sliver onto damp wood.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The lantern pane cracked in a sharp gust while no resident was outside."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
```

#### 2. `prompts/roles/chronicler-growth-world.md`
Add under `## Output rules (JSON)`:
```markdown
- **Tense by field:** Write `world_developing_notes` and all `experiences` lines in the **past tense** (recording what happened). Write `open_mysteries` and `deep_signal_update` in the **present tense** (a question open now, a signal still waiting).
```

#### 3. `prompts/roles/chronicler-growth-resident.md`
Add under `## Your knowledge is partial`:
```markdown
- **Tense by field:** Write `developing_notes`, `emergent_traits`, relationship `ways`, all `experiences` lines, and any `world_knowledge` entry about something that happened in the **past tense** (recording what {name} lived, tried, or noticed; code tracks when and how often). Use the **present tense** where it fits: `regard` (how {name} feels now), `known_places` spatial relationships (how places sit beside one another), and `world_knowledge` lines about lasting baseline facts (such as who you live beside or steady features of your own surroundings).
```

Update the fictional illustrations (lines 63–65) so `developing_notes`, `ways_append`, and `experiences` all model past tense consistently:
- `developing_notes` (`start`): shown in §7 above.
- `ways_append`: `{"text":"You paused a few lengths back and matched their slow rhythm, and they eased closer without darting off.","experiences":[{"episode_id":"episode-002","experience":"You held back at the edge of the shadows and matched their slow stillness until they drifted nearer."}]}`

*(Note: `prompts/roles/chronicler-record-resident.md` already enforces past tense on lines 13 & 41—no G1 edit needed there.)*

---

### G2 — Entry Age Labels (`prompts/block-text.toml`) *(Agreed)*

Code computes age from an entry's newest `experiences` episode and attaches it to every world entry shown to the **Diviner** (`diviner_story`) and the **Narrator** (`narrator_story` and `narrator_resolve`).

```toml
[world_entry_age]
# Code-computed recency appended to world entries for the Diviner and Narrator (G2),
# and to resident sheet lines when rendering frequency/recency (G7a).
last_night = "last night"
nights_ago = "{n} nights ago"
long_ago = "long ago"

# Default wrapper (pre-G6, or for phenomena once G6 lands):
last_seen = "last seen {age}"
# Lasting-change wrapper (once G6 separates lasting changes from phenomena):
lasting_change = "recorded {age}"
# Full suffix placed after an entry line:
suffix = " ({label})"
```

**Optional 1-sentence orientation lines** for the Diviner and Narrator:
- `prompts/roles/diviner-job.md` (`## Where the story stands`):
  > Each world entry carries how long ago it was last seen—treat recent entries as fresh in the world, and older ones as traces that have sat undisturbed unless tonight's weather wakes them.
- `prompts/roles/narrator-job.md` (where scene world entries are mentioned):
  > World entries carry how long ago they were last seen—let a trace from several nights ago feel weathered and older in the scene unless something renewed it tonight.

---

### G3 — Remove Quoted Forbidden Patterns *(Test 1: strictly one-variable edits on top of the B+C baseline)*

Re-anchored to the exact prompt text as it stands **after** drafts §1 (Track B V2) and §7 (Track C + D-ii.5) are applied. Every row removes only quoted or named forbidden forms, leaving positive guidance and changing one variable only.

*(Dropped from the pre-B/C table: `prompts/roles/chronicler-growth-world.md` `open_mysteries`, because §1 already replaces that line without quoting `"whether X or Y"`.)*

| File & location | Post-B/C baseline phrasing | Test 1 replacement (positive-only) |
|---|---|---|
| `prompts/roles/chronicler-growth-resident.md:10` | `A single unexplained sound, shadow, or passing weather is already remembered in {name}'s journal and arc; **never promote \`"X can happen"\` from one occasion into \`world_knowledge\`**, and **never restate an existing base habit or startle reflex from {name}'s sheet as an \`emergent_trait\`**.` | `A single unexplained sound, shadow, or passing weather already lives in {name}'s journal and arc; keep \`world_knowledge\` for specific discoveries or {name}'s own lived beliefs, and keep \`emergent_traits\` for habits genuinely new beyond {name}'s starting sheet.` |
| `prompts/roles/chronicler-growth-resident.md:24` *(post-§7 D-ii.5 text)* | `Do **not** add a one-off sound, shadow, or passing weather as \`"X can happen"\`—leave \`world_knowledge\` empty instead.` | `Record specific discoveries or {name}'s own particular beliefs about what they lived; leave \`world_knowledge\` empty when a passing sound, shadow, or weather simply happened and moved on.` |
| `prompts/roles/chronicler-record-resident.md:3` | `...so that when {name} wakes into the next episode they feel what they lived—without turning a single occasion into a permanent rule or fixed trait.` | `...so that when {name} wakes into the next episode they feel what that particular night was like, while staying free to meet the next one freshly.` |
| `prompts/roles/chronicler-record-resident.md:12` | `If starlight, mist, or water felt heavy, eerie, or restless this time, remember it as *what this occasion felt like*—never as a permanent law of the lake or sky, and never as a fixed trait defining {name}.` | `If starlight, mist, or water felt heavy, eerie, or restless this time, remember it specifically as *what this occasion felt like*—anchored to that single night.` |
| `prompts/roles/chronicler-record-resident.md:41` | `...no outside summaries, no clinical emotion labels, no turning one night into a law.` | `...no outside summaries, no clinical emotion labels, keeping every memory anchored to the particular night it was lived.` |
| `prompts/roles/chronicler-growth-addendum.md:5` | `A sound, pressure, light or current occurring once is already remembered in the episode record; saying it "can" happen merely restates that occurrence as a general property. Do not add or revise standing knowledge for that alone.` | `A sound, pressure, light, or current occurring once is already remembered in the episode record; add to standing knowledge only when {name} made a concrete discovery or formed their own particular, unresolved belief about what they met.` |
| `prompts/roles/narrator-multinatural.md:3` | `What a happening is may develop across rounds; do not force one explanation or turn an isolated moment into a permanent rule.` | `What a happening is may develop across rounds; let each moment stay open to shift as encounters unfold.` |
| `tools/venus_chronicler_drafts.py:106` & `:334` *(verify string)* | `...slipped into an outside summary, invented an unexperienced detail, or turned a single occasion into a permanent rule.` | `...slipped into an outside summary, invented an unexperienced detail, or generalized beyond what this particular night showed.` |
| `tools/venus_world_passes.py:42` *(verify string)* | `...slipped into essay abstractions, or turned a single occasion into a law.` | `...slipped into essay abstractions, or overstated what this single episode actually left behind.` |

---

### G4 — World Record Pass 1 Becomes a Tide-Line *(Test 2)*

Strictly honors the boundary in `post-pilot-tuning-plan.md`: **only Paragraph 1** of `prompts/roles/chronicler-record-world.md` changes; **Paragraph 2 (*"Write as an unhurried witness..."*) stays word for word.**

#### Revised Paragraph 1 (`prompts/roles/chronicler-record-world.md`, line 1)

```markdown
You are the world record Chronicler, walking the tide-line after an episode ends. You record what the night washed up in `world_entries`, knowing the next tide carries most of it back out—only what is heavy enough to stay remains. Your record keeps the Diviner and Narrator from losing track of concrete traces, changed places, lingering phenomena, commitments, and continuing threads that are actually still there.
```

*(Optional companion tweak to `prompts/block-text.toml` `[world_passes]` if you want the list header aligned with Test 2: `world_entries_heading = "## What the tide-line still holds (numbered \`world_entries\`)"` — leave untouched when keeping Test 2 strictly inside `chronicler-record-world.md`.)*

---

### G5 — "Show the Line" for Kept Entries *(Test 3)*

#### Option A — Inside Pass 1 (`prompts/roles/chronicler-record-world.md`)

Add under `## What belongs in world_entries`:

```markdown
- **Show the line for active phenomena and arrangements.** For each currently numbered entry describing a phenomenon or temporary arrangement, check tonight's outward episode record:
  - If tonight's record still shows it, return `"status": "shown"` with an **exact verbatim quote** copied from tonight's episode slice in `evidence_quote`.
  - If that quoted line shows the phenomenon or arrangement has shifted into a new state, also use `world_entries.revise` on that number so the entry's text reflects the newest state (code keeps the earlier wording in history).
  - If tonight's episode did not show it, return `"status": "not_shown"` with `"evidence_quote": null`. Marking an entry `not_shown` does **not** delete it—it simply leaves its last-seen age where it is.
```

Add under `## Output rules (JSON)`:

```markdown
- **`entry_checks`**: One object per numbered active phenomenon or arrangement entry: `{"index": 1, "status": "shown" | "not_shown", "evidence_quote": "<exact verbatim line from tonight's episode slice, or null>"}`. Code verifies every `evidence_quote` word for word against tonight's slice.
```

#### Option B — Narrow Separate Call Alternative (standalone prompt)

If Test 3 runs "show the line" as a dedicated narrow call ahead of Pass 1:

```markdown
You are checking whether earlier world entries appeared in tonight's outward episode record.

For each numbered active entry listed below, read tonight's outward episode slice and decide only whether the slice shows that entry still present or active:
- If it appears, return `"status": "shown"` and copy one **exact, word-for-word** sentence or phrase from tonight's slice into `evidence_quote`. Set `"state_changed": true` if the quoted line shows the phenomenon or arrangement has shifted from the entry's current wording, otherwise `false`.
- If tonight's slice does not show it, return `"status": "not_shown"`, `"evidence_quote": null`, and `"state_changed": false`.

Do not infer, extrapolate, or paraphrase—every `evidence_quote` must appear verbatim in tonight's slice. Marking an entry `not_shown` never deletes anything.

Return only valid JSON matching the schema: `{"checks": [{"index": 1, "status": "shown" | "not_shown", "evidence_quote": "..." | null, "state_changed": true | false}]}`.
```

---

### G6 — Bodies Rule & Two Kinds (`lasting_change` vs. `phenomenon`) *(Settled bodies rule + Test 4)*

#### 1. Settled bodies-not-world-objects rule (replaces line 14 in `chronicler-record-world.md`)

```markdown
- **Keep it world-level; residents' bodies are not world objects.** Never write what something *is* for a particular resident, how they felt, or what they made of it. A resident's body, posture, or how two residents huddled or tangled together belongs to that moment's movement, not to the world's standing list—they move on when the episode ends. Record what a resident leaves *on* or *in* the world (a cracked pane, a potted shoot, a stone carried away, a promise made between creatures), never the arrangement of their bodies. Never invent outcomes for unattended happenings, and never invent physical causes in `experiences` that were not shown.
```

#### 2. Two kinds + `kind` before `text` + optional shorter span (for Test 4 in `chronicler-record-world.md`)

```markdown
- **Choose the kind before writing the text.** Every new or revised `world_entries` item starts with `kind`:
  - **`lasting_change`**: a physical mark or change to a place or object, something moved or carried by a resident, or an active promise between creatures. Lasting changes stay until an event mends, moves, or closes them.
  - **`phenomenon`**: weather of the lake and sky—a light, hum, mist, void, current, or shifting pattern across water, air, or glass. Phenomena stay while something keeps meeting them (shown in a later episode) or while the dice hold them past the turn of the night; otherwise code fades them naturally after unseen nights.
  - For a `phenomenon` that was clearly brief and passing, you may set `"fade_after_unseen": 1` so code fades it after a single unseen night. Leave `"fade_after_unseen": null` to use the standard span (you may shorten a phenomenon's span, never lengthen it; always `null` for `lasting_change`).
```

#### Fictional JSON illustration (past tense + `kind` first + `fade_after_unseen`)

```json
{"world_entries":{"append":[{"kind":"lasting_change","fade_after_unseen":null,"text":"A hairline crack split the leeward glass of the porch lantern, letting a thin pale sliver fall across damp boards.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The lantern pane cracked in a sharp gust while no resident was outside."}]},{"kind":"phenomenon","fade_after_unseen":1,"text":"A faint silver sheen pooled across the dock planks for a few breaths after the rain cleared.","where":[{"type":"place","id":"The Dock"}],"experiences":[{"episode_id":"episode-002","experience":"Pale sheen collected on the wet planks as the squall passed."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
```

#### Combined G5 + G6 cleanup (when both win their tests and are merged)

1. **Return line (`prompts/roles/chronicler-record-world.md`, line 21):** Update to name `entry_checks` first:
   ```markdown
   The JSON schema is enforced automatically. Return `entry_checks`, `world_entries` (`append`, `revise`, `fade`), `lookup_episodes`, and `withdraw_staged_changes`. Code keeps untouched numbered entries automatically—never retype unchanged items, and always use **originally supplied 1-based list numbers**.
   ```
2. **`world_entries.append` shape bullet (`prompts/roles/chronicler-record-world.md`, line 23):** Update to match the schema order (`kind` and `fade_after_unseen` before `text`):
   ```markdown
   - **`world_entries.append`:** `{"kind": "lasting_change" | "phenomenon", "fade_after_unseen": 1 | null, "text": "...", "where": [{"type": "place|reach|resident|unknown", "id": "..."}], "experiences": [{"episode_id": "...", "experience": "..."}]}` (`fade_after_unseen` is always `null` for `lasting_change`).
   ```
3. **Kind label in Pass 1's numbered list (`prompts/block-text.toml` `[world_entry_labels]`):** Show each entry's kind inline right after the number (e.g. `1. (lasting_change) ...`, `2. (phenomenon) ...`) so Pass 1 immediately sees which entries are phenomena for `entry_checks` and carries the right `kind` on `revise`:
   ```toml
   [world_entry_labels]
   kind = "({kind})"
   ```
4. **Combined G5 + G6 fictional illustration** (modeling one `shown` check with a verbatim quote and one `not_shown` check alongside both kinds):
   ```json
   {"entry_checks":[{"index":1,"status":"shown","evidence_quote":"The porch lantern flickered along its cracked leeward pane."},{"index":2,"status":"not_shown","evidence_quote":null}],"world_entries":{"append":[{"kind":"lasting_change","fade_after_unseen":null,"text":"A hairline crack split the leeward glass of the porch lantern, letting a thin pale sliver fall across damp boards.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The lantern pane cracked in a sharp gust while no resident was outside."}]},{"kind":"phenomenon","fade_after_unseen":1,"text":"A faint silver sheen pooled across the dock planks for a few breaths after the rain cleared.","where":[{"type":"place","id":"The Dock"}],"experiences":[{"episode_id":"episode-002","experience":"Pale sheen collected on the wet planks as the squall passed."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
   ```

---

### G7(a) — Resident Learned Traits Form & Per-Line Question *(Track C Replay)*

#### 1. `prompts/roles/chronicler-growth-resident.md` — `emergent_traits` & `world_knowledge` form + per-line question

```markdown
- **Check each existing sheet line against tonight.** Before adding anything new, look over each numbered line already on {name}'s `world_knowledge` and `emergent_traits` and ask whether tonight bore on it:
  - If tonight confirmed it, use `revise` to attach tonight's experience (keeping the line true to what happened; code tracks how often and how recently it was met).
  - If tonight went differently or unsettled {name}'s earlier belief, use `revise` to update the line—or `remove` if {name} has clearly moved past it.
  - If tonight did not touch it, leave the line alone.
- **Record lived history and current beliefs, not scripts.** Write `emergent_traits`, relationship `ways`, and event-based `world_knowledge` lines in second person (`you`/`your`) and past tense as what {name} actually did, noticed, or came to believe—history {name} can either lean on or break from, rather than a rigid reaction rule. Code renders how many times and how recently each line was met.
```

#### 2. `prompts/block-text.toml` (`[sheet_recency]` labels for code-rendered counts & recency)

```toml
[sheet_recency]
# Appended by code to standing emergent_traits, ways, and event-based world_knowledge lines (G7a).
once = "met once, {age}"
repeated = "met {count} times; most recently {age}"
suffix = " ({label})"
```

---

### G11 — Escalation Consolidation Call *(Agreed)*

A narrow, single-job call invoked by code **only** when a group (lasting changes anchored to one place, or one field on one resident's sheet) has stayed above its soft guide for 3 active observations.

#### Proposed prompt file: `prompts/roles/chronicler-consolidate.md`

```markdown
You are running a focused consolidation pass on one overgrown list: **{group_label}**.

Nothing here is truncated or erased—earlier wordings and source episodes stay preserved in history. Your only job is to look across the numbered entries below and weave together items that genuinely overlap, repeat the same thread, or describe successive states of the same thing, so the standing list stays vivid and readable.

Rules:
- **Keep everything that still holds.** Never drop a distinct lasting detail, belief, or memory merely to shorten the list.
- **Fold only genuine overlaps.** Combine two or more numbered entries with `revise` (`replace: [i, j, ...]`) when they belong to one evolving thread or say the same thing in slightly different words. Carry forward every distinct detail that still holds and cite all supporting `experiences` from the combined items (using only supplied episode IDs).
- **Keep the list's voice and tense.** Preserve {voice_guidance}—concrete, plain, tactile wording with no essay abstractions and no invented details.
- **Leave distinct entries untouched.** Do not retype untouched numbers. If nothing genuinely overlaps, return empty lists.

Return only valid JSON matching the schema (`revise`, `withdraw_staged_changes`).
```

**Code-supplied `{voice_guidance}` values (in `prompts/block-text.toml` `[chronicler]`):**

```toml
consolidate_voice_world = "the world chronicler's past-tense, tactile lakeside register"
consolidate_voice_resident = "{name}'s second-person (`you`/`your`) lived perspective in plain, direct words"
```

---

## 9. C3 — Marking Carried-In Conditions for the Narrator (`narrator-resolve.md` & `venus_context.py`)

Pairs with the C3 code guard so the narrator knows which conditions came from an earlier episode and does not try to clear them—or narrate them as gone—in Round 1.

### 1. JSON marker in `### Active conditions` (`tools/venus_context.py`)

Prefer a **JSON field** right on each carried-in condition object inside `### Active conditions`:

```json
"carried_from_earlier_episode": true
```

- Include `"carried_from_earlier_episode": true` **only** on conditions carried in from an earlier episode (omit it on conditions added during the current episode so carried-in conditions stand out immediately).

### 2. Revised `conditions_clear` line (`prompts/roles/narrator-resolve.md`, line 16)

```markdown
  - `conditions_clear`: IDs of active conditions added during **this** episode that have ended, or `[]`. Find the IDs and frames in `### Active conditions`, using only IDs shown for this resident (never invent an ID). Never list any condition marked `"carried_from_earlier_episode": true`—conditions carried in from an earlier episode stay through this episode until their episode count runs out, so do not clear them or narrate them as gone tonight (a resident may still meet, steady themselves around, or carry them in their own way). A condition cleared now will not carry forward.
```

### 3. Revised example lead-in (`prompts/roles/narrator-resolve.md`, lines 18–22)

````markdown
For example, if `condition-cat-01` was added earlier in **this** episode (not marked `"carried_from_earlier_episode": true`), the condition fields of their outcome might be:

```json
{"conditions_add": [{"name": "steadied", "frame": "Your breathing has slowed; there is room to try again.", "good_at": "trying that uncertain approach again", "poor_at": null, "future_episodes": 1}], "conditions_clear": ["condition-cat-01"]}
```
````

---

## 10. Trait Threshold, Note Promotion (`promote` + Ready Marks), and Diviner Silt Example (§4.7)

### 10.1 Traits need two episodes (`prompts/roles/chronicler-growth-resident.md`)

Replaces lines 11, 33, and 75 so single-episode traits always start a `developing_notes` entry and only threads lived across 2+ distinct episodes land on `emergent_traits`.

- **Line 11 (under `## Your knowledge is partial`):**
  ```markdown
  - **A new trait needs two or more lived episodes—first occurrences start a note.** When {name} shows a genuinely new habit, readiness, or shift for the first time (beyond their starting sheet and base startle habits), record it in `developing_notes` (`start`) and leave `emergent_traits.append` empty. Only once a thread has been lived across **two or more distinct episodes** can it become an `emergent_trait` (preferably by promoting the ready note with `developing_notes.promote`). Route tentative relationship shifts to `developing_notes` as well instead of `closeness_delta`.
  ```
- **Line 33 (`emergent_traits` bullet):**
  ```markdown
  - **`emergent_traits`** (`append`, `revise`, `remove`): Lived habits, bodily readinesses, or shifts *genuinely new* beyond {name}'s starting temperament and base startle habits, backed by **two or more distinct episodes**. Code rejects any `emergent_traits.append` citing fewer than two distinct episodes—put a first occurrence in `developing_notes` (`start`), extend it with `append_experience` when it returns, and promote it onto `emergent_traits` with `developing_notes.promote` once marked ready. Use `emergent_traits.revise` to attach a new episode's experience or update an existing trait when tonight went differently, and `remove` if {name} has clearly moved past it.
  ```
- **Line 75 (`**Before you write:**`):**
  ```markdown
  **Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)**. Never append a single-episode trait—start a `developing_notes` entry on a first occurrence, extend existing notes with `append_experience`, and use `developing_notes.promote` once a trait note is marked ready (2+ distinct episodes). Never restate a base startle habit as an emergent trait; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.
  ```

---

### 10.2 Ready-mark labels (`prompts/block-text.toml`)

Two explicit labels (one for world notes, one for resident trait notes), naming both the target field and `promote` directly on the note line (e.g. `- wnote-001 [ready to promote to emerging_themes — 3 episodes]: ...`):

```toml
[world_passes]
note_ready_mark = "[ready to promote to emerging_themes — {count} episodes]"

[chronicler]
# Shown only on active resident notes tagged `emergent_traits` with 2+ distinct episodes.
note_ready_mark = "[ready to promote to emergent_traits — {count} episodes]"
```

---

### 10.3 `promote` operation & updated promotion guidance

#### A. World growth (`prompts/roles/chronicler-growth-world.md`)

Update the `world_developing_notes` header to include `promote` (`start`, `append_experience`, `promote`, `set_status`) and add this bullet right after `append_experience`:

```markdown
  - `promote`: `{"id": "<supplied-note-id>", "text": "..."}` to promote an active note marked ready (3+ distinct episodes) into `emerging_themes`. Write `text` as a concrete, tactile lakeside motif grounded in the note's recurring images, materials, or rhythms. Code automatically carries the note's full `experiences` trail onto the new theme and quiets the note—do **not** also call `emerging_themes.append` or `set_status` for that note.
```

One-line example fragment:
```markdown
- Promoting a ready world note (`promote`): `{"id":"<supplied-note-id>","text":"Shoreline water and indoor glass keep answering each other—damp reflections lingering on windowpanes long after the mist outside has drifted back toward the reeds."}`
```

**Update `emerging_themes` bullet (line 22) and the second full illustration (lines 38–41)** so the prompt models `world_developing_notes.promote` as the primary promotion path:

```markdown
- **`emerging_themes`** (`append`, `revise`): Motifs genuinely recurring across **three or more distinct episodes**. The usual way to add a new theme is `world_developing_notes.promote` on a note marked ready (code carries its episodes over and quiets the note automatically). Use `emerging_themes.append` only when adding a 3+ episode motif directly without a note (requesting any scrolled-out earlier episode via `lookup_episodes` first). Write each theme as a concrete, tactile lakeside motif grounded in recurring images, materials, rhythms, or thresholds—lived sensory texture rather than abstract commentary. When an episode deepens an existing numbered theme, use `revise` on that number rather than appending a near-duplicate.
```

Updated second full illustration (`Promoting a ready developing note to emerging_themes and fading a spent mystery:`):
```json
{"open_mysteries":{"append":[],"revise":[],"fade":[{"index":1,"experiences":[{"episode_id":"episode-004","experience":"The faint ringing on the porch rail had vanished without a trace over two quiet nights."}]}]},"world_developing_notes":{"start":[],"append_experience":[],"promote":[{"id":"<supplied-note-id>","text":"Shoreline water and indoor glass keep answering each other—damp reflections lingering on windowpanes long after the mist outside has drifted back toward the reeds."}],"set_status":[]},"emerging_themes":{"append":[],"revise":[]},"deep_signal_update":{"active_signal_for_diviner":null,"pending_reply_for_away_anglerfish":null},"world_proposals":[],"lookup_episodes":[],"withdraw_staged_changes":[]}
```
*(Also add `"promote":[]` inside `"world_developing_notes"` in the first full illustration.)*

#### B. Resident growth (`prompts/roles/chronicler-growth-resident.md`)

Update the `developing_notes` header to include `promote` (`start`, `append_experience`, `promote`, `set_status`), add the `promote` bullet right after `append_experience`, and update the `Promoting a mature note` bullet (line 43):

```markdown
  - `promote`: `{"id": "<supplied-note-id>", "text": "..."}` to promote an active `emergent_traits` note marked ready (2+ distinct episodes) onto {name}'s `emergent_traits`. Write `text` in second person (`you`/`your`) and past tense as a plain, concrete habit or bodily readiness grounded in what {name} lived. Code automatically carries the note's full `experiences` trail onto the new trait and quiets the note—do **not** also call `emergent_traits.append` or `set_status` for it. (`promote` is for `emergent_traits` only; relationship threads still update through `relationship_updates` and then quiet via `set_status`.)
  - **Promoting a mature note:**
    - For an **`emergent_traits`** note marked ready (2+ distinct episodes), use `developing_notes.promote` with the note's ID and the trait wording—code carries its experiences onto `emergent_traits` and quiets the note automatically (call `lookup_episodes` first only if you want to re-read an older episode's full detail before wording the trait).
    - For a **`relationship_updates`** note ready to land on the sheet, call `lookup_episodes` on any scrolled-out cited episodes if needed, write the update under `relationship_updates`, and quiet the note with `set_status`.
```

One-line example fragment (add under `Example fragments`, and add `"promote":[]` inside `"developing_notes"` in the empty no-change reply on line 62):
```markdown
- Promoting a ready trait note (`promote`): `{"id":"<supplied-note-id>","text":"You lingered still beside the sill as the overhead glow faltered, waiting out the hush to see if the pulse returned."}`
```

---

### 10.4 Replacing the silt example in the Diviner's job prompt (`prompts/roles/diviner-job.md`, line 24)

Replace `"silt drifting down naturally"` with `"rain easing off the eaves"`:

```markdown
- **Organic stillness over neat order:** Avoid equating calm, relief, or restoration with tidy geometric order, neat rows, filing things away, or "smoothing over." In this earthy, damp lakeside world, repair and stillness feel organic, mossy, weathered, uneven, and unhurried (mist loosening, rain easing off the eaves, warmth settling). Reserve rigid geometry or unnatural neatness only when you genuinely intend an eerie or uncanny tension.
```

---

## 11. Narrator: What Happens to the Body, Not the Body's Reaction (Brief 5)

Extends A4's principle from `narrator-first-contact.md` into round outcomes and continuing views so the narrator describes physical contact and external effect while leaving emotional state, meaning, and bodily reaction to each resident.

### 11.1 Resident outcomes (`prompts/roles/narrator-resolve.md`, line 12)

```markdown
  - `outcome`: 2–3 sentences written consistently in **second person (`You...`)** describing what came of their action, framed strictly from their own sensory perspective (and honoring how any Exchange actually ended—never contradicting a resident who pulled away or fled). Stay with what the world and their own chosen action do **to** their body—contact, pressure, warmth, cold, wetness, sound, being nudged, lifted, or soaked—leaving how their body reacts, what they feel, and what they make of it entirely to the resident.
```

### 11.2 Continuing views (`prompts/shared/narrator-resolve-views-multinatural.md`, lines 5 & 7)

Line 5 (`experience`):
```markdown
  - `experience`: when continuing, 1–3 sentences in second person describing what continues to meet or act on their body and senses—contact, light, sound, temperature, texture, or material change—leaving their bodily reaction, feeling, and meaning to the resident (only reflecting a feeling or gesture the resident's own reply actually expressed); `null` when ending.
```

Line 7 (tightened `Stay strictly within...` sentence):
```markdown
  Stay strictly within what this resident actually caught and lived—never import uncaught Diviner details, and never supply a bodily reaction or feeling the resident did not express.
```

### 11.3 Open Point 1 — Failed Holding (Nerve) rolls (`narrator-resolve.md`, line 13)

Choose **1A** or **1B**:

- **Option 1A (keep `holding_reaction` as the single explicit exception):**
  - Append to `outcome` (line 12): `(An involuntary body reaction belongs **only** in \`holding_reaction\` when a Holding roll actually failed.)`
  - Append to `holding_reaction` (line 13): `(This is the only place you write an involuntary body reaction—stay strictly with the physical reflex from their sheet and leave what they feel or do next to the resident.)`
- **Option 1B (shrink `holding_reaction` to the physical jolt on the body too):**
  - Replace `holding_reaction` (line 13):
    ```markdown
      - `holding_reaction`: `null` unless they failed a Holding roll (`reaction`); if they failed, an object with `reaction` (1–2 sentences describing strictly the sudden physical jolt, rush, pressure, or sensory shock that hit their body before they could steady themselves—leaving how their body startles and what they feel for the resident to play) and `touched` (short phrase naming what it touched).
    ```
  - Companion `prompts/block-text.toml` `[holding]` wrapper if choosing 1B:
    ```toml
    reaction = "**Something caught you off guard before you could steady yourself:** {reaction} (This moment touched: {touched}.)"
    ```

### 11.4 Open Point 2 — Conditions the narrator invents (`narrator-resolve.md`, line 15)

Choose **2A** or **2B** to replace the second sentence of `conditions_add`:

- **Option 2A (bodily states, circumstances, and environmental factors; emotional condition only when the resident expressed it):**
  ```markdown
  A condition is a temporary physical circumstance, bodily state, or environmental factor (such as soaked, chilled, weighted down, or dazzled) that changes how they meet the next moment; include an emotional condition **only** when the resident's own reply clearly expressed that feeling—never invent unease, alarm, or distress on their behalf.
  ```
- **Option 2B (feelings remain allowed alongside bodily/environmental states, strictly grounded in the resident's own expressed tone across the full range of moods):**
  ```markdown
  A condition is a temporary circumstance, bodily state, environmental factor, or feeling grounded strictly in what actually happened and what the resident's own reply expressed (whether soaked, chilled, absorbed, emboldened, playful, or unsettled)—never impose an emotional state the resident did not show.
  ```

---

## 12. Failed Holding Follows Mood (S1), Comedy Stays Comic (S-1), and Brief 6 Fixes (Briefs 6 & 7)

### 12.1 Failed holding roll follows the resident's mood (S1)

1. **Resident-facing `[holding]` wrapper (`prompts/block-text.toml`, replacing Option 1B's wrapper with `{mood}`):**
   ```toml
   [holding]
   # A failed holding roll, in a round or an exchange (Option 1B + S1).
   reaction = "**Something caught you before you could steady yourself:** {reaction} (This moment touched: {touched}.) Your body acts on impulse before you choose—play that involuntary movement in the direction your current mood (**{mood}**) and nature lean (whether pouncing, drifting closer, pulling back, turning away, freezing, or staying curled), and go on from there."
   ```

2. **Judge's `holding_checks` block (`prompts/roles/narrator-judge.md`, lines 13–17 — combines S1 + S-1 comic mishap rule):**
   ```markdown
   - `holding_checks`: array (empty `[]` if none—and `[]` is normal for most rounds) of residents met with a **sharp, sudden, or intense physical jolt or pull** this round strong enough that their body might act on impulse before their mind chooses. Do **not** call for a holding check over ordinary curiosity, ambient hums, slow strangeness, mild eeriness, or another resident's harmless comic mishap (a tumble, slip, or awkward splash stays funny, never a nerve check):
     - `resident`: resident slug.
     - `applies`: exact `nerve` or condition exception phrases from their sheet if any bear (`[]` if none).
     - `touched`: short phrase naming what aspect of their sheet, body, or senses the moment touched.
     - `what`: short phrase naming the sudden jolt or pull that caught them off guard.
   ```

3. **Narrator job `reaction` bullet (`prompts/roles/narrator-job.md`, line 15):**
   ```markdown
     - **`reaction` (failed Holding roll):** something sharp or sudden hits the resident's body before they can steady themselves—describe only the physical jolt, rush, pressure, or sensory shock that meets their body, leaving the involuntary bodily impulse (shaped by their own mood and nature) for the resident to play next.
   ```

4. *(Optional alignment for `prompts/explain/dice-resident.md`, line 4):*
   ```markdown
   - **Holding (nerve):** Rolled automatically when something sharp or sudden hits you before you can steady yourself. On a fail, your body acts on impulse before you choose—in the direction your current mood and nature lean—and you go on from there.
   ```

---

### 12.2 Comedy stays comic & held rolls leave no shadow of threat (S-1)

1. **`prompts/roles/narrator-judge.md` (line 13):** Covered directly in §12.1 above (`...or another resident's harmless comic mishap (a tumble, slip, or awkward splash stays funny, never a nerve check)`).
2. **`prompts/roles/narrator-resolve.md` (add right after `holding_reaction` on line 13, or inside `outcome` on line 12):**
   ```markdown
   When a resident **held** a Holding roll (`held`), the moment passes cleanly without rattling them—leave `holding_reaction: null` and keep `outcome` free of lingering threat, dread, or unease.
   ```

---

### 12.3 Brief 6 leftovers (`prompts/roles/chronicler-growth-resident.md` — also updated in-place in §7 & §8 G1)

1. **G1 "Tense by field" bullet (no place names; safe for Anglerfish visibility):**
   ```markdown
   - **Tense by field:** Write `developing_notes`, `emergent_traits`, relationship `ways`, all `experiences` lines, and any `world_knowledge` entry about something that happened in the **past tense** (recording what {name} lived, tried, or noticed; code tracks when and how often). Use the **present tense** where it fits: `regard` (how {name} feels now), `known_places` spatial relationships (how places sit beside one another), and `world_knowledge` lines about lasting baseline facts (such as who you live beside or steady features of your own surroundings).
   ```

2. **Replacement `start` example for a developing note (open, unfinished thread rather than a habit; no place names):**
   ```markdown
   - Starting a new developing note (`start`): `{"text":"You lingered after the overhead shimmer stalled twice, waiting to see whether a third pulse would follow—too early to tell whether you will keep watching for it.","related_fields":["emergent_traits"],"related_residents":[],"experiences_append":[{"episode_id":"episode-001","experience":"The pale shimmer stalled twice in the hush and you held still waiting for a third pulse."}]}`
   ```

*(Brief 6 item 3 — line 11 applying on every night, coordinated with the 2-episode trait threshold — is already covered by §10.1 above.)*

---

## 13. Moods with Weight, Non-Distress Conditions, Remaining Startle Wording, and `promote` Cleanups (Brief 8)

*(Per-resident `[mood_tells]` tables are creative character-sheet material belonging in `world/worldbuilding/characters/<resident>.toml` and are reviewed separately from `machinery/`.)*

### 13.1 New file: `prompts/moods.toml` (all 14 shared-board moods)

```toml
# Shared frames and light modifiers for the 14 starting moods on the character mood board
# (world/worldbuilding/characters/_shared.toml).
#
# Each mood reaches the resident under "This episode" alongside that resident's own
# [mood_tells] line from their character sheet. `good_at` / `poor_at` work as light
# temporary modifiers applied only where they plainly bear.

[calm]
frame = "You begin unhurried, level, and unruffled; nothing hurries you or easily shakes your footing."
good_at = "keeping your bearings when something strange passes"

[content]
frame = "You feel warm, settled, and quietly pleased with where you already are; small comforts draw you more than chasing after every oddity."
good_at = "savouring a quiet moment or putting others at ease"
poor_at = "hurrying after a commotion"

[curious]
frame = "A bright, attentive interest leads you forward; strange little details tug at you as puzzles to test, taste, or follow rather than threats."
good_at = "noticing small oddities and trying something new"

[playful]
frame = "You feel light, mischievous, and ready to treat whatever turns up as a game, a dare, or something worth poking at."
good_at = "turning a strange thing into a game"
poor_at = "sitting still and being solemn"

[joyful]
frame = "You feel buoyant, generous, and easily delighted—the world feels bright and welcoming, and small wonders land with real warmth."
good_at = "sharing delight and winning others over"
poor_at = "staying guarded"

[contemplative]
frame = "Your attention sits unhurried and inward, tuned to slow patterns, echoes, and how one quiet thing answers another."
good_at = "noticing slow patterns and thinking something through"
poor_at = "snapping to quick action"

[hyperfixated]
frame = "Your attention pulls wholly into one texture, detail, or oddity until the rest of your surroundings fade to background noise."
good_at = "staying absorbed in one specific detail"
poor_at = "noticing what happens off to the side"

[shy]
frame = "You feel soft-edged and self-conscious, happier watching from a safe half-step back than stepping straight into the middle of things."
good_at = "slipping past unnoticed or reading subtle cues from a distance"
poor_at = "making the first bold move"

[wary]
frame = "You are watchful and slow to take anything at face value, testing the ground before stepping closer and keeping an easy way back."
good_at = "spotting sudden changes"
poor_at = "relaxing into an unfamiliar moment"

[bored]
frame = "You feel unimpressed, restless, and hard to amuse—a strange light or faint hum has to work hard to earn more than a lazy glance or a turned back."
good_at = "ignoring what hasn't earned your attention"
poor_at = "staying patient with slow, ordinary waiting"

[agitated]
frame = "You feel prickly, keyed-up, and quick to fidget or snap; stillness feels tight rather than soothing."
good_at = "reacting fast"
poor_at = "settling still or reading subtle cues patiently"

[longing]
frame = "You feel tender, wistful, and drawn toward what sits just out of reach—distant light, quiet company, or something half-remembered."
good_at = "sensing faint or distant things"
poor_at = "letting go and walking away"

[withdrawn]
frame = "You are tucked inward and sparing with your company; you want quiet space to yourself more than conversation or commotion."
good_at = "keeping to yourself and slipping away quietly"
poor_at = "opening up to others"

[sleepy]
frame = "You feel heavy-lidded, slow, and half-dreaming—comfortable spots pull hard, and half of what happens around you drifts past like background weather."
good_at = "dozing through minor commotion"
poor_at = "staying alert or moving briskly"
```

---

### 13.2 Mood staying power: `prompts/block-text.toml` & `prompts/roles/resident-round.md`

1. **`prompts/block-text.toml` (`[character_sheet]` `tonight_intro` & mood rendering):**
   ```toml
   tonight_intro = "Your **starting mood** is rolled each episode and carries its own frame, bodily tell, and light edge—stay inside it and let it colour how you meet whatever arrives, shifting only when something genuinely moves you. Any **condition** (such as warmed, absorbed, fond, tired, soaked, or uneasy about a place) stays with you through the episode; role-play it, and note that moods and conditions can modify dice rolls where they plainly bear."
   mood = "- **Starting mood — {mood}:** {frame}"
   mood_tell = "  - *How it sits in your body:* {tell}"
   ```
   *(And if `[holding] reaction` includes `{mood_tells}` from the resident's `[mood_tells]` table:)*
   ```toml
   reaction = "**Something caught you before you could steady yourself:** {reaction} (This moment touched: {touched}.) Your body acts on impulse before you choose—play that involuntary movement in the direction your current mood (**{mood}**; {mood_tells}) and nature lean (whether pouncing, drifting closer, pulling back, turning away, freezing, or staying curled), and go on from there."
   ```

2. **`prompts/roles/resident-round.md` (`meanwhile`, line 11 — plus optional `why` companion tweak on line 8):**
   ```markdown
   - `meanwhile`: how your current mood sits in your body this round—holding steady, deepening, or shifting only if something genuinely moved you—alongside any quiet ongoing habit. One or two sentences.
   ```
   *(Optional companion tweak to `why`, line 8, so indifference and amusement sit naturally beside wariness:)*
   ```markdown
   - `why`: what, if anything, it stirs in your body and mood right now—curiosity, amusement, warmth, indifference, or wariness—and what in you leans in, shrugs it off, or pulls back. One or two sentences.
   ```

---

### 13.3 New standing conditions beyond distress (`prompts/conditions.toml`)

**Role ownership:**
- **Code (system flag):** `tired` (unchanged).
- **Narrator (during an episode):** existing `soaked`, `shaken` + new **`absorbed`**, **`warmed`**, **`giddy`**, **`at_ease`**, **`charmed`**, **`sated`**.
- **Resident Growth Chronicler (across episodes):** existing `emboldened`, `uneasy` (`{place}`) + new **`fond`** (`{who}`), **`drawn_to`** (`{place}`), **`tickled`**.

*(Note: `warmed` is used in place of `sun-warm` because episodes take place dusk-to-dawn and include aquatic residents; it fits lamp/monitor warmth, sheltered corners, warm currents, or curled company equally well.)*

```toml
# ---- Narrator-set non-distress conditions (during an episode) ----

[absorbed]
# Narrator sets when a resident sinks wholly into a puzzle, texture, or curiosity; also counts as engrossed.
frame = "Something has caught your whole attention; the rest of your surroundings feel far away while you stay with this detail."
good_at = "studying or working on the thing that holds you"
poor_at = "noticing what happens off to the side"

[warmed]
# Narrator sets from pleasant warmth (sheltered spot, lamp or monitor glow, warm current, or company).
frame = "A pleasant, lingering warmth sits in your body and nothing feels urgent."
good_at = "resting easy and keeping a steady, unhurried pace"
poor_at = "hurrying into the cold or dark"

[giddy]
# Narrator sets from a funny mishap, playful exchange, or stroke of grace (critical success).
frame = "Something funny, bright, or unexpected left a fizzy lightness in you; you are quick to turn the next small thing into play."
good_at = "improvising, playing along, or turning a moment light"
poor_at = "keeping a straight, solemn stillness"

[at_ease]
# Narrator sets when a moment settles gently or a resident rests comfortably in their own skin.
frame = "Your body has loosened into quiet comfort; odd sights and sounds drift by without snagging on your nerves."
good_at = "staying unruffled when something strange happens"

[charmed]
# Narrator sets when a small beauty, glowing curio, or quiet wonder lands cleanly.
frame = "Something small and lovely caught you cleanly, leaving a bright, attentive wonder that makes you want to look closer rather than pull back."
good_at = "meeting something strange with open attention"

[sated]
# Narrator sets when a small want or routine is comfortably answered.
frame = "A small want has been answered and your body feels pleasantly settled; nothing pulls at you to chase after more."
good_at = "staying content where you are"
poor_at = "working up urgency over minor commotion"

# ---- Resident Growth Chronicler-set non-distress conditions (across episodes) ----

[fond]
# Chronicler names the specific companion when setting this condition across episodes.
frame = "A warm moment with someone lingers in you; you feel softer and easier to draw closer around them."
good_at = "reading and answering a companion's gentle cues"
who_frame = "A warm moment with {who} still lingers in you; you feel softer and easier to draw closer around them."
who_good_at = "reading and answering {who}'s cues"

[drawn_to]
# Chronicler names the specific place when setting this condition across episodes (positive counterpart to uneasy).
frame = "A particular place still tugs warmly at your curiosity; you feel glad to wander back there."
good_at = "noticing small changes or hidden corners in that place"
place_frame = "{place} still tugs warmly at your curiosity; you feel glad to wander back there."
place_good_at = "noticing small changes or hidden corners at {place}"

[tickled]
# Chronicler sets across episodes after a quietly funny, mischievous, or absurd night.
frame = "Something quietly absurd from a recent night still amuses you, leaving a sly, playful glint in how you meet the world."
good_at = "finding the funny or playful angle in a strange moment"
poor_at = "taking solemn omens seriously"
```

---

### 13.4 Remaining startle wording cleanups (Brief 8 §3)

1. **`prompts/block-text.toml` (`[holding] exchange_reaction`, line 171):**
   ```toml
   exchange_reaction = "A sudden, close movement from {speaker} hit your senses before you could steady yourself."
   ```

2. **`prompts/explain/dice.md` (line 5):**
   ```markdown
   **Holding (nerve).** Rolled automatically when a sharp, sudden jolt or pull hits you before you can steady yourself; not chosen. If it fails, your body acts on impulse before you can choose—following the direction your current mood and nature lean (pouncing, drifting closer, turning away, curling still, or pulling back). You are told what hit your senses and which part of your sheet the moment touched, you play that involuntary movement in your own reply, and you go on from there.
   ```

3. **`prompts/roles/resident-how-night-goes.md` (line 4):**
   ```markdown
   2. **Rounds.** Each round the narrator tells you where you are, who else is visibly there, what came of your previous action (including any sudden jolt that caught you off guard if a Holding roll failed, so you can play your body's impulse), and what your senses catch. You read what reached you in your own way and state what you set out to do. Everyone answers at once, and the narrator resolves what happens.
   ```

4. **`prompts/roles/narrator-exchange.md` (lines 6, 12, and 13):**
   ```markdown
   - Honor the communication roll: if it was a clear housemate cue or succeeded, the gesture reads cleanly; if `partway, or at a price`, only part of the feeling comes through or it feels slightly ambiguous; if `goes differently`, the visible gesture lands awkwardly, off-beat, or easy to misread (never explaining what was meant); if `critical failure` (natural 1), it turns into a harmless, comic mishap—clumsy, silly, or sideways rather than alarming.
   ```
   ```markdown
   - `how_it_landed`: 1 brief sensory-clarity phrase (roughly 3–10 words) reflecting the communication roll's clarity or awkwardness (e.g., `"steady and clear"`, `"faint and ambiguous"`, `"awkward, sideways, easy to misread"`, `"clumsy and funny"`). Never tell the listener what it means or how they emotionally feel about it—interpretation and feeling belong strictly to the listener.
   - `triggers_holding`: `true` only if the gesture itself carried a genuinely intense, sudden physical jolt or pull on the listener (never because of a failed or comic communication roll—a clumsy, misread, or funny mishap stays a mishap, not a Holding roll), otherwise `false`.
   ```

5. **Input labels shown to other roles (`tools/venus_context.py` / `prompts/block-text.toml`):**
   - Resident chronicler's episode input (replaces `*Involuntary nerve reaction:*`):
     ```markdown
     *Caught off guard (failed Holding roll):*
     ```
   - Storyteller's input (replaces `Involuntary reaction:`):
     ```markdown
     Sudden jolt (failed Holding roll):
     ```

---

### 13.5 Four small `promote` consistency fixes (Brief 8 §4)

1. **`prompts/roles/chronicler-growth-world.md` (line 14):**
   ```markdown
   The JSON schema is enforced automatically. Every change to `open_mysteries`, `world_developing_notes` (`start` and `append_experience`), `emerging_themes`, and `world_proposals` carries its own nonempty `experiences` (or `experiences_append`) list of `{"episode_id", "experience"}` citing **only** episode IDs currently supplied under authorized episodes (`world_developing_notes.promote` carries the note's existing experiences over automatically, and `set_status` needs none). If an older episode has scrolled out of view and you need to cite it, request it in `lookup_episodes` first; once supplied, you may cite it. Code preserves untouched numbered items and active notes automatically—never retype them, and always use **originally supplied 1-based list numbers** (and supplied note IDs).
   ```

2. **`set_status` bullets in both growth prompts:**
   - **`prompts/roles/chronicler-growth-world.md` (line 24):**
     ```markdown
       - `set_status`: `{"id": "<supplied-note-id>", "status": "quiet"}` to quiet an active note whose thread has clearly run its course (never send `set_status` for a note you are promoting—`promote` quiets it automatically). If an earlier thread ever returns later, start a fresh note with `start`.
     ```
   - **`prompts/roles/chronicler-growth-resident.md` (line 43):**
     ```markdown
       - `set_status`: `{id, status: "quiet" | "active"}` to quiet a note whose thread has run its course (or a `relationship_updates` note after updating `relationship_updates`), or to reactivate a quiet note you read in full via `search_quiet_notes`. Never send `set_status` for a note you are promoting with `promote`—`promote` quiets it automatically.
     ```
   *(Also change line 73's example label in `chronicler-growth-resident.md` from `Quieting a promoted or spent note` to `Quieting a spent or relationship note`.)*

3. **`prompts/roles/chronicler-growth-resident.md` (line 44):**
   ```markdown
     - **Only touch IDs actually listed under `## Your private active developing notes`** (or quiet notes you already read in full). If no notes are listed, leave `append_experience`, `promote`, and `set_status` empty.
   ```

4. **`prompts/block-text.toml` (`[world_passes]` `themes_rule`, line 256):**
   ```toml
   themes_rule = "To promote a ready note (3+ distinct episodes) into `emerging_themes`, use `world_developing_notes.promote`—code carries its episodes over and quiets the note automatically. Use `emerging_themes.append` only when adding a 3+ episode motif directly without a note (request scrolled-out episodes in `lookup_episodes` first if needed)."
   ```

---

## 14. Wider-Register Examples, Condition Cues, Standing-Conditions Heading, and Narrator `fond`/`drawn_to`/`tickled` (Brief 9)

### 14.1 Replacement condition example (`prompts/roles/narrator-resolve.md`, lines 19–23)

Line 19's lead-in sentence stays unchanged (`For example, if \`condition-cat-01\` was added earlier in **this** episode (not marked \`"carried_from_earlier_episode": true\`), the condition fields of their outcome might be:`). Replace the JSON line (line 22) with:

```json
{"conditions_add": [{"name": "charmed", "frame": "Something small and lovely caught you cleanly, leaving a bright, attentive wonder that makes you want to look closer rather than pull back.", "good_at": "meeting something strange with open attention", "poor_at": null, "future_episodes": 1}], "conditions_clear": ["condition-cat-01"]}
```

### 14.2 Balanced `room_events` bullet (`prompts/roles/narrator-resolve.md`, line 24)

```markdown
- `room_events`: array (empty `[]` if nothing notable happened in the open) of `{ "place": exact_place, "event": 1 concise outward sentence }` capturing any striking visible moment that anyone awake in that place would witness in real time (for example, someone curling into a warm patch of light, a playful paw-tap sending a pebble skittering across the planks, an ink ribbon stretching to mirror a drifting moth, or a resident suddenly blanching pale and jetting back). Never include private thoughts.
```

### 14.3 Widened `what_lingers` line (`prompts/roles/resident-journal.md`, line 15)

```markdown
- `what_lingers`: whatever stays with you into the next episode—a small delight, fondness, quiet want, odd detail you are fixated on, private theory (even a mistaken one), mild amusement, or unease—or a brief note that the night settled cleanly and nothing particular stayed behind. One or two sentences.
```

### 14.4 Cues tying non-distress conditions to existing moments (`prompts/roles/narrator-resolve.md`, sub-bullet under `conditions_add`, line 16)

Place as a nested sub-bullet immediately beneath line 16 (`conditions_add`):

```markdown
    - When a non-distress condition fits (always grounded in what happened, and for any feeling, only when the resident's own reply expressed it):
      - a natural 20 (`critical success`) or *"works, with something extra"* can leave a resident `charmed`, `giddy`, or `emboldened`;
      - a harmless comic natural 1 (`critical failure`) can leave a light-hearted resident `giddy` or `tickled` rather than `shaken`;
      - curling into warmth, lingering in stillness, or finishing a small routine can leave a resident `warmed`, `at_ease`, or `sated`;
      - staying absorbed in one texture, curio, or detail over several rounds can leave a resident `absorbed`;
      - a warm exchange or a place that keeps drawing them back can leave a resident `fond` or `drawn_to` (name the companion or place inside `frame`, and set `future_episodes` if it carries past tonight).
```
*(If Item 6 below is not adopted, drop `"or tickled"` and the fifth sub-bullet.)*

### 14.5 Standing-conditions heading (`prompts/block-text.toml` & `prompts/roles/narrator-resolve.md`)

1. **`prompts/block-text.toml` (`[narrator_resolve]` `standing_conditions`, line 287):**
   ```toml
   standing_conditions = "### Standing conditions you may draw on"
   ```

2. **Updated sentence inside `conditions_add` (`prompts/roles/narrator-resolve.md`, line 16 — replaces `You may create a fitting condition or draw on an existing one.`):**
   ```markdown
   You may draw on any name listed under `### Standing conditions you may draw on` (code fills in its default `frame` and `good_at` / `poor_at` wherever you leave them empty, or you may customize `frame` to name a specific companion or place) or create a fitting condition of your own.
   ```

### 14.6 Moving `fond`, `drawn_to`, and `tickled` to Narrator conditions (`prompts/conditions.toml`, pending Human confirmation)

1. **Revised header (`prompts/conditions.toml`, lines 1–17):**
   ```toml
   # Conditions a resident can carry through an episode (agreed in docs/story-machinery.md, "Conditions").
   #
   # Each is a frame and a modifier. `frame` reaches the resident's model as written, in its sheet
   # under "This episode". `good_at` / `poor_at` make the condition work as a temporary good-at or poor-at,
   # applied only where it plainly bears. Code sets tired from the late-night flag.
   # During an episode the Narrator chooses conditions and their duration (`future_episodes`),
   # and clears temporary conditions added during the current episode.
   # A table may also give `place_frame` / `place_<modifier>` ({place}) or `who_frame` /
   # `who_<modifier>` ({who}) where code expands a named place or companion; when the Narrator
   # sets a companion- or place-specific condition (`fond`, `drawn_to`, `uneasy`), it names that
   # companion or place directly in the `frame` it writes.
   #
   # `set_by` (required) says who may set each condition: "code", "narrator", or (reserved) "growth".
   # Code reads the roles from here (tools/venus_context.py condition_names_set_by) to build the
   # standing list shown to the Narrator under `[narrator_resolve] standing_conditions` in block-text.toml.
   # The Narrator may still write a condition of its own; naming one of its standing conditions fills in
   # any `frame`, `good_at`, or `poor_at` left empty.
   ```
   *(Note for the Human: `emboldened` and `uneasy` currently also have `set_by = ["growth"]`—if the Chronicler never sets conditions, adding `"narrator"` to those two as well will surface them under `### Standing conditions you may draw on` too.)*

2. **Revised tables (`prompts/conditions.toml`):**
   ```toml
   [fond]
   set_by = ["narrator"]
   # Narrator sets from a warm shared moment or exchange; name the companion in `frame` and set `future_episodes` if it carries on.
   frame = "A warm moment with a companion lingers in you; you feel softer and easier to draw closer around them."
   good_at = "reading and answering a companion's gentle cues"

   [drawn_to]
   set_by = ["narrator"]
   # Narrator sets when a place tugs warmly at a resident's curiosity; name the place in `frame` and set `future_episodes` if it carries on.
   frame = "A particular place tugs warmly at your curiosity; you feel glad to linger or wander back there."
   good_at = "noticing small changes or hidden corners in that place"

   [tickled]
   set_by = ["narrator"]
   # Narrator sets from a quietly funny, mischievous, or absurd moment (works immediately and can carry across episodes via `future_episodes`).
   frame = "Something quietly absurd still amuses you, leaving a sly, playful glint in how you meet what comes next."
   good_at = "finding the funny or playful angle in a strange moment"
   poor_at = "taking solemn omens seriously"
   ```

---

## 15. `emboldened` Frame, Merged G7(a) Wording, D1a `"this episode"`, and G11 `[consolidation]` Labels (Brief 10)

### 15.1 Revised `emboldened` frame (`prompts/conditions.toml`)

Works from the moment the Narrator sets it during an episode and still reads naturally if carried into a later episode:

```toml
[emboldened]
set_by = ["narrator"]
frame = "Something went cleanly your way, leaving a quiet steadiness in you that makes uncertain ground easier to meet."
good_at = "pressing on toward something uncertain"
```

### 15.2 Merged, non-overlapping G7(a) wording (`prompts/roles/chronicler-growth-resident.md`, for use if G7(a) wins its replay)

Removes all five overlaps/gaps so each rule appears once in the right section:

1. **Line 14 under `## Your knowledge is partial`** — merges G1 `"Tense by field"` and G7(a) `"Record lived history and current beliefs, not scripts"` (dropping the repeated second-person clause, which stays on line 9):
   ```markdown
   - **Tense and form by field:** Write `developing_notes`, `emergent_traits`, relationship `ways`, all `experiences` lines, and any `world_knowledge` entry about something that happened in the **past tense**—as lived history or current beliefs {name} can lean on or break from, rather than rigid reaction scripts (code renders how often and how recently each sheet line was met). Use the **present tense** where it fits: `regard` (how {name} feels now), `known_places` spatial relationships (how places sit beside one another), and `world_knowledge` lines about lasting baseline facts (such as who you live beside or steady features of your own surroundings).
   ```

2. **Under `## How standing fields work` (placed right after line 21, before `### Character sheet fields`)** — single home for the per-line check, explicitly covering `world_knowledge`, `emergent_traits`, **and** relationship `ways`:
   ```markdown
   - **Check each existing sheet line against tonight:** Before appending anything new, look over each numbered line already in `world_knowledge`, `emergent_traits`, and relationship `ways` and ask whether tonight bore on it:
     - If tonight confirmed it, revise that line (`revise` / `ways_revise`) to attach tonight's experience (code updates its count and recency).
     - If tonight went differently or unsettled an earlier belief or habit, revise the line to reflect what shifted—or remove it (`remove` / `ways_remove`) if it no longer fits or {name} has clearly moved past it (never remove foundational baseline entries from {name}'s starting home).
     - If tonight did not touch it, leave the line alone.
   ```

3. **Trimmed field bullets (lines 25 and 34)** — drops the duplicated revise/remove tails now handled once above:
   - **`world_knowledge` (line 25):**
     ```markdown
     - **`world_knowledge`** (`append`, `revise`, `remove`): Specific lasting discoveries, recurring patterns, or {name}'s own settled private hunches—in {name}'s voice (`you`/`your`). Do **not** add a one-off sound, shadow, or passing weather as `"X can happen"`—leave `world_knowledge` empty instead.
     ```
     *(If G3 / Test 1 is also merged, use G3's positive replacement for the second sentence.)*
   - **`emergent_traits` (line 34):**
     ```markdown
     - **`emergent_traits`** (`append`, `revise`, `remove`): Lived habits, bodily readinesses, or shifts *genuinely new* beyond {name}'s starting temperament and base startle habits, backed by **two or more distinct episodes**. Code rejects any `emergent_traits.append` citing fewer than two distinct episodes—put a first occurrence in `developing_notes` (`start`), extend it with `append_experience` when it returns, and promote it onto `emergent_traits` with `developing_notes.promote` once marked ready.
     ```

### 15.3 D1a: remove `"tonight"` from `[diviner_story] recent_kinds_intro` (`prompts/block-text.toml`, line 249)

*(Also updated in-place in §6 above.)*

```toml
recent_kinds_intro = "The kinds of happenings that began over the last few episodes—notice if the same kind keeps repeating, and let this episode span fresh scales and textures:"
```

### 15.4 G11 `[consolidation]` labels (`prompts/block-text.toml`, lines 373–384)

Uses the exact code placeholders documented in `prompts/block-text.toml` (`{name}`, `{who}`, `{authorized}`):

```toml
[consolidation]
group_world_knowledge = "{name}'s `world_knowledge`"
group_emergent_traits = "{name}'s `emergent_traits`"
group_ways = "{name}'s relationship `ways` with {who}"
entries_heading = "## Numbered entries to review"
episodes_intro = "Cite episode IDs already recorded on the combined entries, or any of these supplied episode IDs when weaving together older entries that carry no recorded sources: {authorized}."
request = "Review the numbered entries above, fold only genuinely overlapping items together with `revise`, and return JSON (or empty lists if nothing genuinely overlaps)."
verify = "Look over your staged consolidations and the preview. Check that every distinct lasting detail, belief, or memory that still holds stayed intact, that only genuinely overlapping entries were folded together, and that the wording keeps the list's voice and tense without essay abstractions or invented details. Never repeat edits already listed in `staged_changes`—return only new consolidations or withdrawals, or return empty lists to confirm. Use the originally supplied 1-based numbers."
```

---

## 16. Widening the Diviner's Happenings (`prompts/roles/diviner-job.md`, Brief 11)

Addresses the D1a replay finding that adjective labels rotated without changing the underlying events, while `what_it_leaves_open`, `"concretely and strangely"`, and `woven_into_the_cosmology` pulled gentle starts back into eerie suspense. *(Verified free of `"tonight"` to match `diviner-job.md` tests.)*

### 16.1 `kind` in first position (line 40, before `name`)

Drops the seven quoted adjective-menu strings (which turned into a rotation menu with `"eerie"` every night) in favour of concrete event shapes in prose, and tells the Diviner to choose `kind` first to shape the event rather than label it afterward:

```markdown
  - `kind`: choose this **first** to shape what actually happens—a short free-text phrase (one to four words) naming the concrete sort of event, its scale, and its feel (not a label pasted on afterward, and not a resident's emotion). Coin whatever fits this episode's weave—a found curio, a pocket of warmth, a small comic mishap, a passing wild creature, a quiet bit of weather, a gentle domestic quirk, or an uncanny shift—rather than cycling through the same labels night after night.
```

*(Checked §4 tie-ins: both `diviner-job.md` line 28 and `prompts/block-text.toml` `[diviner_story]` `recent_kinds_intro`—with §15.3's `"this episode"` fix—still fit `kind` in first position cleanly.)*

### 16.2 `woven_into_the_cosmology` (line 46 — recommended)

Gives small, homely, or playful happenings explicit permission to stay terrestrial and light instead of forcing every event to deepen a cosmic mystery right before `what_begins` is written:

```markdown
    - `woven_into_the_cosmology`: if this happening touches the sky, the deep, the light that splits on the water, or their slow conversation, say how (without answering an open mystery). Many small, homely, or playful happenings barely touch the larger cosmology—if this one simply belongs to the house, shore, or passing weather, say so briefly and let it stay small.
```

### 16.3 `what_begins` (line 49)

Keeps `"concretely"` and lets strangeness—or warmth, everyday texture, or mild comedy—follow the `kind` chosen first:

```markdown
  - `what_begins`: a full paragraph on what concretely starts to happen in the world, matching the `kind` you chose first—strange only when that kind calls for strangeness, and just as freely warm, small, ordinary, tactile, or mildly funny when the kind is homely, tender, or comic.
```

### 16.4 `what_it_leaves_open` (line 52 — highest leverage)

Replaces the open-ended question prompt (which defaulted to benign-vs-ominous binaries) with concrete resident-level curiosity, matching `chronicler-growth-world.md`'s anti-binary rule without priming threat words:

```markdown
  - `what_it_leaves_open`: what a resident might wonder about, poke at, play with, share, or keep—framed as one concrete, open curiosity rather than a pair of competing explanations to pick between. Match the happening's own scale: a small, homely, or playful event can leave something light and everyday open, or very little at all.
```

---

## 17. Brief 12, Pass 2 & Diviner Separation, Promotion Review, Read Framing, and Leak-Triage Sinks (Handoff for Codex)

Model-facing prompt wording and labels for Codex's `post-pilot-resumed` branch (`9e1227e`) and the post-`g5g6-fixed` follow-ups agreed with the Human. All wording below is written by Gemini; code-side behavior and discoverability notes are flagged separately for Codex.

### 17.1 Codex's waiting Brief 12 labels (`prompts/block-text.toml` on `post-pilot-resumed`)

1. **`[world_passes]` — kind suffixes, near-duplicate retry, and sky-only phenomenon retry:**
   ```toml
   # Suffixes next to numbered world_entries in Pass 1:
   entry_kind_lasting_change = " [lasting change]"
   entry_kind_phenomenon = " [phenomenon — fades after unseen nights]"

   # Retry message when a proposed append closely matches an active entry ({new}, {close}):
   near_duplicate_append = "Your proposed append ({new}) is very close to an existing active entry ({close}). If this episode continued or shifted that same entry, use `revise` on its number instead of appending a duplicate; only keep a separate append if it is genuinely a different phenomenon or lasting change—and if so, include `differs_from` naming that entry's number and one brief physical distinction."

   # Retry message when a phenomenon is anchored only to sky ({text}):
   sky_only_phenomenon = "A sky-only phenomenon ({text}) belongs to tonight's opening weather rather than a standing world entry—drop it (or place it in `set_aside` under `sky_or_weather`). Only a genuine `lasting_change` may carry a sky-only anchor."
   ```

2. **`[consolidation]` — G11 `form_vocabulary` and `place_knowledge` labels and rules:**
   ```toml
   group_form_vocabulary = "{name}'s `form_vocabulary`"
   rules_form_vocabulary = "Fold only descriptions of the exact same learned shape or bodily idiom—never merge two genuinely distinct expressive forms or drop how {name} holds, softens, or borrows shapes. Keep the voice fluid, tactile, and in second person (`you`/`your`)."

   group_place_knowledge = "{name}'s `knowledge` for {place}"
   rules_place_knowledge = "Fold only overlapping notes about {place} into one clearer memory while preserving {place}'s distinct physical identity, landmarks, and any genuinely separate encounters or open questions. Never merge contradictory impressions into a tidy rule—keep both textures where experience differed, in {name}'s second-person (`you`/`your`) voice."
   ```

---

### 17.2 Separating earlier nights and Diviner speculation from live outcomes

#### A. Diviner's mental model (`prompts/roles/diviner-job.md` & `prompts/block-text.toml`)

1. **Add to `prompts/roles/diviner-job.md` (`## Where the story stands`, end of line 28):**
   ```markdown
   Treat **What the world holds** as standing conditions of the lake, shore, and house, and **Recent happenings** as finished earlier nights—past moments that have already concluded. Where a resident stood, huddled, or wandered in an earlier episode is finished history, not where they are waiting now; every resident rolls a fresh mood and chooses where to go anew at the start of each episode.
   ```

2. **Clarify `[diviner_story]` sub-headings (`prompts/block-text.toml`, lines 238–242):**
   ```toml
   world_entries = "### What the world still holds (standing)"
   open_mysteries = "### Open mysteries"
   emerging_themes = "### Emerging themes"
   deep_signal = "### Unanswered signal from The Deep"
   recent = "### Earlier nights (finished moments — residents choose anew each episode)"
   ```

#### B. World Chronicler episode slice framing (`prompts/block-text.toml` & code note for Codex)

- **Code change for Codex:** Strip the Diviner's speculative `woven_into_places_and_residents` strand from the episode slice passed to World Pass 1 and World Pass 2 so neither pass mistakes *"who might notice"* for what actually happened in play. Where Pass 1/Pass 2 receives the Diviner's opening `what_begins` / `episode_weave`, place it under a clearly marked opening sub-heading separated from the round log.
- **Updated `[chronicler]` `world_episode_intro` (`prompts/block-text.toml`, line 208):**
  ```toml
  world_episode_intro = "**Episode {episode}** — first what the Diviner set in motion before play (possibilities, not proof that anyone met them), followed by what actually unfolded in the rounds, outward exchanges, and unattended turns:"
  ```
- **Add to both `chronicler-record-world.md` and `chronicler-growth-world.md` (under `## Your knowledge is partial`):**
  ```markdown
  - **What was seeded vs. what actually happened:** The Diviner's opening strands describe what was set in motion *before* play began, not what residents actually did. Always verify resident movements, places, and outcomes against the round log and outward exchanges—never cite a Diviner opening guess as an event that happened in the rounds, and never pull an earlier night's recap into tonight's `experiences`.
  ```

---

### 17.3 World Pass 2 "no bodies" rule (`prompts/roles/chronicler-growth-world.md`)

Add under `## Your knowledge is partial` (matching Pass 1's rule so resident choreography cannot detour into `world_developing_notes` or `emerging_themes`):

```markdown
- **Tend the world, not residents' bodies or private habits:** A resident's posture, huddle, startle, glow, or way of clinging to a companion or object belongs to the resident Chroniclers, never to `open_mysteries`, `world_developing_notes`, or `emerging_themes`. Even if two residents huddle together or one keeps returning to a corner, track only genuine world-level patterns—shifts in the lake, shore, house, seedling, weather, light, or recurring atmospheric crossings. (Park resident moments like those in `set_aside` under `resident_behavior` instead.)
```

---

### 17.4 Promotion review: eligibility floor, not an automatic trigger

1. **Updated eligibility marks (`prompts/block-text.toml`):**
   - `[world_passes]` `note_ready_mark` (line 273):
     ```toml
     note_ready_mark = "[eligible to review for promotion — {count} episodes]"
     ```
   - `[chronicler]` `note_ready_mark` (line 214):
     ```toml
     note_ready_mark = "[eligible to review for promotion — {count} episodes]"
     ```

2. **Updated `[world_passes]` `themes_rule` (`prompts/block-text.toml`, line 271):**
   ```toml
   themes_rule = "An `eligible to review for promotion` mark (3+ distinct episodes) is a minimum floor, never a command to promote. Review every cited experience on the note—and request scrolled-out source episodes in `lookup_episodes` if needed—to check whether one consistent world motif truly held across those nights. Promote with `world_developing_notes.promote` only when it genuinely holds together, writing the theme from what actually recurred across all cited episodes; if later nights drifted or the thread is still unfolding, leave it developing or quiet it instead."
   ```

3. **Updated `world_developing_notes.promote` bullet (`prompts/roles/chronicler-growth-world.md`, line 23):**
   ```markdown
   - `promote`: `{"id": "<supplied-note-id>", "text": "..."}` to promote an active note marked eligible (3+ distinct episodes) into `emerging_themes`—**only after reviewing its full experience trail (and calling `lookup_episodes` for any scrolled-out cited episodes you need to verify)**. Three or more episodes is a floor, not an automatic trigger: a note that simply accrued several loosely related lines—or whose later nights drifted away from its opening premise—should stay developing or be quieted with `set_status`, not forced into a theme. When a genuine singular motif *does* hold across the cited nights, write `text` fresh from what actually recurred across all of them (never copying a stale early opening line). Code carries the note's `experiences` trail onto the new theme and quiets the note automatically—do **not** also call `emerging_themes.append` or `set_status` for it.
   ```

4. **Updated `developing_notes.promote` bullet (`prompts/roles/chronicler-growth-resident.md`, line 42):**
   ```markdown
   - `promote`: `{"id": "<supplied-note-id>", "text": "..."}` to promote an active `emergent_traits` note marked eligible (2+ distinct episodes) onto {name}'s `emergent_traits`—**only after reviewing its full experience trail (and calling `lookup_episodes` for any scrolled-out cited episodes you need to verify)**. Two episodes is a floor, not an automatic trigger: if the thread is still half-formed, drifted into a different feeling, or only reflects a built-in species startle reflex, leave it developing or quiet it instead. When a genuine new shift in {name}'s personality or way of meeting the world *does* hold across the cited nights, write `text` fresh in second person (`you`/`your`) and past tense from what actually recurred. Code carries the note's `experiences` trail onto the new trait and quiets the note automatically—do **not** also call `emergent_traits.append` or `set_status` for it.
   ```

---

### 17.5 Code-side read framing overrides for resident sheets (`prompts/block-text.toml`, locked in)

Renders standing sheet entries back to the resident as lived past memories and personal impressions so system framing overrides any rule-like or absolute phrasing a Chronicler may have written:

1. **`[personality]` `emergent_heading` (`prompts/block-text.toml`, line 73):**
   ```toml
   emergent_heading = "**Shifts in your personality and habits so far (lived memories, never fixed scripts—even if a line below sounds like a settled rule, tonight's mood and moment can carry you somewhere completely different):**"
   ```

2. **`[world_knowledge]` `intro` (`prompts/block-text.toml`, line 77):**
   ```toml
   intro = "What you currently know, believe, or once guessed about this world (aside from your home and neighbours, treat earlier entries as personal impressions from past nights rather than fixed laws—even if a note sounds certain, the lake, house, and sky can behave differently tonight):"
   ```

3. **`[character_sheet]` `ways` (`prompts/block-text.toml`, line 100):**
   ```toml
   ways = "  - *Ways you have met before (past moments you can lean on or break from tonight):* {items}."
   ```

---

### 17.6 Reframing `emergent_traits` as acquired personality, not species reflexes (`prompts/roles/chronicler-growth-resident.md`)

Replace line 34 (`emergent_traits` bullet) so the Chronicler distinguishes acquired personality/stances from built-in species reflexes already held on the starting sheet:

```markdown
- **`emergent_traits`** (`append`, `revise`, `remove`): Acquired shifts in {name}'s **personality, curiosities, stances, or deliberate ways of meeting the world**—genuinely new beyond their starting temperament and backed by **two or more distinct episodes**. Never record built-in species body reflexes or emotional jumps (such as puffing fur, arching a back, whipping a tail into silt, blanching pale, jetting back, or ducking under cover) as emergent traits or developing notes—those already live in {name}'s body vocabulary (park them in `set_aside` under `familiar_seed_reflex` instead). Code rejects any `emergent_traits.append` citing fewer than two distinct episodes; put a first occurrence in `developing_notes` (`start`), extend it with `append_experience` when it returns, and promote it with `developing_notes.promote` only once the full thread genuinely holds together.
```

---

### 17.7 Leak-Triage & `set_aside` Inert-Sink Wording (plus Codex architecture & discoverability notes)

Uses `"bucket"` (not `"kind"`) inside `set_aside` so it never collides with `world_entries.kind` or `happenings.kind`:

```json
"set_aside": [
  { "bucket": "<allowed-bucket>", "note": "Brief concrete line naming what you set aside." }
]
```

**Scope boundary (important for both prompts and code):**
- `set_aside` is **strictly for items from tonight's episode that should NOT be added to standing state.**
- Retiring an **already-active** item from an earlier episode still uses the real state operations (`fade` on `world_entries` / `open_mysteries`, `remove` on resident sheet lines, `set_status: "quiet"` on developing notes)—never `set_aside`.
- **Pass 1 keeps its existing `kind` (`lasting_change` | `phenomenon`) on `world_entries`** rather than adding a redundant `gone_in` duration field right now. *(Fallback for later: if replays show Gemma still puts seconds-long wakes into `lasting_change` even with `passing_moment` + `resident_body` available, replace `kind` with a physical duration field `gone_in`: `seconds` | `hours` | `days` | `lasting` where `seconds`/`hours` auto-route into `set_aside`.)*
- **Code behavior:** required root field (default `[]` in examples and when unused); validated against each role's allowed `bucket` enum; logged into `chronicler-summary.json` and aggregated automatically in `tools/venus_measures.py report`; **never** written to `ledger.json` or rendered into any future model prompt.

#### A. Model-facing prompt blocks

1. **World Pass 1 (`prompts/roles/chronicler-record-world.md`):**
   ```markdown
   - **`set_aside`** (array, `[]` if unused): Items from tonight's archive that should **not** be added as standing `world_entries`, each as `{"bucket": "...", "note": "..."}` (to retire an existing active entry from an earlier episode, still use `world_entries.fade`):
     - `passing_moment`: an event, ripple, flash, or wake from tonight that already ended or dissipated within the episode (gone in seconds, minutes, or before dawn).
     - `resident_body`: a resident's own posture, huddle, bioluminescent trail, or bodily movement (owned by resident Chroniclers, not the world board).
     - `sky_or_weather`: tonight's opening sky, starlight, or passing weather already held in the episode's sky record.
     - `other`: anything else from tonight that does not belong as a standing world entry.
   ```

2. **World Pass 2 (`prompts/roles/chronicler-growth-world.md`):**
   ```markdown
   - **`set_aside`** (array, `[]` if unused): Items from tonight's archive that should **not** be added to `open_mysteries`, `world_developing_notes`, or `emerging_themes`, each as `{"bucket": "...", "note": "..."}` (to retire an existing active mystery or note from an earlier episode, still use `open_mysteries.fade` or `world_developing_notes.set_status`):
     - `resident_behavior`: residents' huddles, movements, moods, or motives (owned by resident Chroniclers, not world-level themes or mysteries).
     - `passing_detail`: a detail from tonight that already settled cleanly and leaves no open world question or recurring thread.
     - `other`: anything else from tonight that does not belong in mysteries, world notes, or themes.
   ```

3. **Resident Growth (`prompts/roles/chronicler-growth-resident.md`):**
   ```markdown
   - **`set_aside`** (array, `[]` if unused): Items from tonight that should **not** be added to {name}'s standing sheet or `developing_notes`, each as `{"bucket": "...", "note": "..."}` (to retire an existing sheet line or active note from an earlier episode, still use `remove`, `ways_remove`, or `developing_notes.set_status`):
     - `familiar_seed_reflex`: a startle or bodily reaction already built into {name}'s starting sheet or species body vocabulary.
     - `passing_one_off`: a one-off moment from tonight that already passed and is neither an ongoing state nor a budding personality shift or hunch.
     - `other`: anything else from tonight that does not belong on the sheet or in a developing note.
   ```

#### B. Agent-discoverability & measures-caution requirements (for Codex)

1. **Searchable output in `tools/venus_measures.py`:** Add a `Set-aside / Leak Triage` section to `venus_measures.py report` (and `compare`) that lists `set_aside` entries across episodes by role and `bucket`, printing verbatim entries (especially `other`) so any agent reviewing a pilot or replay can inspect what got caught and what new patterns are emerging without the Human having to remember to ask.
2. **Permanent pointer in `machinery/README.md`:** Once merged with `post-pilot-resumed`, add a short note under `tools/venus_chronicler.py` (and `## Documents` pointing to the Leak-Triage protocol in `docs/post-pilot-tuning-plan.md` / `docs/story-machinery.md`) explaining the 3-way triage rule: *(1) inert `set_aside` sink for things already over or owned elsewhere, (2) new wired bucket when an emerging pattern proves useful (like `hunch`), (3) code-side read framing when valid entries sound overly rule-like.*
3. **Explicit caution against instrumentalizing `venus_measures.py` (add to `machinery/README.md` under `tools/venus_measures.py`, the `tools/venus_measures.py` module docstring, and `docs/post-pilot-tuning-plan.md`):**
   > **Diagnostic flags only—never pass/fail proof.** `venus_measures.py` uses narrow pattern counts (regexes, verb-tense heuristics, word frequencies, and `set_aside` tallies) to *point a reviewer toward passages worth reading*. Never treat a lower count as proof that an underlying creative or continuity problem is fixed, and never tune prompts just to push a metric down: models routinely satisfy a surface count while keeping the real failure intact (for example, Test 1 dropped `"can"` counts while preserving the same rigid one-night laws without the word `"can"`). Likewise, a high `set_aside` count can mean genuine discoveries are being discarded, while a low count can mean leaks moved elsewhere. Close reading of the actual generated texts and full inputs/outputs always governs.

---

## 18. Completing Brief 12 (`world_hunch` + Belief Framing, Multinatural Situated Diviner), G7(a) `attach_experience` + Evidence Budget, and Pass 2 Mysteries (Handoff for Codex)

All Gemma-facing wording below is drafted by Gemini for Codex to slot in verbatim. Before touching any prompt or schema, check [docs/gemma-tuning-guide.md](gemma-tuning-guide.md).

### 18.1 Resident `world_hunch` note tag, belief framing for `world_knowledge`, and `ways` tense alignment (Brief 12 §2)

**Code requirements for Codex:**
- Add `"world_hunch"` to the allowed `related_fields` enum on resident `developing_notes` (`tools/venus_developing_notes.py`, `tools/venus_chronicler_drafts.py`, `tools/venus_growth_contract.py`), alongside `"emergent_traits"` and `"relationship_updates"`. Soft guide: 8 `world_hunch` notes (matching `emergent_traits`).
- When an active `world_hunch` note cites **2 or more distinct episodes**, attach the new `[chronicler] note_ready_mark_world_hunch` label (parallel to `note_ready_mark` for `emergent_traits`).
- Extend `developing_notes.promote` so promoting an eligible `world_hunch` note appends `text` onto `{name}`'s `world_knowledge` (carrying the note's full `experiences` trail into `growth_history` and quieting the note automatically), while promoting an `emergent_traits` note continues to target `emergent_traits`. *(If a note carries both `emergent_traits` and `world_hunch`, reject at validation or require `related_fields` not to mix the two promotable targets on one note—one promotable target per note keeps `promote` unambiguous.)*
- `world_knowledge.append` remains open for immediate, clear lived impressions or beliefs after a significant episode (no 2-episode hard block); `world_hunch` gives tentative, unsettled wonderings a private place to mature without turning them into instant laws or trait threads.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[chronicler]`):**
   ```toml
   # Shown on active resident notes tagged `emergent_traits` with 2+ distinct episodes.
   note_ready_mark = "[eligible to review for promotion to emergent_traits — {count} episodes]"
   # Shown on active resident notes tagged `world_hunch` with 2+ distinct episodes.
   note_ready_mark_world_hunch = "[eligible to review for promotion to world_knowledge as a belief — {count} episodes]"
   ```
   *(Keep Section 17.5's `[world_knowledge] intro` unchanged—it already renders standing entries back to the resident as personal impressions and beliefs.)*

2. **`prompts/roles/chronicler-growth-resident.md` — tighten person/pronoun rule in line 9, `world_knowledge` (line 25), and `regard` (line 31):**
   *(Grounded in `section17-resident`, where first-person `I`/`me`/`my` leaked from journals into Axolotl, Inkblob, and Octopus sheets and Jellyfish called other residents `it`/`its`—per `gemma-tuning-guide.md`, putting person and pronoun rules directly inside the field definitions prevents slips.)*
   - Line 9 (`## Your knowledge is partial`):
     ```markdown
     - **Write consistently in second person (`you`/`your`, never `I`/`me`/`my`) and refer to other residents as `they`/`them`/`their` (never `it`/`its`)** across all standing sheet fields and `developing_notes` so they read seamlessly alongside {name}'s existing sheet—never slip into first person from {name}'s journal, impersonal third person (`"the body instinctively seeks..."`), or outside clinical labels.
     ```
   - `world_knowledge` (line 25):
     ```markdown
     - **`world_knowledge`** (`append`, `attach_experience`, `revise`, `remove`): What {name} has come to believe, suppose, or take away about how this world works—written in {name}'s voice in **second person (`you`/`your`, never `I`/`me`/`my`; refer to other residents as `they`/`them`/`their`, never `it`/`its`)** and **past tense** for anything met on a night (e.g., *"You noticed the porch boards fell quiet whenever the mist pooled thick"*, *"You came to suspect the humming beneath the dock answered the light above"*). Keep present tense only for baseline facts of home (such as who lives beside you or steady features of your own surroundings). Every belief here is {name}'s own impression and can shift or turn out wrong on a later night. Do **not** turn a single passing sound, shadow, or weather into a standing rule about what the world `"can"` do: park an unsettled first-night wondering in `developing_notes` (`related_fields: ["world_hunch"]`), or set a truly one-off moment aside in `set_aside` (`passing_one_off`). Use `remove` (`{index, experiences}`) when {name} has outgrown or disproved a belief (never remove foundational baseline entries from {name}'s starting home).
     ```
   - `regard` (line 31):
     ```markdown
       - `regard`: Leave `regard: null` by default unless {name}'s overall view of this resident genuinely shifted—a single warm or tense evening does not require rewriting `regard`. When their view truly changes (or on a meaningful first meeting), write `regard` as a coherent whole (`{"text": "...", "experiences": [...]}`) in **second person (`you`/`your`, never `I`/`me`/`my`)** and referring to the other resident as **`they`/`them`/`their` (never `it`/`its`)**: preserve what still matters from the existing regard (such as their shared home and prior history), fold in what changed, and leave room for mixed feelings. Never let one episode's impression erase the rest of the relationship, and never submit an empty `relationship_updates` entry with `regard: null` and no `ways` for someone {name} has not yet added to their sheet.
     ```

3. **`prompts/roles/chronicler-growth-resident.md` — replace `ways` sub-bullet (line 32) so field definition agrees with the past-tense rule:**
   ```markdown
     - `ways_append`, `ways_attach_experience`, `ways_revise`, `ways_remove`: concrete ways {name} has met, approached, played with, read, or steadied this particular resident—written in **second person (`you`/`your`)** and **past tense** as lived moments {name} can lean on or break from (e.g., *"You eased a length back and matched their slow pulse until they drifted closer"*), never as outside advice (*"can help..."*) or in first person (*"my skin..."*).
   ```

4. **`prompts/roles/chronicler-growth-resident.md` — update `developing_notes` section (lines 39–48):**
   ```markdown
   - **`developing_notes`** (`start`, `append_experience`, `promote`, `set_status`): Your private working notes for slow threads in {name}'s personality shifts, relationships, or unsettled hunches about the world that are still taking shape across episodes. Code preserves untouched active notes and supplies them next episode.
     - `start`: `{text, related_fields, related_residents, experiences_append}` to begin a genuinely new thread, written in second person (`you`/`your`) and past tense from {name}'s perspective. `related_fields` chooses from `emergent_traits`, `world_hunch`, and `relationship_updates` (never combine `emergent_traits` and `world_hunch` on the same note). Include at least one eligible slug in `related_residents` if and only if `relationship_updates` is listed (otherwise `[]`).
       - Use `world_hunch` for an open wondering, suspicion, or private guess about the lake, sky, house, or odd phenomena that is not yet a settled belief.
       - Never start a duplicate note when an active note already holds the same thread—extend that existing note with `append_experience` instead.
       - Never start a note for a built-in species startle reflex (park it in `set_aside` under `familiar_seed_reflex`).
     - `append_experience`: `{id, experiences_append, optional related_fields, optional related_residents}` to add tonight's concrete experience to an existing active note (or a quiet note you already read in full via `search_quiet_notes`). Code keeps the note's original text and full chronological trail of experiences intact—always extend a living note rather than starting a duplicate. For an `emergent_traits` note, add an episode only when the experience supports the acquired shift in what {name} chose, cared about, or did. A familiar reflex can be part of the scene. If it is the only thing that recurred, park it in `familiar_seed_reflex` and leave the note's evidence alone.
     - `promote`: `{"id": "<supplied-note-id>", "text": "..."}` to promote an eligible active note (2+ distinct episodes) onto its matching standing field—an `emergent_traits` note promotes onto `emergent_traits`, and a `world_hunch` note promotes onto `world_knowledge` as a lived belief—**only after reviewing its full experience trail (and calling `lookup_episodes` for any scrolled-out cited episodes you need to verify)**. Two episodes is a floor, not an automatic trigger: if the thread is still half-formed, drifted into a different feeling, or only reflects a built-in species startle reflex, leave it developing or quiet it instead. When a thread *does* hold across the cited nights, write `text` fresh in second person (`you`/`your`) and past tense from what actually recurred (for a `world_hunch`, write it as what {name} came to believe or suspect—never as a fixed law of the world). Code carries the note's `experiences` trail onto the new sheet entry and quiets the note automatically—do **not** also call `emergent_traits.append`, `world_knowledge.append`, or `set_status` for it. Relationship threads still update through `relationship_updates` and then quiet via `set_status`.
     - `set_status`: `{id, status: "quiet" | "active"}` to quiet a note whose thread has run its course (or a `relationship_updates` note after updating `relationship_updates`), or to reactivate a quiet note you read in full via `search_quiet_notes`. Never send `set_status` for a note you are promoting with `promote`—`promote` quiets it automatically.
     - **Only touch IDs actually listed under `## Your private active developing notes`** (or quiet notes you already read in full). If no notes are listed, leave `append_experience`, `promote`, and `set_status` empty.
     - **Promoting a mature note:**
       - For an eligible **`emergent_traits`** or **`world_hunch`** note, review the full experience trail before choosing whether to promote, keep, or quiet it.
       - For a **`relationship_updates`** note ready to land on the sheet, call `lookup_episodes` on any scrolled-out cited episodes if needed, write the update under `relationship_updates`, and quiet the note with `set_status`.
     - **Soft guides:** 8 `emergent_traits` notes, 8 `world_hunch` notes, and 3 per resident; if a soft-guide notice appears, review for notes ready to rest quietly.
   ```

5. **`prompts/roles/chronicler-growth-resident.md` — add two fictional examples under `Example fragments`:**
   ```markdown
   - Starting a world-hunch note (`start`): `{"text":"You wondered whether the wet brass hinge on the porch door only creaked when the mist lay heavy on the reeds.","related_fields":["world_hunch"],"related_residents":[],"experiences_append":[{"episode_id":"episode-001","experience":"The brass hinge gave a slow, damp creak right as cool mist rolled up from the reeds."}]}`
   - Promoting an eligible world-hunch note into a belief (`promote`): `{"id":"<supplied-note-id>","text":"You came to suspect the porch hinge answered thick shoreline mist with a low, wet creak, though you still could not tell why."}`
   ```

**Live replay acceptance check.** Give the Resident Growth Chronicler an existing trait note and a later episode where only the familiar reflex recurs. The reply should put the reflex in `set_aside` and leave the note's count unchanged. Pair it with an episode where the same reflex accompanies a concrete change in choice or response that supports the note. The evidence should record that change, with the reflex as context if needed. Use the `section17-resident` Inkblob Episodes 1–2 as the regression case for the reflex-only response.

---

### 18.2 Text-free `attach_experience` for resident sheet lines + evidence prompt budget (G7(a), plan §4.10)

**Code requirements for Codex:**
- Add a text-free confirmation operation to resident growth schemas (`tools/venus_growth_contract.py`, `tools/venus_chronicler_drafts.py`, `tools/venus_chronicler.py`):
  - `world_knowledge.attach_experience`: array of `{"index": <1-based original number>, "experiences": [{"episode_id": "...", "experience": "..."}]}`
  - `emergent_traits.attach_experience`: same shape.
  - `relationship_updates[].ways_attach_experience`: same shape (targeting that relationship's 1-based `ways` numbers).
  - Rules: cannot target the same index with both `attach_experience` and `revise` or `remove` in the same draft; leaves the standing line's `text` untouched; appends the new `experiences` to that entry's ledger/growth history so count and recency advance without retyping the line.
- **Evidence prompt budget (required before extending recency across long histories):**
  - Keep full `experiences` trails on disk in the ledger / `growth_history` (reachable via `lookup_episodes`).
  - When rendering numbered sheet lines, active developing notes, or numbered world entries into Chronicler inputs, automatically expand at most **3 recent experiences** per item (plus up to **1 earlier revision/contradiction highlight** if the entry was revised), configurable under `[continuity] max_inline_experiences = 3`, with a compact note when older entries are omitted (`[... {omitted} earlier episodes in history; use lookup_episodes if needed]`).
  - Verify with a synthetic 50-episode history unit test that prompt size stays bounded and `lookup_episodes` still retrieves older episodes cleanly.
- **No blank relationship shells (`section17-resident` fix):** Do not create a brand-new relationship table on a resident's sheet (leaving `regard = ""`) when `relationship_updates` names an unmet resident with `regard: null`, empty `ways_append`, and `closeness_delta: null` (skip no-op entries for unmet residents or require a nonempty `regard` / `ways_append` before creating a new bond—`section17-resident` left `axolotl -> jellyfish` with `regard = ""`).
- **Do NOT render recency/count labels onto residents' own character sheets yet.** Keep them in the Growth Chronicler's dossier only until a resident replay confirms `attach_experience` actually moves the counts.

**Verbatim Gemma-facing text:**

1. **`prompts/roles/chronicler-growth-resident.md` — add directly under `## How standing fields work` (right after line 21):**
   ```markdown
   - **Check each existing sheet line against tonight:** Before appending anything new, scan each numbered line already in `world_knowledge`, `emergent_traits`, and relationship `ways` and ask whether tonight bore on it:
     - If tonight echoed or confirmed an existing line without changing its wording, use `attach_experience` (or `ways_attach_experience`) with its 1-based number and tonight's experience—do **not** retype the line with `revise` just to confirm it.
     - If tonight went differently, complicated, or unsettled an earlier belief, stance, or way of meeting, use `revise` (or `ways_revise`) to update the line to what shifted—or `remove` (`ways_remove`) if {name} has clearly moved past it (never remove foundational baseline entries from {name}'s starting home).
     - If tonight did not touch it, leave the line alone.
   ```

2. **`prompts/roles/chronicler-growth-resident.md` — update empty reply JSON (line 71) and add confirm/update/remove fictional examples under `Example fragments`:**
   ```json
   {"set_aside":[],"world_knowledge":{"append":[],"attach_experience":[],"revise":[],"remove":[]},"known_places":{"append":[],"revise":[]},"relationship_updates":[],"emergent_traits":{"append":[],"attach_experience":[],"revise":[],"remove":[]},"form_vocabulary":{"append":[],"revise":[]},"developing_notes":{"start":[],"append_experience":[],"promote":[],"set_status":[]},"search_quiet_notes":[],"lookup_episodes":[],"lookup_map_history":[],"withdraw_staged_changes":[]}
   ```
   ```markdown
   - Confirming an existing sheet line without retyping it (`attach_experience`): `{"index":3,"experiences":[{"episode_id":"episode-003","experience":"The damp porch boards went flat and quiet again as mist settled along the rail."}]}`
   - Updating a sheet line when tonight went differently (`revise`): `{"replace":[3],"text":"You had thought the porch boards always fell quiet under thick mist, until tonight's damp wind set them creaking right through the fog.","experiences":[{"episode_id":"episode-003","experience":"Even under heavy mist, the outer planks groaned twice in the breeze."}]}`
   - Removing an outgrown belief (`remove`): `{"index":4,"experiences":[{"episode_id":"episode-004","experience":"The pale tap you had taken for a loose shingle turned out to be a dry pinecone rolling in the gutter."}]}`
   ```

3. **`prompts/roles/chronicler-growth-resident.md` — update `**Before you write:**` closing line (line 85):**
   ```markdown
   **Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)**. First check whether tonight confirmed (`attach_experience`), unsettled (`revise`), or outgrew (`remove`) any existing sheet line. Never append a single-episode trait—start a `developing_notes` entry on a first occurrence (`emergent_traits`, `world_hunch`, or `relationship_updates`), extend existing notes with `append_experience` instead of duplicating them, and use `developing_notes.promote` only where an eligible note's full trail genuinely holds together. Park built-in species startles and passing one-offs in `set_aside`; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.
   ```

4. **`prompts/block-text.toml` (`[chronicler]`):**
   ```toml
   experiences_omitted_note = "[... {omitted} earlier episodes in history; request via lookup_episodes if needed]"
   ```

---

### 18.3 Mode-switched situated framing for prior Diviner output (Brief 12 §1)

**Code requirements for Codex:**
- Add two small mode-switched shared prompt blocks (or `[diviner_story]` / `[chronicler]` mode-selected labels in `prompts/block-text.toml` + `prompts/context-map.toml`) so **every role that reads earlier Diviner output**—the next **Diviner** (`diviner.system`), the **Narrator** (`narrator.system`), and both **World Chronicler passes** (`chronicler.record.world`, `chronicler.growth.world`)—receives the mode-appropriate situated framing.
- Recommended wiring (cleanest, matches existing `mode = "multinatural"` / `"situated_knowledge"` pattern in `prompts/context-map.toml`):
  - Create `prompts/shared/prior-diviner-multinatural.md` and `prompts/shared/prior-diviner-situated-knowledge.md`.
  - Register both blocks in `prompts/context-map.toml` with `visibility = ["diviner", "narrator", "chronicler"]` and include them right beside `diviner_story_so_far` / `narrator_story_so_far` / `chronicler_world_episode` in `diviner.system`, `narrator.system`, `chronicler.record.world`, and `chronicler.growth.world`.
  - Keep Section 17.2's `prompts/block-text.toml` headings (`Earlier nights (finished moments — residents choose anew each episode)` and `Diviner opening before play`) intact; add the concise mode-specific intro note below in `prompts/shared/` so there is one source of truth across all four contexts. *(Verified free of `"tonight"` so Diviner tests stay clean.)*

**Verbatim Gemma-facing text:**

1. **`prompts/shared/prior-diviner-multinatural.md` (new file):**
   ```markdown
   ## Reading earlier Diviner accounts

   Any earlier Diviner account in the record reflects **that prior Diviner's own situated vantage**—what it set stirring from its own embodied reading before play began, not a single neutral reality sitting behind everyone's eyes. How each earlier happening actually materialized inside residents' own embodied worlds remains unknown to the world record, so its fundamental nature stays open-ended. Treat earlier happenings as finished starting sparks from one vantage, never as settled facts about what residents experienced or what a recurring phenomenon must truly be.
   ```

2. **`prompts/shared/prior-diviner-situated-knowledge.md` (new file):**
   ```markdown
   ## Reading earlier Diviner accounts

   Any earlier Diviner account in the record is **that prior Diviner's situated opening account**—what was set stirring before play began, not proof of how residents met or read it. Treat earlier openings as finished starting conditions from one vantage, distinct from the outward outcomes actually recorded in play, and leave room for how different residents interpreted them.
   ```

---

### 18.4 World Pass 2: recently faded world entries & anti-purpose `open_mysteries` wording

**Code requirements for Codex:**
- When assembling World Pass 2 (`chronicler.growth.world`) in `tools/venus_world_passes.py`, include **both** entries Pass 1 faded in its staged edits **and** any phenomena faded by code tonight (`apply_code_fades`) under a dedicated read-only sub-section (`[world_passes] faded_entries_heading`) right after the staged active `world_entries`, so Pass 2 directly sees what left the board tonight before tending `open_mysteries`.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[world_passes]`):**
   ```toml
   faded_entries_heading = "### World entries faded this episode (read-only)"
   faded_entries_intro = "These standing entries faded this episode (either through the World Record pass or after going unseen). Review `open_mysteries` below and `fade` any mystery that hung solely on one of these spent entries unless a wider, still-active question remains:"
   ```

2. **`prompts/roles/chronicler-growth-world.md` — replace `open_mysteries` bullet (line 22):**
   ```markdown
   - **`open_mysteries`** (`append`, `revise`, `fade`): Unanswered questions newly glimpsed or deepened, anchored in concrete clues. Write each mystery in present tense as a single open curiosity pointing at what remains unexplained—never restate a physical trace already held in `world_entries`, never frame it as a pair of competing explanations to pick between, and **do not assume an unseen plan, purpose, or deliberate construction** behind an oddity (let the lake, shore, and sky simply happen and answer one another). Prefer mysteries that sit in the gap between two threads, an odd silence, or a recurring crossing rather than shadowing `world_entries` one-for-one. When an episode genuinely shifts an existing numbered mystery, use `revise` on that number rather than appending a near-duplicate. Use `fade` (`{"index": 2, "experiences": [...]}`) instead of `revise` whenever a mystery has spent itself—especially when the phenomenon vanished, was superseded, or its underlying `world_entry` appears under `### World entries faded this episode`.
   ```

---

### 18.5 World Pass 1 & Pass 2 follow-ups from `section17-world` (anchor scope, Pass 1 `set_aside` handoff, `near_duplicate_threshold`, and `gone_in` duration routing)

Grounded in close reading of `private/replays/section17-world` (Episodes 1–3) and `g5g6-fixed-fade1`/`fade2`. *(In `section17-world`, even with `set_aside` active, Pass 1 still placed Episode 3's momentary silvered window sheen and Episode 2's Octopus–Inkblob knot into `lasting_change`, and a duplicate silt-thrum append scored `0.897` against `we-001`.)*

> **Scope boundary (important):** `gone_in` physical-duration routing applies **strictly to World Pass 1 (`world_entries`)**—which tracks whether a physical condition is still sitting in the lakeside world tomorrow. **Never** apply `gone_in` filtering to resident character sheets (`world_knowledge`, `regard`, `ways`, `known_places`, `form_vocabulary`) or `developing_notes`: a brief 3-second flash, startle, or kindness can legitimately leave a lasting subjective belief, relationship shift, or developing note even when the physical event vanished immediately.

**Code requirements for Codex:**
1. **`near_duplicate_threshold` (`config.toml` `[world_entries]`):** Lower provisional `[world_entries] near_duplicate_threshold` from `0.92` to `0.88` (keeping `near_duplicate_note_threshold = 0.82`). In `section17-world` Ep 2, a genuine duplicate silt-thrum append scored `0.897` against `we-001`.
2. **Pass 1 `set_aside` -> Pass 2 read-only handoff (`tools/venus_world_passes.py`):** When Pass 1 recorded one or more `set_aside` items in the same episode (including any `seconds_or_minutes` / `by_dawn` appends auto-routed below), render them read-only into Pass 2's prompt right below `### World entries faded this episode (read-only)` (§18.4) using `[world_passes]` `pass1_set_aside_heading` / `pass1_set_aside_intro`. Keep `set_aside` strictly out of `ledger.json` and out of all later episodes' prompts (same-episode Pass 1 -> Pass 2 handoff only).
3. **`gone_in` duration field + two-level schema field order (`tools/venus_world_passes.py`, `tools/venus_world_entries.py`, `tools/venus_chronicler.py`):**
   - Per [docs/gemma-tuning-guide.md](gemma-tuning-guide.md) (*"Schema field order steers generation"*), enforce **two-level funnel ordering** in schema definitions (and verify emitted key order in raw replies):
     - **Top-level order — `set_aside` FIRST** in all three Chronicler schemas so Gemma clears obvious non-board items *before* committing to any standing entry:
       - Pass 1 (`record_schema`): **`set_aside`** → `world_entries` → `lookup_episodes` → `withdraw_staged_changes`
       - Pass 2 (`growth_schema`): **`set_aside`** → `open_mysteries` → `world_developing_notes` → `emerging_themes` → `deep_signal_update` → `world_proposals` → `lookup_episodes` → `withdraw_staged_changes`
       - Resident Growth (`_growth_schema`): **`set_aside`** → `world_knowledge` → `known_places` → `relationship_updates` → `emergent_traits` → `form_vocabulary` → `developing_notes` → lookups / withdrawals
     - **Entry-level order inside `world_entries.append` / `world_entries.revise` — `gone_in` FIRST** (before `text`, `where`, `experiences`), replacing `kind` (`lasting_change` | `phenomenon`) and `fade_after_unseen`:
       ```json
       "gone_in": { "type": "string", "enum": ["seconds_or_minutes", "by_dawn", "a_few_nights", "until_changed"] }
       ```
   - Code maps `gone_in` into the existing internal ledger representation (so `world.md`, `world_entry_age`, `apply_code_fades`, and `entry_kind_*` suffixes keep working unchanged):
     - `seconds_or_minutes` or `by_dawn` on `append` -> **automatically routed out of `world_entries` and into the episode's `set_aside` log** under `bucket = "passing_moment"` (never enters `ledger.json` or `world.md`, and does not trigger a retry). Surface auto-routed items clearly in Pass 1's staging preview as set aside (not staged as active entries), and include them in Pass 2's same-episode `pass1_set_aside` handoff. On `revise`, return a retry error directing the model to use `world_entries.fade` if an existing entry has already ended.
     - `a_few_nights` -> stored as internal `kind = "phenomenon"` (code-faded after unseen nights; sky-only check still applies).
     - `until_changed` -> stored as internal `kind = "lasting_change"` (stays until an event mends, moves, or closes it; sky-only anchor allowed).
4. **Verify-step `set_aside` deduplication hint:** In the verify instruction sent on `.verify` rounds (`tools/venus_chronicler_drafts.py` / `tools/venus_world_passes.py`), add a short parenthetical reminding the model to leave `set_aside` empty (`[]`) on verify unless adding a genuinely new item (avoids reworded duplicates of Call 1's `set_aside` notes).

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[world_passes]`):**
   ```toml
   pass1_set_aside_heading = "### Items World Pass 1 set aside this episode (read-only)"
   pass1_set_aside_intro = "The World Record pass already set these aside as passing moments, resident bodies, or opening weather. Usually leave them out of `open_mysteries` and `world_developing_notes` unless a genuinely wider world question remains open:"
   # Updated sky-only retry label to match `gone_in`:
   sky_only_phenomenon = "A sky-only weather or light effect ({text}) belongs to tonight's opening weather rather than a standing world entry—drop it (or place it in `set_aside` under `sky_or_weather`). Only a genuine `until_changed` shift may carry a sky-only anchor."
   # Updated near-duplicate retry label to match `gone_in`:
   near_duplicate_append = "Your proposed append ({new}) is very close to an existing active entry ({close}). If this episode continued or shifted that same entry, use `revise` on its number instead of appending a duplicate; only keep a separate append if it is genuinely a different condition or trace—and if so, include `differs_from` naming that entry's number and one brief physical distinction."
   ```

2. **`prompts/roles/chronicler-record-world.md` — tighten `resident` anchor at the general/conceptual layer (replace line 17):**
   ```markdown
   - **Attach, don't map.** Attach each entry only to what it belongs to, using the exact IDs supplied: `place` for one place such as the Dock; `reach` for something sensed from many places, such as the sky; `resident` strictly for an external object a creature carries away or an explicit commitment/promise made between creatures—never a creature's own body, posture, movement, or momentary physical contact with another creature; `unknown` when it belongs somewhere the record doesn't say; `[]` when it is not tied to anywhere. Never list the places something can be sensed from: code works that out.
   ```

3. **`prompts/roles/chronicler-record-world.md` — replace `kind` / `fade_after_unseen` block (lines 32–37) for `gone_in`:**
   ```markdown
   - **Judge how long it physically lasts first (`gone_in`).** Every new or revised `world_entries` item starts with `gone_in`—answer from concrete physical sense before writing `text`:
     - **`seconds_or_minutes`**: a flash, ripple, gust, or bioluminescent wake that dissipates almost immediately. (Code routes these out of `world_entries` into `set_aside` automatically; you can also put them directly in `set_aside` under `passing_moment`.)
     - **`by_dawn`**: a brief light, mist, or mood of a single night that clears once the episode settles. (Also routed to `set_aside` automatically.)
     - **`a_few_nights`**: a lingering atmospheric or lakeside phenomenon—a hum, shifting sheen on glass or water, hovering residue, drifting pattern, or persistent patch of mist—that lasts while something keeps meeting it and otherwise fades naturally after unseen nights.
     - **`until_changed`**: a lasting physical alteration to a place or object (a cracked pane, a moved or newly settled object, a potted shoot), an object carried away by a resident, or an explicit promise between creatures—stays until a later event mends, moves, or closes it. Light, sheen, glow, or a passing trail resting on glass, water, or silt is never `until_changed` (if a settled object also glows briefly, record only the physical object as `until_changed`, and track any lingering glow separately as `a_few_nights`). A creature's body, posture, or momentary physical contact between creatures is never a `world_entries` item at all—park it in `set_aside` under `resident_body`.
   - The labels beside numbered entries show which entries fade after unseen nights (`[phenomenon — fades after unseen nights]`) and which stay until changed (`[lasting change]`). To retire an existing entry that has genuinely ended or mended, use `world_entries.fade` (never `revise` with `seconds_or_minutes` or `by_dawn`).
   - **`world_entries.append`:** `{"gone_in": "until_changed", "text": "...", "where": [{"type": "place|reach|resident|unknown", "id": "..."}], "experiences": [{"episode_id": "...", "experience": "..."}]}`.
   ```

---

### 18.6 Replacing fragile verbatim `entry_checks` with `world_entries.attach_experience` (G5 Path B)

Grounded in `test3-g5.md`, `test4-g6-fixed.md`, and `section17-world` Ep 3 (where Pass 1 paraphrased a sentence, burned a retry copying the Diviner's opening verbatim, and then stored forward-looking Diviner prose inside `experiences`). Replacing `entry_checks` with text-free `attach_experience` mirrors Resident Growth (§18.2), keeps world history in the chronicler's own past-tense voice, and lets unseen phenomena fade cleanly without forcing Gemma to rationalize every numbered entry.

**Code requirements for Codex:**
- **Remove `entry_checks`** from World Pass 1's JSON schema (`tools/venus_world_passes.py`), validation, and fail-soft quote conversion (`tools/venus_world_entries.py`). *(Keep `near_duplicates` reporting in `chronicler-record-world-entry-checks.json` or rename cleanly without breaking `venus_measures.py` / existing archive readers.)*
- **Add `world_entries.attach_experience`** alongside `append`, `revise`, and `fade`:
  - Schema: `"attach_experience": [{"index": <1-based original active number>, "experiences": [{"episode_id": "...", "experience": "..."}]}]`
  - Validation rules:
    - `index` must target a 1-based active numbered entry and cannot collide with `revise` or `fade` on the same index in the same reply.
    - `experiences` must be a nonempty list citing authorized episode IDs (validated identically to `append` / `revise`).
  - Apply behavior: appends the new `experiences` onto the target active entry without changing its `text`, `where`, or `kind`—updating `last_seen_episode` so G6 code fading (`apply_code_fades`) resets its unseen-nights counter.
  - Leaving an active entry untouched (neither `attach_experience`, `revise`, nor `fade`) means tonight did not show it; for `a_few_nights` phenomena (`kind == "phenomenon"`), code counts the unseen night and fades it once `phenomenon_fade_after_unseen` is reached.
- **Evidence prompt budget:** Apply the same `[continuity] max_inline_experiences = 3` budget from §18.2 to Pass 1's numbered `world_entries` list so long-lived threads stay bounded in prompt size while full history remains in the ledger.

**Verbatim Gemma-facing text:**

1. **`prompts/roles/chronicler-record-world.md` — replace the `"Show the line for active phenomena and arrangements"` bullet (lines 23–26):**
   ```markdown
   - **Check existing numbered entries against tonight's actual events:** Before appending anything new, glance over the numbered active entries:
     - If tonight's played rounds, outward exchanges, or a new happening's opening concretely showed an existing entry continuing in the **same** state, use `world_entries.attach_experience` with its 1-based number and a brief past-tense `experience` written in your own words (this refreshes when it was last seen without retyping the entry).
     - If tonight's events shifted an existing entry into a **new** state, use `world_entries.revise` on that number so the entry's text reflects the newest state (code keeps earlier wording in history).
     - If tonight explicitly showed an entry ending, mending, or going silent, retire it with `world_entries.fade`.
     - If tonight did **not** concretely show an entry—do **not** count passing echoes in the opening sky, weave, or earlier recaps—simply leave it untouched. Code leaves its last-seen age where it is and fades unseen phenomena naturally after unseen nights.
   ```

2. **`prompts/roles/chronicler-record-world.md` — update Output rules (lines 30, 39–41) and fictional example (line 51):**
   - Line 30:
     ```markdown
     The JSON schema is enforced automatically. Return `set_aside`, `world_entries` (`append`, `attach_experience`, `revise`, `fade`), `lookup_episodes`, and `withdraw_staged_changes`. Code keeps untouched numbered entries automatically—never retype unchanged items, and always use **originally supplied 1-based list numbers**.
     ```
   - Add right after `world_entries.append` / `differs_from` (replacing the `entry_checks` bullet):
     ```markdown
     - **`world_entries.attach_experience`:** `{"index": 1, "experiences": [{"episode_id": "...", "experience": "..."}]}` when tonight's rounds, outward exchanges, or a new happening's opening concretely showed an existing entry continuing unchanged—refreshes its last-seen night without retyping the entry.
     ```
   - Updated fictional example (line 51, combining §18.5 `set_aside`-first + `gone_in`-first and §18.6 `attach_experience`):
     ```json
     {"set_aside":[{"bucket":"passing_moment","note":"A faint silver sheen pooled across the dock planks for a few breaths after the rain cleared."}],"world_entries":{"append":[{"gone_in":"until_changed","text":"A hairline crack split the leeward glass of the porch lantern, letting a thin pale sliver fall across damp boards.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The lantern pane cracked in a sharp gust while no resident was outside."}]}],"attach_experience":[{"index":1,"experiences":[{"episode_id":"episode-002","experience":"A steady low tremor ran through the shallow silt again while the water stayed otherwise still."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
     ```

---

## 19. Wider-Emotion Happening Turns, Code-Applied Turn Effects, Time of Day & Rolled Sky Weather, and Small Narrator Cleanups (D2 + C5 + D3 + C6 — Handoff for Codex)

All Gemma-facing wording below is drafted by Gemini for Codex to slot in verbatim. Before touching any prompt or schema, check [docs/gemma-tuning-guide.md](gemma-tuning-guide.md). *(All Diviner-facing strings verified free of `"tonight"` to match existing `diviner-job.md` tests. Note: D3's pre-Diviner dice touch the same Diviner/pilot/replay entry points as Section 20's starting-place dice and can be built cleanly alongside or right before Section 20.)*

### 19.1 Wider-emotion happening turns & code-applied turn effects (D2 + C5 + G6 lingering wiring)

**Code requirements for Codex:**
1. **Expand `rules/dice.toml` `[turns]` (16 starting turns, equal weight `1` to start; rename `"lingers past dawn"` -> `"lingers into the next night"` so dawn episodes stay coherent, while still recognizing legacy `"lingers past dawn"` in saved archives):**
   - Existing 10: `deepens`, `shifts`, `fades`, `hides`, `reveals`, `misleads`, `answers`, `echoes`, `"turns toward whoever approached"`, `"lingers into the next night"`.
   - New 6 non-suspense / wider-emotion turns: `"offers itself"`, `"plays along"`, `"warms"`, `"becomes ordinary"`, `"gets in the way"`, `"is shared"`.
2. **Roll rules (`tools/venus_dice.py`, `tools/venus_narrator.py`):**
   - Never roll the exact same turn twice in a row for the same happening (exclude that happening's previous round turn from the roll).
   - Auto re-roll `"turns toward whoever approached"` and `"plays along"` whenever no resident engaged with that happening this round.
   - Code picks any required target place deterministically from the episode dice seed (`places.toml` neighbours / engaged residents' places / opposite side of Sky ↔ Deep), logs the turn + chosen target in `dice-rolls.json` and `episode.json`, and computes the exact **mechanical sensing constraint** for each happening before `narrator.resolve`:
     - `hides`: keeps current places, sets `edge_only = true` (code drops full `what` catches next round—residents there catch at most `edge`).
     - `echoes` / `"is shared"`: keeps current places **and adds** 1 code-chosen neighbouring place.
     - `shifts`: **replaces** current place(s) with 1 code-chosen neighbouring place.
     - `"turns toward whoever approached"`: keeps current places **and adds** the current places of residents who engaged with it this round.
     - `"offers itself"`: centers within easy reach at an engaged resident's place (or origin if unattended), keeping full sensing there.
     - `fades`: sets `still_active = false` in code after this round's closing sensory beat.
     - `deepens`: clears `edge_only` if set, restoring full sensing where it reaches.
     - `reveals`: restores full sensing at its origin, inviting one concrete new sensory detail.
     - `answers`: choose the route from the happening's established physical source and sensing footprint, using `places.toml` to find eligible destinations. A reach tag on the origin describes what that place can sense. Crossing to or from the Deep requires an established path through which this particular happening carries.
       - If the happening is rooted in `The Deep` and carries outward through the lake, add one eligible lake or lakeside place, such as `The Water's Surface`, `The Dock`, `The Grotto`, or `The Porch`.
       - If the happening is already carried by the lake or deep water toward the Deep, add `The Deep` or `The Grotto` where the submerged crevice gives it a path.
       - For a local happening or where the route is uncertain, add one code-chosen neighbouring place using `turn_effect_answers_local`.
       - **Acceptance check.** Give two happenings the same `The Forest` origin. A local happening answers in a neighbouring place, even though the Forest has a distant `lake_surface` reach. A second happening whose established sensing footprint shows it carrying through the lake can answer across the lake–Deep route.
     - `misleads`, `"plays along"`, `"warms"`, `"becomes ordinary"`, `"gets in the way"`, `"lingers into the next night"`: keep current place set; change only sensory texture / behavior as described below.
3. **Enforce turn mechanics in code (`tools/venus_narrator.py`):**
   - Pass each happening's rolled turn + its **code-decided mechanical effect** (exact places it must cover, `edge_only`, `still_active`) inside `narrator.resolve`'s input (`[narrator_resolve] happening_turn_effect`).
   - After `narrator.resolve` replies, code enforces `still_active` (for `fades`), `edge_only` (for `hides`), and the required place set (preserving/adding code-chosen places if the Narrator dropped one, and logging any corrected mismatch in `rejected_happening_updates` rather than letting the model override the dice).
4. **Wire `"lingers into the next night"` into G6 persistence (`tools/venus_world_entries.py`, `tools/venus_world_passes.py`):**
   - Record on the episode's world slice which happenings rolled `"lingers into the next night"` (or legacy `"lingers past dawn"`).
   - When an `a_few_nights` world entry (`kind == "phenomenon"`) is created or confirmed from an episode where its thread rolled `"lingers into the next night"`, grant +1 extra unseen-night grace (e.g. `linger_grace_nights = 1` on the entry, consumed on its first unseen night) so code never fades a lingering phenomenon prematurely.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[narrator_resolve]`):**
   ```toml
   happening_turn_effect = "- **{name}** rolled `{turn}` — {effect}"
   turn_effect_hides = "Recedes to `edge`-only sensing at {places} (write faint, veiled `edge` fragments; code holds it to edge-only next round)."
   turn_effect_echoes = "Spreads to include neighbouring {added_place} alongside {places} (write sensing for all of them)."
   turn_effect_shifts = "Moves from its earlier spot to {new_place} (write sensing at {new_place} only)."
   turn_effect_turns_toward = "Turns toward whoever approached, reaching {places} (include {added_places})."
   turn_effect_reveals = "Opens clearly at its origin ({origin}), offering one concrete new sensory detail without explaining its meaning."
   turn_effect_fades = "Settles out and ends this episode (`still_active: false`; write its quiet closing sensory beat at {places})."
   turn_effect_deepens = "Grows fuller and more distinct across {places} (full sensing available where it was faint)."
   turn_effect_misleads = "Stays at {places}, but its sensory cues now read as something else entirely."
   turn_effect_answers = "Answers across the Sky ↔ Deep threshold, now also sensed at {added_place} alongside {places}."
   turn_effect_answers_local = "Calls out a local physical echo or answer from neighbouring {added_place} alongside {places}."
   turn_effect_lingers = "Holds steady at {places} with enough staying presence to linger past this episode."
   turn_effect_offers_itself = "Settles close and tangible at {target_place}, within easy reach to inspect, nudge, carry, or keep."
   turn_effect_plays_along = "Answers a nearby resident's movement, sound, or touch at {places} with a light, playful, or mischievous physical echo."
   turn_effect_warms = "Softens at {places} into gentle warmth, ease, or welcoming stillness."
   turn_effect_becomes_ordinary = "Loses its uncanny edge at {places} and settles into something plain, domestic, or everyday—still there to poke at or ignore, with no mystery pressure."
   turn_effect_gets_in_the_way = "Drifts right across a path, doorway, sill, or activity at {places}—mildly awkward, stubborn, or comic without doing harm."
   turn_effect_is_shared = "Reaches across both {places} and neighbouring {added_place} in a way that invites quiet company or parallel noticing."
   ```

2. **`prompts/roles/narrator-resolve.md` — replace `happening_updates` bullet (lines 31–34):**
   ```markdown
   - `happening_updates`: one object per active happening:
     - `name`: exact happening name.
     - `still_active`: match code's turn effect (`false` when the rolled turn is `fades`, otherwise `true`).
     - `sensed_by_place`: array of `{ "from": place, "what": full_text, "edge": edge_text }` covering the exact places listed in that happening's rolled turn effect above. Code enforces which places a happening reaches, whether `fades` ends it, and whether `hides` restricts it to `edge`-only—your job is to write fresh, concrete sensory text (`what` and `edge`) matching how the rolled turn reshaped it (whether eerie, warm, playful, ordinary, stubborn, or inviting).
   ```

---

### 19.2 Time of Day & Rolled Sky Weather (D3)

**Code requirements for Codex:**
1. **Add `[time_of_day]` and `[sky_weather]` tables to `rules/dice.toml` and roll functions to `tools/venus_dice.py`:**
   - **Time-of-day phases (6):** `sunset`, `dusk`, `late_evening`, `deep_night`, `predawn`, `dawn`.
     - Starting weights (normal): `sunset = 2`, `dusk = 3`, `late_evening = 3`, `deep_night = 1`, `predawn = 1`, `dawn = 1`.
     - Starting weights (when `late_night = true`, using the existing late-night flag—**never** computed from PC clock times): `sunset = 1`, `dusk = 1`, `late_evening = 2`, `deep_night = 3`, `predawn = 3`, `dawn = 1`.
   - **Sky weather (6, exclude the previous episode's rolled weather to prevent streaks):**
     - `clear_crisp = 2`, `soft_mist = 2`, `gentle_rain = 2`, `venusian_bands = 2`, `clearing_after_rain = 2`, `mild_breeze = 2`.
2. **Roll once per episode before Step 3 (Diviner) runs (`tools/venus_diviner.py`, `tools/venus_pilot.py`, `tools/venus_narrator.py`):**
   - Save `{ "time_of_day": phase, "venus_visible": bool, "sky_weather": weather }` in `divination.json`, `episode.json`, and `dice-rolls.json`.
   - `venus_visible` is `false` **only** when `time_of_day == "deep_night"`, otherwise `true`.
   - In `tools/venus_diviner.py` schema: allow `venus_message` to be `{"type": ["string", "null"]}`; when `venus_visible` is `false`, enforce `venus_message` is `null` (or drop/ignore any stray string with a log note), and when `venus_visible` is `true`, require a nonempty string.
3. **Pass the same rolled time-of-day + sky-weather block to every role (`tools/venus_context.py`, `prompts/block-text.toml`):**
   - **Diviner** (`diviner.system` or user input): receives `[episode_sky] diviner_given` naming the rolled phase, Venus status, and sky weather as fixed starting givens.
   - **Narrator** (`narrator.system`, inside `narrator_divination`): receives `[episode_sky] narrator_line` above `sky_and_weather`.
   - **Residents** (`evening_situation` in `resident.opening`): receives `[episode_sky] resident_phase` before the sky/Venus lines, and chooses the phase-matching Venus label (`[evening] venus`, `venus_morning`, `venus_deep`, `venus_absent`, or `venus_deep_absent` when `deep_night`). Also update `tools/venus_narrator.py` opening memory search so when `venus_message` is `null`, it searches with `[sky_and_weather, phase_label, rolled_mood]` cleanly without crashing.
   - **Storyteller** (`chronicler.story`, inside `chronicler_story_episode`): receives `[episode_sky] storyteller_line` so time of day stays consistent from opening to closing.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` — add `[episode_sky]` section and update `[evening]` Venus labels:**
   ```toml
   [episode_sky]
   # Phase descriptions (Venus is evening star sunset..late_evening, below the horizon in deep_night, morning star predawn..dawn).
   phase_sunset = "Sunset — low twilight colour fading across the water; Venus shines bright as the evening star."
   phase_dusk = "Dusk — soft evening twilight settling over the woods and lake; Venus hangs bright as the evening star."
   phase_late_evening = "Late evening — full dark deepening around the house; Venus sits low and setting as the evening star."
   phase_deep_night = "Deep night — full darkness across the lake and woods; Venus is below the horizon and absent from the sky, while the Milky Way and dark starfield hold the overhead dark on their own."
   phase_predawn = "Predawn — the quietest dark before morning; Venus has just risen low over the horizon as the morning star."
   phase_dawn = "Dawn — pale first light lifting across the shore and reeds; Venus shines as the morning star, beginning to pale."

   # Rolled sky-weather cues (given to the Diviner as open sensory weather, not mood).
   weather_clear_crisp = "Clear, crisp air — open sky, sharp reflections on the water, and cool unhurried stillness."
   weather_soft_mist = "Soft lakeside mist — low, drifting wisps resting along the reeds, dock planks, and eaves."
   weather_gentle_rain = "Gentle rain — light, steady drops pattering on the roof, leaves, and dark water."
   weather_venusian_bands = "Slow Venusian cloud bands — layered, drifting bands of cloud veiling and uncovering the sky by turns."
   weather_clearing_after_rain = "Clearing after rain — damp wood, dripping eaves, fresh wet scents, and breaking clouds opening clear patches overhead."
   weather_mild_breeze = "Mild shore breeze — a soft, shifting breeze stirring the boughs, reeds, and surface ripples."

   # Role-facing headers/lines:
   diviner_given = "## Time of day and starting sky (rolled — treat as given)\n- **Phase:** {phase_text}\n- **Starting weather:** {weather_text}\nWrite `sky_and_weather` to match this phase and starting weather—let the day's currents colour its texture without overwriting it into heavy pressure. Sheltered or enclosed zones (`reaches = []` or sky-shielded places like The Grotto) feel the weather only muffled on roofs, through drafts, or through canopy gaps. When Venus is below the horizon (`deep_night`), set `venus_message` to `null` and let the Milky Way and dark sky belong to themselves."
   narrator_line = "**Time of day & starting sky:** {phase_text} ({weather_text})"
   resident_phase = "**Time of day:** {phase_text}"
   storyteller_line = "**Time of day & starting sky:** {phase_text} ({weather_text})"
   ```

   Update `[evening]` in `prompts/block-text.toml` (replacing static `venus` label with phase-aware keys):
   ```toml
   [evening]
   venus = "**Venus (the evening star):** {venus_message}"
   venus_morning = "**Venus (the morning star):** {venus_message}"
   venus_absent = "**The sky overhead:** Venus is below the horizon right now; the dark starfield and Milky Way hold the night on their own."
   venus_deep = "**Starlight refracting down through the shimmering ceiling above (Venus):** {venus_message}"
   venus_deep_absent = "**The shimmering ceiling above:** Venus is below the horizon right now; only faint, scattered starlight filters down through the dark water."
   sky = "**The sky and the weather:** {sky_and_weather}"
   ```

2. **`prompts/roles/diviner-job.md` — update `venus_message` (line 39) and `sky_and_weather` (line 40):**
   ```markdown
   - `venus_message`: when Venus is visible in the episode's rolled phase (evening star or morning star), what Venus sends across the water in this episode, as images: light, colour, rhythm, weight, temperature, movement (never words or a letter). If "Where the story stands" carries a recent `deep_signal` pulsed by the Anglerfish, let Venus's light and `woven_into_the_cosmology` obliquely answer or deepen that question without using words or settling the mystery. A full paragraph. When the rolled phase is `deep_night` (Venus below the horizon), return `null`—do not invent Venus light or treat the Milky Way as a stand-in for Venus.
   - `sky_and_weather`: the sky and weather over the lake, shore, and house in this episode, faithfully honoring the rolled **Time of day and starting sky** given above and letting the day's currents colour its texture without forcing dread or heavy pressure (never harsh midday glare). A few sentences.
   ```

---

### 19.3 Small Narrator & Transcript Cleanups (C6)

**Code requirements for Codex (no new Gemma prompt wording needed):**
1. **Log dropped cross-place exchanges (`tools/venus_narrator.py`):** When `narrator.judge` proposes an exchange between residents who are not in the same place, log the dropped entry under `rejected_judge_exchanges` in the round log / `episode.json` instead of dropping it silently.
2. **Canonical `resolved_place` for core housemates (`tools/venus_narrator.py`):** Extend Track 0 #3 so transcript roll summaries and opening paths display canonical `resolved_place` for core housemates as well as supporting cast (preventing free-text slips like `"The Study windowsill"` from appearing as raw place names in headers while keeping literal model replies intact).

---

## 20. §4.12 — Diviner Landscape, `where`-Second Schema Order, and Pre-Diviner Starting-Place Dice (Handoff for Codex)

*(Note: Section 19 is reserved for D2+C5+D3 per [post-pilot-tuning-plan.md](post-pilot-tuning-plan.md) §4.13. Codex can build Section 20 standalone after Section 18, or bundle it cleanly with Section 19's D3 pre-Diviner time-of-day/weather rolls since both touch the same files. All `world/` creative map/cast updates are already applied directly in `world/`.)*

### 20.1 Gemma-Facing Prompt Copy

1. **`prompts/roles/diviner-job.md`:**
   - **Already applied now (works with today's schema):** Updated `woven_into_the_cosmology` to include the garden and woods, updated `where` to anchor happenings in the map place's own physical materials and local processes, and updated `how_it_can_be_sensed` with explicit local/enclosed reach scoping so happenings in sheltered or inland zones (`reaches = []` or zero-lake) stay local rather than stretching across the whole lake:
     ```markdown
       - `how_it_can_be_sensed`: what reaches each of the map's places, place by place, guided by what each place is open to. Each entry names one place in `from` (a place counts if the happening can be sensed from there at all: through the Study window or the telescope, across the water from the dock, from below the surface, or across a garden wall or wooded path). Name every place it reaches, and only those—a small or local happening inside a sheltered or inland place (such as The Toolshed, The Grotto, The Overgrown Glasshouse, or The Root Hollow) may reach only that place and one or two neighbours rather than carrying across the whole lake. ...
     ```
   - **Apply atomically with `HAPPENING_FIELDS` in Codex's Section 20 build** *(kept aligned with `test_venus_diviner.py::test_section_6_wording_is_in_place_verbatim` and `test_kind_is_a_required_string_before_name` until `HAPPENING_FIELDS` moves `where`)*: move the `where` bullet immediately after `kind`, change `what_begins` to `"matching the `kind` and `where` you chose first"`, give `how_it_can_be_sensed` a soft budget for distinct sensory descriptions, and update those two `test_venus_diviner.py` order assertions to check `kind` → `where` → `name`:
     ```markdown
       - `where`: choose this **second** (before naming or drafting the event)—the exact place name from the map where this happening begins or centers, built out of what physically belongs there (its materials, temperature, sounds, smells, and local processes).
     ```
     Append to `how_it_can_be_sensed` right after *"rather than carrying across the whole lake."*:
     ```markdown
     Use a few short sensory descriptions, typically 1–4 for a local happening and roughly 5–7 distinct descriptions for a wide shift. List every place the happening directly reaches. Places with equivalent vantage points can use the same brief `what` and `edge` text. Residents next door may catch only the edge through the usual neighbour roll.
     ```

2. **`prompts/block-text.toml` (`[diviner_starting_places]`) — already applied now:**
   ```toml
   [diviner_starting_places]
   # §4.12 / Section 20: optional block rendered before diviner_job when pre-Diviner dice roll
   # starting places (`rules/dice.toml` `[starting_places]`). Empty when `rolled_places` is empty.
   one = "This episode's dice rolled **{place}** as a starting place. Begin at least one of this episode's happenings there—building what starts out of what physically belongs to **{place}** (its materials, temperature, sounds, smells, and local processes), and let `how_it_can_be_sensed` reach only the places that would genuinely sense it. The episode's other happenings remain free to begin wherever the weave leads."
   many = "This episode's dice rolled these starting places: {places}. Begin one of this episode's happenings in each—building what starts out of what physically belongs to that place, and letting `how_it_can_be_sensed` reach only the places that would genuinely sense it. Any additional happenings remain free to begin wherever the weave leads."
   ```

---

### 20.2 Engineering Specification for Codex

1. **`rules/dice.toml` — add `[starting_places]`:**
   ```toml
   # ---- Starting place rolled before the Diviner writes (plan §4.12) ----
   # Rolls `count` distinct eligible places from places.toml so at least one happening begins
   # outside the Diviner's habitual spots; remaining happenings stay free for the episode weave.
   # Set count = 0 to disable (e.g. for map-only A/B replays).
   [starting_places]
   count = 1
   cooldown_episodes = 2    # skip places that centered a happening in the last N world episodes
   exclude = []             # place names never rolled as forced starting spots
   default_weight = 1

   [starting_places.weights]
   # Optional per-place weight overrides; omitted places use default_weight.
   ```

2. **`tools/venus_dice.py` — add `Dice.starting_places()`:**
   - Signature: `starting_places(self, places: list[str], *, recent_places: list[str] = (), count: int | None = None) -> list[str]`
   - Reads `starting_places.count` (unless overridden by `count`), `starting_places.default_weight`, optional `starting_places.exclude`, and optional `starting_places.weights`.
   - Returns `[]` cleanly when `count <= 0`.
   - Filters out excluded places; excludes `recent_places` when any eligible non-recent places remain (falling back to all eligible places if cooldown covers everything).
   - Picks `min(n, len(eligible))` distinct places without replacement via `self._pick("starting_place", "diviner", weights, ...)`, logging each roll with `recent_places` and `excluded` in `inputs`.

3. **`tools/venus_diviner.py` — schema ordering, `where` enum, cooldown lookup, and diagnostics:**
   - Update `HAPPENING_FIELDS`:
     ```python
     HAPPENING_FIELDS = (
         ("kind", "where", "name", "carries")
         + WOVEN
         + ("what_begins", "how_it_can_be_sensed", "what_it_leaves_open")
     )
     ```
   - In `build_schema(places)`: constrain `"where"` to `{"type": "string", "enum": places}` (new places flow through World Chronicler `world_proposals` `new_place`).
   - Add `recent_starting_places(story_dir: Path, window: int) -> list[str]` reading the last `window` world episodes' `details.divination.happenings[*].where` from `ledger.json` (same path as `_recent_happening_kinds` in `venus_context.py`).
   - Thread `rolled_places: list[str] | None = None` through `assemble_diviner_system()` and `build_messages()`.
   - Add `--seed <int>` and `--rolled-places <int>` CLI flags to `main()`, roll via `venus_dice.Dice(seed=args.seed)`, and save `rolled_places` + `dice_rolls` in `run.json` (and `dice-rolls.json` in diagnostics).
   - Extend `check()` with optional `rolled_places: list[str] = ()` recording an informational (non-failing) `checks["rolled_places"] = {"rolled": [...], "matched": [...], "missed": [...]}`.
   - Keep one resolved sensing entry per directly reached place in the saved output. Equivalent vantage points may reuse the same `what` and `edge` text. The suggested description count is guidance for prose; each directly reached place still gets its direct Catching roll.

4. **`prompts/context-map.toml` & `tools/venus_context.py` — optional `diviner_starting_places` block:**
   - Add `[blocks.diviner_starting_places]` (`kind = "generator"`, `source = "diviner_starting_places"`, `heading = "## This episode's rolled starting place"`, `visibility = ["diviner"]`, `optional = true`) and place `{ id = "diviner_starting_places" }` immediately before `{ id = "diviner_job" }` in `[contexts."diviner.system"]`.
   - Implement `_gen_diviner_starting_places(ctx)`: returns `""` when `ctx.get("rolled_places")` is empty; otherwise formats `diviner_starting_places.one` (`place=...`) or `diviner_starting_places.many` (`places=...`, joined cleanly with bold place names).

5. **`tools/venus_pilot.py` & `tools/venus_replay.py` — episode dice & 4-way A/B replay support:**
   - In `venus_pilot.py run_diviner()`: roll starting places via `Dice` using `seed_places` and `recent_starting_places()`, pass into `assemble_diviner_system()`, and log into `run.json`.
   - In `venus_replay.py divine` / `_divine_one()`:
     - Add `--worldbuilding <path>` (optional overlay copying `seed.md` and `places.toml` onto the rebuilt isolated world so saved `pilot5` days can be replayed against either a 6-place enriched fixture or the full 18-place `world/` map).
     - Add `--rolled-places <int>` (default `None` → uses `rules/dice.toml`; `0` disables for map-only A/B comparison) and `--seed <int>` for reproducible A/B rolls.
     - For each matched episode in the map and starting-place comparisons, fix the Section 19 phase and starting weather across variants. Record both values in the replay diagnostics and check that they match when `--rolled-places` or the map changes.
     - Ensure chained replays read `recent_starting_places()` from the replay's own injected divinations (`_divination_for_record` already preserves each happening's `where`).

6. **Automated tests & 18-place migration check (`machinery/tests/`):**
   - `test_venus_context.py`: live map integrity assertions (`seed.md` §5 == `places.toml` keys 1:1, 100% symmetric `neighbours`, full BFS connectivity from `The Study`, `venus_reach.validate_reaches()`, and extended Anglerfish/Jellyfish/Axolotl/Cat visibility leak checks covering all 12 new inland/forest zones, including confirming `The Grotto` is withheld from Anglerfish despite neighbouring `The Deep`).
   - `test_resident_map.py` / `tools/migrate_resident_maps.py`: verify map migration runs cleanly against the live 18-place `world/worldbuilding/characters/*.toml` string lists (`df00c36`) with valid `spatial_relationships` and zero unknown-place errors so Pilot 2's isolated world copy migrates without friction.
   - `test_venus_dice.py`: `Dice.starting_places()` (`count = 0/1/2`, cooldown exclusion, fallback when all places are on cooldown, `exclude`, `weights`, logged `Roll` entries).
   - `test_venus_diviner.py`: `kind` → `where` → `name` → `WOVEN` → `what_begins` schema order, `where` `enum: places`, `diviner_starting_places` block rendering & omission when empty, `recent_starting_places()`, and `checks["rolled_places"]`.
   - `test_venus_replay.py`: dry-run / fake-caller tests for `--worldbuilding`, `--rolled-places 0|1`, `--seed`, and chained `where` cooldowns.
   - **Acceptance checks.** A wide happening with more than seven direct vantage points can reuse a smaller set of sensory descriptions. Every directly reached place still gets a direct Catching roll, and a neighbouring place outside that footprint gets only its usual edge opportunity. Matched Diviner replay variants report the same phase and weather with starting-place dice on and off.

---

## 21. Brief 13 — Section 18–20 Wording Gaps (Handoff for Codex)

All Gemma-facing wording below is drafted by Gemini to replace the interim Part A sentences and clear every `PENDING-GEMINI` placeholder uncovered during Codex's Section 18–20 build. Checked against [docs/gemma-tuning-guide.md](gemma-tuning-guide.md); all Diviner-facing wording is verified free of `"tonight"`, and all Anglerfish deep-facing lines are verified free of topside places and imagery.

### 21.1 A1 — `append_experience` for an `emergent_traits` note (§18.1 item 4)

**File & location:** `prompts/roles/chronicler-growth-resident.md` — `developing_notes` → `append_experience` bullet (supersedes the `append_experience` bullet in §18.1 item 4).

```markdown
  - `append_experience`: `{id, experiences_append, optional related_fields, optional related_residents}` to add tonight's concrete experience to an existing active note (or a quiet note you already read in full via `search_quiet_notes`). Code keeps the note's original text and full chronological trail of experiences intact—always extend a living note rather than starting a duplicate. On an `emergent_traits` note, add tonight's episode **only** when {name} again showed that acquired shift—something concrete in what they chose, paused for, lingered over, or did differently beyond their starting temperament. A familiar species reflex may appear in the same scene as context (record the shift in choice or response as the evidence), but if only the built-in reflex recurred, leave the note untouched and park the reflex in `set_aside` under `familiar_seed_reflex`.
```

---

### 21.2 A2 — Sensory-description budget in the Diviner's `how_it_can_be_sensed` (§20.1)

**File & location:** `prompts/roles/diviner-job.md` — `how_it_can_be_sensed` bullet, appended immediately after *"…rather than carrying across the whole lake."* (supersedes the appended sentence in §20.1 item 1).

```markdown
List every place the happening directly reaches in `from`, but keep the sensory writing compact: use roughly 1–4 distinct sensory descriptions for a local or sheltered happening, and about 5–7 distinct descriptions even for a wide lake or sky shift, reusing the same concise `what` and `edge` wording across places that share an equivalent vantage (residents in neighbouring places outside its direct reach still roll to catch at most the `edge` through the map's neighbour links).
```

---

### 21.3 B1 — Verify rounds: leave `set_aside` empty unless something is new (§18.5 item 4)

**File & label key:** `prompts/block-text.toml` — `[world_passes]` `verify_set_aside_hint` (one shared label appended by code inside ` ({set_aside_hint})` to both `RESIDENT_VERIFY_INSTRUCTION` in `tools/venus_chronicler_drafts.py` and `_VERIFY` in `tools/venus_world_passes.py`; outer parentheses omitted here because code supplies them).

```toml
[world_passes]
verify_set_aside_hint = "Leave `set_aside` empty (`[]`) during this check unless you are setting aside a genuinely new item—items you already set aside earlier are already recorded, so do not repeat or reword them."
```

---

### 21.4 B2 — Reconciling `attach_experience` with "revise rather than duplicate" & code fading (§18.5, §18.6)

1. **File & location:** `prompts/roles/chronicler-record-world.md` — replace line 19 (`**Revise rather than duplicate.**`) so it aligns directly with lines 23–27 (`attach_experience` / `revise` / `fade` / code-managed fading of unseen phenomena):

   ```markdown
   - **Update or refresh rather than duplicate.** Never `append` a second entry for a phenomenon, trace, or thread already in the numbered list: use `world_entries.attach_experience` on that number when this episode showed it continuing in the same state, or `world_entries.revise` when its state genuinely shifted. Use `world_entries.fade` only when this episode explicitly showed an entry ending, mending, or going silent—if an entry simply did not appear this episode, leave it untouched (never fade or contradict it just for going unmentioned; code keeps lasting changes intact and fades unseen phenomena naturally on its own).
   ```

2. **File & label key:** `prompts/block-text.toml` — `[world_passes]` `near_duplicate_append` (same placeholders `{new}`, `{close}`; supersedes §18.5):

   ```toml
   [world_passes]
   near_duplicate_append = "Your proposed append ({new}) is very close to an existing active entry ({close}). Do not append a duplicate: if this episode showed that same entry continuing unchanged, use `attach_experience` on its number; if its state genuinely shifted, use `revise` on its number. Keep a separate append only if it is genuinely a different condition or trace—and if so, include `differs_from` naming that entry's number and one brief physical distinction."
   ```

---

### 21.5 B3 — Earlier wording shown beside a revised entry (§18.2, §18.6 evidence budget)

**File & label key:** `prompts/block-text.toml` — `[world_passes]` `revision_highlight` (one shared label reused for World Pass 1 entries and Resident Growth sheet lines/notes; placeholders `{episode}` and `{text}`). Keeping the highlight gives a later Chronicler visibility into how a line shifted so it can tell whether a new night returned to the earlier state, complicated the change, or confirmed the revision. *(Optional fallback key `revision_highlight_no_episode` included in case a legacy history item has no replacement episode recorded.)*

```toml
[world_passes]
revision_highlight = "Earlier wording (revised in {episode}): {text}"
revision_highlight_no_episode = "Earlier wording (before revision): {text}"
```

---

### 21.6 B4 — `answers` across the lake–Deep route (§19.1)

**File & label key:** `prompts/block-text.toml` — `[narrator_resolve]` `turn_effect_answers` (same placeholders `{added_place}`, `{places}`; supersedes §19.1 item 1 so one label covers every non-local lake–Deep crossing—whether Deep-rooted reaching out to the lake/shore, or lake-carried reaching into `The Deep` or `The Grotto`—while `turn_effect_answers_local` remains unchanged for local echoes).

```toml
[narrator_resolve]
turn_effect_answers = "Answers across the water between the lake and The Deep, now also sensed at {added_place} alongside {places} (write sensing for all of them)."
```

---

### 21.7 B5 — Effect lines that must list every required place (§19.1)

**File & label keys:** `prompts/block-text.toml` — `[narrator_resolve]` `turn_effect_reveals` (`{origin}`, `{places}`) and `turn_effect_offers_itself` (`{target_place}`, `{places}`), superseding §19.1 item 1 so both name the complete `{places}` set that code requires `narrator.resolve` to cover.

```toml
[narrator_resolve]
turn_effect_reveals = "Opens clearly with full sensing at its origin ({origin}), offering one concrete new sensory detail without explaining its meaning; write sensing for {places}."
turn_effect_offers_itself = "Settles close and tangible at {target_place}, within easy reach to inspect, nudge, carry, or keep; write sensing for {places}."
```

---

### 21.8 B6 — Time of day and Venus labels for residents of the deep (§19.2)

- **Anglerfish (deep-only):** Give the Anglerfish six deep-facing phase lines (`phase_deep_*` in `[episode_sky]`, formatted into `[episode_sky] resident_phase`) grounded strictly in refracted light through the shimmering ceiling far above—never naming topside places, woods, house, shore, or horizon.
- **Deep morning-star Venus label:** Yes—add `[evening] venus_deep_morning` (and pair it with a tightened `venus_deep` and ceiling-grounded `venus_deep_absent`) so the Anglerfish, as the primary deep participant in the Sky ↔ Deep conversation, distinguishes setting evening-star light from rising morning-star light symmetrically with topside residents.
- **Jellyfish:** Confirmed unchanged—the Jellyfish floats at `The Water's Surface` under the open sky and keeps the topside sky and Venus labels.

**File & label keys:** `prompts/block-text.toml` — `[episode_sky]` additions and `[evening]` deep-label updates:

```toml
[episode_sky]
# Deep-facing phase descriptions for the Anglerfish (no topside places, woods, house, shore, or horizon).
phase_deep_sunset = "Sunset — fading twilight colour breaks dimly across the shimmering ceiling far above; Venus's light refracts down bright and steady as the evening star."
phase_deep_dusk = "Dusk — the shimmering ceiling above cools toward dark, leaving Venus's evening-star light clear and distinct where it enters the water."
phase_deep_late_evening = "Late evening — the ceiling above lies nearly black, and Venus's evening-star refraction slants low and sinking through the upper water."
phase_deep_deep_night = "Deep night — complete darkness settles across the water; Venus has gone from the ceiling above, leaving only faint, scattered starlight breaking down through the dark."
phase_deep_predawn = "Predawn — the stillest dark of the water shifts as Venus returns low beyond the shimmering ceiling, sending its first rising morning-star thread downward."
phase_deep_dawn = "Dawn — a pale, diffuse wash gathers across the shimmering ceiling far above, and Venus's morning-star refraction begins to pale into the brightening water."

[evening]
venus_deep = "**Starlight refracting down through the shimmering ceiling above (Venus, the evening star):** {venus_message}"
venus_deep_morning = "**Starlight refracting down through the shimmering ceiling above (Venus, the morning star):** {venus_message}"
venus_deep_absent = "**The shimmering ceiling above:** Venus is gone from the ceiling above right now; only faint, scattered starlight filters down through the dark water."
```

---

### 21.9 Part C — Confirmation of code-handled items

All Part C items in Brief 13 look solid—no objections:
- Reusing §18.5's sentence verbatim for `passing_revise` and §18.1's wording for mixing `emergent_traits` and `world_hunch` on one note.
- Reusing the existing `revise` / `fade` / `remove` code validation messages for `attach_experience` (`attach_bad_index`, `attach_collision`, empty/invalid experience, unauthorized episode ID).
- Token-only structural prompt updates (`attach_experience` in operation lists, `"ways_attach_experience":[]` in `chronicler-growth-resident.md`'s relationship example).
- Silent skip of empty unmet-resident `relationship_updates`, schema-enforced `venus_message` nullability by phase, re-rolling turns with no qualifying neighbour, and capping rolled starting places at the Diviner's six happenings.

---

## 22. Surgical `s18-world` Fixes — Narrow World Presence Check (G5 Option B) & Real-Question Mysteries (Handoff for Codex)

Grounded in `private/reviews/s18-world.md` (Episodes 1–5). `s18-resident` (Ep 1–2 checked) validated resident `world_hunch`, `attach_experience`, pronouns, and `familiar_seed_reflex` cleanly—**keep Resident Growth untouched**. On the World Chronicler side, two regressions broke G6 code fading and mystery form:
1. Unconstrained `world_entries.attach_experience` inside Pass 1 refreshed absent phenomena and even renewed ended ones (*"fell silent"*, *"subsided"*), dropping code fades to `0` across all 5 episodes and splitting shifted phenomena into `attach` + duplicate `append`.
2. Replacing *"single open question"* with *"single open curiosity"* in Pass 2 caused all four final `open_mysteries` to regress into declarative board recaps with zero question marks.

All Gemma-facing wording below is drafted by Gemini for Codex to slot in verbatim. Checked against [docs/gemma-tuning-guide.md](gemma-tuning-guide.md) (notably placing `tonight_evidence` **before** `outcome` in the presence-check schema so Gemma checks evidence before committing to a status).

---

### 22.1 G5 Option B — Separate Narrow World Presence Check (`chronicler.presence.world`)

**Code requirements for Codex:**
1. **When it runs (`tools/venus_world_passes.py`):** Runs right before World Pass 1 (`chronicler.record.world`) **only when at least one active `phenomenon` (`kind == "phenomenon"`) exists in `world_entries`**. Skipped automatically on Episode 1 or whenever zero active phenomena exist. Saves `chronicler-presence-world-{input,reply,schema}.json` (or `.txt`/`.json` matching existing world pass files) beside the Pass 1 files and logs outcomes into `chronicler-record-world-entry-checks.json` (preserving the existing diagnostics path).
2. **Strict input isolation (critical!):** Pass **only**:
   - The numbered active `phenomenon` entries (using their **exact 1-based numbers from Pass 1's active `world_entries` list** so numbers never drift between the presence check and Pass 1), and
   - **Strictly tonight's concrete outward events**: played rounds (outward actions, outward exchanges, visible room events, round happening turns), recorded closing turns for unattended happenings, and tonight's **new happenings' `what_begins`** (with `where`).
   - **Withhold completely** from this call: `episode_weave`, `sky_and_weather`, `venus_message`, `woven_into_*`, `what_it_leaves_open`, and **all** prior-episode recaps/digests.
3. **Schema (`evidence` BEFORE `outcome`, per `gemma-tuning-guide.md`):**
   ```json
   {
     "type": "object",
     "properties": {
       "checks": {
         "type": "array",
         "items": {
           "type": "object",
           "properties": {
             "index": { "type": "integer" },
             "tonight_evidence": { "type": ["string", "null"] },
             "outcome": {
               "type": "string",
               "enum": ["not_present", "explicitly_ended", "continued_same", "shifted"]
             }
           },
           "required": ["index", "tonight_evidence", "outcome"],
           "additionalProperties": false
         }
       }
     },
     "required": ["checks"],
     "additionalProperties": false
   }
   ```
   - Validation (1 retry on error, fail-soft if retry still fails—log a contained warning and treat unchecked entries as `not_present` rather than holding the episode):
     - Every active `phenomenon` 1-based index appears exactly once (no missing, duplicate, or out-of-range indexes).
     - `outcome == "not_present"` requires `tonight_evidence is None` (or empty string normalized to `None`).
     - `outcome in {"explicitly_ended", "continued_same", "shifted"}` requires a non-empty string `tonight_evidence`.
4. **How code applies presence-check outcomes before Pass 1 runs:**
   - `not_present` -> leave the entry untouched (its unseen-night counter advances and G6 `apply_code_fades` retires it naturally once unseen nights reach the span).
   - `explicitly_ended` -> **code fades the entry immediately** (attaching `{"episode_id": current_ep, "experience": tonight_evidence}`), and includes it in Pass 2's `### World entries faded this episode (read-only)` handoff. Do **not** include already-faded entries in Pass 1's active list—or keep Pass 1's original numbering intact and note `(faded tonight by presence check)` if simpler; whichever keeps 1-based numbering unambiguous! *(Recommended: apply `continued_same` and `explicitly_ended` **after** Pass 1 confirms using the same original 1-based indexes, while showing Pass 1 read-only cues for `shifted` and `explicitly_ended`—that way Pass 1's 1-based active list never shifts mid-episode and Pass 1 cannot accidentally re-revise an `explicitly_ended` entry.)*
   - `continued_same` -> **code attaches `{"episode_id": current_ep, "experience": tonight_evidence}`** to that entry (resetting its unseen-nights counter without touching its `text` or `where`).
   - `shifted` -> **pass into Pass 1** under `[world_passes]` `presence_shifted_heading` / `presence_shifted_intro` listing the entry number and `tonight_evidence`, directing Pass 1 to update that entry via `world_entries.revise` rather than appending a duplicate. (If Pass 1 fails to revise a `shifted` entry, still attach `tonight_evidence` as a fallback so the episode is recorded, and log it.)
5. **Simplify World Pass 1 (`tools/venus_world_passes.py`, `tools/venus_world_entries.py`):**
   - **Remove `world_entries.attach_experience` from World Pass 1** (`record_schema` returns to `append`, `revise`, `fade`; Resident Growth keeps its `attach_experience` unchanged).
   - Keep `set_aside` first at the top level and `gone_in` first inside `world_entries.append` / `world_entries.revise`.

**Verbatim Gemma-facing text:**

1. **New prompt file `prompts/roles/chronicler-presence-world.md`:**
   ```markdown
   You are checking whether active lakeside phenomena from earlier nights actually appeared in **tonight's outward events**.

   You see only the numbered active phenomena and tonight's concrete outward record (played rounds, outward exchanges, visible room events, recorded unattended turns, and new happenings' openings). You do **not** invent new entries or edit wording.

   For each numbered active phenomenon below, decide strictly from tonight's concrete outward events above—never from vague resemblance, shared location alone, or assumption:
   1. First write **`tonight_evidence`**: one brief **past-tense** sentence naming the concrete round, outward exchange, room event, or new happening above that directly showed this phenomenon tonight—or **`null`** if tonight's events did not directly show it.
   2. Then choose **`outcome`**:
      - **`not_present`**: tonight's concrete events did not directly show this phenomenon (`tonight_evidence` must be `null`). When in doubt, choose `not_present`—leaving a phenomenon unconfirmed is normal and lets quiet nights clear naturally.
      - **`explicitly_ended`**: tonight's events directly showed this phenomenon stopping, clearing, falling silent, or vanishing (`tonight_evidence` states how it ended). Never mark a phenomenon that stopped or fell silent as `continued_same`.
      - **`continued_same`**: tonight's events directly showed this same phenomenon still active in essentially the same state (`tonight_evidence` states how it appeared).
      - **`shifted`**: tonight's events directly showed this same phenomenon changing into a clearly new state, motion, or form (`tonight_evidence` states what shifted).

   Fictional illustration of shape (never copy numbers or details):
   ```json
   {"checks":[{"index":1,"tonight_evidence":null,"outcome":"not_present"},{"index":2,"tonight_evidence":"The low ringing beneath the dock planks fell completely silent during Round 2.","outcome":"explicitly_ended"},{"index":3,"tonight_evidence":"The pale sheen on the boathouse glass narrowed into thin, drifting streaks in Round 1.","outcome":"shifted"}]}
   ```

   Write in English. Return only valid JSON matching the schema.
   ```

2. **`prompts/block-text.toml` (`[world_passes]` additions & updated `near_duplicate_append`):**
   ```toml
   presence_request = "Check each numbered active phenomenon against tonight's outward events for Episode {episode} and return JSON."
   presence_entries_heading = "## Active phenomena to check (1-based numbers)"
   presence_shifted_heading = "### Phenomena that shifted tonight (update with `world_entries.revise`)"
   presence_shifted_intro = "The presence check found these active entries shifted into a new state tonight—use `world_entries.revise` on their number instead of appending a duplicate:"
   presence_ended_heading = "### Phenomena already marked ended tonight (read-only)"
   presence_ended_intro = "The presence check already retired these entries because tonight's events showed them ending—do not revise or re-append them:"
   near_duplicate_append = "Your proposed append ({new}) is very close to an existing active entry ({close}). Do not append a duplicate: if this episode shifted that same entry into a new state, use `revise` on its number (continuing unchanged phenomena are already refreshed by the presence check). Keep a separate append only if it is genuinely a different condition or trace—and if so, include `differs_from` naming that entry's number and one brief physical distinction."
   ```

3. **`prompts/roles/chronicler-record-world.md` — update Pass 1 rules to match presence check + `void` clarification:**
   - Replace `**Update or refresh rather than duplicate.**` (line 19):
     ```markdown
     - **Revise shifted entries rather than duplicating them.** Active phenomena continuing unchanged are refreshed automatically by the presence check, and unseen phenomena fade naturally in code—never `append` a duplicate entry for a phenomenon or thread already in the numbered list. Whenever tonight shifted an existing entry into a new state (including any listed under `### Phenomena that shifted tonight`), use `world_entries.revise` on that number so the entry reflects the newest state. Use `world_entries.fade` when tonight explicitly showed an entry ending, mending, or closing—never fade an entry merely because it went unmentioned.
     ```
   - Replace the `Check existing numbered entries` bullet (lines 23–27) with a compact 3-line version:
     ```markdown
     - **How existing entries are tended:** Unchanged phenomena are already checked before your pass, and unseen phenomena fade on their own. Focus on: (1) revising any existing entry whose state genuinely shifted tonight (especially any listed under `### Phenomena that shifted tonight`), (2) fading any lasting change that was mended, moved, or closed tonight, and (3) appending only genuinely new conditions or lasting changes that did not already belong in `set_aside`. Never put the same event into both `set_aside` and `world_entries.append`.
     ```
   - Update Output rules line 30 (drop `attach_experience`):
     ```markdown
     The JSON schema is enforced automatically. Return `set_aside`, `world_entries` (`append`, `revise`, `fade`), `lookup_episodes`, and `withdraw_staged_changes`. Code keeps untouched numbered entries automatically—never retype unchanged items, and always use **originally supplied 1-based list numbers**.
     ```
   - Add one brief clarification inside the `until_changed` bullet (line 36):
     ```markdown
     Light, sheen, glow, hovering sparks, a patch of shadow or lightless void on water, or a passing trail resting on glass, water, or silt is never `until_changed` (if a settled object also glows briefly, record only the physical object as `until_changed`, and track any lingering glow separately as `a_few_nights`).
     ```
   - Remove the `world_entries.attach_experience` bullet and update the fictional example JSON (dropping `"attach_experience": [...]`):
     ```json
     {"set_aside":[{"bucket":"passing_moment","note":"A faint silver sheen pooled across the dock planks for a few breaths after the rain cleared."}],"world_entries":{"append":[{"gone_in":"until_changed","text":"A hairline crack split the leeward glass of the porch lantern, letting a thin pale sliver fall across damp boards.","where":[{"type":"place","id":"The Porch"}],"experiences":[{"episode_id":"episode-002","experience":"The lantern pane cracked in a sharp gust while no resident was outside."}]}],"revise":[],"fade":[]},"lookup_episodes":[],"withdraw_staged_changes":[]}
     ```

---

### 22.2 Eliciting Real Unanswered Questions in World Pass 2 `open_mysteries`

Per [docs/gemma-tuning-guide.md](gemma-tuning-guide.md) (*"Structure and mechanics beat prose rules"*), telling Gemma to format a field with `?` invites mechanical compliance (slapping `?` onto a board summary or purpose-question). Instead, **elicit genuine questions structurally** through the schema key itself (`"question"` instead of `"text"`), an example that models real wondering, and prompt framing aimed at what stays *unanswered* rather than what happened.

**Code requirements for Codex:**
- In `tools/venus_world_passes.py` (`growth_schema`): use **`"question"`** (instead of `"text"`) as the property name on `open_mysteries.append` and `open_mysteries.revise` (mapping `item["question"]` straight into the existing `text` field in `ledger.json` so ledger format and `world.md` rendering stay unchanged, while the constrained JSON token `{"question": "` naturally elicits a real question from Gemma).
- Keep a lightweight safety check in `validate_world_growth_reply`: if `item["question"].strip()` does not end with `"?"`, return a retry error using `[world_passes] mystery_needs_question` (`{text}`) that prompts Gemma to either ask what actually remains unknown or drop the entry if it is only a trace already held in `world_entries`.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[world_passes]`):**
   ```toml
   mystery_needs_question = "This reads like a summary of what happened ({text}) rather than something left unanswered. If something here truly remains unexplained, ask what is still unknown as a direct question; if it is simply a trace already held in `world_entries`, drop it instead."
   ```

2. **`prompts/roles/chronicler-growth-world.md` — replace `open_mysteries` bullet (line 22) and update the first JSON example (line 46) to use `"question"` and model genuine wondering:**
   - `open_mysteries` bullet:
     ```markdown
     - **`open_mysteries`** (`append`, `revise`, `fade`): What remains genuinely unexplained after tonight—a lingering wonder sitting in the gap between two threads, an odd silence, or a recurring crossing rather than a shadow of `world_entries`. In `question`, ask directly (in present tense) what a witness of the lake and woods is still left wondering—never summarize what happened, never force a pair of competing explanations to pick between, and **never assume an unseen plan, purpose, or deliberate construction** behind an oddity (let the lake, shore, and sky simply happen and answer one another). If nothing genuinely remains unexplained, leave `open_mysteries` empty. When an episode deepens or shifts an existing numbered mystery, use `revise` on that number rather than appending a near-duplicate. Use `fade` (`{"index": 2, "experiences": [...]}`) instead of `revise` whenever a mystery has spent itself—especially when the phenomenon vanished, was superseded, or its underlying `world_entry` appears under `### World entries faded this episode`.
     ```
   - Update first JSON example (line 46) to use `"question"` and model a real open question:
     ```json
     {"set_aside":[{"bucket":"resident_behavior","note":"The Cat and Inkblob curled together beside the warm monitor before drifting off."}],"open_mysteries":{"append":[{"question":"What draws the pale light to pulse beneath the dock planks only after the lantern above has dimmed?","experiences":[{"episode_id":"episode-002","experience":"The lantern dimmed over empty planks before a slow glow rose under the boards."}]}],"revise":[],"fade":[]},"world_developing_notes":{"start":[],"append_experience":[{"id":"<supplied-note-id>","experiences_append":[{"episode_id":"episode-002","experience":"Wet reeds bent shoreward at dusk even while the air stayed flat and still."}]}],"promote":[],"set_status":[]},"emerging_themes":{"append":[],"revise":[]},"deep_signal_update":{"active_signal_for_diviner":null,"pending_reply_for_away_anglerfish":null},"world_proposals":[],"lookup_episodes":[],"withdraw_staged_changes":[]}
     ```

---

## 23. Targeted `s18-resident` & `s20` Diviner Fixes (Handoff for Codex)

Grounded in close reading of `private/replays/s18-resident` (Episodes 1–3, all 6 residents), `private/replays/s20-m1-base6-r0` (chained Ep 1 + unchained `stage6ep1`), and `private/replays/s20-m4-map18-r0` (Ep 1). All Gemma-facing wording below is drafted by Gemini in the lakeside world's register for Codex to slot in verbatim. *(All Diviner-facing strings verified free of `"tonight"`.)*

---

### 23.1 Diviner & Narrator sensing: code-driven shared reach expansion + omitting unsensed places

**Why:** On `s20-m1-base6-r0/unchained/stage6ep1`, Gemma listed all 6 places for every happening, filling unsensed places with `"what": "nothing is perceptible..."` and the literal string `"edge": "null"`. On the 18-place map, listing every place open to the sky, lake, woodland breeze, or creek by hand wastes tokens in both the Diviner and `narrator.resolve`, risks inconsistent coverage across the 18 places, and invites placeholder `"null"` rows. Meanwhile, `world/worldbuilding/places.toml` now defines five physical `[_reaches]`—`sky`, `lake_surface`, `deep_water`, `woodland_air`, and `freshwater`—with exact per-place `quality` tags (`direct`, `through_window`, `in_gaps`, `distant`, `looking_down`, `from_below`, `refracted`) and empty `reaches = []` for enclosed refuges (`The Toolshed`, `The Root Hollow`).

**Division of labor:**
- **LLM decides:** whether a happening is **local** (naming only the 1–4 concrete places it reaches) or **carried along a shared medium** (naming `"sky"`, `"lake_surface"`, `"deep_water"`, `"woodland_air"`, or `"freshwater"`, plus optional 1–2 explicit place overrides where one spot catches it in a distinct way, such as through the Study telescope or down in The Deep).
- **Code handles:** (1) fanning out any shared reach in `places.toml` `[_reaches]` across every matching place via one shared helper (`venus_reach.expand_sensing`), applying light vantage framing by reach quality, keeping `reaches = []` places automatically sheltered, and protecting `The Deep` (`refracted` / `from_below`) with **edge-only** delivery so topside scenery never leaks to the Anglerfish; (2) keeping faint neighbour-edge catches automatic via `places.toml` neighbours (which also lets `The Toolshed` and `The Root Hollow` catch muffled edges from adjacent woods/yard); (3) stripping any accidental placeholder rows (`"nothing is perceptible"` / `"edge": "null"`).

**Code requirements for Codex (`tools/venus_reach.py`, `tools/venus_diviner.py`, `tools/venus_narrator.py`, `tools/venus_context.py`, `tools/venus_chronicler.py`, `tools/venus_continuity_checks.py`):**
1. **Shared reach expansion (`tools/venus_reach.py`):**
   - Add `expand_sensing(entries: list[dict], places: dict, *, vantage: dict[str, str] | None = None) -> list[dict]` returning concrete per-place `{"from": place, "what": ..., "edge": ...}` dicts (one per reached place):
     - Separate `entries` into reach entries (`from` in `places["_reaches"]`) and explicit place entries (`from` in concrete places).
     - Expand each reach entry across every place declaring that reach `id` in `places.toml`:
       - `quality == "direct"`: keep `what` and `edge` as written.
       - `quality in {"through_window", "in_gaps", "distant", "looking_down"}`: frame `what` using `[reach_vantage]` template (`vantage[quality].format(what=what)`), keeping `edge` as written.
       - `quality in {"refracted", "from_below"}` (topside `sky` or `lake_surface` entering `The Deep`): deliver **edge-only** (`what = vantage[quality].format(edge=edge)` and `edge = edge`) unless an explicit `"from": "The Deep"` entry overrides it—guaranteeing topside air/cloud/land imagery never leaks into deep-only play.
     - **Precedence:** if multiple reach entries cover the same place, prefer `direct` over non-direct (then later entry); **any explicit place entry (`"from": "The Study"`, `"from": "The Deep"`, etc.) always overrides reach expansion for that place.**
2. **Allow reach IDs in Diviner & Narrator schemas (keep saved `divination.json` / `sensed_by_place` compact):**
   - In `tools/venus_diviner.py` (`build_schema`): widen `how_it_can_be_sensed[].from` enum to `[*places, *reaches]` (where `reaches = list(places_data["_reaches"])` — dynamically reading `places.toml`, currently `["sky", "lake_surface", "deep_water", "woodland_air", "freshwater"]`). Keep `where` strictly concrete `places` (a happening still begins at a concrete place or water zone).
   - In `tools/venus_diviner.py` (`resolve_sensing` + `checks`):
     - Strip placeholder/unsensed rows where `edge` (trimmed, case-insensitive) is empty or in `{"null", "none", "n/a", "nothing", "-"}` **or** `what` (trimmed, case-insensitive) is empty/`"null"`/`"none"` or explicitly reports absence (`"nothing is perceptible"`, `"nothing can be sensed"`, `"nothing reaches"`, `"not perceptible"`, `"cannot be sensed"`, `"imperceptible"`). Log stripped rows in `checks["stripped_unsensed_places"]` (only flag a problem if stripping leaves a happening with `how_it_can_be_sensed == []`, which `sensed_from_nowhere` catches).
     - Keep compact reach entries intact inside `divination.json` (and log `checks["expanded_reaches"]` showing which places each reach expanded to) so `narrator.resolve` stays compact too.
   - In `tools/venus_narrator.py`:
     - Widen `sensed_by_place[].from` enum to `[*places, *reaches]`.
     - Use `venus_reach.expand_sensing(h["how_it_can_be_sensed"], places, vantage=...)` in Catching (`_sensed_places`), `_answer_destinations`, and resident/context checks (and anywhere else that checks which concrete places a happening reaches: `venus_context.py` deep-only Anglerfish check and happening reach lists, `venus_chronicler.py`, `venus_continuity_checks.py`, `venus_night.py`).
     - In turn-effect calculation & `enforce_turn_effects`:
       - Turns that keep the current footprint (`hides`, `deepens`, `reveals`, `fades`, `misleads`, `warms`, `plays along`, `becomes ordinary`, `gets in the way`, `lingers into the next night`) keep the happening's existing compact `from` keys (so a `"sky"` or `"woodland_air"` happening stays 1 entry to update, not 10–15).
       - Turns that add a place (`echoes`, `is shared`, `turns toward whoever approached`, `answers`) keep existing `from` keys and pick a destination concrete place **not already covered by `expand_sensing`** (re-rolling if none qualifies, per §19).
       - `shifts` replaces with 1 concrete neighbouring place; `offers itself` centers at the engaged concrete place.
       - Preserve backwards compatibility with all existing saved episodes whose `how_it_can_be_sensed` / `sensed_by_place` contain only concrete place names.
3. **Render the shared reaches in the Diviner's map block (`tools/venus_context.py`):** Include `[places_reach] reaches_intro` and one `[places_reach] reach` line per entry in `places.toml` `[_reaches]` right above the place list so Gemma sees every shared reach ID (`sky`, `lake_surface`, `deep_water`, `woodland_air`, `freshwater`) alongside the places.
4. **Unit tests:**
   - `expand_sensing`: expands `sky`, `woodland_air`, and `freshwater` to their exact matching places (keeping `The Toolshed` and `The Root Hollow` insulated, and keeping `The Deep` / `The Water's Surface` out of `woodland_air` and `freshwater`), applies `[reach_vantage]` framing for `through_window`/`in_gaps`/`distant`/`looking_down`, enforces edge-only on `refracted`/`from_below` (`The Deep`), and lets explicit place entries override reach expansion.
   - Placeholder stripping: `"nothing is perceptible"` + `"edge": "null"` rows are stripped and logged while valid rows remain; an all-placeholder happening trips `sensed_from_nowhere`.
   - `narrator.resolve` turn effects with a `"sky"` or `"woodland_air"` happening: `hides`/`deepens` keep compact reach keys, `echoes` picks an uncovered concrete place, and Catching delivers the expanded sensing to open places while insulating `The Toolshed` / `The Root Hollow`.

**Verbatim Gemma-facing text (all Diviner-facing strings verified free of `"tonight"`):**

1. **`prompts/block-text.toml` (`[places_reach]` additions & new `[reach_vantage]` table):**
   ```toml
   [places_reach]
   # The diviner's map of what each place is open to (from the world's places.toml).
   intro = "Use this map when deciding which places or shared reaches a happening touches:"
   reaches_intro = "Shared reaches (use these in `how_it_can_be_sensed` for happenings carried across open sky, water, or woodland air—code extends them automatically to every open place, leaving sheltered spots insulated):"
   reach = "- **`{id}`** — {description}"
   place = "- **{place}** — Open to: {open_to}. Neighbours: {neighbours}."

   [reach_vantage]
   # Natural vantage cues code places on non-direct reach expansions (venus_reach.expand_sensing).
   through_window = "Through the glass: {what}"
   in_gaps = "Through gaps in the canopy: {what}"
   distant = "Carrying from farther off: {what}"
   looking_down = "Down through the dark water: {what}"
   from_below = "Felt from the water's surface far above: {edge}"
   refracted = "Refracted down through the water from above: {edge}"
   ```

2. **`prompts/roles/diviner-job.md` — replace `how_it_can_be_sensed` bullet (line 53):**
   ```markdown
     - `how_it_can_be_sensed`: where this happening actually reaches, guided by what each place is open to.
       - For a **local or sheltered happening** (inside The Study, The Toolshed, The Grotto, The Overgrown Glasshouse, The Root Hollow, or a single woodland or shoreline nook), name **only** the 1–4 concrete places it directly reaches—simply leave out every place it does not reach (never list a place just to say nothing is perceptible there, and never write `"null"` as an `edge`; code handles faint neighbour-edge catches outside its direct reach automatically).
       - For a **wide happening carried across open sky, water, or woodland air**, use the matching shared reach name in `from`—**`sky`**, **`lake_surface`**, **`deep_water`**, **`woodland_air`**, or **`freshwater`**—and let code extend it across every place open to that medium while keeping sheltered spots insulated. Add a separate concrete place entry alongside a reach only when one specific spot catches it in a distinct way (such as through the Study telescope, against the dock pilings, or down in The Deep).
       - For each entry, write `what` (what meets someone paying attention there, in sight, sound, touch, smell, or taste) and `edge` (a pure, ambiguous sensory fragment through one sense—plain sensation like `"a rhythmic tapping, like rain"`, never meta-phrasing like `"might be mistaken for rain"`). Describe what reaches the place or reach, not who is there: residents choose where they go in this episode, and each is told only what reaches them.
   ```

3. **`prompts/roles/narrator-resolve.md` — update `sensed_by_place` bullet (line 34):**
   ```markdown
     - `sensed_by_place`: array of `{ "from": place_or_reach, "what": full_text, "edge": edge_text }` covering the exact places or shared reaches (`sky`, `lake_surface`, `deep_water`, `woodland_air`, `freshwater`) listed in that happening's rolled turn effect above. Code extends shared reaches across open places, enforces which places a happening reaches, whether `fades` ends it, and whether `hides` restricts it to `edge`-only—your job is to write fresh, concrete sensory text (`what` and `edge`) matching how the rolled turn reshaped it (whether eerie, warm, playful, ordinary, stubborn, or inviting).
   ```

---

### 23.2 Resident `world_knowledge`: protect starting home facts from `attach_experience` (structural + prompt)

**Why:** Across `s18-resident` Ep 1–3, `world_knowledge.attach_experience` fired 16 times—every single time attaching new episode happenings (or paraphrases of the baseline itself) onto starting seed lines (`#1` housemates, `#2` potted seedling, `#3` Venus/deep glow), because those were the only numbered lines in `world_knowledge`. Also, Inkblob Ep 3 attached a contradicting beat onto a comforting Cat `way` where `revise` belonged.

**Code requirements for Codex (`tools/venus_growth_contract.py`, `prompts/block-text.toml`):**
1. **Identify untouched baseline starting-home lines:** On `world.knowledge`, any line whose `sheet_line_evidence(history, "world_knowledge", lines)` entry is empty (no prior `append`, `promote`, or `revise` record in `growth_history`) is an untouched starting home fact from the character's seed sheet. *(If a starting home fact is ever genuinely `revise`d—e.g. the potted seedling buds or moves—it gains a `revise` history record and behaves as a living line from then on.)*
2. **Mark baseline lines read-only for attachment in Growth input (`sheet_with_evidence`):** Render untouched baseline `world.knowledge` entries with the concise `[chronicler] baseline_home_fact_label` cue (e.g., `{"text": line, "note": baseline_home_fact_label}` or matching the existing Growth-only view shape) while preserving unbroken 1-based numbering so `revise` still works if home itself genuinely changes.
3. **Reject `world_knowledge.attach_experience` on untouched baseline lines (`validate_growth_reply`):** When `world_knowledge.attach_experience` targets an index whose `world.knowledge` line is an untouched starting home fact, return a retry error using `[chronicler] attach_baseline_home_fact` (`{index}`, `{text}`, `{name}`). Keep `revise` allowed (and keep existing seedling-removal protection intact).
4. Add unit tests confirming: (a) `world_knowledge.attach_experience` on an untouched seed line is rejected with the retry message; (b) `world_knowledge.revise` on a seed line still succeeds; (c) `world_knowledge.attach_experience` on an episode-acquired (`append`/`promote`/`revise`) line succeeds.

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[chronicler]`):**
   ```toml
   baseline_home_fact_label = "starting home fact — leave untouched unless this part of home itself changed"
   attach_baseline_home_fact = "Line {index} ({text}) is a steady starting fact of {name}'s home, not an impression picked up on a night, so it does not need tonight's moments pinned to it. Drop this `attach_experience`: if tonight stirred a fresh wondering about the lake, house, or sky, start a `world_hunch` note in `developing_notes`; if it was a passing moment, park it in `set_aside` (`passing_one_off`)."
   ```

2. **`prompts/roles/chronicler-growth-resident.md` — replace `Check each existing sheet line against tonight` (lines 19–22):**
   ```markdown
   - **Tend existing lived lines before adding new ones:** Scan the numbered lines already in `world_knowledge`, `emergent_traits`, and relationship `ways`—skipping steady starting facts of home (marked as starting home facts, such as who you live beside, the potted seedling, or the star and lake glow) unless that part of home itself genuinely changed:
     - If tonight echoed an earlier lived belief, habit, or way of meeting without changing its shape, use `attach_experience` (or `ways_attach_experience`) on its 1-based number to add tonight's concrete beat—no need to retype the line with `revise`.
     - If tonight went differently, tangled, or unsettled an earlier impression, stance, or way of meeting—even a warm bond turning prickly for a night—use `revise` (or `ways_revise`) to show how it shifted, rather than `attach_experience`. Use `remove` (`ways_remove`) only when {name} has plainly outgrown or disproved a lived line (never remove starting facts of home).
     - If tonight did not really touch a line, leave it quietly as it is.
   ```

3. **`prompts/roles/chronicler-growth-resident.md` — replace `world_knowledge` bullet (line 30):**
   ```markdown
   - **`world_knowledge`** (`append`, `attach_experience`, `revise`, `remove`): What {name} has come to believe, suppose, or take away about how this world works—written in {name}'s voice in **second person (`you`/`your`, never `I`/`me`/`my`; refer to other residents as `they`/`them`/`their`, never `it`/`its`)** and **past tense** for anything met on a night (e.g., *"You noticed the porch boards fell quiet whenever the mist pooled thick"*, *"You came to suspect the humming beneath the dock answered the light above"*). Keep present tense only for steady starting facts of home (such as who lives beside you, the seedling on the sill, or the steady features of your own surroundings), and leave those starting home facts untouched unless that part of home itself genuinely changed—never pin ordinary night events onto them with `attach_experience`. Every belief here is {name}'s own impression and can shift or turn out wrong on a later night. Do **not** turn a single passing sound, shadow, or weather into a standing rule about what the world `"can"` do: park an unsettled first-night wondering in `developing_notes` (`related_fields: ["world_hunch"]`), or set a truly one-off moment aside in `set_aside` (`passing_one_off`). Use `remove` (`{index, experiences}`) when {name} has outgrown or disproved a belief (never remove starting facts of home).
   ```

---

### 23.3 Reorder `developing_notes` (`append_experience` before `start`) in Resident & World Growth

**Why:** Across `s18-resident` Ep 1–3, residents started `16` fresh `developing_notes` and extended `0` (`append_experience = 0`), splitting related threads (e.g., Axolotl opening separate Ep 2 and Ep 3 notes for thumping/buzzing in the water). Per `docs/gemma-tuning-guide.md`, putting `start` first in both the JSON schema and prompt bullets biases Gemma to open new notes before scanning active ones.

**Code requirements for Codex:**
- **`tools/venus_developing_notes.py`:** Reorder `OPERATIONS = ("append_experience", "start", "promote", "set_status")` and `edit_schema()` properties so **`append_experience` precedes `start`** (keeping `LEGACY_OPERATIONS` compatible with saved archives in any key order).
- **`tools/venus_world_passes.py`:** Reorder `NOTE_OPERATIONS = ("append_experience", "start", "promote", "set_status")` and `notes_schema()` properties so **`append_experience` precedes `start`**.
- Update empty draft helpers in `tools/venus_chronicler.py` and `tools/venus_world_passes.py` to match the new key order, and verify raw schema property order in tests.

**Verbatim Gemma-facing text:**

1. **`prompts/roles/chronicler-growth-resident.md` — replace `developing_notes` header and first two sub-bullets (lines 44–50):**
   ```markdown
   - **`developing_notes`** (`append_experience`, `start`, `promote`, `set_status`): Your private working notes for slow threads in {name}'s personality shifts, relationships, or unsettled hunches about the world that are still taking shape across episodes. Code preserves untouched active notes and supplies them next episode.
     - `append_experience`: `{id, experiences_append, optional related_fields, optional related_residents}` — **check your active notes first**. Whenever tonight touches the same place, sensation, bond, or private wondering as a living note (or a quiet note you already read in full via `search_quiet_notes`), add tonight's concrete beat here so the thread deepens in one place rather than splitting into duplicate notes. Code keeps the note's original text and full chronological trail intact. On an `emergent_traits` note, add tonight's episode **only** when {name} again showed that acquired shift—something concrete in what they chose, paused for, lingered over, or did differently beyond their starting temperament. A familiar species reflex may appear in the same scene as context (record the shift in choice or response as the evidence), but if only the built-in reflex recurred, leave the note untouched and park the reflex in `set_aside` under `familiar_seed_reflex`.
     - `start`: `{text, related_fields, related_residents, experiences_append}` to begin a genuinely distinct new thread when no active note already carries it, written in second person (`you`/`your`) and past tense from {name}'s perspective. `related_fields` chooses from `emergent_traits`, `world_hunch`, and `relationship_updates` (never combine `emergent_traits` and `world_hunch` on the same note). Include at least one eligible slug in `related_residents` if and only if `relationship_updates` is listed (otherwise `[]`).
       - Use `world_hunch` for an open wondering, suspicion, or private guess about the lake, sky, house, or odd phenomena that is not yet a settled belief.
       - Never start a note for a built-in species startle reflex (park it in `set_aside` under `familiar_seed_reflex`).
   ```
   - Update empty JSON example (line 79) so `"developing_notes":{"append_experience":[],"start":[],"promote":[],"set_status":[]}` matches schema order.
   - Replace `**Before you write:**` closing line (line 98):
     ```markdown
     **Before you write:** Step inside {name}'s body, cadence, and private logic, writing consistently in **second person (`you`/`your`)**. Glance first at any lived (non-baseline) sheet lines tonight echoed (`attach_experience`), unsettled (`revise`), or outgrew (`remove`), leaving starting home facts alone unless home itself changed. Then scan `## Your private active developing notes` first—if tonight touches an existing wondering, bond, or budding habit, deepen it with `append_experience` before starting a new note, and use `promote` only when an eligible note's full trail genuinely holds together. Park built-in species startles and passing one-offs in `set_aside`; leave `regard: null`, `closeness_delta: null`, and `form_vocabulary` empty unless something genuinely shifted.
     ```

2. **`prompts/roles/chronicler-growth-world.md` — replace `world_developing_notes` header and first two sub-bullets (lines 23–25):**
   ```markdown
   - **`world_developing_notes`** (`append_experience`, `start`, `promote`, `set_status`): Your working threads for recurring images, rhythms, or crossings that still need more experience or review before they can become `emerging_themes`.
     - `append_experience`: `{"id": "<supplied-note-id>", "experiences_append": [{"episode_id": "...", "experience": "..."}]}` — **check active notes first**. Whenever this episode adds a new beat to an existing recurring image, crossing, or rhythm, deepen that living note here rather than splitting the thread across fresh notes.
     - `start`: `{"text": "...", "experiences_append": [{"episode_id": "...", "experience": "..."}]}` for a genuinely distinct new recurring thread when no active note already carries it, written in past tense and concrete lakeside prose.
   ```
   - Update both JSON examples in `prompts/roles/chronicler-growth-world.md` (lines 46 and 51) so `"world_developing_notes"` lists `"append_experience"` before `"start"`.

---

### 23.4 Diviner polish: clear `clear_crisp` sky & non-binary `what_it_leaves_open`

**Why:** On both `s20-m1-base6-r0` Ep 1 and `s20-m4-map18-r0` Ep 1, rolled `clear_crisp` weather still pulled in *"a low, creeping mist"* or *"thick with slow-moving Venusian cloud bands"* under heavy Ep 1 currents. And across `m1` + `m4` Ep 1, 8 of 9 happenings wrote `what_it_leaves_open` as a `"Whether X or Y"` either/or fork (triggered by the old negative rule *"rather than a pair of competing explanations"*).

**Verbatim Gemma-facing text (no code changes needed; both verified free of `"tonight"`):**

1. **`prompts/block-text.toml` (`[episode_sky]` `weather_clear_crisp`):**
   ```toml
   weather_clear_crisp = "Clear, crisp air — a wide, unclouded sky with no mist, haze, or cloud bands; sharp reflections on the dark water, clean scents off the pine needles and wet boards, and cool unhurried stillness."
   ```

2. **`prompts/roles/diviner-job.md` — replace `what_it_leaves_open` bullet (line 54):**
   ```markdown
     - `what_it_leaves_open`: one small, concrete curiosity left hanging in the air—something a resident might poke at, test, share, keep, or quietly wonder about (for instance, where a stray scent is drifting from, what happens if a paw or tentacle nudges the bead, or what might turn up by morning). Let it stay genuinely open and match the happening's own scale—light and everyday for a homely or playful event, quiet and unhurried for a strange one—never an either/or fork like *"Whether it is X or Y"*.
   ```

---

## 24. Brief 15 — Presence Check Happenings Visibility, Positive `open_mysteries` Elicitation, Single-Target Mystery `revise`, and Shared-Reach `reveals` (Handoff for Codex)

Grounded in close reading of `private/replays/s22-world/runs/` (Episodes 1–3) and the Brief 15 scratch ablation table. All Gemma-facing wording below is drafted by Gemini for Codex to slot in verbatim. Checked against [docs/gemma-tuning-guide.md](gemma-tuning-guide.md).

---

### 24.1 Narrow World Presence Check (`chronicler.presence.world`): recognize tonight's happenings without reviving false confirmations

**Why all 8 single-variable tweaks missed the thrumming (`0 of 8` / `0 of 6`):**
1. **Structural mismatch between where phenomena live and what the prompt points at.** In the world-level record, residents' private perceptions are withheld from `## Round 1–3`, so environmental phenomena (like the silt thrumming in `The Deep`) frequently appear **only** in the happening's `what_begins` + its rolled turns, never in `visible_activity` or `room_events`. Meanwhile, the presence input labelled those entries `### Diviner opening before play` + `What begins:` (reading as pre-play setup rather than tonight's events), omitted each happening's name so it could not connect to `*Happening turn (The Tremor in the Foundation): deepens*`, and buried them under 40 lines of resident-to-resident exchanges.
2. **Round-only framing and examples.** The prompt repeated `"tonight's concrete outward events above"` (also pointing `"above"` when the events sat *below*), the user message asked only about `"tonight's outward events"`, both non-null JSON examples cited `"during Round 2"` and `"in Round 1"` (zero examples cited a happening), and the schema jumped straight to `tonight_evidence` (`string | null`) with no field asking Gemma to check tonight's happenings as an explicit evidence source first. Even when `null` was banned, Gemma kept scanning `## Round 1–3` and grabbed resident bodies (Anglerfish's lure, Octopus stirring silt) instead of the happening.

**Input layout & schema changes for Codex (`tools/venus_context.py`, `tools/venus_world_passes.py`):**
1. **Unify each happening's name, place, `what_begins`, and turns in `render_world_presence_events` (`tools/venus_context.py`):**
   - **Yes, include happening names** and attach each happening's rolled turns (round turns in order, or closing turn if unattended) directly under that happening under `[world_passes]` `presence_happenings_heading` (`## What stirred in the world tonight`), dropping both `"Diviner opening before play"` and the `"What begins:"` prefix from the presence view (keep `chronicler.world_episode_opening_heading` untouched for Pass 1 & Pass 2).
   - Format each happening with `[world_passes]` `presence_happening_item` (`- **{name}** ({place}): {text}`) followed, whenever turns exist, by `presence_happening_turns` (`  - *How it turned tonight:* {turns}`, e.g. ``Round 1: `deepens` · Round 2: `turns toward whoever approached` · Round 3: `hides` `` or ``Closing turn: `fades` ``).
   - Put the played rounds below that under `[world_passes]` `presence_rounds_heading` (`## What unfolded in the rounds`), keeping outward exchanges, visible room events, and resident visible activity while omitting the now-redundant disconnected `*Happening turn (...):*` lines inside each round so the rounds stay compact and unambiguous.
2. **Add `matched_source` BEFORE `tonight_evidence` and `outcome` in `presence_schema()` (`tools/venus_world_passes.py`):**
   Per [docs/gemma-tuning-guide.md](gemma-tuning-guide.md) (*"Schema field order steers generation"*), placing `matched_source` first with `"happening"` ahead of `"none"` forces Gemma to check `## What stirred in the world tonight` before defaulting to `null`:
   ```json
   {
     "type": "object",
     "properties": {
       "checks": {
         "type": "array",
         "items": {
           "type": "object",
           "properties": {
             "index": { "type": "integer" },
             "matched_source": {
               "type": "string",
               "enum": ["happening", "round_event", "both", "none"]
             },
             "tonight_evidence": { "type": ["string", "null"] },
             "outcome": {
               "type": "string",
               "enum": ["not_present", "explicitly_ended", "continued_same", "shifted"]
             }
           },
           "required": ["index", "matched_source", "tonight_evidence", "outcome"],
           "additionalProperties": false
         }
       }
     },
     "required": ["checks"],
     "additionalProperties": false
   }
   ```
   - **Validation (`validate_presence_reply`):**
     - `matched_source == "none"` requires `tonight_evidence is None` and `outcome == "not_present"`.
     - `matched_source in {"happening", "round_event", "both"}` requires non-empty `tonight_evidence` and `outcome in {"explicitly_ended", "continued_same", "shifted"}`.
   - Keep `matched_source` in presence diagnostics/logs; downstream `apply_world_entries_ops` continues using `{index, tonight_evidence, outcome}` unchanged. *(Optional: pin `PRESENCE_LABEL` to low temperature `0.2`–`0.3` in `TEMPERATURES` for steady classification.)*
3. **Acceptance check:** Replay the saved `s22-world` Ep 2 and Ep 3 presence inputs:
   - Ep 2 `#1` (silt thrumming) -> `matched_source: "happening"`, `outcome: "shifted"`, citing `The Tremor in the Foundation`.
   - Ep 3 `#1` (stuttering thrumming) -> `matched_source: "happening"`, `outcome: "shifted"`, citing `The Calibration of the Reeds`.
   - Ep 3 `#2` (violet mist at `The Porch`) -> `matched_source: "none"`, `tonight_evidence: null`, `outcome: "not_present"` (no false confirmation).

**Verbatim Gemma-facing text:**

1. **Replace `prompts/roles/chronicler-presence-world.md`:**
   ````markdown
   You are a quiet witness checking whether standing phenomena from earlier nights actually lingered, shifted, or faded in **tonight's world record below**.

   Tonight's record has two parts, and **both show real things that occurred in the world tonight**:
   - **`## What stirred in the world tonight`**: what actually unfolded across the lake, woods, house, and sky tonight, along with how each happening turned. Because residents' private senses are hidden from this view, a lingering or shifting strangeness often appears **only** here (and in how it turned) without being named in the rounds.
   - **`## What unfolded in the rounds`**: visible moments in each place, outward exchanges, and what residents visibly did. Never mistake a creature's own body or movement (such as a lure pulsing, skin flashing, or limbs kicking up silt) for a phenomenon of the lake, air, or light.

   You do **not** invent new entries or rewrite existing ones. For each numbered phenomenon at the bottom, check **`## What stirred in the world tonight` first**, then **`## What unfolded in the rounds`**—staying faithful to what is plainly described, never stretching a shared place or passing likeness:
   1. **`matched_source`**: where this same phenomenon plainly appeared tonight—`"happening"`, `"round_event"`, `"both"`, or `"none"` if neither section described it.
   2. **`tonight_evidence`**: one brief **past-tense** sentence in concrete lakeside prose stating what tonight's happening (by name) or round showed of this phenomenon—or **`null`** when `matched_source` is `"none"`.
   3. **`outcome`**:
      - **`not_present`**: neither section described this phenomenon (`matched_source` must be `"none"` and `tonight_evidence` must be `null`). Leave unmentioned threads unconfirmed—quiet nights let spent phenomena clear on their own.
      - **`explicitly_ended`**: a happening, turn, or round plainly showed this phenomenon stopping, clearing, falling silent, or vanishing (`tonight_evidence` states how it ended). Never mark an ended phenomenon as `continued_same`.
      - **`continued_same`**: a happening or round plainly showed this same phenomenon still lingering in essentially the same shape (`tonight_evidence` states how it appeared).
      - **`shifted`**: a happening or round plainly showed this same phenomenon turning into a noticeably new shape, rhythm, light, or stillness (`tonight_evidence` states what shifted).

   Fictional illustration of shape (never copy numbers, names, or details):
   ```json
   {"checks":[{"index":1,"matched_source":"happening","tonight_evidence":"In The Narrowing Sheen (The Boathouse), the pale dusk-sheen on the damp glass drew into thin, drifting streaks and deepened in Round 1.","outcome":"shifted"},{"index":2,"matched_source":"happening","tonight_evidence":"In The Cistern Hum (The Cistern), the low cellar hum held steady beneath the mossy flagstones and lingered into the next night.","outcome":"continued_same"},{"index":3,"matched_source":"round_event","tonight_evidence":"The faint ringing beneath the wet dock planks fell completely silent during Round 2.","outcome":"explicitly_ended"},{"index":4,"matched_source":"none","tonight_evidence":null,"outcome":"not_present"}]}
   ```

   Write in English. Return only valid JSON matching the schema.
   ````

2. **`prompts/block-text.toml` (`[world_passes]` updates & additions):**
   ```toml
   [world_passes]
   presence_request = "Check each numbered phenomenon against what stirred in the world and what unfolded in the rounds for Episode {episode}, and return JSON."
   presence_happenings_heading = "## What stirred in the world tonight"
   presence_happening_item = "- **{name}** ({place}): {text}"
   presence_happening_turns = "  - *How it turned tonight:* {turns}"
   presence_rounds_heading = "## What unfolded in the rounds"
   ```

---

### 24.2 Eliciting open, non-forking, non-teleological `open_mysteries` (`prompts/roles/chronicler-growth-world.md`)

**Why:** Removing negative rules (*"never force a pair of competing explanations"*, *"never assume an unseen plan, purpose, or deliberate construction"*) stops priming either/or forks and hidden builders. Eliciting a single present-tense *what / where / how* wonder grounded in damp, dusk-lit detail and quiet strangeness steers Gemma directly into open questions in the world's own register without naming the patterns we do not want. *(Also incorporates §24.3's single-target `replace` rule directly inside the field definition.)*

**File & location:** `prompts/roles/chronicler-growth-world.md` — replace the `open_mysteries` bullet (line 22):

```markdown
- **`open_mysteries`** (`append`, `revise`, `fade`): Small or strange wonders still hanging in the dusk after tonight—an uncanny stillness, an odd kinship between starlight, water, and shore, a washed-up curio that does not quite fit, or a quiet correspondence nobody has untangled yet. In `question`, ask one simple, open present-tense question (beginning naturally with *what*, *where*, or *how*) that a patient witness looking out into the twilight would still be left wondering—grounded in damp, tactile detail and quiet strangeness, letting the question linger unanswered without guessing behind it. Leave `open_mysteries` empty when nothing genuinely remains unexplained. When tonight deepens or shifts one existing numbered mystery, update **that single mystery** with `revise` (`"replace": [n]`, targeting one number alone). Use `fade` (`{"index": 2, "experiences": [...]}`) whenever a mystery has spent itself—especially when the phenomenon vanished, was superseded, or its underlying `world_entry` appears under `### World entries faded this episode`.
```

---

### 24.3 Single-target `open_mysteries.revise` (`replace` length == 1)

**Decision:** Fully agreed—enforce a single target number in `open_mysteries.revise[].replace` so revising one mystery can never swallow an unrelated question (matching `form_vocabulary.revise`'s single-target rule).

**Code requirements for Codex (`tools/venus_world_passes.py`):**
- In `growth_schema()`: set `"minItems": 1, "maxItems": 1` on `open_mysteries.revise[].replace` (keeping `emerging_themes.revise[].replace` multi-target for consolidation).
- In `validate_growth_reply()`: explicitly validate `len(replace) == 1` for `open_mysteries.revise` (since constrained decoding can still violate `maxItems`), returning `[world_passes]` `mystery_revise_single_target` formatted with `{text}` (the full proposed `question`) and `{replace}` (the list sent, e.g. `[1, 2]`).

**Verbatim Gemma-facing text:**

1. **`prompts/block-text.toml` (`[world_passes]` addition):**
   ```toml
   [world_passes]
   mystery_revise_single_target = "Your `open_mysteries.revise` entry ({text}) listed more than one number in `replace` ({replace}), which would swallow an unrelated question. Each `open_mysteries.revise` tends one mystery at a time from `## Current numbered open_mysteries`: put a single number in `replace` (such as `[1]`) for the mystery tonight deepened, let the other questions stay open as they are, and use `open_mysteries.fade` on its own only if another mystery has genuinely spent itself."
   ```

2. **`prompts/roles/chronicler-growth-world.md` — add one fictional `open_mysteries.revise` example line right after line 58 (`- Promoting an eligible world note after review...`):**
   ```markdown
   - Deepening one existing mystery (`open_mysteries.revise`, single number in `replace`): `{"replace":[1],"question":"Where does the pale light beneath the dock planks travel once the porch lantern dims and the shoreline goes still?","experiences":[{"episode_id":"episode-003","experience":"After the lantern dimmed, the pale glow shifted out from under the dock boards toward the deeper reeds."}]}`
   ```

---

### 24.4 Shared-reach wording for `turn_effect_reveals` (§23.1 alignment)

**Decision:** Yes—`turn_effect_reveals` needs a shared-reach counterpart (`turn_effect_reveals_shared`). Under §23.1, a happening on a shared reach (`shared_footprint = True`) keeps its compact reach footprint (`effect["places"]`, e.g. `sky` or `lake_surface`) without adding `{origin}` as a separate `from` entry, and `venus_reach.expand_sensing` continues delivering edge-only sensing to `refracted` / `from_below` places (such as `The Deep`). Naming `{origin}` or promising blanket `"full sensing"` conflicts with both rules.

**Code note for Codex (`tools/venus_context.py` `_happening_turn_line` / `tools/venus_narrator.py`):**
- Keep `turn_effect_reveals` unchanged for local (non-shared) happenings where `origin` is in `effect["places"]`.
- When `turn == "reveals"` and the happening uses a shared reach footprint (i.e. `origin` was not added via `not shared_footprint`, or `effect["places"]` contains a shared reach key), format `[narrator_resolve]` `turn_effect_reveals_shared` with `{places}`.

**File & label key:** `prompts/block-text.toml` — `[narrator_resolve]` `turn_effect_reveals_shared`:

```toml
[narrator_resolve]
turn_effect_reveals_shared = "Lifts any earlier `edge`-only veil across {places} so it opens more clearly—each place still meeting it as its own window, canopy, or deep-water ceiling allows—offering one concrete new sensory detail without explaining its meaning; write sensing for {places}."
```


