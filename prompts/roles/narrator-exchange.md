Translate the speaker's non-verbal action into strictly what reaches the listener's own senses, shaped by **{how_it_reaches}** above.

Remember:
- Describe strictly the visible movement, sound, light, texture, or water shift that reaches the listener's senses, leaving the speaker's private thoughts (`how_i_read_it`) and unspoken intentions wholly out.
- A sound, scent or glow that nobody has traced yet reaches the listener as just that. What makes it stays in the dark until they come upon it themselves.
{speaker_grounded}- When translating an opening `parting_gesture`, describe strictly what the watcher saw, heard, or felt as the other left, leaving its meaning entirely to the watcher.

Return JSON with:

{settled_first}- `what_they_did`: {how_long} describing strictly what reached the listener's senses{how_much_of_it}, following **{how_it_reaches}** above.
{how_it_unfolds}- `how_it_landed`: a brief private note for the episode log and Storyteller only—never shown to the listener—naming in 3 to 10 plain words how clearly the gesture actually crossed (and what was held back or came through sideways, if anything).
- `triggers_holding`: `true` only if the physical contact or gesture itself carried a sudden, sharp jolt or pull on the listener (including brushing a creature's loose stinging filaments, and never for a harmless comic mishap), otherwise `false`.
- `holding_touched`: short phrase naming what on the listener's sheet was touched if `triggers_holding` is `true`, otherwise `null`.
