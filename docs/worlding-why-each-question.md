# Why each question is there

For the six steps that make a place, thing or happening something in one resident's own world (`tools/venus_worlding.py`, prompts in `prompts/world-building/worlding/`).

**Read this before you cut, merge, reorder or reword a question, or suggest doing so.** These questions were found by trial and error. Most of them are the Human's, and the Human chose or approved the wording. Some look like waste because no later step reads them. Being read later is only one way a question does its job: Gemma writes in order, so each answer is also the ground the next one is written on.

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
| Each step has few jobs | Many fields in one reply thin out quality, detail and imagination (the Human's principle). Two questions got 24 to 28 words a line when ten lines were answered together, 82 to 101 when one was asked alone. Fewer lines and fewer earlier answers did most of the work. | Seen |
| Each line has its own slot in step 1's reply | Asked only in words, Gemma merged neighbouring lines in 6 of 6 tries. | Compared |
| Step 5 takes one line a call | One line a call transformed most lines. All ten together transformed none or almost none. Fives also did well with the short set of answers; pairs varied, and nobody knows why. | Compared |
| Step 5 has no world introduction, and sees four earlier answers | Four answers: 9 to 10 of ten lines transformed, against about 6 with everything shown; the feeling answers carried the old object along. No introduction: as many transformed, and invented names fell from 8 lines to 1. Two short opening paragraphs do stay. | Compared, one try each |
| Places have no proper names | Names leak into what is written. | Seen |
| Each line, then the whole, then groups | Every line gets its own answer first, and nothing that only shows between lines is lost. | The Human's decision |
| One key thing a line, subject first | Gemma tends to write one thing for each line. A key thing sharing a line got lost; with a line of its own it became something. | Seen |
| Each supplied answer is said to be for something | Gemma ignored what it was given until it was told what each part was for. | Seen |
| What the creature does is asked apart from what the place is | The Human: "we really need to seperate out the asks for what the octopus is doing or wants to do from naming and describing the landscape." | The Human's decision |
| Moving a question changes what it asks | What sits beside a question turns Gemma's attention. With the character sheet and the description in view of step 2, all 29 `how_it_holds_there` answers became about personality. Keep both out of it. | Seen |
| Residents never become things or landscape | The Human's rule. Code checks for it too, because a rule alone was risky. | Seen |
| Housemates need not be named at the end | The Human: "not keeping the cat or inkblob is fine - the qualities remain, and thats what counts." | The Human's decision |
| No examples in the wording | Gemma copies them. | The Human's decision |
| No fixed number of groups | The Human rejects arbitrary limits. | The Human's decision |

## 1. Relationships

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `lines` | Says which lines an answer came from | Each single line is fixed by its slot. For groups, code uses it to drop a group of every line or the same group twice, and it lets a finished thing be traced back. | Reasoned |
| `how_you_know` | **Finding its ground before it writes** | The Human's, one for each block: "essential. it improved the quality", and "a nice auditing surface that doesnt have to be rendered in the system". Our reading of why it helps: Gemma finds its evidence first, and literal details have somewhere to go. Once turned into bare line numbers for a code check, then put back as written evidence. No test changed only this. **No later step reads it, on purpose.** | Seen |
| `relationship` | What is joined, and what each does for the other | The core that must survive every form. A newer wording gave "light-bearers" in 2 of 3 tries against 1 of 3, so this one was kept. | Compared |
| `what_can_be_sensed` | What there is to sense, other senses before sight | So the next answers have something of the thing itself to build on. The Human wanted to "break up the visual ascendency". When the list of senses was dropped, answers turned mostly visual; put back, warmth, wingbeats and singed wick came through. | Seen |
| `what_they_sense` | What this creature senses, with the thing unnamed | The Human added it because the moths were "super vague". Overlaps the questions beside it. Not tested by itself. | Reasoned |
| `how_it_reaches_the_body` | How the thing's own sensations arrive in a body | The Human: "Gemma is describing the ocean, at the expense of the lanterns." It was writing the creature's world and losing the thing. Afterwards the senses stayed with the thing, though other questions moved at the same time. | Seen |
| `affordances` | What can be done here, and what gets harder | The plain wording gave "use the final, crooked point as a landmark". The Human had "what might it make harder?" put back. | Seen |
| `mattering` | Why the relationship matters to what this is | Steps 4 and 5 hold the new form to it. | Reasoned |
| `what_remains_true` | What stays true in any form | The same. Keeps the leap from losing what it leapt from. | Reasoned |

## 2. Landscape, and the creature's own life

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `where_it_sits` | The place on a map | So that places stay in relation and the world is not a random collage. Comes first, so that the next answers are written from within that landscape. | Reasoned |
| `known_connections_places` | How it fits with what its neighbours already are for this resident | Builds one connected world. An earlier form stopped everything being a lung: "how we get from everything being lungs to different parts of a body." Asked only when a neighbour has become something. | This form not yet run |
| `in_a_life` (`in_an_octopus_life`...) | What in the creature's own life already holds this | The clearest gain of all. "What is a garden to an octopus?" With only the relationships in view, the terrace became a den in three of three tries. Later tried in step 1, beside the body questions, and by itself: all worked, and the Human chose its own step "for now". | Compared |
| `how_it_holds_there` | How the relationship holds in that part of its life | The second half of the question above, and the one that shows when this step has gone wrong. | Seen |

## 3. Two webs meet

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `how_you_know` | **Finding its ground before it writes** | As in step 1, for what this becomes entangled with. **No later step reads it, on purpose.** | Seen |
| `how_they_entangle` | The two webs shaping each other | It replaced asking whether each relationship was relevant to the creature: ask how, not whether. Strangeness and distance count as relationships. | Reasoned |
| `how_it_manifests` | How that meets them, building directly on the answer before | One or two sentences came out vague, so it has room to write. | Seen |
| `how_you_know_residents` | **Evidence** for the answer after it | The Human gave each known-world block its own, and had the wording filled out to match the others. **No later step reads it, on purpose.** | Reasoned |
| `known_connections_residents` | Weaves the other residents into this | The Human's. One trial left it out, and nobody the Octopus knows appeared. Step 4 builds the form from it. | Seen |
| `how_you_know_other` | **Evidence** for the answer after it | The Human gave each known-world block its own, and had the wording filled out to match the others. **No later step reads it, on purpose.** | Reasoned |
| `known_connections_other` | The same, for things, phenomena and routes | One of the three known-world blocks the Human built. Step 4 builds the form from it. | Reasoned |
| `who_it_reminds_them_of` | Gathers the residents into one clear answer | The Human's, for crystallising that part of the known world. | Reasoned |
| `what_it_reminds_them_of` | The same for everything else | As above. | Reasoned |

## 4. Choose

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `what_it_is` | The whole, before its parts | "Otherwise they wont fit." The parts fitted together once the whole came first. | Seen |
| `takes_its_form_from` | Picks the ingredient each line is made from | Choosing worked well by itself; using the choice needed step 5. "Particular thing, creature or place" replaced "part of a life", because choices were often a taste or a rhythm. Solid things did not increase (about 5 of 11 both times), but the rest got plainer. Three other changes went in with it. | Seen |
| `where_it_fits` | Joins each piece to those around it | Step 6 reads it. | Reasoned |

## 5. Transform one line

The order is the Human's: relationships first, then the thing, so that each answer is the ground for the next. With this order and wording, asked about one line alone, the hammock became kelp in 6 of 6 tries; with all ten lines together, in 0 of 3. The old order was never tried on one line alone, so we can't say how much is the order and how much is asking about one line.

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `relationship_transformation` | Moves the relationships into the new world first | The Human's. Transformation worked once this and one line a call were both in place; neither was tested without the other. "Limits" was cut because the answers repeated. | Seen |
| `thing_transformation` | Then says what the thing is | Its two closing sentences went in with three other changes: titles fell from seven to one, and no resident became a thing. "Say plainly what it is" had made no difference in the run before, so it may not be what helped. | Seen |
| `what_this_is` | What it is like, what it does, what they can do with it | Carries the senses and affordances through to the finished version. | Seen |

## 6. Gather

| Question | What it is for | Why it is here, and what was seen | How sure |
|---|---|---|---|
| `what_it_has_become` | One place, thing or happening again | The version everyone reads, and the one the Human judges: whether the pieces fit together "is essential". A closing summary once gave "a fragile sanctuary", and "gather the strongest parts" fixed it. That line was later taken out, and the Human has since agreed it was weaker (2026-12-25): what is here now works, so leave it. | Seen |
| "part of one coherent landscape", and the map above it | Where it is, what every changed place already is for them, and how this one fits | The Human, 2026-12-27: "the final pass needs the full map and to be instructed to make it part of a coherent landscape". Before, the landscape answers never reached this step: a glasshouse beside a tide pool did not mention it. With the map it was "tucked between" its neighbours, with the way in. Watch for places' ordinary names in the answer. | Seen once |

## 7. Within reach (only a body whose parts reach for things by themselves)

| Question | What it's for | Why, and what was seen | How sure |
|---|---|---|---|
| `what_it_is_now` | Turns each small thing an arm could touch into what it now is there | The arms were still "near the sagging hammock rope" after the hammock had become kelp, right above the Octopus's answer, and it wrote the old terrace. The Human: the arm "needs to run on the post-transformation material". Code uses the last word to tell whether a dropped thing has been spoken of, so it must end on the thing's name. The wording is Claude's. | Not yet run |

## Suggested, and why not

| Suggestion | Answer |
|---|---|
| Cut `how_you_know` from step 3 to save time, because nothing reads it (2026-12-25) | **No.** The Human: it is essential and improved the quality. It would have saved well under a minute. |
| Shorten `known_connections_residents` and `known_connections_other` (2026-12-25) | Perhaps, after Pilot 7. They carry the known world, so it needs testing. |
| Do step 1 once and share it between residents (2026-12-25) | Later. The Human: "could be fine", once it is explained more clearly. |

## Not settled

- **Do creatures end up sensing the same things?** An older senses question was kept out of the next step because the Cat and the Octopus sensed alike. Steps 2 and 3 now see `what_can_be_sensed`, and no two creatures have been compared since.
- **The Cat, and a place beside a finished neighbour,** have never been through all six steps.
