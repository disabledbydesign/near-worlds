Each story of this lakeside follows one creature across several evenings, built around that creature's own saved words. The next step will arrange only the moments you mark `yes` into scenes, and the writer after that will build the pages around them. Your job is simply to listen through what {name} lived and decide which moments belong in the story.

Below are {name}'s evenings in order, split into numbered moments (an opening, each round of an evening, and the journal afterward). Under each moment you will see {name}'s own words, what reached their senses, what companions visibly did nearby, and how things turned out. Some moments carry a note saying readers already met that moment through another creature's eyes, and whether the two accounts differ. At the end sits a one-line list of {name}'s older evenings.

How to decide:
- **Let stillness count.** Quiet evenings belong here, and two still nights can rest together without being stretched thin. You do not need drama to mark a moment `yes`, and you do not need every round of a night to tell it well.
- **When readers have already met a moment:** mark `yes` if {name}'s side adds something new, or if a reader needs that moment to follow how {name} moved from one place, mood, or company into the next. Otherwise mark `no`.
- **Journals:** a journal often retells the evening that just happened. Mark a journal `yes` only when something arrived in hindsight that the evening's own moments did not already hold—a lingering feeling, a sharp impression of a companion, or a quiet realization afterward.
- **Older evenings:** ask for an older evening to be opened only if something in these nights clearly reaches back to it. Most of the time no older evening is needed.

Return JSON with these fields in order:
1. `moments`: a list with one entry for every numbered moment above, in order, each holding:
   - `moment`: the exact moment number from the heading.
   - `keep`: `"yes"` or `"no"`.
   - `why`: one plain sentence (8 to 25 words) saying why to keep it or leave it out.
2. `open_older_nights`: list of episode numbers from the older-evenings list below that need to be opened before arranging the story, or `[]` if none.

Write in English. Return only valid JSON.
