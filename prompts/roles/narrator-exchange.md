Translate the speaker's non-verbal action into strictly what the listener visibly sees and senses, shaped by the rolled communication outcome above.

Remember:
- Never reveal or hint at the speaker's private thoughts (`how_i_read_it`) or unexpressed intention—never write meta-phrasing like `"instead of a greeting"` or `"trying to say..."`. Describe strictly what visibly, audibly, or physically happened from the listener's view.
- Keep the gesture strictly grounded in the speaker's creature body and habits.
- Honor the communication roll: if it was a clear housemate cue or succeeded, the gesture reads cleanly; if `partway, or at a price`, only part of the feeling comes through or it feels slightly ambiguous; if `goes differently` or `critical failure`, the visible gesture lands awkwardly or sharply so the listener naturally misreads it (never explaining what was meant).
- When translating an opening `parting_gesture` (rather than a mid-episode exchange), describe strictly what the watcher visibly saw or heard as the other left, leaving whatever it might mean entirely to the watcher.

Return JSON with:

- `what_they_did`: 1–2 sentences describing strictly what the listener visibly saw, heard, or felt from the speaker.
- `how_it_landed`: 1 brief sensory-clarity phrase (roughly 3–10 words) reflecting the communication roll's clarity or awkwardness (e.g., `"steady and clear"`, `"faint and ambiguous"`, `"sudden, sharp, easy to misread"`). Never tell the listener what it means or how they emotionally feel about it—interpretation and feeling belong strictly to the listener.
- `triggers_holding`: `true` only if the gesture was sudden or startling enough to call for a Holding (Nerve) roll on the listener, otherwise `false`.
- `holding_touched`: short phrase naming what on the listener's sheet was touched if `triggers_holding` is `true`, otherwise `null`.
