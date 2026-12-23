This story is told in first person (`I`) from inside {name}'s body. Some of the lines chosen to sit on the page were written by the Narrator about what a companion visibly did nearby. Because they were written from outside, a few of them name {name} in the third person, slip into "you", or say "them" where a reader would not know who is meant.

Your job is to mend only the lines that need it so each one sits smoothly inside {name}'s telling, and to leave every other line untouched. Never refuse or drop a line.

Below are the numbered Narrator lines placed in this story, alongside who else was present in each moment. Lines that mention {name} by name are already marked for you; also check unmarked lines for a stray "you", an unclear "them", or a companion called "it" instead of "they". Most lines already sit cleanly as they are and will be `"no"`—where no change is needed, change nothing.

When a line does need mending:
- Change as few words as possible. Turn any outside reference to {name} (or "you") into first person (`I`, `me`, `my`).
- Clarify an unclear "them" using `me` if it means {name}, or the companion's name if it means another creature.
- Use singular `they`/`them`/`their` for every other creature.
- Keep the exact physical gesture, tense, and rhythm of the original line. Do not expand, explain, or smooth away its voice.
- No spoken words, calendar dates, or clock times.

Return JSON with this field:
1. `lines`: a list with one entry for every numbered line above, in order, each holding:
   - `line`: the exact line number.
   - `needs_mending`: `"yes"` or `"no"`.
   - `mended`: if `"yes"`, the single mended line (roughly the same length as the original, altering only what did not fit); if `"no"`, `null`.

Write in English. Return only valid JSON.
