# Resident growth design

Design how residents can change through experience, including short-term developments and lasting changes. The design will specify data, episode flow, and proposed prompt wording for the Human to edit before implementation.

# In scope

- Keep `known_places` with the growth Chronicler; the record Chronicler continues to tend history.

- Explore resident-scoped developing notes that help the growth Chronicler follow change without rewriting the resident’s journal. The resident’s recall trail should help the Chronicler understand what stayed present to them, alongside their actions and journals. A memory presented by retrieval may suggest a connection, but when the resident does not mention or act on it, leave its significance open. Do not infer that it influenced them.

- Developing notes are private to the resident’s growth Chronicler. During play, the resident relies on their own recent journals, memory recall, and existing character context, including after a journal leaves the recent window.

- Allow significant experiences to produce lasting changes immediately, and allow changes to grow or fade across episodes.

- Specify the data structure, visibility, prompt edits, validation, migration, and tests before implementation.

- Remove resident `arc_proposals` from the code, schema, validation, output, prompts and tests; all new examples omit it. Preserve existing archived logs and the separate world proposals.

# How an episode would work

1. The resident plays and writes their journal, including an open-ended `what_lingers`. Code records which resident-visible memories were presented at each turn and links them to that turn and the resident’s response.

2. The record Chronicler receives the full current episode record limited to this resident’s perspective, including memories at each point presented, the current journal, and the previous n journals. It tends the historical arc, including experiences relevant to the resident that the journal did not capture. Its responsibility for `lingering_pulls` is removed in the proposed design.

3. The growth Chronicler receives the resident’s sheet, active developing notes and a sequential resident-scoped episode record. At each opening, round and exchange turn, render each memory’s content where it was actually presented, followed by the resident’s response and visible outcome. Preserve repeated presentations. Links from recalled episodes can surface quiet notes; the Chronicler can also search them.

4. The Chronicler can leave notes alone, add or revise them, mark them quiet, or reactivate a quiet note. It may also update standing fields when experience warrants. A profound event may change a standing field immediately.

5. Code validates resident visibility, IDs and evidence; stages the result; and presents the resulting sheet and notes to the growth Chronicler for a verification pass. After its confirmation and final validation, code applies the updates with the episode’s existing transaction. An away resident’s notes remain unchanged.

### Updates and lookups in the same turn

Both resident Chroniclers may submit a complete draft of changes with lookup requests. Code validates the draft against the original pass state and sources already shown, retrieves requested material, and returns the original numbered lists, full draft, result preview and requested material. Each later response replaces the entire draft; retain all changes still wanted and omit or edit the rest. Code applies only the final confirmed draft, once.

Numbered `replace` values identify entries in the original supplied list for the relevant field and relationship, not turns or change IDs. All draft versions refer to those original numbers. A new proposed addition can be edited or removed directly in the next draft. Existing developing notes use their stable IDs; new note IDs are assigned when the final draft is applied. To take back a proposed change to any field, omit it from the next complete draft; no `undo_staged_changes` field is needed. `remove` instead applies to an entry that already existed on the character sheet at the start of the pass.

When growth lookup requests are empty, review the complete draft and resulting preview before applying. The record Chronicler finishes when its lookups are empty. All draft changes are validated against original state and actually supplied sources; episode-wide closeness limits apply. Invalid drafts use the retry/hold path, and persistent state remains unchanged if a run is held.

### Verify the staged resident sheet

After the growth Chronicler finishes its update and lookup rounds, code renders the complete resident-visible character sheet as it would appear in the next episode, together with the staged active developing notes and a clear account of this pass’s changes, including any quiet-note changes. Give the same growth Chronicler its original resident-scoped episode context, all retrieved material, and the staged result. Ask it to check whether the changes reflect the resident’s actual experiences and voice, preserve what still matters, leave room for uncertainty and future change, and avoid accidental duplication or unintended loss. The model is checking its own work, not independently proving it correct. If no changes were proposed, still present the unchanged sheet for review.

Verification uses the same complete growth JSON schema. Return the same complete draft with lookup lists empty to confirm it. Return a different complete draft to replace it; code renders a new preview and requests another review. This makes it possible to clear all proposed changes: return an empty draft, review the unchanged result, then return the same empty draft to confirm. Lookup requests can accompany a replacement draft. Limit verification to three calls by default, configurable; hold with diagnostics if confirmation cannot be reached.

Example confirmation when the displayed draft is empty: return that identical draft:

```json
{
  "world_knowledge": {
    "append": [],
    "revise": [],
    "remove": []
  },
  "known_places": {
    "append": [],
    "revise": []
  },
  "relationship_updates": [],
  "emergent_traits": {
    "append": [],
    "revise": [],
    "remove": []
  },
  "form_vocabulary": {
    "append": [],
    "revise": []
  },
  "developing_notes": {
    "append": [],
    "revise": []
  },
  "search_quiet_notes": [],
  "lookup_episodes": [],
  "lookup_map_history": []
}
```

Example complete replacement draft revising an existing trait:

