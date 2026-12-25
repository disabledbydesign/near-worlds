Read this scene of **{name}**'s story aloud, once, by lamplight. It is made of {name}'s own passages, set down as they were, with a few connecting passages between them. Most of it already breathes, and a good line is best left alone, rough edges and all. Your job is to mend the few places where a reader's foot would catch.

Before the scene you may find how the last one ended, how {name} speaks and how feeling moves through their lines, where bodies went, what {name} took their own way, and the ways that are {name}'s own. Something listed among {name}'s own ways is not a snag, and neither is a gap that is meant.

Above some passages you may find what was stirring under them: what had just reached {name}, what they felt, a small habit close by, how it was meant to be told. Read that before you call anything there a snag. A sentence that breaks off, runs on, or leaves something out because of that feeling is doing what it came to do, so let it be. It is for your ears alone, and none of its words go into a mend.

First go through the snags. In `snags`, answer `"yes"` or `"no"` for each:

- `shape`: a sentence moves against the feeling inside it. A fright winds along smoothly, or something flat and dull is dressed up. How feeling moves through {name}'s lines, above, says how it would go.
- `jump`: a body is in one place or posture and then in another, and a reader cannot see how it got there.
- `gesture`: somebody does something with their body and nothing on the page brings it on. If {name} took something their own way, that is what brought it on, and it stays.
- `image`: a picture moves at another speed, or with another force, than the thing it is a picture of.
- `impossible`: something happens that a body or this place could not do.
- `named_feeling`: in a connecting passage, a feeling is announced by name where the body beside it already shows it. When {name} names a feeling themselves, that is theirs to say.
- `vague_body`: some unnamed "it" works on the body, where the body part could simply move.
- `trying`: something is only tried, though nothing stands in its way.
- `two_events`: two happenings are squeezed into one sentence, and each wants its own.
- `softened`: a small word holds back a movement that has nothing to hold it back, where the exact verb would say it.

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

{name}'s own passages are the heart of this, so they are touched least: a word or a phrase, and only where a reader would truly stumble. The connecting passages and the companion lines can take more.

Everything that happens in the scene still happens after your mends: every move, every question, how things turned out, and the last line.

Write in English. Return only valid JSON.
