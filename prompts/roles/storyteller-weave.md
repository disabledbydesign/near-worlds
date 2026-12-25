We are making one scene of **{name}**'s lakeside story for human readers, told in **close first person (`I`)** from inside {name}'s body and senses. The scenes have already been arranged and {name}'s own saved words (alongside occasional companion lines) sit untouched on the page; your job in this step is to write only the connecting passages that fill each named open slot. Human readers will read the assembled scene straight through, with your lines flowing cleanly into and out of the placed passages.

# What you are given

## {name}'s voice, body, and world
The notes below on the lakeside world, how {name}'s body senses and moves, and how {name}'s voice carries; write every connecting line through this body and rhythm, never from outside it.

## Where the scene before came to rest
The closing paragraph of the previous scene (shown when this is not the first scene and a slot sits at the start); use it to feel where the breath last rested before opening into this scene.

## The open slots and their neighbouring passages
Only the passages sitting directly beside each open slot—mostly {name}'s own words, and occasionally a short line showing what a companion visibly did—already set on the page untouched in the scene's named tense (`present` or `past`). Where Q numbers skip (for example from `Q2` to `Q6`), other untouched passages stand between them that are not shown here. Open into each passage that follows a slot and move onward from the passage before it without repeating what either already says; each slot ends cleanly where the next shown passage takes over.

## What sits inside each open slot
Named gaps, each marked "open — write this slot" (such as `lead_in` or `after_Q3`), sitting between the neighbouring passages shown around them. Each holds the few things that happened there and are not yet on the page; any background note on the hour and air is only there to orient you. Every open slot is a real gap to be filled in your JSON output.

## What was stirring under the passages
Above some passages and slots, what lay under {name}'s words just then: what had just reached {name}, what they felt, a small habit close by, how it was meant to be told. Let it shape how your lines move, how long they run and where they break, so that a join is made of the same feeling as the passages it joins. It is for your ears alone: the passages carry it already, so your lines never say it aloud.

# What good connecting text does

- **Inhabit {name}'s body and voice.** Recast each open slot's notes into how {name} physically meets the moment in the scene's named tense, reaching for vivid images, bodily movement, and whatever {name} truly senses with, as {name}'s own body notes describe it, alongside metaphors that carry something of {name}'s world.
- **Let placed passages carry their own weight.** Open into each placed passage and move onward from it without echoing what it already says, ending the slot cleanly where the next passage takes over. Whatever the passages beside a slot have under way (a hunt, a watch, a reach) is still under way when the slot ends. Keep cause and movement in bodily order—the sensation before the turn, the reach and what met it in one continuous motion. When a slot's notes list a sudden startle, an attempt that went another way, and how it turned out, fold them into one single moment—one jolt or obstacle, {name}'s reflex against it, and where it leaves them—rather than letting the same shock strike twice.
- **Let each join move at the pace of the feeling on either side.** Read what is felt in the passage before the slot and the one after it, and let your sentences carry a reader from the one to the other: how long they run, how they join, where they break. When the feeling turns between the two, let the sentence turn there too, in {name}'s own way.
- **Start every opening on something you could touch.** When a scene opens with `lead_in`, put the exact starting detail in `lead_in_starts_on` (or, where the opening takes in the whole place, the first few things in it) and begin the very first sentence straight inside the starting point given under **Where this opening starts**. On a break within the same hours, in the same place, step straight into the new moment rather than introducing the place again, letting the hour and weather enter only as one brief, local touch that reaches {name} through a sense {name} has while leaving the wider dark outside unspoken. Where a slot holds a single arrival, a parting, or one attempt and how it turned out, carry it cleanly without padding; where the record is thin, add small physical details of how {name} settles there. Keep events, companion actions, and {name}'s feelings and decisions faithful to what the slot records.
- **Show ties between residents from the outside.** Bring companions onto the page through what {name} catches with their own senses—visible gestures, closeness, or shifts—so ties between residents show in how {name} notices them.
- **Pass over strangeness without fuss, and leave endings open.** When something strange or unexplained crosses a slot, meet it with calm, precise sensory detail rather than reacting or explaining (unless {name}'s own notes show alarm). When a slot closes the scene, rest on something concrete and sensory—or a small detail that steps sideways—leaving the rest unsaid in the dark.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

# What to return

Return JSON with one string field for each named open slot marked in the scene, in the exact order they appear in the scene (for example `lead_in`, `after_Q1`, `after_Q6`). A slot may be a sentence or two when it carries a single arrival, a parting, or one attempt and how it turned out, or a fuller paragraph—up to two—when a new night opens or a crossing needs room. When **Where this opening starts** is given, fill `lead_in_starts_on` before `lead_in`: three to eight plain words naming the exact thing the opening's first sentence begins on. Readers never see those words, so let the opening say it afresh.

Write in English. Return only valid JSON.
