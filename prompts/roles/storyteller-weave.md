We are making one scene of **{name}**'s lakeside story for human readers, told in **close first person (`I`)** from inside {name}'s body and senses. The scenes have already been arranged and {name}'s own saved words (alongside occasional companion lines) sit untouched on the page; your job in this step is to write only the connecting passages that fill each named open slot. Human readers will read the assembled scene straight through, with your lines flowing cleanly into and out of the placed passages.

# What you are given

## {name}'s voice, body, and world
The notes below on the lakeside world, how {name}'s body senses and moves, and how {name}'s voice carries; write every connecting line through this body and rhythm, never from outside it.

## Where the scene before came to rest
The closing paragraph of the previous scene (shown when this is not the first scene); use it to feel where the breath last rested before opening into this scene.

## The scene, with its passages already in place
The chosen passages—mostly {name}'s own words, and occasionally a short line showing what a companion visibly did—already set on the page untouched in the scene's named tense (`present` or `past`); open into them and move onward from them without repeating what they already say.

## The open slots, inside the scene
Named gaps, each marked "open — write this slot" (such as `lead_in` or `after_Q3`), sitting where they fall among the placed passages. Each holds the few things that happened there and are not yet on the page; any background note on the hour and air is only there to orient you. Every open slot is a real gap to be filled in your JSON output.

# What good connecting text does

- **Inhabit {name}'s body and voice.** Recast each open slot's notes into how {name} physically meets the moment in the scene's named tense, reaching for vivid images, bodily movement, and senses beyond sight (scent, touch, warmth, pressure, sound) alongside metaphors that carry something of {name}'s world.
- **Let placed passages carry their own weight.** Open into each placed passage and move onward from it without echoing what it already says, keeping cause and movement in bodily order—the sensation before the turn, the reach and what met it in one continuous motion.
- **Open a new evening right where {name} sits.** A good opening begins straight inside {name}'s body and the immediate corner around them—the floorboards, stone, grass, or water beneath them, a companion's movement nearby, or whatever first catches their senses—letting the hour and air enter only as one brief, local touch that reaches this spot (a cool draft, pale light across glass, dampness on wood, a single scent on the air) while leaving the wider dark outside unspoken. Where a slot holds a single arrival, a parting, or one attempt and how it turned out, carry it cleanly without padding; where the record is thin, add small physical details of how {name} settles there. Keep events, companion actions, and {name}'s feelings and decisions faithful to what the slot records.
- **Show ties between residents from the outside.** Bring companions onto the page through what {name} catches with their own senses—visible gestures, closeness, or shifts—so ties between residents show in how {name} notices them.
- **Pass over strangeness without fuss, and leave endings open.** When something strange or unexplained crosses a slot, meet it with calm, precise sensory detail rather than reacting or explaining (unless {name}'s own notes show alarm). When a slot closes the scene, rest on something concrete and sensory—or a small detail that steps sideways—leaving the rest unsaid in the dark.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

# What to return

Return JSON with one string field for each named open slot marked in the scene, in the exact order they appear in the scene (for example `lead_in`, `after_Q1`, `after_Q6`). A slot may be a sentence or two when it carries a single arrival, a parting, or one attempt and how it turned out, or a fuller paragraph—up to two—when a new evening opens or a crossing needs room.

Write in English. Return only valid JSON.
