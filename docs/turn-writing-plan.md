# Turn writing: build plan

**Status, 2026-12-27:** the method works in trial scripts. The engine does not use it yet. The next session builds it.

**The idea.** Before a resident writes, a director (a novelist who knows them well) works out how they feel, what drives them, and how their own voice would express this moment. The resident then writes the turn as a piece of prose, with those notes in front of them. Openings work the same way.

## One component, one place to look

Everything about *how a turn is written* lives together. `tools/venus_steps.py` already does most of the job: it is switched on for each resident, keeps what a creature was given apart from what it was asked, retries, logs its calls, and begins with a novelist. Rework it instead of building beside it.

| Part | Where |
|---|---|
| The code | `tools/venus_steps.py`, renamed `tools/venus_turn_writing.py`. (`venus_voice.py` stays: it rolls the card and reads the sheet's own questions.) |
| The shared wording, which names no creature | a new folder, `prompts/turn-writing/`: `director.md`, `writer.md`, `labels.toml` |
| Each creature's own wording | its sheet |
| How it works, and where to look | `docs/writing-loop.md`, rewritten as `docs/turn-writing.md` |

**When something is off:**

| What is wrong | Where to look |
|---|---|
| A creature sounds like the others, flat, or in the wrong mood | `prompts/turn-writing/`, then its sheet |
| One creature's metaphors, habits or misreadings | its sheet |
| It misunderstands where it is, or who it has met | not here: the Narrator (`places.toml` `ground`, `block-text.toml` `[first_meeting]`) |
| The happening itself is dull or repeats | not here: the Diviner |

Keep that last pair of rows. Good notes cannot rescue a turn that was told the wrong thing.

## The calls

| | Director | Resident |
|---|---|---|
| Opening | feels, drives, guidance (JSON) | the opening's own form |
| Each round or meeting | the same, and sees what the last director said of the feeling | the page, as plain prose |

The page goes to the Narrator as the creature's `what_i_do`, the way its act does today. A few small choices are asked beside it (below). The old steps 2 to 5 go.

**What the director gets:** the world's tone, the creature's sheet, how it sees the world (what it takes for granted, where its metaphors come from), its voice, how it misreads things, memories under their own heading, the episode so far, its mood and what the mood is for, the last notes on the feeling, what is happening now.

**What the resident gets:** the same facts and the notes. It does not get the metaphor wording itself: only the director does (version C in the trials).

## The wording

It is the owner's, tested line by line. **Carry it over word for word.** Change it only with the owner.
- **Whole example prompts,** one of each kind for each creature: `studies/turn-voicing/example-prompts/` in the world folder.
- **Each creature's own wording,** to move onto the sheets: `studies/turn-voicing/wording.toml` there.
- **The script that builds them:** `trials/cleaned_prompts.py` in the private story-machinery folder. The Jellyfish has its own, `cleaned_jellyfish.py`.

**The check that matters:** the engine's prompts for those saved moments must match the example prompts exactly. Then retire the scripts, so that there is one copy.

## Decided

- The director says how long and what shape. No length in the resident's prompt.
- No dice for comparisons, and no line about them for the resident. The director advises.
- The director is not asked for words the creature would never use (see the tuning guide).
- Ask for what is wanted. Leave out what to avoid.
- The nudges (one habit, one thing it sometimes does) stay, used only if they suit the moment.
- Shared prompts name no creature.
- A stranger is known by what they are: a cat is the Cat. A creature may come to have its own name for a friend later.

## To build

1. **Hand the page to the Narrator.** No new step (the owner, 2026-12-27). The Narrator already turns an act into what others can sense, and is already told to leave private thoughts out: `visible_activity` in a round, `what_they_did` in a meeting. What to know:
   - **In a round it already gets the whole reply, private thoughts and all.** Only a meeting hands it the act alone.
   - **At the end of a round, a page works as it is.** Tried once with four pages in it: `visible_activity` held only what could be seen.
   - **In a meeting the prompt has to change.** See "The meeting prompt" below. Private thoughts stayed out from the start, but the old prompt told the moment being answered all over again, as if the one answering had made it.
   - **Only the places Chronicler must not read a page.** It keeps the shared record of what each place is made of, and is promised that it never sees private thoughts. Give `venus_places.visible_actions` the Narrator's outward account instead. A resident's own Chronicler and the story Chronicler should have the whole page: they already get private thoughts. The crossing step reads the creature's own words for its own story, so check only that a page is not too long for it.
   - **Three small answers for code:** where it is heading (`move_to`), whether it follows what reached it (`do_i_follow`), whether it pulls away from a meeting (`pulling_away`). Keep the old last step for this. It hands the finished words back with "Go by the words themselves", and took about 4 seconds a turn. Asked afterwards, the choice comes out of the writing instead of steering it. `do_i_follow` moves there from step 3b. A journey already under way (`journey_choice`) can go with it.
   - Check every reader of the other old boxes before dropping one (`how_i_read_it`, `what_i_wonder`, the feeling boxes, `notices`).
2. **Sheets:** move the wording above onto them. The Axolotl's sheet still has its older voice line.
3. **The creature's own question for a quiet turn:** picked by hand in the trials. The Cat has none. **For now, a stand-in:** "no question" is one of the choices the code rolls, so with one question on a sheet it comes every other round after arriving, whatever is happening. That is not yet the rule for a quiet turn, which waits until the engine can tell what is sudden.
4. **What counts as sudden:** picked by hand in the trials. **Now** the Narrator says how each thing comes and whether it hits all at once (`first_contact.how_it_comes`). Not yet tried on the local model.
5. **Bodies whose parts act for themselves** (`where_the_i_lives = "gathers_and_scatters"`): use the engine's `gathers` wording instead of a separate script. The Jellyfish's page was tried once.
6. **Awake arms:** the Octopus's arms are listed for it, but they are not asked anything.
7. **A lost mood:** `venus_context._gen_character_tonight` reuses the name `frame` for each lingering state, so a creature with one loses its mood's sentence. The script works around it.
8. **Memories:** they have their own heading saying that none of it is happening now. No page has been written with one yet.
9. **Several turns in a row** have not been tried. Everything so far is an opening and one turn.

**Time:** about 2 to 2½ minutes for an opening and a turn together, on the local model.

## The meeting prompt (`narrator.exchange`)

Agreed with the owner on 2026-12-27 and tried on three saved pages (`trials/narrator_gets_a_page_12.py`, and `_14.py` for gestures that go astray). A whole one is in the world repository, `studies/turn-voicing/example-prompts/meeting-*.txt`. **(owner)** marks the owner's own wording: keep it word for word. The rest is a draft that tested well.

In this order:

1. **`# {Speaker} and {the listener}`**: the place, who is who, how they know each other, the ways they have learned, who else is there, and the first-meeting part if it is one.
2. **`# Here is what has happened so far`**: the whole night from the *listener's* side (owner). `venus_steps.night` already tells a creature's night that way. Say that "you" and "I" in it mean the listener.
3. **`# Pick up here`** (owner): "**This is where the action left off.** Next comes what {speaker} did. Tell what happens as {listener} perceives it."
4. **`## What {speaker} did, in their own words`**: the two lines about what is already over (below), then the page.
5. **`## What really happens`**, only when something was rolled (owner): "{Speaker}'s words say what they meant to do. The dice have decided the outcome, and that is your story to tell. Build the moment around it: tell {listener} what happened. Where {speaker}'s words say one thing and the dice another, tell the story based on what the dice say."
   - "**What {speaker} tried:**" the judge's own short phrase for the roll (`what` in `action_judgments`).
   - "**What came of it:**" one line for each outcome, in place of the raw roll:

   | Outcome | Line |
   |---|---|
   | works, with something extra | It works, and something small and lovely comes of it that {speaker} never planned. Show both. |
   | works | It works, just as {speaker} meant it to. |
   | partway, or at a price | It only partly works, or it costs {speaker} something small. Show how far it gets, and what gets in the way or what it costs. Let the turn come from {speaker}'s own body, or from the very thing it was reaching for. |
   | goes differently | It goes differently from what {speaker} meant. Show the try, show it miss, and show what happens instead. Let the turn come from {speaker}'s own body, or from the very thing it was reaching for. |
   | a comic mishap | It turns into a harmless, comic mishap of {speaker}'s body, clumsy or silly or sideways, and leaves everyone fine. Show the try, show it go sideways, and show how {speaker} ends up. |

   A natural 20 has wording in `venus_dice.py` already. Holding rolls and contests also reach this prompt today, and have no line yet.
6. **How it reaches {listener}**, then the instructions the prompt already has, unchanged.

**Answer boxes, in this order.** The order matters: each one is settled before the next is written.

- `already_over`: "for the story's record alone, name in a few bare words everything in {speaker}'s words that {listener} did, with its sounds and splashes."
- `what_came_of_it`, only when something was rolled (owner): "1–2 sentences told to {speaker} as "you", saying what came of what they tried, as {speaker}'s own senses would tell them. Keep to what {speaker}'s own body experiences. How {listener} took it stays out."
- `what_they_did`: as now, with "from {speaker}'s own body, leaving what you named in `already_over` wholly out, and telling the same outcome you gave in `what_came_of_it`, now from {listener}'s side" added.
- then the boxes there are today.

**When the gesture goes astray.** Some kinds in `[misreading]` hide things from the listener on purpose. "From {speaker}'s own body" and "telling the same outcome" would work against them, so when one of them is in play (`venus_misreading.NARRATED`), code gives this ending to `what_they_did` instead: "leaving what you named in `already_over` wholly out, and giving only as much of what really happened as **How it reaches {listener}** lets through". The kind's own first box (`ANSWERED_FIRST`) comes after `already_over` and `what_came_of_it`, and before `what_they_did`. The one who acted still learns what its own body did, and never that it was misread.

**What is already over.** Code decides when, with no text matching: show these lines and the `already_over` box only when the listener is the one who acted just before, so that the speaker is answering them. On a meeting's first gesture nobody knows what is being answered, but the listener's last moment can still be in the page: the *splut* was one. So when the speaker had been shown something the listener did before it wrote (from the second round on), ask `already_over` and keep only the sentence that is true either way, "Any shape, sound or spray in …". This shorter form has not been tried on the local model. "Whatever {speaker} takes them for" is for strangers, so show that part only on a first meeting.

- "What {speaker} is answering is {listener}, whatever {speaker} takes them for. Any shape, sound or spray in {speaker}'s words that came from {listener} is {listener}'s own doing, and {listener} has already lived it."
- "{Speaker} starts by living that last moment over again. Your story starts after it, with the first thing {speaker} does because of it."

**Tell the one who acted what came of it (owner).** Today a creature hears its outcome only at the end of the round. Give it `what_came_of_it` at the start of its next turn in the meeting, before what the other one did. If the meeting ends first, it goes to the end-of-round step. Its memory of the meeting should keep it too: `beats_by_resident` now saves only what it meant to do (`i_began`). A gesture that was misread stays hidden from the one who made it.

**A bug to fix with this (owner agrees): old rolls are handed over again.** `own_rolls` goes in with every gesture a creature makes in a meeting. On a saved night a failed try at counting a light's pulses was handed over with two later gestures that had nothing to do with counting. Give a roll only with the act it was made for: the round's own act, when that is what opens the meeting.

**What the trials showed.** One to three tries each, all on the same *splut*, so check it on other nights:

- The dice were ignored in 2 misses of 2 when the prompt only said "It doesn't come off". With a line saying what to do, all 6 misses and both partway results became part of the story.
- For the Axolotl's page, laying the prompt out in order was not enough, and neither were the two lines: the *splut* came back every time. Its page has the old moment in the middle of what it does, not at the start. With `already_over`, it stayed out in 2 of 2.
- With `what_came_of_it` answered last, the Cat was told it stumbled and the Inkblob was told of calm grooming. Answered first, the two agreed.

- Gestures that go astray, all five kinds the Narrator words, one try each, each with a missed reach on top. Nothing hidden got out, with the first wording or the second. But with the first, 4 of 5 misses were blamed on something from outside that had not happened (a surge of water, a shuddering dock), and two kinds then showed the dock instead of the creature. "Let the turn come from…" was added for that: 1 of 5 still brought in a current, and all five were about the creature. Watch for invented events: other creatures there would have felt them.

**Not tried yet:**

- A long night in part 2. The trial's was one opening and one act. Check the length and the time late in an evening.
- A gesture that goes astray with nothing rolled, or towards a stranger. The trials had a missed reach towards a friend.
- A first gesture that answers something only the speaker noticed. It may need a line: "Just before this, {speaker} had met: …"
- Whether the listener's guesses about others start coming true. If they do, add: "What {listener} supposed about others is only its guess. Go by what {speaker} does."
- More room than "1–2 sentences" in `what_they_did`, if outcomes feel squeezed.

## Built in the engine already

- **First meetings.** The first time a gesture reaches a resident from somebody it has never met, the Narrator is told so, given the listener's senses and the other's looks, and asked to describe them on the listener's terms. Later beats and later nights are as before. `[first_meeting]` in `block-text.toml`; `has_met` in `venus_narrator.py`. A gesture that goes astray does not count as the meeting: the next one does. Parting gestures and simply being in the same place are not covered.
- **Places say what is underfoot,** so a water creature is not put in water on dry land.

## Ideas waiting

- **If comparisons scatter:** see "No comparison, one, or two that come together" in [after-pilot-7.md](after-pilot-7.md).
- **If the feeling cannot turn within a page:** a step that sets out the feeling, thought and act first, for the director to work from.
- **If "never" and "avoid" still crowd the notes:** code flags the clause, the director rewords only that clause, and a note that is nothing but a ban is dropped. Every flag, verdict and whole note is logged with its source and shown in the episode report. Count what is left first: the question that asked for most of them is gone. Notes with *never*, *avoid*, *do not* or *don't* went from 72 of 336 (rounds 7 to 9) to 8 of 72 (round 10). The moments differ, so that is only a first look.
- **Private names** for friends, after some meetings.
- **First visits:** first contact with a place already has a step in multinatural mode (`venus_meeting.py`). Check that it reads as a first visit.
- **Reword the Axolotl's "fingertip-by-fingertip" habit.** It was copied onto four pages out of four.

## Watch while building

- **The director's own phrases land on the page.** In the last three pages, *"poorly aimed pounce"* and a texture that has *"forgotten its purpose"* came straight from the notes. The notes are told not to write any of the story. The results read well, so ask the owner before changing it.
- **"Heavy"** is still on every page.
- **Three pages in the last round, one try each.** The Cat's was the first with its dry humour in it. The habit it was dealt that turn was the one about grooming a paw after a flinch, so the nudge earned its place there.
