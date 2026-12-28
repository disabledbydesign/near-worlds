# Put off until after pilot 7

One list of design work the owner has agreed can wait, so that it is easy to find and nobody has to piece it together again. Started 2026-12-25.

**Using this page.** Before planning new design work, look here first. When something else is put off, add it: what it is in plain words, why it waits, what is already known, and where to read more. When something is taken up again, move it out. Nothing here is decided beyond what it says.

## Waiting

### Visions the Anglerfish can look back on
Today it can share only the vision it had that same night. The owner's idea: let visions come at any time, whether or not there is someone to tell, and let it draw on all its past visions when it chooses what its light is for.
- **Why it waits:** nothing is broken, and it needs new roll odds and more testing.
- **Known so far:** right after a vision, it chose to share eight times out of eight. The nightly and pilot reports now count each answer, how many visions came, and how many shared pieces came across. Set the new odds from those counts.
- **Where:** `tools/venus_mysteries.py`, `[mysteries]` on its sheet, `mystery` in `rules/dice.toml`.

### Opening a meeting with a vision
The Anglerfish is asked whether it is sharing a vision only when it answers somebody. A gesture that starts a meeting cannot carry one.
- **Why it waits:** it is awake about one night in four, so this may never come up in the pilot. Agreed with the owner, 2026-12-25.
- **When it is taken up:** about five minutes of Gemma, eight round replies. It belongs with the item above, since both change when a vision can be passed on.

### How a mystery is noticed
A mystery is a moment that goes against ordinary cause and effect, or a hidden working of the world itself. The owner asked for more careful design here.
- **Known so far:** a box for it in the Narrator's round came back empty eight times out of eight, under two wordings, so it was taken out. The world Chronicler finds them for now. In one try on each of two nights it found three, all from things that happened: two clear and one smaller, which the owner also counts. No night where nothing strange happened has been tried, so filling the box for its own sake is still possible.
- **Where:** `open_mysteries` in `prompts/roles/chronicler-growth-world.md`.

### The Anglerfish's always-known lines
Seven lines it falls back on when a vision has nothing else to show. They are drafts, for the owner to change (`knows` on its sheet).

### A freeze that follows a pause
If the model freezes on a call that was paused earlier, the call waits for good. A freeze without a pause is handled. See `tools/venus_currents.py` and `tests/test_freeze_recovery.py`.

### World building: how a place, a thing or a happening becomes part of a creature's own world
From the `worlding` branch, where the six steps are built. Read `docs/worlding-why-each-question.md` there before changing any of its questions, and `docs/why-each-question.md` before changing any other.

#### Telling the moment something known becomes something else
The owner's idea: when a creature meets something it knew differently, a call of its own writes how it lives through the change. It would come back as prose, and code would save it beside the finished version. It would do what the director and the writer do in the writing loop, from the same blocks, or by running that part of the loop, so there is only one source for both.
- **Why it waits:** the writing loop has to land first.
- **Known so far:** a resident reads the finished version and acts before the Narrator writes, so the Narrator cannot frame that first moment. Fourteen calls with the Octopus and a Garden Terrace that had become a tide pool tried no frame, one sentence of framing, a line to the Narrator, and the old and new joined by the sentence. None of them showed the change being felt. Wherever the old description was still in view, Gemma wrote flagstones and moss. So the new call should be the only place the old one is told.
- **Framing sentence, the owner's words:** "This is how it was to you then. It has become something else and you experience it differently since:"

- **The owner's design, 2026-12-25:** the call sits inside the transformation itself. It is given the creature and the world, the episode so far, a few key memories if there are any, how the thing was, and what it has become, and it is told plainly which is which. Its question, in the owner's words: "How do they experience this transformation in the moment?" It needs enough of the world's own logic to follow why things change. After it, the creature is given the whole transformed thing, framed by what the call wrote. Not yet settled: whether it can be ready in time for pilot 7.
- **What is older always reads as memory,** wherever it appears: in the standing instructions, in the night so far, and in recalled memories.

#### Memories from before a change
The frame can point to three things by name: what it was then, what it is now, and a short account of how the creature lived the change. If the full old description is no longer given elsewhere, it comes back here, so that the memory makes sense.

A memory of a place as it used to be should come back framed as that. Memories already keep their night and place, and finished versions their night and round, so code can tell which came first. Use the sentence above.