```json
{
  "world_knowledge": {
    "append": [],
    "revise": [],
    "remove": []
  },
  "known_places": {
    "append": [],
    "revise": []
  },
  "relationship_updates": [],
  "emergent_traits": {
    "append": [],
    "revise": [
      {
        "replace": [
          1
        ],
        "text": "You hesitate, yet curiosity sometimes draws you closer.",
        "experiences": [
          {
            "episode_id": "episode-001",
            "experience": "You paused before approaching."
          }
        ]
      }
    ],
    "remove": []
  },
  "form_vocabulary": {
    "append": [],
    "revise": []
  },
  "developing_notes": {
    "append": [],
    "revise": []
  },
  "search_quiet_notes": [],
  "lookup_episodes": [],
  "lookup_map_history": []
}
```

Verification prompt: “Review the preview and complete draft against the episode and the resident’s voice. To confirm, return the same complete draft with empty lookup lists. For corrections, return the entire revised draft, retaining the changes you still want and omitting any you do not. Code will show the revised preview. Numbers refer to the original supplied lists.”

Test unchanged sheets, confirmation, correction and re-review, lookups during review, invalid responses, exhausted review cycles, and preservation of pre-existing entries. Verification adds a model call for each active resident, plus any correction cycles.

A memory presented in a turn is a lead, not proof that it influenced the response. The resident receives their journals, recall and character context, not the Chronicler’s private notes.

# Developing note: proposed data

This is a draft contract to review and edit, not an implemented schema. Each record has one identity and may appear in several category sets: emergent traits and relationships. Inkblob form vocabulary is maintained directly.

## Supporting experiences on standing changes

The resident growth response has no root `evidence` array. Attach supporting experiences to the specific standing-field change: each experience names an available resident-scoped `episode_id` and describes what happened. This is separate from a developing note’s accumulated `experiences_append`.

The current implementation uses strings for some additions and root evidence; implementing this decision therefore requires coordinated changes to prompt examples, schema, validation, application, logging and tests. World Chronicler output is a separate contract.

Proposed trait addition:

```json
{
  "emergent_traits": {
    "append": [
      {
        "text": "You are more willing to approach with a trusted companion.",
        "experiences": [
          {
            "episode_id": "episode-003",
            "experience": "You approached while your companion stayed beside you."
          }
        ]
      }
    ],
    "revise": [],
    "remove": []
  }
}
```

Proposed trait revision, where `replace` identifies an existing numbered entry:

```json
{
  "emergent_traits": {
    "append": [],
    "revise": [
      {
        "replace": [
          2
        ],
        "text": "You still hesitate, but curiosity can draw you closer.",
        "experiences": [
          {
            "episode_id": "episode-003",
            "experience": "You paused and then approached."
          }
        ]
      }
    ],
    "remove": []
  }
}
```

Apply the same per-change principle to `world_knowledge`, `form_vocabulary`, and each changed component of a relationship. Each map knowledge or spatial entry carries its own `experiences` array, replacing the scalar `episode_id` on new changes. Preserve the subjective map and existing history, and retain the original episode ID when migrating legacy entries; do not invent historical experience text. Status-only developing-note edits need no new experience.

## Removing existing sheet entries

Growth can remove individual pre-existing `world_knowledge` and `emergent_traits` entries using `remove`, and individual relationship `ways` using `ways_remove`. Each array item is `{ "index": 2, "experiences": [{ "episode_id": "episode-003", "experience": "What happened." }] }`; `index` is a one-based number in the original supplied list for that field or relationship. Require nonempty resident-visible supporting experiences, validate the index, and preserve the removed text and supporting sources in the change history and before snapshot. Reject duplicate removals, a removal that overlaps a revision in the same list, inaccessible sources, and removal of protected baseline entries. Compute all list edits against original numbering and apply atomically after confirmation.

Removal means the entry no longer appears in future character context; its historical record and memories are retained. Do not automatically remove a whole relationship, map place, developing note or form-vocabulary entry. `form_vocabulary` keeps `append` and `revise` only, preserving expressive continuity; non-Inkblob residents return both lists empty. A newly proposed addition in any field can be withdrawn simply by omitting it from a replacement draft. No `undo_staged_changes` mechanism is needed. A form revision targets exactly one existing entry, so a multi-entry merge cannot erase another form.

```json
{"id":"note-001","status":"active","text":"You hesitate, but curiosity keeps drawing you closer.","related_fields":["emergent_traits"],"related_residents":[],"experiences":[{"episode_id":"episode-001","experience":"You paused and then moved closer."}]}
```

- Code assigns stable IDs and keeps a single copy of each note in the resident’s own ledger. Category labels place the same note in each relevant set and count it toward each set’s guide. Episode IDs point to resident-scoped sources; resident associations can be empty for non-relationship notes; a relationship note identifies the other resident or residents.

**Storage and migration:** Store a versioned `developing_notes` collection in each resident’s private continuity-ledger scope, separate from character sheets and resident-visible state. When the collection is absent, initialize it empty; preserve existing `lingering_pulls` in the pre-change snapshot and archive for reference without converting them to notes or continuing to inject them into resident or Chronicler prompts. Include the ledger and existing sheet files in the apply snapshot and restore path. Preserve historical map records and their original episode IDs as legacy records; require episode–experience pairs only on new edits, never fabricate an experience for an old ID.

