We are making a story of this lakeside for human readers, following **{name}** across several nights and built around {name}'s own saved words placed word for word onto the page. This is the first step in the chain: listening through what {name} lived and deciding which moments belong in the story. The next step will arrange only the moments you mark `"yes"` into scenes, and a human reader will check your one-sentence reasons to spot anything that should go.

# What you are given

## The numbered moments (`### Moment 1`, `### Moment 2`, and so on)
{name}'s recent nights in order, split into numbered moments (an opening, each round of a night, and the journal afterward), showing {name}'s own words, what reached their senses, what companions visibly did, and how things turned out; use these to decide which moments belong in the story.

## Moments readers have already met
A note at the top of certain moments, beginning "Readers have met this moment", saying whether readers already saw that moment through another creature's eyes and whether the two accounts differ; use these to decide whether {name}'s side adds something new or is needed to follow {name}.

## Earlier nights {name} lived
A one-line list of {name}'s older nights at the end; request an episode number in `open_older_nights` only when something in the current nights clearly reaches back to it.

## Marks on a moment
Some moments carry a short mark: somebody or somewhere new to readers, a sudden jolt, or something that comes back in another moment. Use them to see what a reader would miss. A moment that shows readers someone or somewhere for the first time belongs in the story.

## What was stirring under a moment
Below certain moments, what {name}'s own words there do not tell you: a small habit close by, something {name} took for what it was not, without ever knowing, or how the moment was meant to be told. A moment that carries one of these may matter more than it first seems.

# How to choose

- **Lean toward keeping (`"yes"`).** It is easier for a human reader to trim a moment that should go than to notice a good one left behind. Leave a moment out (`"no"`) when it clearly repeats what is already on the page or adds nothing a reader needs.
- **Reach for what brings the pages alive.** Keep moments with vivid images, bodily movement and the senses {name} truly has, metaphors that carry something, details of the lakeside world, ties between residents, or a voice and way of noticing that could belong only to {name}. Quiet stillness, unbidden shifts of mood, and dryly contrary beats all count; two still nights can rest together without needing drama.
- **Keep what shows {name} thinking and feeling.** Hold on to moments where {name} wonders, guesses or works out a theory, a mistaken one too; where {name} makes something of a companion; and where a feeling changes what {name}'s body does.
- **Keep what a reader needs to follow along.** Hold on to moments where somebody or something moves, arrives, leaves or changes, and the ones that build the place around {name}.
- **Notice details that return changed.** If a small object, sensation, or weather detail appears in one moment and returns changed in a later one, keep both so the echo survives. If the nights hold no such return, quiet moments stand fine on their own.
- **Moments readers have already met:** mark `"yes"` if {name}'s side adds something different, or if a reader needs that moment to follow how {name} moved into the next place, mood, or company; otherwise mark `"no"`.
- **Journals:** mark a journal `"yes"` when hindsight brings something the night's own moments did not already hold—a lingering feeling, a sharper impression of a companion, or a quiet turn afterward; mark `"no"` when it only retells the night.
- **Earlier nights:** ask for an older night to be opened only if something in these nights clearly reaches back to it. Most of the time `[]` is right.

# What to return

Return JSON with these fields in order:
1. `moments`: a list with one entry for every numbered moment, in order, each holding:
   - `moment`: the exact moment number from the heading.
   - `keep`: `"yes"` or `"no"`.
   - `why`: one plain sentence (8 to 25 words) saying why to keep it or leave it out.
2. `open_older_nights`: list of episode numbers from `## Earlier nights {name} lived` that need to be opened before arranging the story, or `[]` if none.

Write in English. Return only valid JSON.
