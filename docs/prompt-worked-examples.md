# Prompt wording that worked, and what it replaced

Real before-and-after wording from building the world-building prompts (2026-12-22), for anyone drafting a prompt for Gemma. Read it beside [gemma-tuning-guide.md](gemma-tuning-guide.md), *Write a prompt someone could follow with no other context*. Each "after" was written or reshaped by the Human. Learn the moves, not the sentences: these prompts are for their own jobs. Samples are small, one or two tries unless it says more.

## 1. Has a comparison come back?

**Before.** Nobody could follow it, the Human included.
> - `what_carries_across`: for the nearest earlier likeness beneath this reading, a few plain words naming the underlying impression, shape, or movement that carries across between one of `likenesses_in_reading` and that earlier likeness—or `null` if nothing genuinely carries across…
> - `connection`: one of `"none"`, `"echo"`, or `"clear"`…

**After.**
> In this world, what a creature compares things to can become real for them. If {name} keeps finding that something is like a kettle about to boil, then one night there may truly be a kettle.
>
> You help decide when that might happen. Below are numbered pairs… Most pairs will have no connection, and that is fine.
> - `connected`: `yes` if the new comparison echoes the earlier one's imagery, otherwise `no`.
> - `the_connection`: if yes, say in one plain sentence what you saw come back. If no, `null`.

**Result:** every return the Human called real was caught in both tries. A few weak ones came too, and the one-sentence reasons made them easy to spot.

**What changed**
- It opens with how the world works and what the answer sets in motion, so the model can fill small gaps sensibly.
- Six fields became three. One yes or no decides; one sentence explains.
- It says what most answers will be.
- *Likeness*, *carries across* and *echo* went. They needed our design history.

## 2. What is this place, underneath?

**Before.** One call saw the place and invented what it was for a resident.
> **`relationships`** (2–3 objects): Name the two or three relationships this moment crosses—not loose objects or details, only what passes between two…
> **`candidates`** (3 objects): Give three distinct whole things, places, or presences that what is met here could truly *be* for {who_arrives}…

**Result:** the glasshouse became "the breathing greenhouse". What lay over a whole lake became a petal or a brass key.

**After.**
> Deciding what a place becomes takes multiple steps, done by different writers. You are being given a description of a place, {place}: your job is to abstract from that description (which represents a single manifestation of what {place} can become) and name the core, underlying relationships that define the place and should shape *any other* manifestation it takes. The next writer will see only your abstractions, never the description below. This ensures that the place's other manifestations remain fluid and dynamic.

**Result:** "damage is integrated rather than erased" for a mended pane; "the destination for things that have lost their purpose elsewhere" for the deep.

**What changed**
- It tells the model its place in the chain, who reads the answer, and why that reader must not see the original.
- No fixed number of relationships.
- Each field asks about the thing from a different side (what it makes possible, why it matters, what stays true). Some overlap does no harm.
- `how_you_know` comes first: evidence before prose, a check for us, and a safe place for literal details to land.

## 3. What is this place to the Cat?

**Before.**
> For each relationship, is it relevant to the Cat? `yes` or `no`…

**Why it was wrong:** everything a creature meets stands in some relation to it. The question is how, and distance is an answer too. A yes or no suits a decision that code acts on (example 1), not an interpretation.

**After.**
> - `how_they_entangle`: in 2-4 descriptive sentences, how the place's relationships and the Cat's own shape each other… Strangeness and distance are relationships too.
> - `how_it_manifests`: in 3-5 descriptive sentences, building directly on what you just wrote in `how_they_entangle`…

**Result.** Short and unconnected: "A shimmering, scented veil that hums with the tension of being held together." Longer and built on the field before: the ground was "sometimes yielding like a plush shadow, sometimes snagging a claw with a stubborn, organic grip".

**What changed**
- Every block of input has a heading and a line saying what it is and how to use it.
- Each field builds on the one before, and says so.
- 3-5 sentences where there were 1-2. Vagueness was often just lack of room.
- Things already known are carried in under places, residents and others, each with its own evidence field.

## 4. Gathering the best of it

**Before:** a summary of what the place is to the Cat. **Result:** "a fragile sanctuary".

