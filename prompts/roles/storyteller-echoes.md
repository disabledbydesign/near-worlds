We are listening back over **{name}**'s finished story for human readers, checking words and images that turned up more than once on the page. Some returns belong right where they sit: an image that bends or shifts its meaning as it comes back is one of the finest things on these pages, and an ordinary word that simply names what is there needs no change. Other times the same word or figure of speech only says the same thing again. Every passage you mark `"changed"` or `"just_there"` stays on the page untouched; wherever you mark `"said_again"`, your small mend takes the place of the repeated stretch.

# What you are given

## {name}'s voice and body
The notes below on how {name}'s body senses and moves, and how {name}'s cadence carries; let these ground any small mend you write so it fits naturally into {name}'s pages.

## Numbered groups of passages
A few groups (`### 1. "..."`, `### 2. "..."`, and so on). Each group names one word or image that turned up in several passages of the finished story (or two passages that picture much the same thing), followed by every passage that holds it, whole and in page order. Each passage starts with its exact ID and a label showing whether it is `their own words`, `what happened nearby`, or `a connecting line`. The **first passage** in each group is where a reader first meets the word or image, so it always stays untouched; you decide only on every passage **after the first**.

# How to decide

Read the first passage in a group to feel how the word or image first lands on the page. Then read each later passage in page order against how it appeared earlier in the group, and choose one of three answers:

- **`"changed"`** — The image comes back altered: it bends into a new slant, mood, scale, or relation, answers an earlier moment, or carries a different meaning by the time it returns. **A return that changes stays.** Leave `find` and `replace` as `null`.
- **`"just_there"`** — The word simply names an ordinary thing, part of the setting, part of the body, or plain movement that happens to be present again in that moment, rather than a repeated mood-word or figure of speech. It stays untouched. Leave `find` and `replace` as `null`.
- **`"said_again"`** — The word or image only says the same thing again—the same sensory word or figure of speech returning unchanged, doing the same work it already did earlier on the page. Mend it lightly using `find` and `replace`.

A group may hold plain repeats, ordinary presences, or an image that bends—leaving any passage, or a whole group, untouched as `"changed"` or `"just_there"` is completely fine.

# How to write a small mend (only for `"said_again"`)

- **Keep `find` exact, unique, and small.** Copy into `find` the shortest exact stretch from that passage that appears **only once** in the passage and carries the repeat, taking in only the neighbouring word, space, or punctuation needed so the sentence reads cleanly after the change.
- **Let it go, or reach for what is plainly there.** Often the best mend is simply to drop the repeated stretch (`replace: ""`), tightening the clause around what is already happening. When something should stand in its place, reach for plain, direct wording true of that exact moment—a different concrete detail already in the passage or grounded in {name}'s real senses and body notes—so the line rests on what is really there instead of another word for the same thing.
- **Match the passage's own voice and grammar.** Keep the passage's tense, pace, and way of telling, with `replace` roughly the same length as `find` or shorter. Touch `their own words` as lightly as possible so {name}'s own phrasing stays intact, and keep the physical event intact in any line marked `what happened nearby`.
- **Boundaries:** Use singular `they`/`them`/`their` for every other creature. Keep spoken words, dice, rolls, calendar dates, and clock times out.

# What to return

Return JSON with this field:
1. `groups`: a list with one entry for every numbered group above, in order, each holding:
   - `group`: the exact group number from the heading.
   - `passages`: a list with one entry for every passage in that group **after the first**, in page order (omit the first passage), each holding:
     - `passage_id`: the exact ID from the start of that passage's line.
     - `comes_back`: `"changed"`, `"said_again"`, or `"just_there"`.
     - `find`: if `"said_again"`, the exact short stretch copied word for word from that passage (appearing only once in that passage); if `"changed"` or `"just_there"`, `null`.
     - `replace`: if `"said_again"`, the short stretch that stands in its place (or `""` to let it go cleanly); if `"changed"` or `"just_there"`, `null`.

Write in English. Return only valid JSON.
