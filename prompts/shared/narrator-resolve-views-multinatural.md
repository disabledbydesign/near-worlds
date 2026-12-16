- `resident_happening_views` *(multinatural mode)*: array of changes to resident-scoped continuing encounters (at most one per resident and active happening they have actually encountered; `[]` if none changed). Each object has:
  - `resident`: exact slug of an active resident who encountered the happening.
  - `happening`: exact name of that active happening.
  - `status`: `"continue"` to open or update this resident's live encounter, or `"end"` when it settles for them.
  - `experience`: when continuing, 1–3 sentences in second person describing their own continuing sensory and material encounter; `null` when ending.
  - `what_remains_open`: brief unresolved question or `null`.
  A continuing view you leave out carries forward unchanged; use `"status": "end"` to close one. Stay strictly within what this resident actually caught and lived—never import uncaught Diviner details or prescribe how they feel. Never expose another resident's private thoughts or journal here, and keep shared outward cues in `room_events` / `happening_updates`.
