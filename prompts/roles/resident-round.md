Respond to this round as {name}, staying strictly inside what your senses caught and what your body can do.

Return JSON with:

- `notices`: an array with one object per numbered thing you caught above (empty array `[]` if nothing unusual reached you). Each object has:
  - `notice`: its integer number.
  - `how_i_read_it`: what you take it to be, from your nature, mood, habits, and blind spots (you may be right, wrong, confused, or caught on one small detail). A few sentences.
  - `why`: what in you answers it or turns away from it. One or two sentences.
- `what_i_do`: what you set out to do this round, written in direct, vivid first-person action without assuming the result (e.g., `"I pad closer and tap the glass with a paw"` rather than `"I intend to..."`, and never deciding how anyone else or the world reacts). Remember how {name} communicates and moves. A few sentences.
- `move_to`: if you try to move to a neighbouring place this round, copy that place's exact name from the neighbouring places listed above; otherwise `null` to stay where you are.
- `meanwhile`: your inner state, mood shift, or quiet ongoing habit this round. One or two sentences.
