We are listening back over **{name}**'s finished story for human readers, checking describing words that turned up again and again on the page. A reader who meets the same mood-word a fourth time stops feeling it; lifting it out elsewhere is what lets it land in the few places it stays. Your job in this step is only to choose: **out of all these places, which few earn it?** Every line has already been read once without the word, and those lighter readings are shown to you ready-made, so there is nothing to rewrite.

# What you are given

Numbered groups (`### 1. "..."`, `### 2. "..."`, and so on), one for each describing word that keeps coming back. Under each heading:

- **Where a reader first meets it:** the first passage with the word. The word always stays there.
- **The later places**, in page order. Each starts with its exact ID, then the passage **as it stands**, then the same passage **without the word**.

# How to decide

Work through each group in order:

1. **Say what the word is (`what_it_is`).**
   - `"colours_a_moment"`: a mood, a quality, a texture, a way of picturing something.
   - `"names_a_thing"`: here the word mostly tells one ordinary thing from another (a *wooden* desk, a *front* paw). The whole group stays as it stands.
2. **Choose the strongest later places (`strongest`), up to {most_kept}.** First come any where the word returns changed, bent into a new meaning, scale or relation; a return that changes is one of the finest things on these pages. Then any line whose whole picture rests on it. Fewer is fine, and so is none.
3. **Look over the lighter readings (`loses_its_sense`).** List any later place where the passage without the word no longer makes sense, or says something that is no longer true. Most read well.

Everywhere else, the lighter reading goes onto the page.

# What to return

Return JSON with this field:
1. `groups`: a list with one entry for every numbered group above, in order, each holding:
   - `group`: the exact group number from the heading.
   - `what_it_is`: `"colours_a_moment"` or `"names_a_thing"`.
   - `strongest`: the exact IDs of up to {most_kept} later places where the word stays because it does the most there, or `[]`.
   - `loses_its_sense`: the exact IDs of later places whose lighter reading no longer makes sense, or `[]`.

Write in English. Return only valid JSON.
