This paragraph from **{name}**'s story has run on for a good while. That can be just right: a long breath, one thing noticed from every side. Or there may be a turn inside it that slipped past the first reading.

Read it straight through once more. For every passage after the first, say whether the same breath carries on or something really turns there. Change no words. If it holds together, let it stay whole.

Above some passages you may find what was stirring under them. It shows where one feeling holds, and where it gives way to another.

Return JSON with one entry in `joins` for every passage after the first, in order:

- `passage`: the passage's number.
- `opens_with`: one of these.
  - `runs_on`: the same breath carries on.
  - `attention_moves`: attention flicks or drifts onto something else.
  - `someone_else_acts`: another creature or presence does something.
  - `place_or_time_turns`: the spot changes, or it is later now.
  - `thought_becomes_act`: a thought turns, or a feeling becomes something the body does.
  - `interrupted`: something breaks in.
  - `lands_alone`: this line wants quiet on both sides of it.

Write in English. Return only valid JSON.
