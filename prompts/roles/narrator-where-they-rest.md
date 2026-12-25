Here is what **{name}** has just done, in {name}'s own words and in the order it happened. When it began, {name} was at **{place}**.

Look for the lines a body can cross: a doorway, a threshold, a sill, the skin of the water, a shore, the mouth of a crevice. There is one place on this side of it and another on that side. Floorboards slid over, or a companion leaned on, are only what the body touched along the way.

Go by the words themselves. A body that turns toward a door, or moves toward it, is still on this side. A body that has passed the threshold, broken the surface, or come ashore is already on the other.

Return JSON with:

- `crossings`: each such line these words bring {name} up to or across, in order; or `[]` when there is none, which is often. Each holds:
  - `what`: the doorway, sill, surface or shore, in a few plain words.
  - `their_words`: the words that tell it, copied exactly.
  - `kind`: `"a way through"` for a doorway, threshold, sill or gap; `"the skin of the water"` for going into or out of it; `"a shore"`; or `"only touched"` for a floor, a desk, a companion, or anything else with no other side to it.
  - `how_far`: `"across"` when {name}'s body is on the other side of it by the time the words end, or `"toward"` when {name} is still on the way.

Write in English. Return only valid JSON.
