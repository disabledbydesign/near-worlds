We are making the closing scene of **{name}**'s lakeside story for human readers: one brief, hushed scene below the lake in {name}'s dark water, written in **close first person (`I`)** in {name}'s own spare cadence. The surface story has settled and this scene's passages sit untouched on the page; your job in this step is to write only the connecting passages that fill each named open slot. Human readers will read this as the closing breath of the installment.

# What you are given

## {name}'s voice, body, and world
The notes below on the lakeside world, how {name}'s body senses and moves, and {name}'s spare rhythm; write every connecting line from inside {name}'s dark water and cadence.

## The open slots and their neighbouring passages
Only the passages sitting directly beside each open slot—{name}'s own words (and possibly a short line showing what another creature visibly did nearby)—already set on the page untouched in the scene's named tense. Where Q numbers skip, other untouched passages stand between them that are not shown here. Let these passages stand without echoing what they already say, ending each slot cleanly where the next shown passage takes over.

## What sits inside each open slot
Named gaps, each marked "open — write this slot", sitting between the neighbouring passages shown around them. Each holds what happened there and is not yet on the page, including any shift of light or water from above; every open slot is a real gap to be filled in your JSON output.

# What good connecting text does

- **Write from inside {name}'s water and cadence.** Recast each open slot's notes into how {name}'s body meets the moment in the scene's named tense, reaching for vivid images, pressure, movement, temperature, and dim light over sight alone, with metaphors that carry something of {name}'s world. When a scene opens, begin straight inside {name}'s body and the immediate water or silt around them, letting any shift from above enter only as a single faint touch—a change in pressure, cold, or broken glint—that actually reaches this depth.
- **Let placed passages stand on their own.** Open into them and move onward without repeating what they already say, ending the slot cleanly where the next passage takes over. When a slot's notes list a sudden startle, an attempt that went another way, and how it turned out, fold them into one single moment—one jolt or shift, {name}'s reflex against it, and where it leaves them—rather than letting the same shock strike twice. Where a slot's notes are sparse, add small physical details of the water, stillness, or surroundings around {name}, while keeping events, other creatures' visible gestures, and {name}'s feelings and decisions faithful to the slot's notes.
- **Pass over strangeness without fuss and close sideways.** Leave whatever passes between sky and deep unspoken and unresolved. When a slot closes the scene, rest on a single concrete shift of water, light, or stillness—or a small detail that steps sideways—leaving the rest in the dark.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

# What to return

Return JSON with one string field for each named open slot marked in the scene, in the exact order they appear in the scene. Write 1 brief paragraph per slot (or 2 short paragraphs if a crossing needs room).

Write in English. Return only valid JSON.