**After.**
> gather the strongest parts of your own answers above: the most vivid images, the details of sense and movement, the metaphors and symbols that carry the most, and the details that tell us something about this world… Keep your own wording…

**Result:** "the hidden, interior heart of the Garden Terrace"; "a damp, heavy exhale following the long, warm sleep of the Garden Terrace".

**The Human on what makes the best lines good:** "There is vivid imagry, sensory details/details about movement, and there are strong metaphors and symbols. And there are world-building details." This replaced a draft that explained the lines by how they were built ("where this place and something in the Cat's life do something to each other"). The lines they were talking about:
- "from the skin of a sleeper into the breath of a dream" (metaphor)
- "sometimes yielding like a plush shadow, sometimes snagging a claw with a stubborn, organic grip" (sense and movement)
- "the eerie, silent calligraphy of the frost" (vivid image)
- "every new shoot or new crack is a significant, living event" (world-building)

**What changed:** it names what good looks like, in the kinds of thing a reader enjoys, and points to where the material is. **Use this for any prompt that writes or picks prose,** the Storyteller's included. Start from the wording under *After*, which the Human prefers; the quote is there to show where it came from.

## 5. Say what to make, not what to be careful of

**Before.**
> What is said here about the senses is only what this place gives off. What those smells, sounds and textures become depends on the body that meets them…

**Result:** the Cat and the Octopus repeated the same phrases.

**After** *(in testing)*.
> Build what is there for {name} out of these smells, sounds and textures. In `how_it_manifests`, name what {name} finds…

## How the Human said the world-building prompts should work
Their instructions, in their words, with what each one led to. The whole prompts are [name-relationships.md](world-building-prompts/name-relationships.md) and [two-webs-meet.md](world-building-prompts/two-webs-meet.md): read both in full, since the excerpts above leave out how the parts hang together.

**The shape of the task**
- "the web of ties needs to be named, and then translated (and transformed!)" → two calls: one names the relationships, the next lets them meet the creature's own.
- "Something to get it from the step of 'literal thing' to 'some kind of relational structure that can be used to shape its different manifestations' (and then we hide the starting point from the call that writes the output)" → the wall between the two calls.
- "ties are relationships - and the numbered list helps us see them, but the list items aren't necessarilly ties. For example, a crack or a bug isn't a tie or relationship in itself" → fields ask what passes between things, not what is there.
- "telling the model the purpose of what it is doing and how it feeds into the system will help them understand how to do that task well and fill in the missing gaps" → each prompt opens with how the world works, its own place in the chain, and who reads the answer.

**What goes in**
- "gemma needs to know what to do with each one/how to use each correctly" → one line under every heading, saying what that material is and how to use it.
- "if we're asking them to reference something earlier in the prompting or later, I need to know what it is and how it is presetned" → anything a field mentions has its own heading above.
- "What does it even mean to assess if a relationship 'is relevent' to the cat or not - rather than how?" → no yes or no on relevance.
- On a heading for the evening: "They're describing how they enter the place? And how will the framing generalize across calls?" → "What {name} is doing, in their own words".
- On neighbouring places already known: "that's how we get from everything being lungs to different parts of a body" → what is already there for the creature always goes in.

**What comes out**
- "manifests should extend the prior field" → "building directly on what you just wrote in `how_they_entangle`".
- "What is really great in the fuller output's material? What kinds of things are those? Lets try to give the model more specificity" → name the kinds of thing: vivid images, sense and movement, metaphors and symbols, details of the world.
- "I just want to make sure it draws in that material when it assembles" → the gathering field points to the `known_connections` answers.
- "change... a negative guard - to a positive guard that tells gemma to interpret or craft what those sounds correspond to" and "make it more direct about the kind of output were trying to get them to do" → example 5.
- "how_you_know gives us a nice auditing surface that doesnt have to be rendered in the system" → evidence is kept for us and never passed on.

**For creative prompts,** the full world-building prompts are the closer model. The judge prompt (example 1) is the model for a decision that code acts on.

## Questions the Human kept asking of drafts
- What is this referring to, and will the model have seen it?
- What do you actually want back?
- Is this prompt doing too many jobs?
- Why this number?
- Does this word only make sense to us?
- What does the reader of this output do with it?
