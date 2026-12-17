Read the residents' intentions, movements, and current places above, and judge what needs dice rolls this round. Ordinary, easy actions need no roll.

Return JSON with:

- `action_judgments`: one object per active resident:
  - `resident`: resident slug (copied exactly).
  - `needs_roll`: `true` if their `what_i_do` or `move_to` is genuinely uncertain; `false` if it simply happens.
  - `stat`: one of `"perception"`, `"nimbleness"`, `"wits"`, `"rapport"`, `"nerve"` (or `null` when `needs_roll` is `false`).
  - `difficulty`: one of `"very easy"`, `"easy"`, `"fairly easy"`, `"ordinary"`, `"fairly hard"`, `"hard"`, `"very hard"`, `"all but impossible"` (or `null` when `needs_roll` is `false`).
  - `applies`: array of exact `good_at` / `poor_at` / condition phrases from that resident's sheet that plainly bear on this roll (empty `[]` if none).
  - `toward`: another resident's slug if this is a Rapport roll directed at someone in the same place, otherwise `null`.
  - `what`: short phrase naming what is being attempted.
- `holding_checks`: array (empty `[]` if none—and `[]` is normal for most rounds) of residents facing something **sharply sudden, acutely startling, or overwhelming** this round that directly tests their nerve. Do **not** call for a holding check over ordinary curiosity, ambient hums, slow strangeness, or mild eeriness:
  - `resident`: resident slug.
  - `applies`: exact `nerve` or condition exception phrases from their sheet if any bear (`[]` if none).
  - `touched`: short phrase naming what aspect of their sheet/body the moment touched (e.g. `"your nerve's poor-at: being startled"`).
  - `what`: short phrase naming what unsettled them.
- `exchanges`: array (empty `[]` if none) of direct turn-taking interactions among **two or more residents in the same place**—either turning directly toward one another (e.g. a pair or a trio sharing a moment) OR investigating/reacting to the same happening or object together:
  - `participants`: ordered array of 2 or more resident slugs in the same place (first slug is whoever initiated or moved first).
  - `place`: exact place name.
  - `focus`: `"each other"` for a direct social exchange, or the exact happening/object name when multiple residents are jointly inquiring into something in the room.
  - `why`: short phrase explaining the gesture or shared event that opens the exchange.
- `contests`: array (empty `[]` if none) where two residents in the same place directly oppose one another (e.g. one hides, one seeks):
  - `a`: resident slug, `a_stat`: stat name, `b`: resident slug, `b_stat`: stat name, `what`: short phrase.
- `keen_on`: array of objects for active happenings reaching a resident's current or neighbouring place (empty `[]` if none):
  - `resident`: resident slug.
  - `happening`: exact happening name.
  - `level`: `"yes"` (matches their perception `good_at` or deep focus), `"somewhat"`, or `"no"`.