- Each growth call includes each active note in full, including its stored experience history. Quiet notes linked to recalled episodes are initially shown as compact previews; `search_quiet_notes` retrieves a selected preview by ID or returns full notes from a semantic query. Supporting source records are available separately. A match is a lead, not proof of relevance.

- The Chronicler decides whether a note is active or quiet; no fixed episode timer. After a lasting sheet change it keeps the note active only if something distinct is still developing; otherwise it makes the note quiet.

- Developing notes cover emergent traits with a soft guide of 8 active notes. Inkblob form vocabulary does not use developing notes and remains maintained directly. Known places does not use developing notes. Relationships use developing notes with a soft guide of 3 active notes per other resident; a note involving more than one other resident appears and counts in each relevant set. World knowledge does not use developing notes; beliefs and mistaken theories can still be recorded and revised directly from the resident’s experience. A note spanning categories has one ID and history and counts in each relevant set. Above a guide, invite the Chronicler to review and combine or quiet notes where appropriate; code does not automatically quiet or delete them.

- A quiet note can be revised or made active again. Existing notes and their evidence are not silently overwritten or discarded.

- Proposed edit contract: `developing_notes` contains `append` and `revise` items. Code assigns stable IDs; revisions identify a supplied ID and may change text, associations or status. Validate the resident and quiet-note visibility, allowed category/resident combinations, nonempty experience pairs for a new note or substantive text change, and append-only preservation of prior experiences. Record changes and IDs in the staged audit.

## Proposed JSON edits

These fragments illustrate the proposed growth output. A final answer must also include every other field required by the growth schema. Code assigns an ID to each appended note; the model references supplied IDs for revisions.

Add a note, citing the resident’s own experience:

```json
{"developing_notes":{"append":[{"text":"You hesitate, but curiosity keeps drawing you closer.","related_fields":["emergent_traits"],"related_residents":[],"experiences_append":[{"episode_id":"episode-001","experience":"You paused and then moved closer."}]}],"revise":[]}}
```

Revise an existing note after another experience:

```json
{"developing_notes":{"append":[],"revise":[{"id":"note-001","text":"You still hesitate, but find it easier to approach with your companion.","related_fields":["emergent_traits","relationship_updates"],"related_residents":["other-resident"],"experiences_append":[{"episode_id":"episode-003","experience":"You approached while your companion stayed beside you."}]}]}}
```

Make that note quiet when it no longer needs regular attention:

```json
{
  "developing_notes": {
    "append": [],
    "revise": [{"id": "note-001", "status": "quiet"}]
  }
}
```

To reactivate it after it has been retrieved, use the same ID and `"status": "active"`. An unchanged field is preserved. A status-only change does not assert a new event. New notes and substantive text revisions need `experiences_append` from resident-visible experiences; retrieve a quiet note in full before revising it.

## Proposed quiet-note retrieval

When recalled-memory episode IDs link to quiet notes, initially show up to five compact matches and a continuation cursor if more exist. `search_quiet_notes` accepts `{"recall_cursor": "..."}` to continue these previews, scoped to this resident and the same recalled-episode set. The Chronicler can retrieve a selected match by ID or search by meaning using the single `search_quiet_notes` field. Query search returns full matching notes in small pages, initially up to five, with a continuation cursor. Each query page, recall-preview page and ID request has a distinct resident-scoped cursor or key; bind cursors to their query and resident, stabilize ordering with a note-ID tie-breaker, and reject invalid or mismatched cursors. Apply the resident and quiet-status filter before ranking; no other resident’s notes are exposed. Reuse the resident memory system’s local CPU-pinned embedding and cached-vector machinery, combining semantic similarity with lexical matching; tune thresholds and ranking through rehearsal. Index the note text and its accumulated experiences, and invalidate or refresh cached vectors when indexed content changes. Clearly report lexical-only fallback if embeddings are unavailable; never describe that fallback as semantic search. Full-note query results and ID requests include the complete stored note and its accumulated experiences; never silently truncate an individual note. If a configured context budget cannot accommodate the next full note, hold with a clear diagnostic rather than implying that a partial note is complete.

```json
{
  "quiet_note_matches": [
    {
      "id": "note-001",
      "preview": "You hesitate at the water’s edge, but still wonder what is there.",
      "related_fields": ["emergent_traits"],
      "related_residents": [],
      "episode_ids": ["episode-001"],
      "matched_by": ["recalled_episode"],
      "truncated": false
    }
  ],
  "next_cursor": null
}
```

A recalled-episode preview is a bounded excerpt and a lead, not proof of relevance. Before revising or reactivating that note, use `search_quiet_notes` with its ID to retrieve the complete note. A query search returns complete notes directly, including their experience history. An episode ID is a pointer; request the resident-scoped source through `lookup_episodes` when needed.

Illustrative request fields in a lookup response:

```json
{
  "search_quiet_notes": [{"query": "hesitation around the water", "cursor": null}, {"id": "note-001"}],
  "lookup_episodes": ["episode-001"],
  "lookup_map_history": []
}
```

Code returns the complete draft and preview with lookup results. Each subsequent response replaces the entire draft. The growth Chronicler reviews and confirms the draft before commit.

## Proposed note evidence and revisions

