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

### Cutting a repeated image in a creature's own words
Joining text is cut; a creature's own words are only suggested for a cut, on the review page. The owner has two real examples still to decide.
- **Known so far:** taking an image out of a creature's own sentence can leave the rest with no cause ("making my edges feel easy", with nothing making them).
- **Where:** `_images` in `tools/venus_storyteller.py`.

### An arm that corrects what the eyes said, and a Jellyfish image that comes back bent
Two small extras. The Octopus is already asked now and then to let an arm's taste or touch disagree with its eyes, so read what that gives before building more. The bent image needs a second Jellyfish night to bend one from.

### Turning points in a creature's own version of a place
Let the Storyteller treat them as strong moments when it chooses. This waits for the world-building branch, which saves each one with its creature, night and round, enough to point at the moment it belongs to.

### World building: how a place, a thing or a happening becomes part of a creature's own world
From the `worlding` branch, where the six steps are built. Read `docs/worlding-why-each-question.md` there before changing any of its questions, and `docs/why-each-question.md` before changing any other.

#### Telling the moment something known becomes something else
The owner's idea: when a creature meets something it knew differently, a call of its own writes how it lives through the change. It would come back as prose, and code would save it beside the finished version. It would do what the director and the writer do in the writing loop, from the same blocks, or by running that part of the loop, so there is only one source for both.
- **Why it waits:** the writing loop has to land first.
- **Known so far:** a resident reads the finished version and acts before the Narrator writes, so the Narrator cannot frame that first moment. Fourteen calls with the Octopus and a Garden Terrace that had become a tide pool tried no frame, one sentence of framing, a line to the Narrator, and the old and new joined by the sentence. None of them showed the change being felt. Wherever the old description was still in view, Gemma wrote flagstones and moss. So the new call should be the only place the old one is told.
- **Framing sentence, the owner's words:** "This is how it was to you then. It has become something else and you experience it differently since:"

#### Memories from before a change
A memory of a place as it used to be should come back framed as that. Memories already keep their night and place, and finished versions their night and round, so code can tell which came first. Use the sentence above.

#### Making the six steps shorter
One creature and one place took 14 to 16 minutes, and a small happening about 9. Only 2 to 4.5 of that is the transforming, which is the one step that has been pared down.
- **To try:** give the other steps less to read and fewer lines at once. Ask step 1 once and share it, since only `what_they_sense` names the creature. Shorten the known-connections answers. Give the transforming step three or four lines at a time.
- **Keep:** `how_you_know`. The owner: "essential. it improved the quality."

#### Do two creatures come out sensing the same things?
An early version made the Cat and the Octopus too alike. The first step's list of what can be sensed is read by later steps, which could do it again. The owner wants to see how it comes out for each creature first.

#### Things left behind by play
Only the potted seedling is met as a thing of its own. Things made or left in play have no record of their own yet (see "one record for things" in `docs/world-building-build-plan.md`).

#### Smaller pieces
- **The leaning lanterns as a real place.** Decided. Ask the owner first what they pictured.
- **The creature's own words.** A last pass where the creature says what the place is to it.
- **Pictures from a finished version.** Choose two or three things, show what is felt, and save how a new thing looks the first time it is drawn.
- **What a smell becomes.** What is a burning wick in an octopus's world?
- **Clusters read as one.** The drowned bell is seen and never heard. Give such pairs a pass together as well as their own lines.
- **Where `affordances` belongs:** in what gives a thing its form, or only in what it does.
- **The Cat's and the Inkblob's empty `ways` lists,** which the owner will fill.
- **Descriptions the owner may want to touch:** the Lichen Stones, the Water's Surface, and whether a pebble drifts in the Deep.

## Built, and switched off
Turn one on only if the pilot shows it is needed. More of these are in section 7 of [pilot7-build-plan.md](pilot7-build-plan.md).

- **`assign_currents_to_happenings`:** gives the day's quieter currents to a night's happenings, in case the Diviner keeps choosing the loudest ones.
- **`domain_distance_guard`:** rolls again when an image lands too close to the day's work or to the night before.

## Known faults with no fix that worked

- **The Octopus comes out of the water without choosing to.** It swims up toward something bright, and the Narrator carries it through the surface into the air. Two ways of telling the Narrator to stop at the surface failed, and both were taken out. What to look for in the pilot, this included, is in [pilot7-watch-list.md](pilot7-watch-list.md).

## Not waiting: these are in pilot 7
Listed because earlier notes put some of them off. The owner moved all four into pilot 7 on 2026-12-25.

What to look for in each is in [pilot7-watch-list.md](pilot7-watch-list.md).

- The writing loop, where a creature writes a turn in small steps with its feeling first.
- Cutting images that repeat across a finished story.
- Folding journal lines into the evening where they fit.
- A detail readers recognise when a second creature tells the same moment.
