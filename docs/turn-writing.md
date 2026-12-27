# Turn writing

With turn writing on, a director makes notes for the creature and the creature writes its turn as a page. Small choices are asked after the page. The switch is off as shipped; the page can contain private thoughts, and some readers may pass them on.

Set `[turn_writing] on = true` in `config.toml` to enable it. Creatures whose bodies gather and scatter keep their existing form.

The code is in `tools/venus_turn_writing.py`; shared wording is in `prompts/turn-writing/`, and each creature’s own wording is on its sheet.

If a creature sounds wrong, look at the shared wording and then its sheet. If it misunderstands where it is or whom it has met, look at the Narrator. If the happening itself is dull or repeats, look at the Diviner.

A page writer’s meeting memory uses its own words for how its body showed a feeling. Those words may leave out the deed itself—what was pushed, given, or touched—until a later meeting prompt brings what came of it. A final beat may have no such account at all. If a round's small call fails and that creature then begins a meeting that ends after one beat, it has no memory of that meeting.
