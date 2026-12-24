We are assembling a lakeside story for human readers, told by **{name}** out of {name}'s own saved evenings. The page is laid out below, and beside it lie the passages that were left off. Most were left off for good reason: the evening was long, and the page already tells it. Now and then one of them is the only place where something lives. Your job is to find those.

Read the page through once, the way a reader would, knowing nothing else. Then take up each passage that was left off and turn it over.

Return JSON with one entry in `passages` for every numbered passage, in order:

- `number`: the passage's number.
- `what_it_holds`: in a few plain words, the one thing this passage gives that matters most.
- `kind`: what sort of thing that is.
  - `a_wondering`: an edge or a part leaning toward something it does not know.
  - `how_another_creature_seems`: how somebody else reached this body just then: by light, by wake, by touch.
  - `a_mood_shaping_an_act`: a feeling somewhere in the body that changes how it moves.
  - `a_move_or_a_change`: somebody or something goes from one spot to another, or is no longer as it was.
  - `someone_met_or_arriving`: the first a reader would see of a creature, a place or a strange thing.
  - `why_something_happens`: the cause of something that is on the page.
  - `nothing_more`: it is more of what the evening was already full of.
- `page_already_has_it`: `"yes"` when a reader of the page alone would already know this, in any words. `"no"` when they would never learn it.
- `in_voice`: only for a Narrator's line that holds something the page does not have. Tell that same moment in one or two lines of this body's own telling, out of the edges, the water, the light and what touches where. No "I" gathers in it, and there is nothing in it that the line does not say. Otherwise `null`.

Write in English. Return only valid JSON.
