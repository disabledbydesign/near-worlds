# Pilot 7: what to look for, night by night

The owner's plan (2026-12-25): one episode, then the second, then the third, reading and tuning between them, then nights 4 and 5, apart or together. What a night can show by itself is looked for here instead of being tested first. `venus_pilot.py run` prints a night's list when that night ends, and leaves it in the night's own folder as `LOOK-FOR.md`.

**Using this page.** Whoever runs a night reads its saved text for each line below and tells the owner what was found, also when the answer is "it didn't come up". Leave a line unticked until it has really been seen, and copy it into the next night's list. Fix nothing on one example without saying that it is one. What waits until after the pilot is in [after-pilot-7.md](after-pilot-7.md).

A story can be told again from the saved nights, so a fault in the telling never needs the night replayed. A change to how creatures write does: start the pilot again with the same day.

## What is tested first, and what a night tests (agreed with the owner, 2026-12-25)

**Tested by itself before night 1:** only the writing loop. It changes every creature's every turn, so a fault in it would spoil the whole night. The two newest arm pieces go along on that same visit to Gemma, a few minutes more.

**Left to the nights:** everything else. A story can be told again from the saved nights, so a telling fault costs minutes and never the night. Lines marked **TEST** below are pieces that have had no other test in their final form: that night is their test, and the owner should hear about each one by name.

| Piece | Where it is tested |
|---|---|
| The writing loop | Four saved moments before night 1, then the whole of night 1, which stands in for a separate practice evening |
| The arms' new variety, and knowing a thing by touch | A few short calls beside the loop's test, then night 1 |
| The Anglerfish's visions and sharing, as finally built | Night 1, or the first night it is awake |
| World building: a place, a thing or a happening becoming part of a creature's own world | Night 2, its first night switched on, and every night after |
| Journal lines folded in, and repeated images cut | The trial story after night 1, then night 2's story |
| A detail readers recognise in a second telling | Night 3's story |

## The other task of pilot 7: a shorter evening

The owner calls this one very important (2026-12-25): cut what does no work, so that a whole episode takes less time, without the writing getting worse. A long pilot is fine. **It begins once there is a night the owner is happy with,** because then every cut can be held up against something good.

**What to look for:** boxes in a reply that nothing needs; context a call is given and does not use; calls that could be fewer, or asked in an order that lets Gemma keep what it has just read.

**How to test a cut**
1. Start from `CALL-TIMES.md` in the night's folder. It says where the time went, by kind of call. Go for the largest first, by the reading and writing columns and not the total: a call can also sit waiting. One saved story took 19 minutes with only 9 of reading and writing. It looked like the mending step, but it was the hour: for about 15 minutes every call waited, whichever step it was, and the calls just before had not waited at all. Another story had 6 such minutes, starting in a different step. So trimming the mending step would not have helped. The wait is inside Ollama, after the model is loaded. The gate's log for that evening shows two to five calls running at once the whole time, with the longest ending in pairs: runs of our own were sharing Venus and waiting on each other. (The gate's clock and the replies' clock seem to differ by some 13 minutes. The other story's stretch isn't in the log.) So nothing else may use Gemma while a pilot night runs, and a night's times only mean something if it ran alone.
2. Every call of the night is kept whole in the night's `calls` folder. Ask the same call again with one thing taken out, a few tries each way, and set the replies side by side. One thing at a time.
3. Before cutting a box, read why it was put there. The reasons are in `docs/why-each-question.md` and `docs/worlding-why-each-question.md` (on the `worlding` branch until it is merged). One that nothing reads may still be what makes Gemma think before the next one, so judge it by the boxes after it.
4. The owner reads before and after. Keep a cut only if nothing is lost.

**Where to begin,** from the last saved evening (three rounds and the Chronicler, no story: 66 calls, about 51 minutes of Gemma). About 31 of those minutes went on reading and 16 on writing, so what a call is given costs more than what it is asked. One evening, before the writing loop, so check it against night 1.

