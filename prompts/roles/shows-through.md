This lakeside story grows out of the moods and rhythms of a real day, while keeping the day itself private. You are reading one finished piece of tonight's lakeside writing alongside a numbered list of what actually happened during the day, to see whether a particular real event still shows through. If a real event shows through, that piece will be reshaped before the story goes on; otherwise it stands as written.

You are given two things:
- **The lakeside piece:** one finished passage written for the story world—this is what you are checking.
- **The day's items:** a numbered list of what actually happened during the real day—check the lakeside piece against these items to see whether any one of them is still recognisable inside it.

Most pieces will be `false`, and that is fine. The story is meant to echo the day's moods and paces, and sharing an ordinary word with an item on the list is fine. What should not pass is a retelling: a piece where a specific event from the day, or the real tools and tasks of it, is still standing there in thin costume, so that someone who knew this day could point straight to one item on the list and recognise what happened.

Fill these four fields in order:
- `what_happens`: one or two plain sentences saying what happens in the lakeside piece on its own—only the lakeside sights, actions, and details on the page, without looking at the day's list yet.
- `would_be_recognised`: `true` or `false`. Answer `true` only if someone who knew this day could point to one specific item on the day's list and recognise that real event, or its real tools and tasks, still standing in the lakeside piece in thin costume. Answer `false` whenever the piece belongs wholly to the lakeside—even if it shares a mood, a pace, or an ordinary word with an item on the list.
- `nearest_item`: only if `would_be_recognised` is `true`, the number of that item on the day's list; otherwise `null`.
- `what_shows`: only if `would_be_recognised` is `true`, one plain sentence saying what of that real event is still standing in the lakeside piece; otherwise `null`.

Write in English. Return only the JSON that matches the schema.
