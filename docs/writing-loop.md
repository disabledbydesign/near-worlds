# The writing loop

A round or a meeting can be written in small steps of prose instead of one long form. It is **off** as shipped. Off, every prompt is the one form's, byte for byte.

**Status:** built and tested against stand-in replies. It has not been tried with the local model as built. An earlier sketch of it was, on four moments, and that is where the shape below comes from. Whether it reads better is not known.

## Why

Filling in one long form flattens the prose: every box tends to come out in the same few even sentences, however the creature feels. In steps, a creature's feeling can change how its sentences are built and not only which words are in them.

## Turning it on

| Where | Setting |
|---|---|
| `config.toml` | `[writing_loop] on = true` |
| each creature's sheet | `[voice] writes_in_steps = true` |

Both are needed. A sheet with `where_the_i_lives = "gathers_and_scatters"` may not say `true` yet: the steps speak to a "you".

Openings, journals and the small calls (a body's first answer, a lost part, sharing a vision, taking a turn up) stay as they are.

## The steps

| Step | What it answers | Reply |
|---|---|---|
| 1 | a novelist says how this creature's own voice bends in this moment, six to eight notes | JSON |
| 2 | what reached it, one question for each thing it caught | prose |
| 3 | what crosses its mind, what it wonders, what its parts are at | prose |
| 3b | a choice, only when there is one | JSON |
| 4 | what it feels, how the body shows it, a small habit | prose |
| 5 | what it wants, and what it does, in one reply | prose |
| 6 | where it leaves the body | JSON |

A step with nothing to ask is skipped. Every call goes through the caller it is given, named like `cat.round1.step2`, so `tools/venus_call_times.py` counts each step apart.

**The conversation is kept as ever:** the whole turn as the form words it, then one reply under today's box names. So forgetting, withholding, the journal, the Narrator, the Chronicler and the Storyteller all work on what they always have. The night as prose is made afresh from it for each prompt.

**Each small call stands in the night without its asking.** Where a small call is made, `venus_narrator.py` keeps what the creature was given beside the message, apart from what it was asked (`keep_situation`, `venus_steps.Given`). Nothing is ever cut out of a prompt to find it. A body's first answer is told once, by the turn it leads into. **A new small call must keep its situation too,** or it stands in the night whole, with its asking.

**Steps 2 to 5 open with the same text to the letter,** up to the end of the moment, so the model reads it once. What differs comes last. A test holds it to that.

**The map comes only where a turn can end somewhere else:** in step 5 of a round, between the moment and what has been written so far, and in step 6. The places are named in one line, as the opening names them, and only those with something written under them are drawn out below it. When all of them have something, the line is left out. A meeting has no map.

**A part's name stands before its answer** in what is written so far and in the night, unless the question's `kind` is in `SAYS_WHOSE`: a `thread` is told in whole sentences that say themselves whose they are. Two or three parts at one thing are asked as if they were one.

**A question every awake part is asked in the same words can be asked once,** with each part after it as a number and a name. Its wording for that is `ask_for_all`, beside `ask` on the sheet. With one part awake, or when a step is asked again one question at a time, a part gets the whole `ask`.

## Where things go: two tables

Both are in `tools/venus_steps.py`.

- **`HOMES`** sends each box to a step: a shared box by its name, a creature's own by its `place`, `kind` and `on_page` on the sheet, and anything with fixed choices to 3b. A box that meets no row, or two, stops the test run, and a sheet with such a question stops an evening before it begins.
- **`BLOCKS`** says which steps see each block of the standing prompt. A block it does not know stops the turn too.

**To split a step in two:** add a row to `STEPS` where it should be asked, and change the step on the rows of `HOMES` that move. The rest follows, tests included. For example, to ask for the feeling apart from the small habit, add `("4b", PROSE)` after step 4 and send the row with `sheets.FELT[:2]` to `"4b"`.

**To add a box:** nothing, if it is a creature's own with a `place` and `kind` already in use. A new shared box needs a row.

**To use the novelist or one step alone:** `turn = begin(...)`, `ask = turn.asking(caller, label)`, then `turn.direct(ask)` or `turn.write_step(ask, "4")`.

## The wording

Each question comes from the same line the form uses (`prompts/roles/resident-round.md`, `resident-exchange.md`, or the sheet), so the two cannot drift apart. Where a few words belong to only one of them, the line holds both, in marks:

| Mark | Shown |
|---|---|
| `[[form:…]]` | in the one form |
| `[[steps:…]]` | in the steps |
| `[[nothing:…]]` | in a step, when this box may be left empty. `may_be_empty = true` on the sheet says that it may. A question with this mark and no such setting may be empty in the steps alone |
| `[[together:…]]` | in an `ask_for_all`, when one of the names stands for several parts |
| `[[follow:…]]`, `[[stay:…]]`, `[[continue:…]]`, `[[linger:…]]`, `[[turn_aside:…]]` | in a step, once that has been chosen |
| `[[journey:…]]`, `[[elsewhere:…]]` | in either, only on a turn that has one |

A sheet's own questions, and its `[mysteries] tell`, can hold the first three. In the words of a small call, `[[form:…]]` goes around the asking.

Everything else the steps say is in `prompts/block-text.toml` `[writing_steps]`.

## What the steps leave out of the one form, and why

| Line | Why |
|---|---|
| "Return only valid JSON…" | a step of prose asks for none |
| "Writing as … right now", "Before you answer:", the `##` headings | headings of the form; their lines stand under others |
| "Respond to this round as…", "You are in a direct exchange…" | "How to write it" says who is writing |
| "Where things stand: …" | the moment says it in full |
| "How this evening finds your body: …" | told once, as the feeling it comes in with |
| "As a feeling moves through you, let it move your sentences: how long they run…" | only the creature's own part of it is kept, for the novelist |
| "Answer it for yourself in `what_this_place_is_to_me`…", among what the place does | said with the question itself, in step 2 |
| the map, in a meeting | a meeting never asks where to go |
| the descriptions of `notices` and `awake_parts` as lists | code numbers what was caught, and asks each part by name |
| a part's `ask`, when several parts are awake and the sheet has an `ask_for_all` | the question stands once above their names, in that wording |
| the dice, the character sheets, the stats, the roles, "how the night goes" | how the evening is run, not something to write from |

`tests/test_venus_steps.py` holds the same list, and fails on any other line that reaches no step.

## When a reply can't be read

| What came back | What happens |
|---|---|
| answers missing or misnumbered | the step once more, then each question by itself |
| an empty answer where one is needed | that question once more, then left empty |
| "nothing", where a box may be empty | the box is empty |
| no list from the novelist | once more, then the turn is written without notes |
| a choice or a form that can't be read | once more, then that box is left out |
| no act at all | step 6 is skipped, and the Narrator takes the turn up as it does now |
| a lost connection | left to the engine |

Each is counted, in `episode.json` under `writing_steps`, on the night's transcript and in the pilot's report. If one of them happens often, its prompt is wrong.

## What is saved

- The novelist's notes, at the turn's `card["director_notes"]`, for the Storyteller. The Chronicler never sees them.
- Every step's prompt and reply, in the night's `steps/` folder.
