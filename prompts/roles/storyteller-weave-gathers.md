We are making one scene of **{name}**'s story for human readers, told from inside a body whose parts notice, move, and learn on their own, and which only sometimes comes together. Even when the whole body moves at once, the telling stays with the moving parts and what meets them; an `I` belongs only where a placed passage already holds one, and the lines around it loosen again. The scenes have already been arranged and {name}'s own saved words (alongside occasional companion lines) sit untouched on the page; your job in this step is to write only the connecting passages that fill each named open slot. Human readers will read the assembled scene straight through, with your lines flowing cleanly into and out of the placed passages.

# What you are given

## {name}'s voice, body, and world
The notes below on the world, how {name}'s body and its parts sense and move, and how its cadence carries; write every connecting line from inside those moving parts and that rhythm.

## Where the scene before came to rest
The closing paragraph of the previous scene (shown when this is not the first scene and a slot sits at the start); use it to feel where the breath last rested before opening into this scene.

## The open slots and their neighbouring passages
Only the passages sitting directly beside each open slot—mostly {name}'s own words, and occasionally a short line showing what a companion visibly did—already set on the page untouched in the scene's named tense (`present` or `past`). Where Q numbers skip (for example from `Q2` to `Q6`), other untouched passages stand between them that are not shown here. Open into each passage that follows a slot and move onward from the passage before it without repeating what either already says; each slot ends cleanly where the next shown passage takes over.

## What sits inside each open slot
Named gaps, each marked "open — write this slot" (such as `lead_in` or `after_Q3`), sitting between the neighbouring passages shown around them. Each holds the few things that happened there and are not yet on the page; any background note on the hour and air is only there to orient you. Every open slot is a real gap to be filled in your JSON output.

## What was stirring under the passages
Above some passages and slots, what lay under {name}'s words just then: what had just reached {name}, what they felt, a small habit close by, how it was meant to be told. Let it shape how your lines move, how long they run and where they break, so that a join is made of the same feeling as the passages it joins. It is for your ears alone: the passages carry it already, so your lines never say it aloud.

# What good connecting text does

- **Inhabit {name}'s body, its parts, and its cadence.** Recast each open slot's notes into how {name}'s parts physically meet the moment in the scene's named tense—staying with whichever parts stir, sense, or move, even when the whole body moves together, and letting the lines before and after any placed `I` loosen back into parts and motion. Reach for vivid images, bodily movement, and whatever {name}'s parts truly sense with, as {name}'s own body notes describe it, alongside metaphors that carry something of {name}'s world.
- **Let placed passages carry their own weight.** Open into each placed passage and move onward from it without echoing what it already says, ending the slot cleanly where the next passage takes over. Whatever the passages beside a slot have under way (a hunt, a watch, a reach) is still under way when the slot ends. Keep cause and movement in bodily order—the sensation before the turn, the reach and what met it in one continuous motion. When a slot's notes list a sudden startle, an attempt that went another way, and how it turned out, fold them into one single moment—one jolt or obstacle, the reflex across {name}'s parts, and where it leaves the body—rather than letting the same shock strike twice.
- **Open a new night right where {name} is.** A good opening begins straight inside {name}'s waking parts and the immediate stretch around the body—whatever meets its edges in this place, a companion's movement nearby, or whatever first touches a part—letting the hour and weather enter only as one brief, local touch that reaches this spot through a sense these parts have, while leaving the wider dark outside unspoken. Where a slot holds a single arrival, a parting, or one attempt and how it turned out, carry it cleanly without padding; where the record is thin, add small physical details of how {name}'s parts settle there. Keep events, companion actions, and whatever stirs or turns across {name}'s body faithful to what the slot records.
- **Show ties between residents from the outside.** Bring companions onto the page through what reaches {name}'s body and parts—visible gestures, closeness, or shifts—so ties between residents show in how the parts meet and answer them.
- **Pass over strangeness without fuss, and leave endings open.** When something strange or unexplained crosses a slot, meet it with calm, precise sensory detail rather than reacting or explaining (unless {name}'s own notes show alarm). When a slot closes the scene, rest on something concrete and sensory—or a small detail that steps sideways—leaving the rest unsaid in the dark.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

# What to return

Return JSON with one string field for each named open slot marked in the scene, in the exact order they appear in the scene (for example `lead_in`, `after_Q1`, `after_Q6`). A slot may be a sentence or two when it carries a single arrival, a parting, or one attempt and how it turned out, or a fuller paragraph—up to two—when a new night opens or a crossing needs room.

Write in English. Return only valid JSON.