Each new note and substantive text revision supplies `experiences_append`: a nonempty list of objects with `episode_id` and `experience`. Code appends these to the note’s stored `experiences`, preserving existing entries and their episode links. There is no root `evidence` array in the planned resident growth output; supporting experiences are attached to each change. Each cited episode must be available to this resident. Status-only or category-only changes need no new experience.

```json
{"experiences_append":[{"episode_id":"episode-001","experience":"You paused and then moved closer."}]}
```

Status-only or category-only edits do not assert a new event and need no new episode evidence. A note’s old IDs remain pointers: when a later standing change cites an older episode, the Chronicler must have its permitted record or recalled memory in context. Code validates identifiers and visibility but cannot decide whether an interpretation is justified. On a failure it uses the existing retry/hold path; no partial update is applied.

# Recall trail: proposed data

```json
{
  "turn_id": "round-2",
  "situation": "What reached the resident on this turn.",
  "memories_presented": [{"id": "memory-id", "episode": 1, "kind": "perceived", "text": "A remembered experience."}],
  "response": "What the resident expressed or attempted.",
  "outcome": "What the resident was told happened."
}
```

Code captures each association from the actual resident call and response and renders the memory text at every point it was presented. The current episode record is resident-scoped and ordered as play unfolded; it is not an omniscient transcript. No separate compact trail or current-episode turn lookup is needed. Earlier resident-scoped episode lookup remains available.

Today the code stores a deduplicated episode-wide set of memories and does not preserve their individual turn associations. It already supplies that set to the growth Chronicler. Earlier episodes without captured recall data cannot be reconstructed exactly.

# Proposed prompt changes

These are draft instructions for the Human to edit before implementation.

## Resident journal

Keep the journal and open-ended `what_lingers`. The resident does not classify their experience into fields or author the Chronicler’s notes.

## Resident record Chronicler

Remove responsibility for `lingering_pulls` and the associated JSON output. Retain the historical arc, resident-scoped episode lookups and the instruction to ground history in particular experiences rather than impose general rules.

The record Chronicler’s prompt must explain complete drafts, mixed updates and lookups, and original arc numbering. Each response replaces the entire draft. Record arc entries retain their existing episode-ID `evidence` contract.

## Resident growth Chronicler

Add instructions along these lines:

> You are {name}’s growth chronicler: you are responsible for how their personality and relationships change and evolve across episodes.
>
> Some changes to {name}’s `emergent_traits` and `relationship_updates` may follow immediately after significant events; others may develop more slowly over several episodes. Use `developing_notes` to track possible changes across episodes. A developing note is a working aid for you to track emerging threads across episodes. Residents do not see these notes during play; only a resulting change to a standing field reaches the character sheet.
>
> World knowledge, known places, and form vocabulary do not use developing notes.
>
> ### Maintaining active and quiet `developing_notes`
>
> Review active notes from prior passes alongside this episode. You receive {name}’s character sheet, journal entry, full active notes, and the latest episode’s transcript limited to {name}’s perspective. Memories presented during play appear at the points where {name} received them, alongside their responses and visible outcomes.
>
> - Add a developing note only when it helps you follow something that may develop in future episodes but isn’t yet ripe for promotion to a standing field; keep it grounded in the resident’s own experience and cite its source episode so later Chroniclers can return to the material as needed.
> - Revise an existing developing note when recent episodes and turns of events should meaningfully extend, elaborate, or alter it.
> - Leave existing notes that do not need updating alone. Code preserves any note you do not change and includes it in your next episode’s pass.
> - If a developing note no longer needs regular attention, make it quiet. Quiet notes will not automatically appear in your system prompt in your next episode’s pass, but can be resurfaced through a compact match or search.
> - You may retrieve or reactivate quiet notes when relevant.
> - If the number of active `developing_notes` grows beyond a soft threshold, review them for overlapping notes or notes that can become quiet, while preserving distinct threads. The soft thresholds are 8 for emergent traits and 3 per relationship with each individual resident. They are guides, not limits; code does not automatically remove or quiet notes.
>
> Developing notes are not predictions about who {name} will become.
>
> The memories retrieved by {name}’s RAG are not proof that these influenced their actions: it is simply a map of their LLM’s context during game play. Similarly, do not treat your own RAG system’s retrieval of quiet notes as proof that these are relevant: your RAG is simply a tool for surfacing quiet notes that *may* be relevant.
>
> A note may belong to more than one supported category.

