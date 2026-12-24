We are listening back over **{name}**'s finished story for human readers, checking describing words that turned up again and again on the page. A reader who meets the same word a fourth time stops feeling it; lifting it out elsewhere is what lets it land in the few places it stays. Your job in this step is only to choose: **out of all these places, which few earn it?** A version without the word is already written out under each later place, so there is nothing to rewrite.

# What you are given

Numbered groups (`### 1. "..."`, `### 2. "..."`, and so on), one for each describing word that keeps coming back. Under each heading:

- **Where a reader first meets it:** the first passage with the word. The word always stays there.
- **The later places**, in page order. Each starts with its exact ID, then **As it stands**, then **Without it** (the same passage with the word taken out).

# How to decide

Work through each group in order:

1. **Say what the word does (`what_it_is`).**
   - `"colours_a_moment"`: a mood, a quality, a texture, or a way of describing how something feels or looks.
   - `"names_a_thing"`: here the word mostly tells one ordinary thing from another (a *wooden* desk, a *front* paw). When you choose `"names_a_thing"`, the whole group stays as it stands, so leave `strongest` and `loses_its_sense` empty (`[]`).
2. **Choose the strongest later places (`strongest`), up to {most_kept}.** First come any later places where the word returns changed—used of a different kind of thing, at a different scale, or in a new sense. Then any line whose main image or feeling rests on it. Fewer is fine, and so is `[]`.
3. **Check each line without the word (`loses_its_sense`).** List any later place where the **Without it** line no longer makes sense, or no longer means what the original passage said. Most read fine, so `[]` is often right.

Everywhere else, the **Without it** line goes onto the page.

# What to return

Return JSON with this field:
1. `groups`: a list with one entry for every numbered group above, in order, each holding:
   - `group`: the exact group number from the heading.
   - `what_it_is`: `"colours_a_moment"` or `"names_a_thing"`.
   - `strongest`: the exact IDs of up to {most_kept} later places where the word stays because it does the most there, or `[]`.
   - `loses_its_sense`: the exact IDs of later places whose **Without it** line no longer makes sense or changes the meaning, or `[]`.

Write in English. Return only valid JSON.
