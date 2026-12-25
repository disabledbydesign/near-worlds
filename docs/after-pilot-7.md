# Put off until after pilot 7

One list of design work the owner has agreed can wait, so that it is easy to find and nobody has to piece it together again. Started 2026-12-25.

**Using this page.** Before planning new design work, look here first. When something else is put off, add it: what it is in plain words, why it waits, what is already known, and where to read more. When something is taken up again, move it out. Nothing here is decided beyond what it says.

## Waiting

### Visions the Anglerfish can look back on
Today it can share only the vision it had that same night. The owner's idea: let visions come at any time, whether or not there is someone to tell, and let it draw on all its past visions when it chooses what its light is for.
- **Why it waits:** nothing is broken, and it needs new roll odds and more testing.
- **Known so far:** right after a vision, it chose to share eight times out of eight. The nightly and pilot reports now count each answer, how many visions came, and how many shared pieces came across. Set the new odds from those counts.
- **Where:** `tools/venus_mysteries.py`, `[mysteries]` on its sheet, `mystery` in `rules/dice.toml`.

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

## Would be nice in pilot 7, but it can go ahead without them
Move each one down to "Waiting" if pilot 7 starts first.

- **More varied arms.** Left to themselves, the Octopus's arms mostly pull a thing closer. They should do more kinds of things (`lost_part_asked` on its sheet).
- **Knowing a thing by touch or taste.** Only looking tells the Octopus what a thing is. A good roll could let its suckers tell it too (`found_text` in `tools/venus_own_parts.py`).
- **Opening a meeting with a vision.** The Anglerfish is asked whether it is sharing only when it answers somebody. A gesture that starts a meeting cannot carry a vision.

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
