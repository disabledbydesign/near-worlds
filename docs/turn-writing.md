# Turn writing

With turn writing on, a director makes notes for the creature and the creature writes its turn as a page. Small choices are asked after the page. The switch is off as shipped; the page can contain private thoughts, and some readers may pass them on.

Set `[turn_writing] on = true` in `config.toml` to enable it.

The code is in `tools/venus_turn_writing.py`; shared wording is in `prompts/turn-writing/`, and each creature’s own wording is on its sheet.

A body that notices in parts, with no single "I" inside it (`where_the_i_lives = "gathers_and_scatters"`), has its own templates (`*-gathers.md`) and its own labels (`gathers` in `labels.toml`), because nothing may call it "you". Its parts are named to it before the page, along with how far the pulse goes. The questions on its sheet come after the page, in the same small call as everyone's: each part that something reached says what it met and how it moved, and keeps that as its own memory. None of it is told to a reader a second time.

If a creature sounds wrong, look at the shared wording and then its sheet. If it misunderstands where it is or whom it has met, look at the Narrator. If the happening itself is dull or repeats, look at the Diviner.

When one creature turns to another, the Narrator is given the listener's whole night, then the speaker's page, and tells what reaches the listener (`narrator.meeting` in `prompts/context-map.toml`; its wording is in `prompts/block-text.toml` under `[meeting]`). If dice were rolled for that act, it first settles what came of it. Only the one who acted is told that, at the start of its next turn, or at the end of the round if the meeting is over by then. It is never told that a gesture was misread.

One thing here changes evenings with whole pages switched off too: a roll is now told only with the act it was made for. Before, every later gesture that creature made in the meeting was handed the same old result.

A page writer’s meeting memory uses its own words for how its body showed a feeling, and what came of anything it tried. A deed that needed no dice—something given or touched—may still be missing from it. A final beat may have no such account at all. If a round's small call fails and that creature then begins a meeting that ends after one beat, it has no memory of that meeting.
