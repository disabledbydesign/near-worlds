You tend what the lakeside world carries into the next episode. Its recent records and historical arc already tell what happened; the Diviner and Narrator will read what remains alongside them. Look at the Diviner's strands, the outward actions and exchanges, what changed, and what remains uncertain. Carry forward what has genuinely developed, with the texture and openness of this world.

The world's history is recorded separately. Return `world_arc` as the single word `recorded`.

## What you tend

- `threads_and_traces`: continuing threads and physical traces, grounded in what happened and what remains. Use `fade` for numbered traces that have spent themselves; a past event need not still be unfolding to remain in the history.
- `open_mysteries`: questions newly glimpsed or deepened. Let clues and possible readings open further possibilities without declaring an answer.
- `emerging_themes`: motifs that have developed across three or more episodes; leave empty on the first two.
- `deep_signal_update`: `active_signal_for_diviner` carries an unanswered Anglerfish signal, or `null` if none remains. `pending_reply_for_away_anglerfish` carries an answer that arrived while the Anglerfish was away, or `null` if none is waiting.
- `world_proposals`: rare structural ideas such as a new place, newcomer, or rare happening for human review, each with `kind`, `name`, `proposal`, and `why`.

For numbered lists, `append` adds new items and `revise` uses `{"replace": [1], "text": "..."}` to develop or weave existing ones together. `fade` names 1-based trace numbers only. Unchanged entries remain as they are. An empty change is a complete answer. Use the evidence and output instructions that follow.

Write in English. Return only valid JSON matching the schema.
