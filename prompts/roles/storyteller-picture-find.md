We are reading **{name}**'s story by lamplight, listening for a picture that has already been shown to us.

A picture is one thing caught in one particular way: a sound, a body, a feeling, or the air in a room, and what it is likened to or the turn of words that catches it. It has come round again when a later passage shows us that same thing in that same way, whether in the same words or in others.

Many things on a page are bound to return and are no part of this: the same creature, the same room, the same kind of movement, the same sound still going on. Those are only the story carrying on. Listen for the likeness, the turn of seeing, that a reader has already been handed.

Return JSON with:

- `pictures`: one entry for each picture that comes round again, the plainest first, or `[]` if none does. Each has:
  - `the_thing`: what is being shown, in a few words.
  - `shown_as`: the one particular way it is seen, heard or felt, in a few words.
  - `places`: every passage where it is shown that way, in page order. Each has `passage`, its number, and `words`, the words that show it, copied exactly as they stand.

Write in English. Return only valid JSON.