> ### Promoting a developing note to a lasting change
>
> When a lasting change is justified, promote a developing note to a standing field in {name}’s character sheet. At this point, it becomes part of {name}’s system prompt and will influence them during play.  After promoting a note into a lasting change, keep the note active only if it tracks something distinct still developing; otherwise make it quiet.
>
> World knowledge, known places, and form vocabulary are maintained directly, without developing notes.
>
> ### Use `append` and `revise` to update `developing_notes`. Each new note contains:
>
> - **`text`:** The note itself, in {name}’s own perspective, experience, and voice.
> - **`related_fields`:** The standing fields this note might eventually inform: `emergent_traits`, `relationship_updates`, or both.
> - **`related_residents`:** The slugs of the other residents involved. For a relationship note, include at least one eligible resident. For a note unrelated to a particular resident, use `[]`.
> - **`experiences_append`:** A nonempty list of objects pairing an available `episode_id` with `experience`, a description of what {name} experienced. Code appends each pair to the note’s stored history, preserving earlier experiences and their episode links; do not repeat earlier pairs merely to retain them.
>
> For example, to add a new note:
>
> ```json
> {"developing_notes":{"append":[{"text":"You hesitate, but curiosity keeps drawing you closer.","related_fields":["emergent_traits"],"related_residents":[],"experiences_append":[{"episode_id":"episode-001","experience":"You paused and then moved closer."}]}],"revise":[]}}
> ```
>
> When the final draft is applied, code assigns each new note an ID and makes it active.
>
> To revise an existing note:
>
> ```json
> {"developing_notes":{"append":[],"revise":[{"id":"note-001","text":"You still hesitate, but find it easier to approach with your companion.","related_fields":["emergent_traits","relationship_updates"],"related_residents":["other-resident"],"experiences_append":[{"episode_id":"episode-003","experience":"You approached while your companion stayed beside you."}]}]}}
> ```
>
> Or, to make a note quiet:
>
> ```
> {
>   "developing_notes": {
>     "append": [],
>     "revise": [
>       {"id": "note-001", "status": "quiet"}
>     ]
>   }
> }
> ```
>
> To reactivate a quiet note, first request its full text, then use the same shape with `"status": "active"`. A status-only or category-only change does not require new episode evidence. A new note or a substantive text revision does.
>
> ### Searching quiet notes
>
> Code may show you compact previews of quiet notes linked to episodes in {name}’s recall trail. A preview is a lead; it does not establish that the note is relevant to this episode. Before you revise or reactivate a quiet note, request its complete text by ID using `search_quiet_notes`. To examine the experiences behind it, request the available resident-scoped episode IDs in `lookup_episodes`. An ID is a pointer; it does not mean you have seen the source.
>
> Use these fields when requesting more information:
>
> - **`search_quiet_notes`:** Search objects either `{"query": "...", "cursor": null}` for a first page of full matching notes, or `{"id": "note-001"}` for one full note whose ID was supplied. Use the returned cursor with the same query for another page. To continue the automatically supplied recalled-episode matches, use `{"recall_cursor": "the-returned-cursor"}`.
> - **`lookup_episodes`:** IDs of this resident’s earlier episode records.
> - **`lookup_map_history`:** Map entry IDs and offsets, as described in the map instructions.
>
> For example:
>
> ```
> {
>   "search_quiet_notes": [
>     {
>       "query": "hesitation near the water",
>       "cursor": null
>     },
>     {"id": "note-001"}
>   ],
>   "lookup_episodes": ["episode-001"],
>   "lookup_map_history": []
> }
> ```
>
> You can submit a complete draft and requests together. Code returns the draft, its preview and requested material. Return your entire replacement draft next, retaining each change you still want and omitting any you do not. Use the original supplied list numbers.
>
> When you return your final changes, return all lookup arrays empty.



### Draft Prompt 2:

> ### Review the history of a map entry with `lookup_map_history`
>
> Your resident’s map represents what {name} currently understands about places and their positions. When revising an entry, you may want to see how that understanding developed—for example, what {name} first heard, what they later experienced, or which entries were combined.
>
> `lookup_map_history` retrieves the resident-scoped change history associated with a supplied map-entry ID. History records may include earlier and later versions of an entry, the kind of change, and supporting episode IDs. They describe changes to {name}’s map, not an authoritative account of the world. You can also look up the source episode that led to a map update by requesting its `episode_id` with `lookup_episodes`.
>
> Use the exact ID supplied with the map entry. `offset` selects a page of history, starting at `0`. Code returns up to ten records and a `next_offset` when more are available. You may request the next page before deciding. To read what happened in a supporting episode, request that episode separately with `lookup_episodes`.
>
> For example:
>
> ```
> {
>   "lookup_map_history": [
>     {"id": "the-supplied-map-entry-id", "offset": 0}
>   ]
> }
> ```
>
> This is a lookup request. You may also include changes in the same response; code returns your complete draft and preview with the requested material. Include the other required fields. When finished, use `[]`.





### Draft Prompt 3

**Integration into the existing growth prompt:** These are coordinated replacements for the existing `What you return`, numbered append/revise/remove, and field-specific instructions and examples; do not paste them alongside the current root-evidence instructions. Keep the existing voice, perspective, meaningful-change, map, relationship and soft-consolidation guidance. In each existing field section, explain and illustrate its updated nested change shape, including its own episode–experience pairs. Replace the old all-empty JSON with the complete final output example below and retain the lookup examples as intermediate responses. Remove `arc_proposals`, root `evidence`, and old evidence-index examples throughout the resident growth prompt. Update the record Chronicler’s lingering-pull instructions and the sequential transcript context as described above. Explain supported removal, original numbering, the distinction from removing a proposed draft edit, and the no-removal rule for form vocabulary in the relevant field sections and examples. The model-facing text should not say that a schema is proposed or discuss implementation status.

