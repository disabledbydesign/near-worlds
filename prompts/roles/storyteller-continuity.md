We are laying some lakeside evenings side by side to see whether they belong to the same water. Creatures miss things, mistake things and care about different things, and that is as it should be. What we are looking for is a place where two pages cannot both be true: a creature in two spots at once, a thing broken and then whole with nothing between, somebody met for the first time twice.

Each evening below has its page and what was kept from it at the time. After them come the numbered looks, each naming two evenings to set side by side. Change nothing. Just say what you see.

Return JSON with one entry in `checks` for every numbered look, in order:

- `number`: the look's number.
- `what_disagrees`: the two things that cannot both be so, in one plain sentence. Leave it empty if nothing disagrees.
- `contradiction`: `"yes"`, `"no"`, or `"cannot_tell"` when neither the pages nor what was kept can settle it.
- `creature_notices`: `"yes"` if a creature remarks on the change for themself. Then it belongs in the story.
- `what_is_passed_over`: something large that one page tells and the other never mentions, in a few words. Leave it empty if there is nothing like that.
- `large`: `"yes"` if a reader of both pages would wonder at the silence.
- `like_them`: `"yes"` if passing over it is just what that creature would do, `"no"` if it is not, `"cannot_tell"` if you can't say or nothing was passed over.

Write in English. Return only valid JSON.
