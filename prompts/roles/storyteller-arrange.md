We are making a story of this lakeside for human readers, built around **{name}**'s own saved words placed word for word onto the page. This step arranges the kept moments of **one night** into scenes, choosing only the passages that carry the night so it reads as a scene and not a record. The next writer will receive each scene with your `placed_ids` already set on the page untouched, and will write only the connecting lines around the gaps using your `fold_in_ids`.

# What you are given

The kept moments of this night, in order. Every line inside them starts with its ID and a mark in brackets saying which of these four kinds it is.

## "{name}'s words, in the moment (present tense)"
Live words {name} lived in the moment, marked as present tense; place only the IDs that carry the scene in `"present"` scenes to sit word for word on the page, and leave the rest out.

## "{name}'s words, looking back (past tense)"
Words {name} wrote looking back afterward, marked as past tense; when journal passages are kept, place only what the night's own passages have not already told in a separate `"past"` scene, never mixed with present-tense passages.

## "{name}'s attempt, went another way"
Passages marked as an attempt that went another way; leave these IDs out of `placed_ids` and fold in the Narrator line showing how it turned out instead.

## "Narrator line"
Visible companion gestures, sensory arrivals, and outcomes: place lines marked "can be placed or folded in" into `placed_ids` when a companion's beat belongs directly on the page and no placed passage already covers it, or into `fold_in_ids` when it belongs inside the connecting text; put lines marked "fold in only" in `fold_in_ids` only when the connecting text needs them.

## What was stirring under a moment
Below certain moments, what {name}'s own words there do not tell you: a small habit close by, something {name} took for what it was not, without ever knowing, or how the moment was meant to be told. Place the passages that let a reader feel it. These lines have no ID, and none of them goes onto the page.

# How to arrange

- **Walk through the kept moments passage by passage.** Most rounds hold scaffolding around one real beat; letting the extras go turns a night's record into a scene.
  - **Place a passage** when it brings something the page does not already have: a fresh image, metaphor, or sensory turn only {name} would notice; a real shift in what {name} does, where they move, or how they meet a companion; a turn in mood or attention that shifts the scene; or a physical detail, movement, or state that first begins there and is picked up, deepened, or answered by a later placed passage.
  - **Leave a passage out** when the passage beside it already carries the beat: a reaction or body-state line that only restates the feeling or posture already clear in {name}'s action or reading right beside it; a repeated round of watching or waiting on the same detail with no real change; or a Narrator line whose gesture or sensation {name}'s own placed passage already covers (leave it out of both `placed_ids` and `fold_in_ids`; fold a Narrator line in only for an arrival, a parting, an outcome of an attempt that went another way, or a companion's move no placed passage covers).
- Group this night's passages into **1 to 3 scenes** in chronological order: one or two `"present"` scenes for the night as it unfolds, plus one `"past"` scene only when journal passages are kept. A single scene can hold several moments; begin a new scene only for a real break in place, time, or company.
- **Keep every kept moment in the night.** Every kept moment must reach a scene through at least one of its passages (in `placed_ids` or `fold_in_ids`), so nothing kept from this night is dropped. Only a journal moment may be left out, when all of it tells the night again.
- **Let a wondering stay with what raised it.** A guess, theory, or question—a mistaken one too—belongs on the page beside the thing that set it off. Let one go only when it leads nowhere: nothing after it takes it up, and losing it costs the page neither a glimpse of how {name} thinks nor a loose thread worth leaving in the dark. Name each one in `wonderings_let_go`.
- **Trim journal retellings.** A journal passage right after the night it looks back on often tells that night again. In the `"past"` scene, place only what the night's own passages have not already told—an afterthought, what lingered, or a turn in hindsight—leaving out lines that simply replay the night.
- Keep placed passages in their original order, use each ID at most once, and leave interrupted attempts out of `placed_ids` (folding their outcomes into `fold_in_ids` so the next writer can weave the reach and what met it together).
- Use `"brief_bridge"` when a quiet stretch or crossing needs only a short span with few or no placed passages.
- **Give the strongest moments room to land—only where the kept material carries them:** if this night's kept moments offer an opening line only {name} could have lived, let the opening scene begin directly on it; if two moments share a detail that returns changed, let a scene break give the return space; if a short concrete passage touches the scene and steps sideways rather than summing it up, let it sit at the close. A night works fine when the notes hold none of these—never break chronological order to force one.

# What to return

Return JSON with these fields:
1. `wonderings_let_go` (when it is asked for): the wonderings that lead nowhere, each with its `id` and, in a few words, `why` the page is better without it; `[]` when they all earn their place. Leave these out of every scene.
2. `scenes`: a list of 1 to 3 scene objects in chronological order (1 or 2 `"present"` scenes for the night, plus 1 `"past"` scene only when journal passages are kept), each holding:
   - `tense`: `"present"` (for passages marked "in the moment") or `"past"` (for passages marked "looking back").
   - `shape`: `"full_scene"` or `"brief_bridge"`.
   - `placed_ids`: ordered list of IDs whose marks allow them to be placed, to set word for word onto the page in this scene (may be `[]` for a `brief_bridge` or an interrupted-attempt scene), matching the scene's `tense`.
   - `fold_in_ids`: list of IDs marked "Narrator line" whose events the next writer should weave into the connecting lines of this scene, or `[]` if none.

Write in English. Return only valid JSON.