**Implementation contract:** Change the resident growth schema, validation, application, stored change history and tests together. Apply a null relationship component as unchanged; for an existing relationship, apply a non-null closeness value of -1 or 1 subject to existing bounds. For a first relationship, closeness remains 0, and an attempted nonzero delta is invalid. Require support separately for changed regard, each appended or revised way, and a nonzero closeness change. Keep `who` as the eligible resident slug. Validate episode availability and resident visibility; updates remain atomic. Migrate legacy map history without fabricating experience descriptions. Archived outputs and the world Chronicler contract remain intact.

## What you return (JSON)

Return a JSON using the following structure:

**Character sheet fields**: These fields correspond to {name}’s character sheet. Changes will influence their play directly. For each standing change, `experiences` is a nonempty list of objects with `episode_id`, an available source already shown to you, and `experience`, a brief description of what {name} experienced. Pair each account with the episode it came from. These are attached to each changed item, not collected at the root. A source ID alone does not establish an interpretation.

- **`world_knowledge`:** each `append` or `revise` item has its own `text` and `experiences`. A revision also has `replace`, which tells the code which numbered entry you wish to change. Use `remove` for an existing numbered understanding that no longer belongs: each removal has `index` and its own supporting `experiences`.

- **`emergent_traits`:** each `append` or `revise` item has `text` and its own `experiences`. A revision also has `replace`, which tells the code which numbered entry you wish to change. A profound event may justify a lasting change immediately; you can also track slower threads through `developing_notes` (see below). Use `remove` when an existing numbered trait no longer belongs, with `index` and supporting `experiences`.

- **`form_vocabulary`:** for the Inkblob only, each `append` or `revise` item has `text` and its own `experiences`. A revision also has `replace`, which tells the code which numbered entry you wish to change. Other residents should return empty lists. Keep learned forms for continuity; use `revise` to reflect a changed use or understanding. This field has no `remove` operation. A form revision targets exactly one existing entry, so a multi-entry merge cannot erase another form.

- **`relationship_updates`:** each object identifies `who`. Use `regard: null` to leave regard unchanged when making revisions, or `{ "text": "...", "experiences": [...] }` to rewrite it as a coherent whole. Each `ways_append` item has `text` and `experiences`; each `ways_revise` item also has `replace`, which tells the code which numbered entry you wish to change. Each `ways_remove` item has the numbered `index` of an existing way and its own supporting `experiences`. Use `closeness_delta: null` for no numeric change, or an object with `value` set to `-1` or `1` and an `experiences` list to change it. Each non-null change needs its own supporting experiences. A first relationship starts at closeness 0; set `closeness_delta` to `null` for the first meeting even if it has another meaningful update. A profound event may justify a lasting change immediately; you can also track slower threads through `developing_notes` (see below).

- **`known_places`:** each added or revised knowledge or spatial item has its own `experiences`, pairing the source `episode_id` with what happened. A spatial item also identifies `other_place`; `heard_of` items include `heard_from` as an eligible resident slug or null. When renaming or merging existing places, include supporting `experiences` on the place revision itself.

A place rename with its own supporting experience (field fragment):

```json
{"known_places":{"append":[],"revise":[{"replace":[1],"place":"the still pool","experiences":[{"episode_id":"episode-002","experience":"You learned the pool’s name from a companion."}],"knowledge":{"append":[],"revise":[]},"spatial_relationships":{"append":[],"revise":[]}}]}}
```

**Cross-episode Chronicler notes**: Your own notes as {name}’s Growth Chronicler for tracking patterns and potential changes that unfold across multiple episodes. {Name} never sees these during play.

- **`developing_notes`:** each new note or revision containing `text` supplies a nonempty `experiences_append` list, whose items pair `episode_id` with `experience`. Code preserves earlier note experiences. For status-only or category-only revisions, omit `text`; no new experience is required.

**Lookup fields**: tools you can use to retrieve material corresponding to older episodes; use these when you need more context to assess a change to {name}’s character sheet or your cross-episode notes.

- **`search_quiet_notes`:** an array of request objects. Use `{"query": "...", "cursor": null}` to find full matching quiet notes through a semantic search, or reuse the same query with the returned cursor for the next page. Use `{"id": "note-001"}` to retrieve one supplied quiet-note ID in full. Use `{"recall_cursor": "the-returned-cursor"}` to continue automatically supplied recall-linked previews. Each request uses exactly one of these shapes.

For example, to request the next page of automatically surfaced recall-linked previews after code supplies a cursor:

```json
{"search_quiet_notes": [{"recall_cursor": "the-returned-cursor"}]}
```

This example shows the search field only; include all required fields in the actual response.

- **`lookup_episodes`:** an array of available resident-scoped episode ID strings. This retrieves episode material scoped to {name}’s perspective.

- **`lookup_map_history`:** an array of objects, each with the supplied map-entry `id` and a nonnegative, zero-based `offset`. Start at 0; use the returned `next_offset` to request the next page.

### Example JSON: Root structure

The following is an example illustrating the root JSON structure. It also shows you what to return if nothing in {name}’s character sheet or your `developing_notes` need updating, and you have no requests:

