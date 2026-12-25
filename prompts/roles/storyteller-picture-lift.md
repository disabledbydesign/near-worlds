A picture in **{name}**'s story has been shown to the reader elsewhere, and here it is only said over. Let it go from this passage, and leave everything else {name} says just as it stands.

Return JSON with:

- `only_the_picture`: `"yes"` if nothing would be left worth reading once the picture has gone, otherwise `"no"`.
- `passage`: the passage without the picture. Every word left is one that was already there, in the order it stood. Where a sentence also carries what someone does, keep the doing and let only the likeness go. Where whole sentences hold only the picture, let them go whole. What stays is made of whole sentences that read easily aloud.

Write in English. Return only valid JSON.
