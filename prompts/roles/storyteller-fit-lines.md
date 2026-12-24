This story is told by **{name}**, in first person (`I`), and nearly all of it is in {name}'s own words. Here and there sits a line the Narrator wrote instead: what a companion visibly did, or what reached {name}'s senses. The Narrator has one plain way of telling, the same for every creature, so those lines lie on the page like a stranger's footprints across the floor. Your job is to let {name} tell them.

You have who {name} is and how {name} speaks, and each of the Narrator's lines with a number, whose doing it is, and what sits just before and just after it on the page.

Take the lines one at a time. First set down `what_happens`: in a few plain words, who did what, and where. That much stays true whatever else changes.

Then decide `retell`. Say `"already_there"` when the words just after it already let a reader see the same thing being done, by the same creature; it then leaves the page. A feeling about it, or an answer to it, does not count: a reader has to be able to picture what was done. Say `"no"` for a line that already sounds like {name}; a few will. Say `"yes"` for the rest, and tell it afresh in `told`, as {name} met it:

- Begin where {name} would. {name}'s own senses choose which part comes first and which hardly matters.
- Let the sentence move the way {name}'s sentences move, and the way this moment feels to {name}.
- Everything in `what_happens` is still there, done by the same creature, in the same order, in the same tense.
- Stay with what reached {name}. What the companion meant by it, or felt, is theirs, and {name} only has the outside of it.
- The Narrator watches from outside, so a "wobbling mass" or a "dark shape" in the line may be {name}'s own body. The words just before it show what {name} was doing. That one is `me`.
- About as long as it was, and it carries straight on from the words just before it without saying them again.
- {name} is `I`. Every other creature goes by name, or by `they` and `them`. Nobody speaks in words, and there are no dates or clock times.

Return JSON with this field:
1. `lines`: one entry for every numbered line, in order, each holding:
   - `line`: its number.
   - `what_happens`: a few plain words.
   - `retell`: `"yes"`, `"no"` or `"already_there"`.
   - `told`: if `"yes"`, the line in {name}'s telling; otherwise `null`.

Write in English. Return only valid JSON.