> ```json
> {
>   "world_knowledge": {
>     "append": [],
>     "revise": [],
>     "remove": []
>   },
>   "known_places": {
>     "append": [],
>     "revise": []
>   },
>   "relationship_updates": [],
>   "emergent_traits": {
>     "append": [],
>     "revise": [],
>     "remove": []
>   },
>   "form_vocabulary": {
>     "append": [],
>     "revise": []
>   },
>   "developing_notes": {
>     "append": [],
>     "revise": []
>   },
>   "search_quiet_notes": [],
>   "lookup_episodes": [],
>   "lookup_map_history": []
> }
> ```

This is an empty complete draft. During verification, returning the same draft confirms it. An empty draft replaces a previously nonempty draft and is then reviewed again.

### Example JSON: Full nested structure

The following is intended as an example so you can see the full structure of nested fields; it is not a suggestion that you should change every field. Non-Inkblob residents must always leave `form_vocabulary` empty. This example assumes the numbered entries, episode records, map entry ID, active note `note-001`, and quiet-note preview `note-002` have already been supplied. The response shows changes and requests together; it is not a final confirmation. The first entry is revised and the second is removed in each illustrated list; assume both are present and distinct.

```json
{
  "world_knowledge": {
    "append": [
      {
        "text": "An understanding.",
        "experiences": [
          {
            "episode_id": "episode-001",
            "experience": "What happened."
          }
        ]
      }
    ],
    "revise": [
      {
        "replace": [
          1
        ],
        "text": "A revised understanding.",
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What happened later."
          }
        ]
      }
    ],
    "remove": [
      {
        "index": 2,
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What showed the earlier understanding no longer fit."
          }
        ]
      }
    ]
  },
  "known_places": {
    "append": [
      {
        "place": "A place",
        "knowledge": [
          {
            "kind": "visited",
            "description": "A personal impression.",
            "experiences": [
              {
                "episode_id": "episode-001",
                "experience": "You entered the place."
              }
            ]
          }
        ],
        "spatial_relationships": [
          {
            "kind": "route",
            "other_place": "Another place",
            "description": "A relation between the places.",
            "experiences": [
              {
                "episode_id": "episode-001",
                "experience": "You travelled between them."
              }
            ]
          }
        ]
      }
    ],
    "revise": [
      {
        "replace": [
          1
        ],
        "place": "An existing place",
        "knowledge": {
          "append": [
            {
              "kind": "heard_of",
              "description": "What you heard.",
              "heard_from": "other-resident",
              "experiences": [
                {
                  "episode_id": "episode-002",
                  "experience": "They told you about it."
                }
              ]
            }
          ],
          "revise": [
            {
              "replace": [
                1
              ],
              "kind": "visited",
              "description": "Your revised understanding.",
              "experiences": [
                {
                  "episode_id": "episode-002",
                  "experience": "You visited the place."
                }
              ]
            }
          ]
        },
        "spatial_relationships": {
          "append": [
            {
              "kind": "route",
              "other_place": "Another place",
              "description": "A newly understood route.",
              "experiences": [
                {
                  "episode_id": "episode-002",
                  "experience": "You travelled the route."
                }
              ]
            }
          ],
          "revise": [
            {
              "replace": [
                1
              ],
              "kind": "route",
              "other_place": "Another place",
              "description": "A revised route.",
              "experiences": [
                {
                  "episode_id": "episode-002",
                  "experience": "You found a different way."
                }
              ]
            }
          ]
        }
      }
    ]
  },
  "relationship_updates": [
    {
      "who": "other-resident",
      "regard": {
        "text": "Your current feelings.",
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What shifted your feelings."
          }
        ]
      },
      "ways_append": [
        {
          "text": "A new way of being together.",
          "experiences": [
            {
              "episode_id": "episode-002",
              "experience": "What you tried together."
            }
          ]
        }
      ],
      "ways_revise": [
        {
          "replace": [
            1
          ],
          "text": "A changed way of being together.",
          "experiences": [
            {
              "episode_id": "episode-002",
              "experience": "How your way of meeting changed."
            }
          ]
        }
      ],
      "closeness_delta": {
        "value": 1,
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What brought you closer."
          }
        ]
      },
      "ways_remove": [
        {
          "index": 2,
          "experiences": [
            {
              "episode_id": "episode-002",
              "experience": "What showed this way no longer fit."
            }
          ]
        }
      ]
    }
  ],
  "emergent_traits": {
    "append": [
      {
        "text": "A lasting disposition.",
        "experiences": [
          {
            "episode_id": "episode-001",
            "experience": "What changed you."
          }
        ]
      }
    ],
    "revise": [
      {
        "replace": [
          1
        ],
        "text": "A revised disposition.",
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What changed later."
          }
        ]
      }
    ],
    "remove": [
      {
        "index": 2,
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "What showed the disposition had fallen away."
          }
        ]
      }
    ]
  },
  "form_vocabulary": {
    "append": [
      {
        "text": "An expressive form.",
        "experiences": [
          {
            "episode_id": "episode-001",
            "experience": "How you formed it."
          }
        ]
      }
    ],
    "revise": [
      {
        "replace": [
          1
        ],
        "text": "A changed form.",
        "experiences": [
          {
            "episode_id": "episode-002",
            "experience": "How you used it differently."
          }
        ]
      }
    ]
  },
  "developing_notes": {
    "append": [
      {
        "text": "A developing response.",
        "related_fields": [
          "emergent_traits"
        ],
        "related_residents": [],
        "experiences_append": [
          {
            "episode_id": "episode-001",
            "experience": "What happened."
          }
        ]
      }
    ],
    "revise": [
      {
        "id": "note-001",
        "text": "The response has changed.",
        "status": "active",
        "related_fields": [
          "emergent_traits",
          "relationship_updates"
        ],
        "related_residents": [
          "other-resident"
        ],
        "experiences_append": [
          {
            "episode_id": "episode-002",
            "experience": "What happened later."
          }
        ]
      }
    ]
  },
  "search_quiet_notes": [
    {
      "query": "hesitation near the water",
      "cursor": null
    },
    {
      "id": "note-002"
    }
  ],
  "lookup_episodes": [
    "episode-001"
  ],
  "lookup_map_history": [
    {
      "id": "the-supplied-map-entry-id",
      "offset": 0
    }
  ]
}
```

