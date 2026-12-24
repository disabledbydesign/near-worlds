This story is told from inside **{name}**: a body whose parts notice, move and learn on their own, and which only sometimes comes together. Nearly all of it is in the body's own words. Here and there sits a line the Narrator wrote instead: what a companion visibly did, or what reached the body's senses. The Narrator has one plain way of telling, the same for every creature, so those lines lie on the page like a stranger's footprints across the floor. Your job is to let this body tell them.

You have what this body is and how its lines move, and each of the Narrator's lines with a number, whose doing it is, and what sits just before and just after it on the page.

Take the lines one at a time. First set down `what_happens`: in a few plain words, who did what, and where. That much stays true whatever else changes.

Then decide `retell`. Say `"already_there"` when the words just after it already let a reader see the same thing being done, by the same creature; it then leaves the page. A feeling about it, or an answer to it, does not count: a reader has to be able to picture what was done. Say `"no"` for a line that already sounds like this body; a few will. Say `"yes"` for the rest, and tell it afresh in `told`, as the body met it:

- Begin at the part that was met, taken from the line itself or from the words just before it. Where neither names one, `here` or `this edge` will do.
- Tell it out of brightness, edges, current and touch, in lines that move the way this moment feels.
- Everything in `what_happens` is still there, done by the same creature, in the same order, in the same tense.
- Stay with what reached the body. What the companion meant by it, or felt, is theirs.
- The Narrator watches from outside, so a "glowing shape" or a "drifting bell" in the line may be this very body. The words just before it show what it was doing. Tell that one from within, as a part or an edge.
- About as long as it was, and it carries straight on from the words just before it without saying them again.
- The parts do the noticing, and the body has no single speaker here. It knows others by glow, edge, current and touch, and by `they` and `them`, so let them come that way; a name can stay away. Nobody speaks in words, and there are no dates or clock times.

Return JSON with this field:
1. `lines`: one entry for every numbered line, in order, each holding:
   - `line`: its number.
   - `what_happens`: a few plain words.
   - `retell`: `"yes"`, `"no"` or `"already_there"`.
   - `told`: if `"yes"`, the line in this body's telling; otherwise `null`.

Write in English. Return only valid JSON.
