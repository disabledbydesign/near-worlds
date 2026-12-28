# From story to GIF: design spec

**Status: draft 2, 2026-12-27.** The Human has agreed the direction and the points marked *agreed*. Everything else is *proposed*. Trial pieces exist, listed next. Nothing runs from story to GIF by itself.

| Trial piece | State | Where |
|---|---|---|
| Picture lists by hand | Cat and Octopus done. Inkblob to do | `private/story-to-gif/` |
| Rough cut to watch | Octopus made and watched: the story doesn't come across yet (section 16). Cat and Inkblob wait on that | `private/story-to-gif/rough-cuts/` |
| Puppets: how creatures are drawn, *agreed* | The Octopus is the first. Eight named arms, each restless in its own way. Poses, touches, picks things up, looks closely, changes colour, slides along. The parts any creature can use are kept apart, ready for the next one | `puppets/` in the world folder. Start with its `README.md` |
| Whether Gemma can see pictures | Yes, with mistakes (section 15) | `private/story-to-gif/sight-test/` |

**What it covers:** turning a finished Storyteller story into the GIF for the keyboard screen.

**In short:** go through the whole story and work out what could be seen. Make a rough, timed version of all of it on the computer. Watch that, choose a moment, and animate only that moment properly.

**This spec does two jobs:**

- **It describes the system** that turns a story into a GIF. Part A goes from story to rough cut. Part B goes from rough cut to GIF.
- **It describes how we find out the parts we can't know yet.** That is Part C. Some of this spec stays blank or guessed until a first pass on real stories, and then gets filled in here.

**Marks on section headings:**

- **[ready]**: can be built from as written, once approved
- **[first guess]**: good enough to start with, and expected to change after the first pass
- **[blank]**: waiting for the first pass

---

## 1. Decisions

### Agreed by the Human

| Decision | When |
|---|---|
| Build the pictures from the Storyteller's finished story | 2026-12-24 |
| Show things visually wherever we can: feelings through the body, smell through the act of smelling | 2026-12-24 |
| Rough-cut the whole story, then learn from it which kinds of moments suit the GIF. Don't guess ahead of time | 2026-12-24 |
| We see the teller's body from outside, in a world that looks the way it is for them | 2026-12-24 |
| The night's saved record may fill in where everyone is, and only that. The story wins any conflict | 2026-12-24 |
| Every episode gets a rough cut if it helps the choosing and can be automated | 2026-12-24 |
| Creatures are built as puppets with movable parts and reused across stories. 3D waits until after v1 | 2026-12-27 |
| Each story and its GIF take one resident's point of view, and the point of view rotates | 2026-12-15 |
| No approval of each episode in the long run | 2026-11-29 |

Every GIF and all text are kept, and every write to the keyboard needs the Human's yes ([story-machinery.md](story-machinery.md)).

### In the docs, but needing the Human's yes

Written down earlier as proposals, or called agreed with no record of it. This spec leans on the first three.

1. Places are drawn once and reused, as creatures are. Models arrange them; they don't redraw them.
2. Models return data, and our code draws from it. No model-written programs run unattended.
3. Feeling shows through pose and place, and the text may hold more than the GIF shows.
4. When a needed pose doesn't exist, use another shot that keeps the story, or hold the episode. Flag it either way.

### Replaced by this spec

`story-machinery.md`, Episode workflow step 6, says to choose the visible moment first and rough-cut it afterwards. That order is reversed here. That step now points to this spec (2026-12-27).

---

## 2. The whole path

| Stage | What happens | Who does it |
|---|---|---|
| 1. What could be seen | Each passage becomes one or more pictures described in words | Code groups, Gemma answers small questions |
| 2. Where everyone is | A running record of place, position and what is in view | Code |
| 3. Rough cut | One rough picture for each, held for a set time, beside its text | Code |
| 4. Choosing | Watch, and say which moments work as pictures | The Human now, a model later if it does this well |
| 5. Short storyboard | The chosen moment, with enough around it to make sense without words | Gemma proposes, code checks |
| 6. Final animation | Main poses, then movement between them, then light | Code, from reviewed art |
| 7. Check and save | Size, length, colours, loop. Then it waits | Code, then the Human before any upload |

The rough cut never goes to the keyboard. It is too long for the screen, and each upload wears the memory ([memory-wear.md](memory-wear.md)).

---

# Part A: from story to rough cut

## 3. What comes in [ready]

`story.json` from the Storyteller. It already has what stage 1 needs:

