# Why each question is there

For the six steps that make a place, thing or happening something in one resident's own world (`tools/venus_worlding.py`, prompts in `prompts/world-building/worlding/`).

**Read this before you cut, merge, reorder or reword a question, or suggest doing so.** These questions were found by trial and error, and most of the wording is the Human's. Some look like waste because no later step reads them. Being read later is only one way a question does its job: Gemma writes in order, so each answer is also the ground the next one is written on.

A question can still go, if it does not do what it is here for. To change one:
1. Find it below. Say what it is for and what was seen, not only that it takes time or is not read.
2. Ask the Human. Wording is theirs.
3. Read finished versions with and without it, on the same lines. Judge by reading: is it still something from this creature's own life, do the pieces fit together, did a feature or a resident get lost?
4. Write the result here, including when the answer was no.

`tests/test_worlding_reasons.py` fails if a question in any step has no row here.

**How sure we are.** Nearly everything had one to three tries, mostly on the Octopus, often with several changes at once.
- **Compared:** read with and without it, or two ways.
- **Seen:** things went better once it was there, but other things changed too.
- **Reasoned:** put there for a stated reason, and never tested by itself.

## What holds the steps together

| What | Why | How sure |
|---|---|---|
| The description is seen only by step 1 | With the thing in view, Gemma goes back to describing it. Withholding worked better than forbidding. | Seen |
| Each step has few jobs | Many fields in one reply thin out quality, detail and imagination. | Compared |
| Each line has its own slot in step 1's reply | Asked only in words, Gemma merged neighbouring lines in 6 of 6 tries. | Compared |
| Step 5 takes one line a call | One line a call transformed most lines. All ten together transformed none or almost none. Fives also did well with the short set of answers; pairs varied, and nobody knows why. | Compared |
| Step 5 has no world introduction, and sees four earlier answers | As good as with everything shown, and faster. Showing every earlier answer transformed about 6 of ten; four answers, 9 to 10. | Compared |
| Places have no proper names | Names leak into what is written. | Seen |
| No fixed number of groups | The Human rejects arbitrary limits. | The Human's decision |

## 1. Relationships

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `lines` | Ties an answer to the lines it came from | Lets code check that every line was used. Groups the model chose are found by it. | Reasoned |
| `how_you_know` | **Evidence before prose** | The Human's. It makes Gemma find its ground before it writes, gives literal details somewhere to land other than the answer, and lets us check the answer. The Human: it improved the quality. Once turned into bare line numbers by mistake, and put back as written evidence. **No later step reads it, on purpose.** | Seen |
| `relationship` | What is joined, and what each does for the other | The core that must survive every form. A newer wording gave "light-bearers" in 2 of 3 tries against 1 of 3, so this one was kept. | Compared |
| `what_can_be_sensed` | The other senses before sight | Sight took over. The list of senses was dropped once and the answers drifted. With it, heat, wingbeats and singed wick came through. | Seen |
| `what_they_sense` | What it is like, unnamed | Naming the thing keeps it literal. Added when the moths came out vague. | Seen |
| `how_it_reaches_the_body` | From the thing to the body | Gemma was describing the setting instead of what reaches the creature. | Seen |
| `affordances` | What can be done here, and what gets harder | The plain wording gave "use the final, crooked point as a landmark". The Human had "what might it make harder?" put back. | Seen |
| `mattering` | Why the relationship matters to what this is | Steps 4 and 5 hold the new form to it. | Reasoned |
| `what_remains_true` | What stays true in any form | The same. Keeps the leap from losing what it leapt from. | Reasoned |

## 2. Landscape, and the creature's own life

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `where_it_sits` | The place on a map | So that places stay in relation and the world is not a random collage. Comes first, so that the next answers are written from within that landscape. | Reasoned |
| `known_connections_places` | How it fits with what its neighbours already are for this resident | Builds one connected world. Asked only when a neighbour has become something. | Not yet run |
| `in_a_life` (`in_an_octopus_life`...) | What in the creature's own life already holds this | The clearest gain of all: the terrace became a den in three of three tries. Has its own step because it worked there; it was also tried inside steps 1 and 3. | Compared |
| `how_it_holds_there` | Makes that answer particular | The second half of the question above. | Seen |

## 3. Two webs meet

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `how_you_know` | **Evidence before prose** | As in step 1, for what this becomes entangled with. **No later step reads it, on purpose.** | Seen |
| `how_they_entangle` | The two webs shaping each other | "Ask how, never whether" something matters to the creature. | Seen |
| `how_it_manifests` | How that meets them, building directly on the answer before | One or two sentences came out vague, so it has room to write. | Seen |
| `how_you_know_residents` | **Evidence** for the answer after it | Each kind of connection has its own evidence. **No later step reads it, on purpose.** | Seen |
| `known_connections_residents` | Carries the other residents into this | Dropped by mistake several times, and each time the resident's own world went missing. Step 4 builds the form from it. | Seen |
| `how_you_know_other` | **Evidence** for the answer after it | As above. **No later step reads it, on purpose.** | Seen |
| `known_connections_other` | Carries in everything else they know | It stopped everything being a lung: "how we get from everything being lungs to different parts of a body." | Seen |
| `who_it_reminds_them_of` | Gathers the residents into one clear answer | The Human's, for crystallising that part of the known world. | Reasoned |
| `what_it_reminds_them_of` | The same for everything else | As above. | Reasoned |

## 4. Choose

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `what_it_is` | The whole, before its parts | "Otherwise they wont fit." The parts fitted together once the whole came first. | Seen |
| `takes_its_form_from` | Picks the ingredient each line is made from | Choosing worked well by itself; using the choice needed step 5. "Particular thing, creature or place" replaced "part of a life", which had been giving events with nothing solid in them. | Seen |
| `where_it_fits` | Joins each piece to those around it | Step 6 reads it. | Reasoned |

## 5. Transform one line

The order matters: relationships first, then the thing. Asked straight out what a hammock becomes, Gemma wrote a "braided pendulum". Asked this way round, kelp.

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `relationship_transformation` | Moves the relationships into the new world first | The Human's. The step that made transformation work. "Limits" was cut from it because the answers repeated. | Compared |
| `thing_transformation` | Then says what the thing is | "Say plainly what it is" and "never become residents" went in together with two other changes: titles fell from seven to one, and no resident became a thing. | Seen |
| `what_this_is` | What it is like, what it does, what they can do with it | Carries the senses and affordances through to the finished version. | Seen |

## 6. Gather

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `what_it_has_become` | One place, thing or happening again | The version everyone reads, and the one the Human judges. A closing summary gave "a fragile sanctuary"; made of the pieces themselves, it held. | Seen |

## Suggested, and why not

| Suggestion | Answer |
|---|---|
| Cut `how_you_know` from step 3 to save time, because nothing reads it (2026-12-25) | **No.** The Human: it is essential and improved the quality. It would have saved well under a minute. |
| Shorten `known_connections_residents` and `known_connections_other` (2026-12-25) | Perhaps, after Pilot 7. They carry the known world, so it needs testing. |