#### Making the six steps shorter
One creature and one place took 14 to 16 minutes, and a small happening about 9. Only 2 to 4.5 of that is the transforming, which is the one step that has been pared down.
- **To try:** give the other steps less to read and fewer lines at once. Ask step 1 once and share it, since only `what_they_sense` names the creature. Shorten the known-connections answers. Give the transforming step three or four lines at a time.
- **Keep:** `how_you_know`. The owner: "essential. it improved the quality."

#### Do two creatures come out sensing the same things?
An early version made the Cat and the Octopus too alike. The first step's list of what can be sensed is read by later steps, which could do it again. The owner wants to see how it comes out for each creature first.

#### Things left behind by play
Only the potted seedling is met as a thing of its own. Things made or left in play have no record of their own yet (see "one record for things" in `docs/world-building-build-plan.md`).

#### A question that turns a creature toward the strange
Gemma takes whatever it is given in its stride. The owner's idea: try a question for the residents that has them stop and consider what is strange here.
- **Known so far:** in fourteen calls where a familiar terrace had become a tide pool, the Octopus never once remarked on it. Before adding a box, see "How a mystery is noticed" above: a box for mysteries in the Narrator's round came back empty eight times out of eight.

#### Smaller pieces
- **The leaning lanterns as a real place.** Decided. Ask the owner first what they pictured.
- **The creature's own words.** A last pass where the creature says what the place is to it.
- **Pictures from a finished version.** Choose two or three things, show what is felt, and save how a new thing looks the first time it is drawn.
- **What a smell becomes.** What is a burning wick in an octopus's world?
- **Clusters read as one.** The drowned bell is seen and never heard. Give such pairs a pass together as well as their own lines.
- **Where `affordances` belongs:** in what gives a thing its form, or only in what it does.
- **The Cat's and the Inkblob's empty `ways` lists,** which the owner will fill.
- **Descriptions the owner may want to touch:** the Lichen Stones, the Water's Surface, and whether a pebble drifts in the Deep.

### How creatures write, and how the Storyteller tells it
Turn writing is being rebuilt: a director writes notes, then the creature writes the moment whole. See [turn-writing-plan.md](turn-writing-plan.md). It covers openings too, so read the older items below about the loop with that in mind.

#### No comparison, one, or two that come together
A page reads best when its comparisons work together. In the page the owner liked most, three of them built one idea of what was under the floor. On weaker pages they scattered, often because the director offered two choices joined by "or" and the page used both.
- **Now:** the director is told "Let the comparisons belong together, each one taking {name} further into the same idea of what is happening."
- **If that is not good enough, the owner's two ideas:** "telling the director to provide a single organizing image or idea", or "use code to roll for whether or not a comparison should be advised, and if so, whether they should direct a single organizing image or two organizing images that come together to make a coherent whole by the end."
- **Why it waits:** the owner wants to see first "if the current version isn't good enough as is". So far it has been read on a few single turns, never across a night.

From the design session that planned the Storyteller's rebuild. Numbers in brackets are sections of the private design document (`storyteller-working-document.md`), which holds the longer reasoning.

#### The writing loop for openings and journals
Pilot 7 uses the loop for rounds and meetings only.
- **Why it waits:** an opening and a journal are each already mostly one long piece of prose, so form-filling flattens them least. Neither has been tried in steps.
- **When it is taken up:** first compare an opening with a loop turn from the same night. If they sound like the same creature, leave openings alone.
- **The Jellyfish** goes last in the loop, after the owner has read the others. If pilot 7 starts without it, its order is already worked out in the loop's brief: the director, then each waking part in one reply (what met it and how it moves), then the pulse, then the form. The director's question must not assume an "I".

#### Who sets the scene
Three ways to compare: the creature alone, the Storyteller alone, or both. Both is built now.
- **Why both, for now:** the creature can write a place in its real voice but can't know what readers have been told. The Storyteller knows what readers have met but writes at one remove.
- **What must hold whichever wins:** the owner has settled how each creature sets a scene (3.2), and later episodes need less of it. That is a leaning, never a ban on describing a place again.
- **What it needs:** several stories, so that "readers already know this room" is really being tested.