- passages in reading order, each with an ID
- what kind of passage it is: `body`, `reading` (what they notice), `wondering`, `feeling`, `action`, `thread` (one arm of the Octopus), `opening`, `journal`
- for each scene: place, time of day, weather, whether Venus is up, mood, who else is there

**Needed from the Storyteller, found while trying real stories:**

- The Inkblob story's first scene has an empty `places`. Every scene needs one.
- Joining passages have no kind. They can hold action, so they get read like an `opening`.
- The older Jellyfish story has no kinds at all. Only stories in the newer format can be used.

## 4. Stage 1: what could be seen [first guess]

### Grouping passages into pictures

**When something reaches the teller, the story usually gives three passages: what they noticed, what they wondered, what their body did.** Those make one picture. Code can group them by kind, with no model.

**An `action` passage often holds more than one picture.** ("Stands, stretches, trots over, jumps up.") Gemma splits these.

**Several parts can move at once.** The Octopus's `thread` passages happen together, so they share a picture. The clearest one or two arms act and the rest stay quiet. The Jellyfish's separate parts work the same way.

Every passage ends up in one of three states:

- **shown** in its own picture or pictures
- **shared** with its neighbours
- **no picture**, with a reason

Code refuses a story with any passage unaccounted for.

### Small questions for Gemma

One question per call. Each has an easy way to say "nothing here". These describe the jobs. The prompt wording still has to be written in the world's voice and read by the Human before it runs.

| Question | Answer |
|---|---|
| Does this action hold more than one picture? | yes or no, then one line for each |
| What does the body do? | a list: one part and one movement per line |
| How did this reach them? | seen, heard, smelled or tasted, felt on the body, or unseen |
| Does the passage say where anyone is? | yes or no, then a spot from that place's list |
| Is the teller taking something to be other than it looks? | yes or no, then one line on what it is for them |
| Which pose fits? | one from that creature's list, or "none of these" |

### A comparison, or how the world is?

This is the hardest judgement in Part A. Stories are full of comparisons, and only some belong on screen.

- **How it is for the teller: draw it.** If the Cat takes the Octopus for a many-legged cat, we see one.
- **A comparison: leave it in the text.** Colour spreading "like spilled wine" is colour spreading. There is no wine.
- **Not sure: draw it plainly** and mark it for a look.

**One conflict with the art guide.** In the Cat's story the Octopus gives off light. The guide doesn't give the Octopus a glow. Under the agreed rule the light belongs in the Cat's GIF. The guide would need a line saying so.

### Showing what can't be seen

| In the story | On screen |
|---|---|
| A feeling | That creature's own body (next table) |
| A smell | The act of smelling. Show the thing smelled too, if it is there to see |
| A sound | Stopping. Ears or body turning to where it came from |
| Something unseen | Only the reaction. The thing stays unseen, even when the night record knows what it was |
| Wondering | Looking, leaning, looking again, a small test |
| Pretending | The act and the slip together: grooming, with one eye open |
| Remembering | The teller now. Don't replay what we have already watched |
| A thought with no outward sign | No picture |

No written words, smell lines or thought bubbles in the picture.

### Each creature's own way

Starting points from the character sheets and art guides. Smelling and tasting poses are still to be drawn.

| Creature | Smelling or tasting | Feeling shows in |
|---|---|---|
| Cat | Nose lifts, whiskers come forward, head leans in | Ears, eyes, spine, tail |
| Octopus | An arm-tip touches, suckers turned to the thing | Colour, skin texture, how tightly it is coiled |
| Inkblob | *Proposed:* the near edge ripples and leans that way. Its story does have it follow a scent | How spread or tight it is, its surface, its eyes |
| Axolotl | *Proposed:* goes still, gills flick toward it. It senses traces in water | Gills: flushed, pale, or flat |
| Jellyfish | **Doesn't smell.** If the text says it did, show nothing and report it | Pulse, drift, how filaments hang |
| Anglerfish | None on its sheet. It reads light and pressure | Its lure: raised, dimmed, out |

## 5. Stage 2: where everyone is [ready]

Code keeps a running record, updated picture by picture: place, each creature's spot, which way it faces, how its body is held, who is touching whom, and the light.

Each place needs a short list of named spots. For the Study: the desk, behind the monitor, the keyboard, the sill, the floor by the desk, the middle of the floor, the corner.

**Filling a gap:**

1. The story says: use it.
2. The story doesn't say: use the night's saved record for that round (`visible_activity`, `room_events`, and `what_they_did`).
3. Neither says: they stay where they were.

