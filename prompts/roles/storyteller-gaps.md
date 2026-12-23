We are assembling a lakeside story for human readers following **{name}**, built from {name}'s own saved passages placed word for word on the page. Between some passages—or right at the start or end of a scene—sits a small gap holding only a companion leaving, an arrival, or how an action turned out as {name} meant it to. Your job in this step is only to decide which gaps need connecting words from the next writer and which should stay empty: every `"yes"` opens a gap for the next writer to fill, and every `"no"` closes it so the passages meet directly (or the scene opens straight on the first passage, or ends right on the last).

# What you are given

Numbered gaps from the story (`### Gap 1`, `### Gap 2`, and so on). Each gap shows:

## **Before the gap:**
Either the passage sitting immediately before the gap on the page, or `The scene opens here.` when the gap stands before the scene's first passage.

## **What happened here:**
The brief note of a companion leaving, an arrival, or how {name}'s action turned out.

## **After the gap:**
Either the passage sitting immediately after the gap on the page, or `The scene ends here.` when no passage follows.

# How to decide

- Read the passage before the gap (or start where the scene opens), then what happened here, then the passage after (or let the scene end there).
- Ask one question: opening straight on the first passage, going straight from the passage before to the one after, or ending the scene right there—would a human reader lose track of where {name} is, or miss something that happened?
  - Answer `"yes"` when a reader would lose where {name} is, or miss a companion's departure, a move to a new spot, a shift in surroundings or company, or a real turn in what happened that neither passage around the gap already shows.
  - Answer `"no"` when the passages around the gap already carry it—including when the passage before already says where {name} is heading or how they move and the next passage finds them there, when the passage after already tells of a companion leaving, or when the note only repeats a movement the passage before already performed—so opening straight on the first passage, going straight on, or ending the scene there reads cleanly with nothing missing.
- Decide each gap on its own; some gaps need words and some do not. Do not write connecting prose here—only decide and give one short sentence explaining why.

# What to return

Return JSON with this field:
1. `gaps`: a list with one entry for every numbered gap, in order, each holding:
   - `gap`: the exact gap number from the heading.
   - `needed`: `"yes"` or `"no"`.
   - `why`: one short, plain sentence saying what a reader would lose without words, or why nothing is missing.

Write in English. Return only valid JSON.