| Kind of call | Calls | Minutes | Tokens read each time | Written |
|---|---|---|---|---|
| The Chronicler on what each creature learned | 6 | 8.0 | 33,500, about half of it afresh | 430 |
| How a gesture lands, in a meeting | 10 | 6.3 | 9,700, all afresh | 100 |
| The Narrator resolving a round | 3 | 5.8 | 16,000, all afresh | 1,540 |
| The Chronicler on each creature's arc | 3 | 4.7 | 24,900, all afresh | 140 |

The second and fourth read the most for the little they write.

## Before night 1
- [ ] **The writing loop has passed its own test,** on four saved moments, and the owner has read before and after. It changes every creature's every turn, so it is the one piece that cannot wait for the night to show it.
- [ ] **Everything has been tested together.** The writing loop, world building, the folded journal lines and the arms were built apart. One full run of the test suite with all of them merged, and one stand-in evening with the loop on, before the first real night.
- [ ] **World building is merged, and set to begin with episode 2:** `from_episode = 2` under `[place_meeting]` in `config.toml`. The owner wants it in this pilot, working in context (2026-12-25). Night 1 runs without it, so that the writing loop is seen by itself. Joining a world already under way has been practised with stand-in replies.
- [ ] **World building and the writing loop have been joined and tested as one.** A creature that writes in steps must read a place as it has become for it, in every step, and the old place only as memory.
- [ ] **The Python with spaCy is where the night runs** (`grammar_python`, same place). Without it nothing stops, but nobody checks for a creature that was turned into landscape.

## Night 1
- [ ] **TEST. Arms:** show the owner the arms' block. Does each arm keep to what it is touching? Code now rolls what each has an itch to do: do they do it, and does it stay plain and bodily? When the Octopus notices, does it inquire first and only then think and act? And in its ordinary turns, does what an arm is at break in on its thoughts, in its own words, and not as a report on which arm is where?
- [ ] **TEST. Knowing by touch:** when a roll lets the suckers tell the Octopus what a thing is, does it read as recognising it? When they don't, does it stay unsure and not name it?
- [ ] **Held fast:** if an arm holds something fixed as the Octopus sets off, is the pull told?
- [ ] **TEST. The writing loop over a whole night:** can the creatures be told apart when they are frightened, and when they are drowsy? Do turns run too long? Does anyone refuse the very thing they just wanted?
- [ ] **The Octopus and the surface:** does the Narrator carry it up into the air before it chooses to come out?
- [ ] **Doorways:** is each crossed once? Is any sentence left without its verb?
- [ ] **The judge:** do the strengths and weaknesses it brings to a roll fit the moment?
- [ ] **Mysteries:** does the world Chronicler keep to moments that go against ordinary cause and effect, and write none when there were none?
- [ ] **TEST. The Anglerfish, if it is awake:** its sheet keeps it away about three nights in four. Read "Visions from Venus" in the transcript. Does it make a vision its own? What did it say its light was for? Did the short piece come across, or everything it said?
- [ ] **Wondering:** does a creature wonder about something and then act on it? Does it come back to it later?
- [ ] **Mood:** does it unfold from what happens, or stay stuck on the opening roll?
- [ ] **Being understood, and misreading:** do rolls between housemates ever fail? Did any misreading come from a real roll? Three kinds have never been seen from Gemma: the wrong moment; busy, so it is missed; sure it landed.
- [ ] **A habit told twice,** once in its own box and again in what the creature does.
- [ ] **The Jellyfish, if it is awake:** do its parts read as parts? Is its "I" rare, but there over time? Does every line start the same way ("My rim…")?
- [ ] **The Anglerfish's "one lit thing":** is it made up when nothing lit is there?
- [ ] **Words that take over,** such as heavy, weight and rhythm. Do the comparisons narrow to the same few?
- [ ] **How each creature looks** matches its sheet, the Cat's coat above all.
- [ ] **TEST. One story told as a trial,** not published as the first (`venus_storyteller.py`, with `--resident` and an `--out` folder of its own). The owner reads it before night 2 builds on night 1.
- [ ] **Time:** what does `CALL-TIMES.md` say took longest? Show the owner. If the night reads well, it is the one to begin trimming from.
- [ ] **A lost connection or a freeze:** did the night stop or recover cleanly?

