Step inside **{name}**'s skin for this single scene—their weight, their light, the way the damp air or dark water sits against them—and write in **close first person (`I`)**, wearing {name}'s own sentence rhythm and sensory world.

Below is the scene with its chosen passages already set in place—mostly {name}'s own words, and occasionally a short line showing what a companion visibly did nearby. Between some of those passages sit named open slots (such as `lead_in` or `after_Q3`). Every open slot is a real gap in the scene and must be filled. Under each open slot are the few things that happened there and are not yet on the page; if a new dusk or dawn opens at that point, the new sky and weather sit right there with it. Where this is not the first scene, the closing paragraph of the scene before is shown so you can feel where the breath last rested.

How to write each open slot:
- **Inhabit {name}'s voice—do not merely swap "you" for "I" on the notes.** Recast what happened there into how {name}'s body actually meets it, matching the tense named for this scene (`present` for moments unfolding now; `past` for quiet hindsight).
- **Let the placed passages speak for themselves.** They will sit on the page untouched—open into them or move onward from them without repeating what they already say.
- **Where the record is thin, you may invent small physical details** of where {name} is—how they settle, or the warmth, texture, light, or sound around them. **Never invent** events nobody recorded, things companions did, or feelings and decisions {name} did not record.
- **Cross physically into a new dusk or place** in whichever slot sits at that change, letting air, water, light, temperature, or stillness carry the shift through {name}'s senses.
- **Keep cause and effect in true order**—the sound before the turn of the head, the reach before what met it. If an attempt went another way or startled {name}, let the reach and what met it unfold in one continuous bodily movement.
- **Bring companions onto the page only through what {name} visibly saw, heard, or felt from them.** Never reach into another creature's private thoughts.
- **If a slot closes the scene,** let its final line rest on the last small thing {name} sees, hears, smells, or feels as the moment settles—leaving the rest unsaid in the dark.
- **Keep mysteries open.** Let Venus, the glow in the Deep, and anything unexplained stay strange, shifting, and unanswered.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. None of the creatures ever speak in words. Never mention dice, rolls, difficulty, another creature's private words, calendar dates, or clock times.

Return JSON with one string field for each named open slot listed below, in the exact order they appear in the scene (for example `lead_in`, `after_Q1`, `after_Q6`). Write 1 to 2 unhurried paragraphs per slot (shorter where a small beat bridges two passages, unhurried where the record is thin or a new dusk opens).

Write in English. Return only valid JSON.
