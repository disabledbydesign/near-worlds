# Turn writing

With turn writing on, a director makes notes for the creature and the creature writes its turn as a page. Small choices are asked after the page. `config.toml` has it on for pilot 7. With no setting it is off: the page can contain private thoughts, and some readers may pass them on.

Set `[turn_writing] on = true` in `config.toml` to enable it.

The code is in `tools/venus_turn_writing.py`; shared wording is in `prompts/turn-writing/`, and each creature’s own wording is on its sheet.

A body that notices in parts, with no single "I" inside it (`where_the_i_lives = "gathers_and_scatters"`), has its own templates (`*-gathers.md`) and its own labels (`gathers` in `labels.toml`), because nothing may call it "you". Its parts are named to it before the page, along with how far the pulse goes. The questions on its sheet come after the page, in the same small call as everyone's: each part that something reached says what it met and how it moved, and keeps that as its own memory. None of it is told to a reader a second time.

Every piece of prose a creature writes for the story has a director first:

- **An opening** is the one form, filled in from the director's notes.
- **A round or a meeting** is a whole page, with the small choices asked after it.
- **A journal** is a whole page too. The director is told that it looks back, and what it is for, mostly in the words the creature itself is given. Its smaller parts (what it made of others, what lingers, the Anglerfish's signal) are asked afterwards in the same conversation, with the notes and the journal in front of it, because they are for the story as well. If no page comes, the old form is sent.

Two short things come before a page without a director. What busy limbs are doing is given to the page as something its reader has not seen, and the Storyteller has it from the page alone. What a body did before it could think is asked first, so that the page can build on it. It is given to the page in the same way, and the Storyteller has it from the page alone too.

When a creature has just come into a place, its director is told whether the creature's own map already had it, and whether readers have been there with this creature in an earlier episode. It is shown the place as it is (its description, or what it has become for this creature), and apart from that, what the creature remembers of it, said to be memory. A creature that stayed where the evening found it has not arrived anywhere.

The Narrator says of each thing that reaches a creature, in a round or a meeting, how it unfolds (`how_it_unfolds`), in a few words for the director alone. The director is asked to guide the pace of the page from it. In a round the Narrator also answers yes or no to whether it hits all at once (`hits_all_at_once`). On a yes, the page is asked to be fast, and the director is asked to show the body reacting first, then the wondering, then what the creature does about it. Something caught only at the edge is never sudden, and neither is a gesture in a meeting.

After a page, the creature is also asked to copy out a sentence where it wondered about something. Code keeps it only if those words are on the page, and it comes back in that evening's memories. A body in parts is not asked: each of its parts already keeps what it made of what it met.

A creature whose sheet has `[drift] needs` is rolled for in each round where it chose to go nowhere. On that number or more, the water carries it to a place beside the one it is in.

When a creature's gesture goes astray, or something it tries goes wrong, its director is asked once what the creature would make of that, from only what it saw, heard and felt (`[amiss]` in `labels.toml`). It is asked when the one the gesture was meant for answers, or on the creature's next turn if the meeting ended first or nobody noticed. It is never told what the other creature took the gesture for. A creature that the dice left sure it was understood is not asked. This is the one exception to the rule that no creature is told its gesture was misread. Only its director knows, and the owner asked for it.

Those two questions, on arriving somewhere and on something going wrong, each have a box of their own in the director's reply (`setting_the_scene` and `what_did_not_fit`, worded under `[its_own_box]`). Each is there only on a turn that asks its question. In the first run on Venus both were asked only in the middle of the prompt, and none of the four directors answered them. The notes that come back join the rest, so the creature still reads one list. If one of these boxes comes back unusable twice, it is left out and the other notes are kept. An opening has one too, `where_they_begin`, with a question of its own (`[begins_with]`): nearly every creature used to open on the sky or the air, whatever the evening, so its director now works out what this creature would notice first. How many other notes the director is asked for is set once, by `HOW_MANY_NOTES` in `venus_turn_writing.py`.

The world's record is told a misread gesture both ways: what was done, what reached the other creature, and what they took it for. No creature is shown that record, with one way round it: a mystery the world's Chronicler has written down can come to a creature that has visions, word for word, so one made from a misread gesture could carry the hidden half with it. A place's own record is told only what was done. This changes evenings with whole pages switched off too.

The Storyteller is not told what a misread gesture really was. It learns only that the teller's own reading is meant.

If a creature sounds wrong, look at the shared wording and then its sheet. If it misunderstands where it is or whom it has met, look at the Narrator. If the happening itself is dull or repeats, look at the Diviner.

When one creature turns to another, the Narrator is given the listener's whole night, then the speaker's page, and tells what reaches the listener (`narrator.meeting` in `prompts/context-map.toml`; its wording is in `prompts/block-text.toml` under `[meeting]`). If dice were rolled for that act, it first settles what came of it. Only the one who acted is told that, at the start of its next turn, or at the end of the round if the meeting is over by then. It is never told that a gesture was misread.

One thing here changes evenings with whole pages switched off too: a roll is now told only with the act it was made for. Before, every later gesture that creature made in the meeting was handed the same old result.

A page writer’s meeting memory uses its own words for how its body showed a feeling, and what came of anything it tried. A deed that needed no dice—something given or touched—may still be missing from it. A final beat may have no such account at all. If a round's small call fails and that creature then begins a meeting that ends after one beat, it has no memory of that meeting.