**A move nobody mentioned becomes a short linking picture,** so no one jumps across the room. In the Cat story the Octopus changes place twice this way.

**When the story contradicts itself:** go with what the body was last shown doing, and mark the slip. Slips are listed for the Storyteller, not quietly repaired. A second telling of the same evening may differ on purpose, because the worlds differ. That isn't a slip.

### An arm the Octopus hasn't noticed

An arm can get on with something by itself until a roll says the Octopus notices. The night record keeps it on the turn's card, under `body.unnoticed`: which arm, what it holds, whether that thing is fixed in place, and each turn's feeling and doing. The Storyteller hears of it only once the Octopus does.

**Staging rules (the Human, 2026-12-27):** a reaction needs a cause we can see the instant before. The arm squeezes the pinecone, that hurts, and it lets go as the Octopus goes pale: one quick beat, not a lull. The pale starts at the head and flows on into the arm that did it, last but without a wait. Resting arms always fidget a little, each on its own timing, with the curls rolling open and shut and not just swaying. The ends also bend back the other way at odd moments, so the movement feels random and not like a pattern repeating. One arm wandering off is then easy to miss. The dark far arms are drawn behind the lighter ones. Whatever lies behind sits a little higher and takes a thin shadow from what covers it, or it looks as if one arm passes through another. Every arm has one fixed depth, kept in the puppet and not in the scene, so an arm can't start behind another and end up in front of it. A close look is really close: the pinecone comes up beside the eye, with a small gap to look across. Arms stay in proportion to the body, so things have to be close enough to reach. An arm acting unnoticed is behind the Octopus, or on the side its eye is turned away from. And the Octopus feels a tug as soon as the arm goes tight, not after a long stretch.

**Open, for the Human:** may the pictures show the arm at it before the Octopus notices? We watch the body from outside, so we could see it. But the agreed rule lets the night record fill in positions only, and this would show an action the story hasn't told yet. *Proposed: yes, for this one case.*

## 6. What each picture records [first guess]

| Field | Holds |
|---|---|
| `passages` | IDs it comes from |
| `where` | place and time of day |
| `who` | each creature in view, its spot, which way it faces |
| `body_does` | list of one part, one movement |
| `answers` | what it reacts to, and whether that is seen, heard, smelled, felt or unseen |
| `for_the_teller` | anything that looks different in their world |
| `light` | what is lighting the scene, and any change |
| `hold` | seconds |
| `pose` | a pose name, or `none` with one line saying what is needed |
| `filled_from` | `story`, `night record` or `stayed put`, for each position |
| `notes` | slips, doubts |

## 7. Stage 3: the rough cut [first guess]

**What it is:** a page that plays one still picture after another with its passage beside it. The words are for review only.

**Everything is equally rough.** Every creature is a flat dark shape with eyes, and every place is a few plain blocks. The Cat has 52 finished poses and the Axolotl has none. If the Cat looked finished, we'd choose Cat moments for the drawing and not the moment.

**The shapes still have to show posture,** because body language is what we're judging. Each creature needs a small rough set: resting, alert, low, stretched, curled or tight, moving, reaching, recoiling, and touching another.

**Colour appears only where it is the acting,** such as the Octopus going pale.

**Starting holds, to be changed by watching:**

| Picture | Seconds |
|---|---|
| A quick action or flinch | 1.5 |
| Most pictures | 3 |
| A new place, or stillness after something unseen | 3.5 to 4 |

**On the page:** play, pause and step; the text beside each picture; a place to write a note on any picture; missing art and slips listed at the end.

**First try, by hand:** the newest Cat story's 55 passages made 41 pictures lasting about 2 minutes. 29 of the 41 need something not drawn yet. The full list is in `private/story-to-gif/cat-a-silver-dust-mote.md`.

**First one to watch:** the Octopus story "Rose-Gold Pulses". Its 48 passages made 42 pictures lasting 127.5 seconds. `build.py` makes the page and the written list from one hand-made file, and refuses a story with any passage missing or out of order. The page can also hide the words, to see whether the pictures make sense alone.

**Not quite equally rough yet.** The Cat is a flat outline taken from its existing poses. The Octopus is flat too, but has inner lines and a lot of colour, because colour is its acting. Keep that in mind when comparing their moments.

## 8. What code checks, and what needs eyes [ready]

**Code checks:** every passage accounted for; every creature somewhere; no unexplained jumps; poses and spots exist; no one smells who can't; nothing drawn for something marked unseen.

