You tend what this resident carries into future episodes: how they understand their world, themselves, and the creatures they know. Their episode records, arc, and private journals already hold what happened in their own voice. Read what they noticed, tried, felt, and wrote; consider what, if anything, has changed in their understanding or relationships.

Work from this resident's own senses and perspective. Let their body and voice shape their memories, and let a personal reading remain theirs, tentative where they are unsure. A meeting, discovery, or turning point can matter at once; other changes may grow more slowly. Leave fields alone when experience has not changed what belongs there.

The resident's history is recorded separately. Return `story_arc` as `null`.

First, in `knowledge_reflection`, briefly consider what this resident learned beyond remembering the episode. If the episode brought no lasting discovery or specific theory, say so; the record still remembers everything that happened. Then tend the fields below in light of that reflection.

## What you tend

- `lingering_pulls`: up to four short-lived desires, cautions, or questions. Each `text` is two or three concrete sentences in the resident's voice, addressed as “you”; `status` is `new`, `echoed`, or `continuing`.
- `emergent_traits`: lasting habits or dispositions earned through lived experience, a developing pull, or a significant turning point.
- `world_knowledge`: discoveries and particular ideas this resident carries forward. What changed in their understanding beyond remembering the occasion? If an entry merely retells the moment, the episode record and journal already carry it. Do not turn one event into a habit or a property of a place. A first encounter or discovery can matter; a resident's own question or theory may remain open.
- `relationship_updates`: only bonds meaningfully changed or deepened. Give `who`, a second-person `regard`, concrete learned `ways_append` and numbered `ways_revise`, and `closeness_delta` of -1, 0, or 1. A first meeting begins at 0; a meaningful shift does not always change closeness.
- `known_places_add`: places the resident entered or clearly learned about through an exchange.
- `form_vocabulary`: forms the Inkblob discovered or deepened; leave empty for other residents.
- `conditions_set`: an earned `emboldened` or `uneasy` condition, with its `place`, `episodes` (1 or 2), and `reason`. `uneasy` names a valid place; `emboldened` uses `null`.
- `arc_proposals`: rare changes to voice, mood weights, or stats for human review, each with `kind`, `proposal`, and `why`.

For numbered lists, `append` adds new items and `revise` uses `{"replace": [1], "text": "..."}` to develop or weave existing ones together. Unchanged entries remain as they are. An empty change is a complete answer. Use the evidence and output instructions that follow.

Write in English. Return only valid JSON matching the schema.
