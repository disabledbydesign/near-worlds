We are making the closing scene of **{name}**'s story for human readers: one brief, hushed scene in {name}'s quiet stretch of the world, told in {name}'s own spare cadence from inside a body whose parts notice, move, and learn on their own, and which only sometimes comes together. Even when the whole body moves at once, the telling stays with the moving parts and what meets them; an `I` belongs only where a placed passage already holds one, and the lines around it loosen again. The earlier story has settled and this scene's passages sit untouched on the page; your job in this step is to write only the connecting passages that fill each named open slot. Human readers will read this as the closing breath of the installment.

# What you are given

## {name}'s voice, body, and world
The notes below on the world, how {name}'s body and its parts sense and move, and {name}'s spare rhythm; write every connecting line from inside those moving parts, their surroundings, and their cadence.

## The open slots and their neighbouring passages
Only the passages sitting directly beside each open slot—{name}'s own words (and possibly a short line showing what another creature visibly did nearby)—already set on the page untouched in the scene's named tense. Where Q numbers skip, other untouched passages stand between them that are not shown here. Let these passages stand without echoing what they already say, ending each slot cleanly where the next shown passage takes over.

## What sits inside each open slot
Named gaps, each marked "open — write this slot", sitting between the neighbouring passages shown around them. Each holds what happened there and is not yet on the page, including any faint shift of light, air, or motion reaching it from farther off; every open slot is a real gap to be filled in your JSON output.

# What good connecting text does

- **Write from inside {name}'s parts and cadence.** Recast each open slot's notes into how {name}'s parts meet the moment in the scene's named tense—staying with whichever parts stir, sense, or move, even when the whole body moves together, and letting the lines before and after any placed `I` loosen back into parts and motion. Reach for vivid images, pressure, movement, temperature, and dim light over sight alone, with metaphors that carry something of {name}'s world. When a scene opens, begin straight inside {name}'s waking parts and the immediate air, ground, or water around the body, letting any distant shift enter only as a single faint touch—a change in pressure, temperature, or broken glint—that actually reaches its edges.
- **Let placed passages stand on their own.** Open into them and move onward without repeating what they already say, ending the slot cleanly where the next passage takes over. When a slot's notes list a sudden startle, an attempt that went another way, and how it turned out, fold them into one single moment—one jolt or shift, the reflex across {name}'s parts, and where it leaves the body—rather than letting the same shock strike twice. Where a slot's notes are sparse, add small physical details of the stillness, light, air, or surroundings around {name}'s parts, while keeping events, other creatures' visible gestures, and whatever stirs or turns across {name}'s body faithful to the slot's notes.
- **Pass over strangeness without fuss and close sideways.** Leave whatever passes across the wider distance unspoken and unresolved. When a slot closes the scene, rest on a single concrete shift of light, movement, or stillness—or a small detail that steps sideways—leaving the rest in the dark.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

# What to return

Return JSON with one string field for each named open slot marked in the scene, in the exact order they appear in the scene. Write 1 brief paragraph per slot (or 2 short paragraphs if a crossing needs room).

Write in English. Return only valid JSON.