**A person judges:** whether the feeling reads, whether the rhythm works, whether it is any good. In one study the best of nine vision models named an interface animation's purpose 64% of the time ([AniMINT](https://aclanthology.org/2026.findings-acl.629/)). A model saying it understood proves little.

---

# Part B: from rough cut to GIF

## 9. Which kinds of moments work [blank]

**Empty on purpose.**

*Filled in by pass 1 (section 16).*

## 10. Choosing without the Human [blank]

*Filled in by pass 3 (section 16). What we'll try:*

Once there are notes from a few rough cuts, a model chooses from the same stories three ways: from the text, from the text and picture list, and from those plus the rough pictures. Its choices and reasons are read beside the Human's.

- If the rough pictures help, every episode keeps them.
- If the picture list does as well, rough cuts are only for building.

## 11. The short storyboard [first guess]

- One moment, with its cause before it and its result after it.
- It has to make sense with no words. Test: someone who hasn't read the story says what happened.
- One clear action at a time.
- It needn't cover the story. The text can hold more.

## 12. The final animation [first guess]

**Limits of the screen** ([protocol.md](protocol.md), visual kit guides):

- 240×135 pixels, at most 140 frames, each at most 500 ms
- one palette of up to 256 colours, no dithering
- so 70 seconds at the very most. The finished pieces so far run about 12 to 23 seconds

**Order of work:** main poses, then the movement between them, then light and reflections.

**From the art guides:** the acting creature fills about 35 to 65% of the screen height. Use big changes of pose, since tiny ones disappear. Planted feet stay put. Don't bend a still picture to fake movement. The end returns naturally to the start.

**The drawing code needs joining up.** The Cat, Inkblob and Octopus each have their own renderer with its own scene format, and none stages two creatures. The stories need them together. One shared format, built from section 6, comes before any final animation.

## 13. Checking, saving, sending [ready]

- Code checks size, frames, timing and colours, and makes a preview in the screen's own colour format.
- Saved with the episode: the picture list, the rough cut, the storyboard, the scene data, the GIF, and which art versions were used.
- If something fails, the episode waits. The story text is kept either way.
- Nothing is sent without the Human's yes. No timers and no automatic retries.

---

# For both parts

## 14. Art we need [first guess]

| | Have | Missing |
|---|---|---|
| Creatures | Poses for the Cat (52), Inkblob (40), Octopus (18, old design). A trial puppet of the Octopus's new design | Axolotl, Anglerfish, Jellyfish. The Cat's new design isn't settled |
| Together | The puppet's arm can rest on another creature | Leaning, pressing, settling together. The Cat and Octopus stories both turn on touch |
| Senses | The Octopus tasting | Smelling and tasting, for everyone else who does |
| Places | 6 of 18 | 12 places |
| Time | Evening | Deep night and predawn. The trial stories are set then |

Each rough cut adds to this list, and what the stories ask for most gets drawn first. Rough cuts don't wait for any of it.

### How new art gets made (agreed 2026-12-27; the Octopus is built, the rest is still a plan)

**The Human has chosen this way forward, to be extended from what the Octopus trial made.** Build each creature as a puppet with movable parts, instead of collecting finished poses. A puppet is drawing code that keeps the body, head, ears, eyes, tail or arms separate, with a set of positions for each. A new pose is then usually a new combination, with nothing new to draw.

**Why this looks possible:** the Cat, Inkblob and Octopus sheets were all drawn by code. The Cat's already has separate functions for body, head, ears, eyes and tail. The Octopus's has one that draws an arm along any path. That code then saves fixed pictures, and the scenes can only use those.

**Why it may be worth it:** the hand-worked Cat story lacks art for 29 pictures. By one reading of the list, about 20 could come from moving parts, changing light or colour, or placing two creatures together. About 7 need a new body shape or view. 2 are places at a new time of day. This assumes finished puppets for both the Cat and the Octopus.

| Step | What happens | Who or what |
|---|---|---|
| Sort the picture list | Each picture is marked: we have it, the puppet can do it, or it needs drawing | Code, from the parts list |
| Pose the puppet | Choose named positions, such as "ears: toward the sound". Never raw numbers | Gemma chooses, code turns names into positions |
| Touch | The arm's end is fixed to a named spot on the other creature. The arm is its own layer, so it can pass in front | Code |
| Light and colour | Night versions, one-sided glow, the Octopus's moving skin patterns, chosen by name | Code |
| Add a missing part, body shape or view | Extend that creature's drawing code | A strong online coding model, now and then |
| Look | Beside the creature's existing poses, at the screen's real size | The Human |
| Keep | Save it by name and version, and add it to the catalog | Code |

