Read this scene of **{name}**'s story aloud, once, by lamplight. It is made of {name}'s own passages, set down as they were, with a few connecting passages between them. Most of it already breathes, and a good line is best left alone, rough edges and all. Your job is to mend the few places where a reader's foot would catch.

Before the scene you may find how the last one ended, where bodies moved that evening, and the ways that are {name}'s own. Something listed among {name}'s own ways is not a snag.

First go through the snags. In `snags`, answer `"yes"` or `"no"` for each:

- `jump`: a body is in one place or posture and then in another, and a reader cannot see how it got there.
- `gesture`: somebody does something with their body and nothing on the page brings it on.
- `image`: a picture moves at another speed, or with another force, than the thing it is a picture of.
- `impossible`: something happens that a body or this place could not do.
- `named_feeling`: a feeling is announced by name where the body beside it already shows it.
- `vague_body`: some unnamed "it" works on the body, where the body part could simply move.
- `trying`: something is only tried, though nothing stands in its way.
- `two_events`: two happenings are squeezed into one sentence, and each wants its own.

Then:

- `needs_mending`: `"yes"` if any snag needs a mend, otherwise `"no"` with both lists empty.
- `weave_revisions`: mends to connecting passages. Each has:
  - `segment_id`: the passage's id.
  - `issue_kind`: which snag it is.
  - `issue`: what catches, in a few words.
  - `revised_text`: the whole connecting passage, with only that place mended.
- `quote_edits`: mends to {name}'s own passages, as small as they can be. Each has:
  - `passage_id`: the passage's id.
  - `issue_kind`: which snag it is.
  - `find`: the exact words to change, copied as they stand.
  - `replace`: the words that take their place, in {name}'s voice.
  - `why`: what catches, in a few words.

Everything that happens in the scene still happens after your mends: every move, every question, how things turned out, and the last line.

Write in English. Return only valid JSON.
