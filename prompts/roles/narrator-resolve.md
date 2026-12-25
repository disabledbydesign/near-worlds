Every requested die has been rolled, along with how each active happening turns this round. Read the exact roll outcomes above and resolve this round cleanly, honoring every roll faithfully (including critical successes, critical failures, and failed Holding reactions).

Remember: frame each resident's `outcome` strictly through what *their* senses can perceive, keep `visible_activity` strictly outward (never private thoughts), preserve ambiguity, and deepen mysteries without answering them.

**Movement, journeys, and being somewhere else:**
- When a resident's movement line above names the place this round's step reaches, ordinary unblocked travel lands cleanly at that place (`new_place`). Hold them at their current place only if a failed roll, a failed Holding jolt, or an exchange where they lingered actually stopped them.
- When a resident is passing through an intermediate place on a longer journey, frame `outcome` as stepping out into that stretch along the way—letting its air, ground, water, or company meet them without pretending they have already reached their final destination. Tell the resident only what reaches their senses, without revealing canonical names of places they do not know.
- When a resident's turn was already taken up above—or while they are somewhere off the map (`somewhere_else`)—carry the round onward cleanly from what met them there, keeping any strangeness damp, dusk-lit, tactile, and unanswered; whenever they head back toward a place or direction, let them step cleanly onto the lakeside again.

Return JSON with:

