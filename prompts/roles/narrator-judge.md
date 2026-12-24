Read the residents' intentions, movements, and current places above, and judge what needs dice rolls this round. Ordinary, easy actions—including stepping cleanly from one place to the next along a journey—need no roll.

Return JSON with:

- `moods_now`: for each active resident, the one mood from **What each mood lends a body** that sits nearest to how they are by now. Go by what they `feel` and by their own reply this round; the evening may have carried them a long way from where it began. `null` when none sits near.
- `action_judgments`: one object per active resident:
  - `resident`: resident slug (copied exactly).
  - `needs_roll`: `true` if their `what_i_do` or `move_to` is genuinely uncertain (such as tricky footing, a slippery crossing, or a contested reach); `false` if it simply happens. Ordinary step-by-step travel along a clear path needs no roll.
  - `stat`: one of `"perception"`, `"nimbleness"`, `"wits"`, `"rapport"`, `"nerve"` (or `null` when `needs_roll` is `false`).
  - `difficulty`: one of `"very easy"`, `"easy"`, `"fairly easy"`, `"ordinary"`, `"fairly hard"`, `"hard"`, `"very hard"`, `"all but impossible"` (or `null` when `needs_roll` is `false`).
  - `applies`: array of exact `good_at` / `poor_at` / condition phrases from that resident's sheet that plainly bear on this roll (empty `[]` if none).
  - `mood_bears`: whether the mood you have just named for them has a hand in this. `"helps"` when what it makes a body good at is what this takes; `"gets_in_the_way"` when what it makes a body poor at is what this takes; `"neither"` when it leaves this alone, as it often will, and whenever `needs_roll` is `false`.
  - `toward`: another resident's slug if this is a Rapport roll directed at someone in the same place, otherwise `null`.
  - `what`: short phrase naming what is being attempted.
- `holding_checks`: array (empty `[]` if none—and `[]` is normal for most rounds) of residents met with a **sharp, sudden, or intense physical jolt or pull** this round strong enough that their body might act on impulse before their mind chooses. Do **not** call for a holding check over ordinary curiosity, ambient hums, slow strangeness, mild eeriness, a strange step that took someone off the map, or another resident's harmless comic mishap (a tumble, slip, or awkward splash stays funny, never a nerve check):
  - `resident`: resident slug.
  - `applies`: exact `nerve` or condition exception phrases from their sheet, if any bear (`[]` if none).
  - `mood_bears`: `"helps"`, `"gets_in_the_way"` or `"neither"`, as above, for keeping steady through this jolt.
  - `touched`: short phrase naming what aspect of their sheet, body, or senses the moment touched.
  - `what`: short phrase naming the sudden jolt or pull that caught them off guard.
- `exchanges`: array (empty `[]` if none) of direct turn-taking interactions among **two or more residents in the same place**—either turning directly toward one another (a pair or a trio sharing a moment, including a brief brush or greeting as a traveller passes through) OR investigating/reacting to the same happening or object together:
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