#### Checking the reader quiz against other methods
The quiz is a reader who sees only the page and answers where, when, who, what moved, why, and what is wanted. It is built.
- **Known so far:** on the old Cat pages it got lost much as the owner did, but missed one unexplained shadow. It also misses confident wrong answers.
- **Best next step:** ask the same questions with one passage in and again with it out. If an answer gets worse, that passage was holding something up. Gemma can do this. It will not notice lost beauty or wondering, so it never decides alone what goes.
- **Already tried, don't repeat:** taking a passage out and measuring how much harder the rest is to predict. With two small models it ranked the three missing lines that had really confused the owner between 34th and 49th of 57, and it partly rewards shared words. Surprise at each word has the same trouble: a fresh image scores as high as a confusing jump.
- **Also untried:** hiding the names and asking a reader who is speaking, to test whether voices differ.

#### Testing the sentence patterns on the owner's own rewrites
Seven patterns behind the owner's line edits are written down (3.11): for example, the body part does the action, and each event gets its own clause.
- **The test:** give the mending step the patterns, never the owner's lines. See whether it finds the same trouble in rewrites held back from it, and in passages the owner never marked. The owner reads before and after, including good lines that should have been left alone. Changing one of those counts as a failure.
- **Keep in mind:** these are defaults, not laws. The Octopus and the Inkblob may run events together, the Jellyfish may be moved by water and light, and the Inkblob may keep "I try".
- **If some prose won't tune:** look for writers on that exact problem before trying more wording, and keep writers who disagree. Different advice can suit different creatures.

#### The Inkblob's two questions
One is built: inside how your own ink feels right now, what do you think the others here are feeling or thinking? The other was never tried: who is on your mind, and what do you think they think or feel about you? The second lets it wonder about friends who aren't there.
- **The test:** the same few moments, each question, with its mood in the body directly above. No "how can you tell?" in either.

#### Shorter memories
A memory from a meeting mixes the Narrator's description with what the creature thought and did. The idea is to trim only the Narrator's part to one plain line.
- **Keep the creature's own words.** The owner thinks memories in its own words are a good thing, and is doubtful about shortening. This is a test only, compared with how memories read today.

#### What a creature takes for granted
Each sheet has a short list of what is normal for that creature. The owner is keeping it as it is, and does not think the Chronicler needs to add to it (2026-12-27): what a creature makes of a moment unfolds in the turn itself, and beliefs it has lived its way to are already kept on their own list.
- **What to read for:** do its readings keep ending up as one of those few lines? If so, show one or two a turn.

#### The Octopus's scene, built by its arms
Agreed in outline. Two pieces are left:
- **An arm corrects what the eyes said.** What looked dry is damp. It is already asked now and then to let an arm disagree with its eyes, so read what that gives before building more.
- **Every detail, and the main thing missed.** A full account of the windowsill, and only then: the Cat has been on it all along. The reader check has to accept this as meant, and the missed thing has to arrive.

#### The Jellyfish's bending image
One image runs through its evening and means something else each time it returns, like light through moving water. It stands in place of a new simile in every line.
- **Known so far:** its card already asks it to carry one image through, changed by the time it comes back. No Jellyfish story has been told yet, so nobody has seen whether that is enough.
- **What to protect:** the repeated-image step must leave a changed return alone. Things *are* what they seem to it, and a plain fact slips through now and then.

#### Three small ideas for story shape, not decided
The owner has not chosen these. The settled shapes are in 3.2.
- **Axolotl:** its story runs a beat behind, so what just happened turns up in the next scene.
- **Anglerfish:** the real signal it missed passes at the edge of its story, unremarked, where a reader can catch it.
- **Inkblob:** its own self shows mostly in the gaps between borrowed shapes.

#### Teaching the check on dropped passages
Each story comes with a short sheet of passages that may have been wrongly dropped, and three taken at random from the pile called safe. The owner's marks on it ("right to drop", "should have stayed") are meant to become the test for the checker.
- **Why it waits:** it needs marks from a few stories.
- **Limit:** a passage unlike the rest of the page may be good or may be garbled. Measuring only chooses what the owner looks at, never what stays.

#### A want told right before the act
"I want to…" is often followed at once by doing it, so a reader may hear it twice. This is only counted for now.
- **The owner's position:** don't take things out yet. In the writing loop the want and the act are written together, which may change this by itself. Look again after that.