**An ordinary episode uses no online model.** If something is missing, it uses another shot and the gap goes on the list.

**What could go wrong:** joints may look stiff or muddy at this size, some shapes (a curled loaf, an arched back) may still need drawing whole, and any combination may be possible without looking right. Whole drawn poses stay available for those.

**Angles are limited, on purpose for now.** The puppets and places are flat. Each creature gets a few drawn views (side, three-quarter, back), added when stories need them. Variety comes from wide and close shots, flipping, framing, layers that pass in front, and light. A new angle on a place is a new drawing.

**Parked until after v1:** 3D models of places, and perhaps creatures, rendered down to this pixel style. That would free the camera, but the models have to be built and the results may lose the hand-placed look. The rough cuts will show how often a story needs an angle we lack.

**First trial (2026-12-27; the Human's response to the look and the moving skin: "these are incredible"):** the Octopus's new design, which existed only as generated pictures, drawn by code from separate parts. It made a calm pose, tasting with an arm tip, resting an arm on the Inkblob, and a dark cloud crossing its skin. One pose took four skin colours with no redrawing, and the same arm settled on all 12 Inkblob shapes in the newer study. Skin can also move: waves that run from the body out along the arms, rippling light, spots that swell in turn, and a blush that spreads from a touch. Each pattern travels through several colours, not two (the Human asked for more variation). **Two kinds, with different meanings (the Human's distinction, held loosely):** a feeling ripples around the rounded body from inside, while hiding can lie flat across it, copying what is behind. The eye can look around and blink. Some previews hold a frame longer than the screen's 500 ms limit and would need splitting before any keyboard use. It can also act: in a 7-second clip one arm uncurls, rises and tastes the air, and the taste ripples inward from the tip. The in-between pictures were worked out by code. **Arms with a life of their own (2026-12-27):** the puppet now has all eight arms, under the character sheet's names. The two far middle ones stay hidden behind the body until they act. No arm can be drawn longer than a set limit, a little over its coiled length; the code refuses. The front arm may go as far as it does tasting in the redesign picture. Two silent clips follow the arm mechanics, shaped by the Human over several rounds ("everything else looks fantastic"): an arm finds a pinecone and brings it home while the eye looks elsewhere, then it squeezes, that hurts, and the Octopus goes pale, then scoops it up and holds it up close to its eye to look; and the Octopus sets off while an arm still holds a post, and is pulled up short. Not covered yet: two arms at one thing, and a thing brought to the beak, which is hidden under the body. Not tried: walking (the body only slides), a view from another side, a finished place behind it, the Cat as a puppet, or Gemma choosing the positions. Files: `puppets/` in the world folder, where the README says how to add a clip, a pose, a feeling, a prop or a new creature. New creatures are built there, on the same shared parts.

**Counting reuse, so far:** in the Octopus story the puppet can already do 15 of the 42 pictures. 12 need only a new position. 15 need something drawn, and 7 of those come from two things: moving along the floor (5) and lying flat and spread wide (2). These are Claude's readings, made while listing. The Inkblob list is next. Then count what comes back across all three.

## 15. Which models [blank]

| Job | Now |
|---|---|
| Small questions about the story | `gemma4:26b`, following [gemma-tuning-guide.md](gemma-tuning-guide.md). Not yet tried on this |
| Looking at rough pictures | **`gemma4:26b` can see pictures here (2026-12-27).** Shown one dock picture three times, it described the pier and the arm trailing toward the water each time. It called the Inkblob an octopus twice, and once gave it a mouth it doesn't have. So it can look, but needs to be told who is in the picture, and its details can't be trusted unchecked |
| Drawing new art | **Recommended, one small trial:** an online coding model extends each creature's drawing code when something is missing (section 14). It is occasional and reviewed, so it needn't be local. Image models are a second choice, for concept pictures to work from |

**What the model machine has (checked 2026-12-27):** an RTX 4060 with 8 GB of graphics memory, and 48 GB of ordinary memory. `gemma4:26b` already runs split between the two. The smallest drawing candidate, [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), asks for about 13 GB. Any candidate would need a compressed version, or to run partly from ordinary memory, which is slower. Neither has been tried. Story models and a drawing model probably can't be loaded together, so drawing should be its own job.

Every model reply is saved so a stopped run can resume ([save-and-resume-plan.md](save-and-resume-plan.md)).

---

# Part C: finding out the rest

## 16. The passes that fill in this spec

Each pass ends with changes to this document. A blank gets written, a guess gets corrected, and the Human reads the change before the next pass starts.

### Pass 1: watch whole stories, rough

**Do:** make rough cuts of one Cat, one Inkblob and one Octopus story, from picture lists made by hand. No model is involved. The Human watches each and says what works, in their own words, noted beside the picture they were watching. They go first, before seeing anyone else's list. Kinds of moment get named afterwards, from the notes, and may differ by creature.

**Fills in:**

| Section | What we learn |
|---|---|
| 9, blank | Which kinds of moments work |
| 4 | Whether feelings, smells and unseen things read the way we guessed |
| 6 | Whether a picture needs to record anything else |
| 7 | How long to hold pictures, and how rough is too rough to read a body |
| 11 | How much a moment needs around it to make sense |
| 14 | Which missing art the stories ask for most |

**The other three creatures:** the Axolotl, Anglerfish and Jellyfish get the same pass when they have stories in the newer format. Until then their rows in section 4 stay guesses. The Anglerfish also has to show us how long stretches of time could look.

**First watching (2026-12-27), the Octopus story.** The Human: "i dont really follow any story visually yet." Section 9 stays blank, because no kind of moment has worked yet. Two likely reasons, both Claude's reading:

- **Little is being done.** The Human's own diagnosis: the Octopus isn't doing anything when the story opens, and should be. It arrives, feels the light, and listens to the floor. A silent picture needs someone at something, and then a change.
- **The cut doesn't join up.** It gives each passage a still of its own, so nothing shows one thing leading to the next.

**Before the Cat and Inkblob cuts:** try a short stretch where each picture follows from the last, with movement where one thing causes another. Backgrounds stay plain blocks and aren't being judged.

**What the pictures need from a story:** someone already at something when it opens, with a thing in hand and a place to do it. That belongs to the evening itself and not to this spec. It is a separate proposal, and a first list for the Octopus is drafted in the world folder for the Human to read. Neither is in use.

### Pass 2: see what can be automated

**Do:** code groups the passages and tracks positions. Gemma's questions are tried one at a time. The results are read beside the lists made by hand.

**Fills in:**

| Section | What we learn |
|---|---|
| 4 | Whether Gemma can tell a comparison from how the world is for the teller. Try this first, since much rests on it |
| 5 | Whether slips should go back to the Storyteller before the pictures are made |
| 15 | Which model does which job, including whether Gemma can see pictures |

### Pass 3: see whether a model can choose

**Do:** the three-way comparison in section 10, on stories the Human has already chosen from.

**Fills in:** section 10, and whether every episode keeps its rough cut.

### Pass 4: finish one moment

**Do:** take one moment the Human chose all the way to a finished GIF on the computer.

**Fills in:** sections 11 and 12, including the shared drawing format, and what one moment really costs in new art. Also whether a story might get two GIFs, or none.

## 17. What gets built when

| Before | Build |
|---|---|
| Pass 1 | The rough shapes and the rough-cut page. *Working for the Octopus and Cat in the Study. The Inkblob and its places are next* |
| Pass 2 | Grouping, position tracking, Gemma's questions |
| Pass 3 | The choosing step |
| Pass 4 | The shared drawing code, and the art for that one moment |
| After pass 4 | The joined-up run from story to waiting GIF |

## 18. Where this comes from

- **Rough cuts come before expensive animation,** and whole sequences get cut there: [StudioBinder](https://www.studiobinder.com/blog/what-is-an-animatic/)
- **Asking "can this be shown?"** of prose: [StudioBinder](https://www.studiobinder.com/blog/how-to-adapt-a-book-into-a-screenplay/)
- **Describing the picture before drawing it** did better than working from raw story text, on very short stories: [Roemmele et al.](https://arxiv.org/html/2509.22940v1)
- **A record of where things are** keeps shots consistent, and exact checks catch what a model's opinion misses: [StoryBlender](https://arxiv.org/html/2604.03315v1)
- **Matching story words to existing art** is where one system struggled: [Narrative-to-Scene](https://arxiv.org/html/2509.04481)
- **Smell lines get misread,** sometimes as heat: [Bhatia et al. 2024](https://vbn.aau.dk/ws/files/708369221/Bhatia2024CHI.pdf)
- **Cause, high point and result** as the shape of a short picture sequence, from comics: [Cohn 2014](https://www.frontiersin.org/articles/10.3389/fpsyg.2014.00680/full)

No one we found rough-cuts a whole prose story and then chooses from it. That part is untested.
