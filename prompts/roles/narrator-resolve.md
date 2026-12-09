Code has rolled every requested die and rolled how each active happening turns. Read the exact roll outcomes above and resolve this round cleanly, honoring every roll faithfully (including critical successes, critical failures, and failed Holding reactions).

Remember: frame each resident's `outcome` strictly through what *their* senses can perceive, keep `visible_activity` strictly outward (never private thoughts), preserve ambiguity, and deepen mysteries without answering them.

Return JSON with:

- `outcomes`: one object per active resident:
  - `resident`: resident slug.
  - `new_place`: exact place name where they end this round (their `move_to` if a move succeeded, otherwise their current place).
  - `outcome`: 2–3 sentences written consistently in **second person (`You...`)** describing what came of their action, framed strictly from their own sensory perspective (and honoring how any Exchange actually ended—never contradicting a resident who pulled away or fled).
  - `holding_reaction`: `null` unless they failed a Holding roll (`reaction`); if they failed, an object with `reaction` (1–2 sentences of their involuntary body reaction before they could choose) and `touched` (short phrase naming what it touched).
  - `visible_activity`: 1 concise sentence describing *only* what another resident in `new_place` would visibly see them doing (no inner thoughts or intentions).
  - `conditions_add`: array of condition names to add from `["soaked", "shaken"]` (empty `[]` if none).
  - `conditions_clear`: array of active condition names that clearly ended (empty `[]` if none).
- `room_events`: array (empty `[]` if nothing notable happened in the open) of `{ "place": exact_place, "event": 1 concise outward sentence }` capturing any striking visible moment that anyone awake in that place would witness in real time (for example, a resident suddenly blanching ghostly pale and knotting their arms, someone darting away into the reeds, or an ink ribbon flowing across the floorboards). Never include private thoughts.
- `happening_updates`: one object per active happening:
  - `name`: exact happening name.
  - `still_active`: `false` if its rolled turn settled/faded it out for this episode, otherwise `true`.
  - `sensed_by_place`: array of `{ "from": place, "what": full_text, "edge": edge_text }` reflecting how the happening evolved this round (may stay unchanged if it waited).
- `scene_summary`: 2–3 sentences of quiet, atmospheric narrative summarizing this round for the episode transcript.
- `episode_settled`: `true` if the episode's rhythms have naturally settled into a quiet resting point (and at least 2 rounds have played), otherwise `false`.
- `settled_reason`: brief 1-sentence note on why the episode continues or settles.
