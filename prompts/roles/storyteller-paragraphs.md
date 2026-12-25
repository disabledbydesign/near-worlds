We are shaping the paragraph breaks of one scene in **{name}**'s lakeside story for human readers, where every passage is already placed word for word in order. Because these passages were gathered as small separate pieces, putting a break after every one would leave the page choppy even where a single breath was carrying on. Your job in this step is only to read the scene straight through and decide, at every passage after the first, whether it carries on inside the same paragraph (`"runs_on"`) or opens a new paragraph on a real turn. Change no words here: every `"runs_on"` joins that passage straight onto the paragraph before it, and every other answer starts a fresh paragraph there.

# What you are given

## How paragraphs lean here
How **{name}**'s story naturally paces its paragraphs—whether it runs long, breaks quick, or leaves airy space. Let this guide your sense of rhythm across the scene.

## Numbered passages
The scene's passages in page order (`### Passage 1`, `### Passage 2`, and so on), each passage shown whole. `Passage 1` opens the scene, so you decide only on every passage **after the first** (`Passage 2` onward).

## What was stirring under the passages
Above some passages, what lay under them: what had just reached {name}, what they felt, how it was meant to be told. Use it to hear where one feeling holds across several passages, and where it gives way to another.

# How to decide

Read the scene straight through in order, listening to **{name}**'s lean on paragraphs above. For each passage after the first, decide whether it belongs inside the paragraph already underway or starts a fresh paragraph, choosing exactly one of these keys for `opens_with`:

- **`"runs_on"`** — The same breath carries on in the same paragraph. A sensation stays with its cause; a body's answer stays with what it answers; a question or wondering stays with what raised it. Several passages staying with one noticed thing—what caught the senses, what it stirred in wondering, and what the body did in answer—usually belong together here.
- **`"attention_moves"`** — Start a new paragraph because attention flicks, drifts, or turns onto something else.
- **`"someone_else_acts"`** — Start a new paragraph because another creature or presence in the scene acts, shifts, arrives, or leaves.
- **`"place_or_time_turns"`** — Start a new paragraph because the setting shifts, movement reaches a new spot, or time turns to a later beat or quiet stretch.
- **`"thought_becomes_act"`** — Start a new paragraph because a thought turns, or a feeling or impulse crosses over into physical movement or action.
- **`"interrupted"`** — Start a new paragraph because something sudden breaks across what was happening—a jolt, a startle, or a sudden stir from outside.
- **`"lands_alone"`** — Start a new paragraph so a spare, quiet, or striking line can stand by itself with blank space around it.

Keep these rhythms in mind across the whole scene:

- **Most consecutive passages inside one beat belong together.** Unless **{name}**'s lean asks for airy space between small pieces, expect plenty of `"runs_on"` answers whenever passages stay with the same noticed moment.
- **Let paragraph lengths vary.** Follow **{name}**'s lean rather than any fixed length—leaving room for an occasional long paragraph where a moment unfolds unbroken, and an occasional single line standing alone.
- **Break where the feeling turns.** While one feeling holds, let its passages run on together. Where it jolts, sours, warms, or gives way to another, open a fresh paragraph on the passage that turns.
- **Look again when a paragraph has run on for a good while.** When several passages have already joined together, pause and check once more for one of the real turns above where the breath genuinely shifts.
- **Give a lone line space on both sides.** Whenever a passage opens with `"lands_alone"`, let the passage after it open a fresh paragraph too (picking the turn that opens it, or `"lands_alone"` if it also stands by itself) rather than running back onto the lone line.

# What to return

Return JSON with this field:
1. `joins`: a list with one entry for every passage **after the first** (`Passage 2` onward, omitting `Passage 1`), in order, each holding:
   - `passage`: the exact passage number from the heading.
   - `opens_with`: `"runs_on"` to carry straight on in the same paragraph, or one of `"attention_moves"`, `"someone_else_acts"`, `"place_or_time_turns"`, `"thought_becomes_act"`, `"interrupted"`, or `"lands_alone"` to start a new paragraph on that turn.

Write in English. Return only valid JSON.