### Night 1: how the creatures write (a director's notes, then the page)
Two short runs on Venus came first (2026-12-27: 22 pages, single moments, mostly the Cat). The owner chose to let night 1 answer the rest. `docs/turn-writing.md` says how it works. Read each page beside its director's notes, and beside what the others were told.
- [ ] **TEST. Comparisons:** does each creature make its own, or use one from its director's notes word for word? One line was added against this on 2026-12-27 and has not been seen from Gemma. An example from before it: "a claw catching on a loose thread of shadow", in the notes and then on the page.
- [ ] **Comparisons that belong together:** do the ones on a page build one idea, or scatter? If they scatter, see "No comparison, one, or two that come together" in [after-pilot-7.md](after-pilot-7.md).
- [ ] **Voice and feeling:** does one creature's writing change when its feeling changes, or sound the same all night?
- [ ] **TEST. How it might handle what didn't fit:** the owner's line, also not yet seen from Gemma. Does the creature do something about it that suits who it is?
- [ ] **TEST. Openings:** do they start somewhere this creature would notice first, and not all on the light, the sky or the air? One try each on 2026-12-27: 5 of 12 with the new question, 7 of 12 without it.
- [ ] **Openings, a new sameness:** do they all start with the body touching something (belly on silt, floorboards under the mantle)? Does any start from a habit, or from something the creature cares about?
- [ ] **The Jellyfish and the Anglerfish:** if either is awake, read its opening first. Neither has been seen with the new question. Does the Jellyfish slip into saying "I"?
- [ ] **A gesture or a try that goes wrong:** does the creature wonder or guess, or state it as fact ("to them, it was a strike")? Do they all start fretting?
- [ ] **Tries and gestures that miss or half work:** does the Narrator build what happens around the roll? Does it invent an outside cause for a miss? Does the creature hear what came of it before its next turn?
- [ ] **Arriving somewhere:** does the page let a reader feel where they are, or go straight to the first thing noticed?
- [ ] **Mysteries in a place:** does a creature find one for itself, get handed one on arriving, or never meet one? If they are handed over, hold them back on a first visit and let a roll bring them later.
- [ ] **Wanting that becomes doing:** how many pages end in waiting ("I wait")? It was 6 of the last 12.
- [ ] **Endings chosen by the director:** do its notes say how the page should end? None of the 4 pages written at 10 to 12 notes had one that did. It helps explain a page that ends in waiting.
- [ ] **Habits that become a tic:** the Cat's arched back, lashing tail, low belly, wide pupils, "cream-rose" eyes, and grooming to save face. Does a calm Cat do them too? Does any other creature have its own set?
- [ ] **The same sound on a line by itself** (*Thrum. Thrum.*), shared by creatures who should sound different.
- [ ] **"Heavy" and "weight":** how many come from the director's notes? They were the largest source in the first run.
- [ ] **What a creature takes for granted:** do most readings turn into one of the lines on its sheet? If so, show one or two a turn.
- [ ] **Sudden and slow:** does a sudden page go body, then wondering, then doing? Is "all at once" rare? Are startles overplayed? Does a slow moment take its time?
- [ ] **Private thoughts getting out:** is anything from a page, or a hint that a gesture was misread, told to another creature or to the world's record in other words? Only copied words are caught by code.
- [ ] **A moment told again as if new,** above all in the first gesture of a meeting.
- [ ] **Busy limbs:** does the page tell what they are doing? If not, a reader never hears of them.
- [ ] **Journals:** do they look back, or read as one more moment happening now?
- [ ] **Arriving, with memory:** does a creature tell what it remembers of a place as past, or as happening now?
- [ ] **A wondering that comes back:** is one copied from the page (the night's report counts `wondering not on the page`), and does a later memory of it lead anywhere?
- [ ] **A quick body reaction:** the story now has it from the page alone. Is it ever missing from the page?
- [ ] **The Jellyfish drifting:** was it ever carried (`drift` in the dice record)? Does it read as done to the body, not chosen?
- [ ] **The Jellyfish, if it is awake:** count "I" and "you". Do parts that nothing reached start reacting?
- [ ] **Counts for the owner:** how many times a director was asked again, how many pages had no director, seconds for each kind of call, and the longest prompt in tokens.

## Before night 2
- [ ] **World building is switched on.** It must not slip past episode 2. First: the Narrator writes from what a place has become for the creature, and no longer from the first description; and the naming job has been run (`from_episode` does nothing without it; allow 45 to 55 minutes). Allow about two hours more for the night.
- [x] **Folded journal lines are merged.** The owner read three in whole stories and said yes (2026-12-27).

## Night 2
The first story, most likely told by somebody who lives in the house.
- [ ] **TEST. Journal lines** sit where they fit in the evening, in the creature's own words, and repeat nothing already said. No thought comes in twice, in other words either. The review page (`reading.md`) lists what was cut for copying a private note (four words in a row, where it was six) and journal lines left out for repeating: were those right to go?
- [ ] **The ending** lands for this creature, judged by its own way of ending.
- [ ] **TEST. Repeated images:** which cuts were made and which were only suggested? Did a cut leave a sentence that no longer makes sense? Only joining text is cut, so read the suggestions for a creature's own words too ("Images revisited", on the review page). Where a cut passage also told an outcome or a move, is that still told?
- [ ] **Events told twice:** did a line go that the reader needed?
- [ ] **A reader's footing:** are where, when and who clear from the page alone? Does a creature or a thing turn up somewhere without having moved?
- [ ] **Each creature's own shape:** do scene-setting, paragraphs and structure differ from the trial story's? Are a creature's quirks left alone by the mends?
- [ ] **Feeling:** does what lay behind a passage survive the editing? None of the notes attached to a passage may land on the page.
- [ ] **What a folded journal line holds:** thoughts and feelings, never events, and "they" means the right creature.
- [ ] **Small things lost with a dropped gesture,** which nobody else mentions, such as the Cat tapping at the monitor.
- [ ] **TEST. World building:** does each creature live in its own version of the place, in what it does and notices, and in the Narrator's words too? Does the first description still show through? Are two creatures' versions of one place truly different? How much longer did the night take?
- [ ] **From one night to the next:** does what lingered come back? Does anybody contradict the night before?

## Night 3
The first time a second creature tells moments readers may already know.
- [ ] **TEST. A detail readers recognise** shows in a moment both creatures shared. If this teller shared none with the first, tell the story again through one who did (`--resident`).
- [ ] **The two stories agree** on what happened, and differ in what it was like.
- [ ] **Images repeated from the first story,** as well as within this one. Looking back at earlier stories is the part of that step Gemma has never been tried on.
- [ ] **Something readers have met before** is not introduced to them again.

## Nights 4 and 5
- [ ] **A first Jellyfish story.** None has ever been told. If its turn does not come, tell one with `--resident`.
- [ ] **World building over time:** do a creature's places and things grow from night to night, and does a change feel like a change to it? What the owner has in mind for that is in [after-pilot-7.md](after-pilot-7.md).
- [ ] **Sameness:** do nights, places and images begin to repeat? If the happenings keep choosing the day's loudest currents, or images sit too near the day's work, see the two switches in [after-pilot-7.md](after-pilot-7.md).
- [ ] **The Anglerfish's counts** in the pilot report: how many visions, which answers, how many came across.
- [ ] **Everything still unticked above.**