#### Lists and moments for the owner to trim
Attitudes, sources of comparison, body feelings for each mood, and kinds of moment are in use as drafted. The owner can trim them at any time. Watch for them narrowing to the same few.

#### Another world's creatures
An evening runs with every creature renamed, and no creature is shown an old name. Three things are left before another world could use this freely:
- A few Narrator examples, and the Diviner's and Chronicler's prompts, still name creatures from this world.
- Those two roles and the Storyteller have not been run with other names.
- Nobody has tried a new *kind* of body, only new names for these.

### Cutting a repeated image in a creature's own words
Joining text is cut; a creature's own words are only suggested for a cut, on the review page. The owner has two real examples still to decide.
- **Known so far:** taking an image out of a creature's own sentence can leave the rest with no cause ("making my edges feel easy", with nothing making them).
- **Where:** `_images` in `tools/venus_storyteller.py`.
- **What works, from three rounds of trials:** ask which showing lands hardest, and whether each other one is changed, understood anew, or only said over. Asking what each showing "gives a reader" let Gemma excuse every one. Code has to find runs of shared words, because Gemma misses them. A cut must leave whole sentences and add no words, and never takes a creature's own first telling.
- **The owner's position:** repeats are easier to judge by reading than by rule. A return that has changed always stays. Don't switch on cutting creatures' own words until the owner has read enough suggestions to trust it.

### Turning points in a creature's own version of a place
Let the Storyteller treat them as strong moments when it chooses. This waits for the world-building branch, which saves each one with its creature, night and round, enough to point at the moment it belongs to.

## Built, and switched off
Turn one on only if the pilot shows it is needed. More of these are in section 7 of [pilot7-build-plan.md](pilot7-build-plan.md).

- **`assign_currents_to_happenings`:** gives the day's quieter currents to a night's happenings, in case the Diviner keeps choosing the loudest ones.
- **`domain_distance_guard`:** rolls again when an image lands too close to the day's work or to the night before.

## Known faults with no fix that worked

- **The Octopus comes out of the water without choosing to.** It swims up toward something bright, and the Narrator carries it through the surface into the air. Likely cause: a place's name says where a body ends up and nothing about how it is in it, so whoever tells the arrival fills that in alone. Two ways of telling the Narrator to stop at the surface failed, and both were taken out. What to look for in the pilot, this included, is in [pilot7-watch-list.md](pilot7-watch-list.md).

- **A page often opens on the air.** The first words are the creature's own ("The air is heavy"). Asking for an opening on the body mends the first sentence only, so nothing was put in. How each creature opens (3.2) may help more.
- **A crossing can still be told twice in three cases:** when the Narrator carries a creature through before its own words do, when a passage mentions it again later, and when two creatures tell one crossing. The usual case is fixed.

## Tried and settled, so nobody tries them again
- **One question at a time in the writing loop.** Every answer told the whole event over, and things were invented. Grouped steps read better.
- **Naming a genre, or writing a moment fresh from bare facts.** The first turned to melodrama. The second lost and changed what happened.
- **Taking out "one sentence" so that mood could set the length.** In today's form it changed almost nothing. In the loop, answers ran two to four times too long.
- **Asking a director which words to reach for.** The owner ruled it out, because it would start a loop of repeated words. (Since 2026-12-27 the director does say what *kinds* of words the creature's own world gives it, at the owner's request. Watch for words it names landing on the page: "heavy" does.)
- **A list of moods with a writing style for each.** Replaced by asking how this creature's voice bends in this moment.
- **Removing overused words by matching them.** Not approved. It fails wherever a word looks the same and does a different job, and "rhythm" suits this world. The owner would rather it came up less often than never.
- **Lowering how close housemates start,** so that they misread each other more. The owner kept it as it is. Dice and varied kinds of misreading do that job.
- **More tries of the separate mood trial.** The writing loop has taken its place.

## Not waiting: these are in pilot 7
Listed because earlier notes put some of them off. The owner moved all four into pilot 7 on 2026-12-25.

What to look for in each is in [pilot7-watch-list.md](pilot7-watch-list.md).

- The writing loop, where a creature writes a turn in small steps with its feeling first.
- Cutting images that repeat across a finished story.
- Folding journal lines into the evening where they fit.
- A detail readers recognise when a second creature tells the same moment.
