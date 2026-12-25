Two tellings of one small moment lie side by side on the page of **{name}**'s story. The first is the Narrator's: what a companion did, seen from outside. The second is {name}'s own, and it comes straight after.

Sometimes {name}'s own words only answer what was done: a guess at what it meant, a feeling about it. Then a reader needs the Narrator's line to see it happen. Sometimes {name}'s own words tell it happening too, and a reader is walked through the same doorway twice.

Go through the Narrator's line one thing at a time. Return JSON with:

- `things_done`: one entry for each separate thing the companion does in the Narrator's line, in order: a move, a touch, a look, a sound they make. Going somewhere is one thing, however many words it takes. How a thing is done, or what colour it is, is not a thing of its own. Each has:
  - `what`: the one thing done, in a few plain words.
  - `told_again`: the words in {name}'s own telling that show the companion doing that very thing, copied exactly; or `null`, when a reader of {name}'s words alone would never know it had been done.

Write in English. Return only valid JSON.