- `outcomes`: one object per active resident:
  - `resident`: resident slug.
  - `new_place`: exact place name where they end this round (the place this round's step reached when an unblocked move or journey step succeeded, their current place when staying or held back, or `"somewhere_else"` only while they remain off the map).
  - `outcome`: 2–3 sentences written consistently in **second person (`You...`)** describing what came of their action, framed strictly from their own sensory perspective (and honoring how any Exchange actually ended—never contradicting a resident who pulled away or fled). A thing they haven't found yet stays what it is to them: a whistle from beyond the door, a warmth with nobody behind it. Its name, and what it is made of, wait in the dark until their own eyes, paws or arms have come upon it. Stay with what the world and their own chosen action do **to** their body—contact, pressure, warmth, cold, wetness, sound, being nudged, lifted, or soaked—leaving how their body reacts, what they feel, and what they make of it entirely to the resident.
  - `holding_reaction`: `null` unless they failed a Holding roll (`reaction`); if they failed, an object with `reaction` (1–2 sentences describing strictly the sudden physical jolt, rush, pressure, or sensory shock that hit their body before they could steady themselves—leaving how their body startles and what they feel for the resident to play) and `touched` (short phrase naming what it touched).
    When a resident **held** a Holding roll (`held`), the moment passes cleanly without rattling them—leave `holding_reaction: null` and keep `outcome` free of lingering threat, dread, or unease.
  - `visible_activity`: 1 concise sentence describing *only* what another resident in `new_place` would visibly see them doing (no inner thoughts or intentions).
  - `conditions_add`: conditions that arise from this resident's experience, or `[]`. A condition is a temporary circumstance, bodily state, environmental factor, or feeling grounded strictly in what actually happened and what the resident's own reply expressed (whether soaked, chilled, absorbed, emboldened, playful, or unsettled)—never impose an emotional state the resident did not show. Give each a concise `name`, an in-world `frame` the resident can play from, `good_at` and `poor_at` (a string describing when each applies, or `null`; at least one must apply), and `future_episodes` (a nonnegative integer, 0 for this episode only, otherwise how many later episodes in which this resident plays). You may draw on any name listed under `### Standing conditions you may draw on` (any `frame`, `good_at`, or `poor_at` left empty takes that condition's standing wording, or you may customize `frame` to name a specific companion or place) or create a fitting condition of your own. Do not impose an understanding the resident could not have reached; conditions do not dictate their choices. A passing feeling need not become a condition.
    - When a non-distress condition fits (always grounded in what happened, and for any feeling, only when the resident's own reply expressed it):
      - a natural 20 (`critical success`) or *"works, with something extra"* can leave a resident `charmed`, `giddy`, or `emboldened`;
      - a harmless comic natural 1 (`critical failure`) can leave a light-hearted resident `giddy` or `tickled` rather than `shaken`;
      - curling into warmth, lingering in stillness, or finishing a small routine can leave a resident `warmed`, `at_ease`, or `sated`;
      - staying absorbed in one texture, curio, or detail over several rounds can leave a resident `absorbed`;
      - a warm exchange or a place that keeps drawing them back can leave a resident `fond` or `drawn_to` (name the companion or place inside `frame`, and set `future_episodes` if it carries past tonight).
  - `conditions_clear`: IDs of active conditions added during **this** episode that have ended, or `[]`. Find the IDs and frames in `### Active conditions`, using only IDs shown for this resident (never invent an ID). Never list any condition marked `"carried_from_earlier_episode": true`—conditions carried in from an earlier episode stay through this episode until their episode count runs out, so do not clear them or narrate them as gone tonight (a resident may still meet, steady themselves around, or carry them in their own way). A condition cleared now will not carry forward.

For example, if `condition-cat-01` was added earlier in **this** episode (not marked `"carried_from_earlier_episode": true`), the condition fields of their outcome might be:

```json
{"conditions_add": [{"name": "charmed", "frame": "Something small and lovely caught you cleanly, leaving a bright, attentive wonder that makes you want to look closer rather than pull back.", "good_at": "meeting something strange with open attention", "poor_at": null, "future_episodes": 1}], "conditions_clear": ["condition-cat-01"]}
```
- `room_events`: array (empty `[]` if nothing notable happened in the open) of `{ "place": exact_place, "event": 1 concise outward sentence }` capturing any striking visible moment that anyone awake in that place would witness in real time (for example, someone curling into a warm patch of light, a playful paw-tap sending a pebble skittering across the planks, an ink ribbon stretching to mirror a drifting moth, or a resident suddenly blanching pale and jetting back). Never include private thoughts.
- `movements`: array of short, plain notes for every creature, object, or phenomenon that shifted its spot or perch *within* a place this round (empty `[]` if everyone and everything stayed put), so whoever tells this evening later knows how each one got from here to there. Each holds:
  - `who_or_what`: the resident, companion, object, or phenomenon that moved, by name.
  - `place`: exact place where it happened.
  - `from_where`: the spot they started from, in a few words.
  - `to_where`: the spot where they came to rest, in a few words.
  - `how`: one brief bodily phrase for the way they went.
  - `now_beside`: who or what is right next to them now, or `null`.
- `happening_updates`: one object per active happening:
  - `name`: exact happening name.
  - `still_active`: match the rolled turn effect above (`false` when the rolled turn is `fades`, otherwise `true`).
  - `sensed_by_place`: array of `{ "from": place_or_reach, "what": full_text, "edge": edge_text }` covering the exact places or shared reaches (`sky`, `lake_surface`, `deep_water`, `woodland_air`, `freshwater`) listed in that happening's rolled turn effect above. Shared reaches carry automatically across open places, and `hides` holds sensing to its faint `edge`—your job is to write fresh, concrete sensory text (`what` and `edge`) matching how the rolled turn reshaped it (whether eerie, warm, playful, ordinary, stubborn, or inviting).
- `went_against`: nearly always `[]`. Only for a moment above that went against how one thing ordinarily leads to another here: an effect with nothing behind it, a cause whose effect never came, or one that came too early, too late, or somewhere else. A thing merely odd, lovely, faint, or not yet known to somebody stays out of it, and so do a step that failed and a creature being strange. Tell only what already happened this round; never add a wonder to fill this. Each holds `place` (exact place), `ordinarily` (one plain sentence: what follows from such a thing on any other evening) and `instead` (one plain outward sentence: what happened).
{resident_happening_views_clause}- `scene_summary`: 2–3 sentences of quiet, atmospheric narrative summarizing this round for the episode transcript.
- `episode_settled`: `true` if the episode's rhythms have naturally settled into a quiet resting point (and at least 2 rounds have played, and nobody is still actively stepping through an intermediate place on a journey), otherwise `false`.
- `settled_reason`: brief 1-sentence note on why the episode continues or settles.