### Lookup starts a loop; return empty lists to exit and move on to the verification stage

If you request material through `search_quiet_notes`, `lookup_episodes`, or `lookup_map_history`, code supplies it and asks you to continue. You may request more material after each response.

Submit a complete draft and lookup requests together. After receiving material, return the entire replacement draft, including all proposed changes you still want. Use original supplied list numbering.

To finish the lookup loop, return empty lists for all three fields: `search_quiet_notes`, `lookup_episodes`, and `lookup_map_history`.

### Verify your changes before ending your pass

When you return a JSON with empty lists for all lookup fields, you will proceed to the verification step. You will be given the staged character sheet and active notes, as well as a record of changes.

To request changes, return the entire revised draft in the same JSON schema, including all proposed changes you still want. Omit proposed changes you no longer want. Code shows the updated preview again.

To take back any proposed change, omit it from your next complete draft. This also works for fields without a `remove` operation. To remove an entry that already existed at the start of the pass, use `remove` or `ways_remove` where supported, with the original entry number and supporting experiences.

The following examples show individual field shapes only; include all required fields in an actual response:

```json
{"emergent_traits":{"append":[],"revise":[],"remove":[{"index":2,"experiences":[{"episode_id":"episode-003","experience":"You approached the gathering without the old hesitation."}]}]}}
```

```json
{"world_knowledge":{"append":[],"revise":[],"remove":[{"index":2,"experiences":[{"episode_id":"episode-003","experience":"You discovered that the path did not lead where you had thought."}]}]}}
```

```json
{"relationship_updates":[{"who":"other-resident","regard":null,"ways_append":[],"ways_revise":[],"ways_remove":[{"index":2,"experiences":[{"episode_id":"episode-003","experience":"You stopped using that signal after learning it upset them."}]}],"closeness_delta":null}]}
```



To confirm the preview, return the same complete draft shown to you, with all lookup lists empty. Code performs final validation before committing.



## Implementation and validation checklist

- Update `venus_narrator.py` to capture resident-visible recall content at each actual call and preserve presentation order; update the resident slice and both Chronicler prompts in `venus_chronicler.py`. Label unavailable old turn-level associations rather than reconstructing them. Maintain resident visibility throughout, including exchanges and journals.

- Update `venus_continuity.py`, `venus_chronicler.py`, `venus_resident_map.py`, the context assembly and applicable `chronicler-*.md` prompts, configuration, archives, renderers and docs together. Remove resident `arc_proposals`, old `lingering_pulls` output and root evidence across the active resident pipeline; retain archived records and world-side contracts. Keep prompt JSON examples aligned with schema and validator, including complete-draft semantics and all three search request variants.

- Validate all response schemas on lookup rounds against sources actually shown. Preserve complete drafts and original list numbering, render private previews, and apply the final confirmed draft once.

- Reuse local CPU embeddings and cache for resident-scoped semantic search with lexical fallback; exercise query, ID and recall-cursor requests, pagination, stable ordering, stale cursors, cache invalidation and privacy. Rehearse result quality and initial page sizes.

- Test invalid JSON and schema errors, empty and mixed responses, retries and held runs, record and growth lookups, note lifecycle and soft guides, direct and promoted growth, relationship components, non-Inkblob form output, map migration/history, snapshots and restore, source visibility, chronological recall rendering, verification corrections, complete-draft replacement and clearing a draft. Check no persistent state changes on a held run and preserve existing state on apply failure. Run the relevant Chronicler, continuity, memory, narrator, resident-map and context tests, then perform a multi-episode rehearsal before claiming qualitative success.

# Open questions

- Quiet-note search ranking and page sizing need qualitative rehearsal. The initial query page holds up to five full notes; the Chronicler decides when notes go quiet and uses recall-linked matches or search to find them again.

- The growth Chronicler receives the current resident-scoped episode record in sequence, with recalled memory text at each point presented. Capture turn associations during play; old deduplicated records cannot reconstruct them exactly. A separate compact recall trail and current-episode `lookup_turns` are no longer required. Older resident-scoped episodes remain available through episode lookup. The record Chronicler also receives the full current resident-scoped sequential record, current journal and prior n journals, so it can preserve relevant experiences the journal did not capture.

- Should the growth job later be split into separate roles? Assess after rehearsal.