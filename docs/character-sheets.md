# What a character sheet can hold

These optional settings make one creature think, misread, sense and be told differently from another. A new world gets all
of it by writing its own sheets: no code or shared prompt names a creature. A sheet without them plays as sheets always have.

`tools/venus_sheets.py` checks every table when a sheet loads. A misspelled key stops the run and names the file and the key,
because a silent typo would look like a creature that simply has no voice.

```toml
[body]
look = "..."                     # its appearance, stated as fact, so that no markings get invented
others_find = "..."              # what others learn by meeting it that it does not know about itself.
                                 # The Narrator and the others are told; the creature never is
in_play = "..."                  # what comes of its own way of acting. Only the Narrator is told

[voice]                          # reaches the creature on the card just above its reply
attitudes = ["..."]              # things it tends to do; one is rolled each turn
feeling_moves = ["..."]          # how its sentences move with whatever it is feeling as it tells a thing; all are shown
wonders = "..."                  # what its wondering is like; asked once a round and once in a meeting, and it may have none
habits = ["..."]                 # ways of thinking or telling; one is rolled, never one that restates the attitude
comparison_sources = ["..."]     # things from its own life to compare with
comparison_odds = { none = 5, one = 3, two = 1 }   # "none" asks for plain telling

[[questions.round]]              # its own boxes in the reply. Also: questions.exchange, questions.opening, and questions.arrival (asked in the first round at a new place)
key = "what_holds_my_watch"
kind = "reading"                 # reading | wondering | feeling | action | thread: how the Storyteller treats it
place = "before_action"          # before_notices | before_action | after_action
ask = "..."
instead_of = "notices"           # optional: a shared box, or a list of them, that this one stands in for
per = "part"                     # optional: asked once for each part that is awake
when = "whole"                   # optional: only when the whole body gathers ("whole") or a busy part comes back ("returns")
on_page = false                  # optional: kept for the record, and never placed in a story

[misreading]
root = "..."                     # why it gets others wrong. For people; never sent to a model
leans = { details_without_the_whole = 3 }   # odds on top of a base weight of 1 for every way of misreading
normal_for_me = ["..."]          # what it takes for granted, which may be set beside a moment that goes astray

[mood_feels]                     # more ways each mood sits in this body. One is rolled each turn, among these and the line in [mood_tells]
calm = ["...", "..."]            # each a small bodily happening, whole on its own

[moments]                        # which kinds of moment this creature leans toward (names from prompts/moments.toml)
tried = { interrupted = 1 }      # when it attempts something
read = { a_dry_joke = 2 }        # when another's gesture comes across to it

[passing]                        # small things that brush past its senses, on some rounds, with nobody signalling
chance = 0.4
places = ["..."]                 # where they can happen (leave out for anywhere)
senses = [{ felt = "...", was = "..." }]     # it is given only what it felt. The Storyteller is told what it was

[self]
where_the_i_lives = "one_centre" # one_centre | centre_with_parts | gathers_and_scatters
parts = ["..."]                  # named parts that may act for themselves
awake = { 1 = 3, 2 = 2, 3 = 1 }  # odds for how many are awake
brushed = ["the edge"]             # parts others touch by accident. One that is touched and left keeps it as its own memory, and learns over the nights
whole_chance = { 1 = 0.25, 2 = 0.375, 3 = 0.5 }    # chance that a pulse takes in the whole body, by parts awake
gatherings = { no_self = 1, hint = 1, i = 1 }      # what a whole body holds when it gathers

[storytelling]
nights_needed = 3                # evenings it must have been present for before it tells a story
journal_ending = { woven = 1, alone = 0 }
for_arranging = "..."            # how its scenes, time and gaps are built
for_joining = "..."              # how it gets from one moment to the next
paragraphs = "..."
own_ways = ["..."]               # habits of a sentence that the mending step leaves alone
opens_on = ["room", "glint"]     # where a scene may open: body | surface | companion | glint | shift | room | watched (leave out for any but the last two)
go_easy_on = ["..."]             # habits to thin when they crowd a story. Left out: only the trailing dots

[nature]                         # rarely needed: what the engine would otherwise work out from the rest of the sheet
knows_only_the_deep = false      # left out: true if The Deep is the only place in [whereabouts]
sends_signals = false            # left out: the same answer as knows_only_the_deep
takes_shapes = false             # left out: true if [body] has a form_vocabulary

[recall]
prefer = ["..."]                 # what its memory leans toward
slots = 3                        # how many memories come back at once
```

## Rules
1. **The Chronicler writes these tables back whole.** It can't change them yet.
2. **What was rolled is saved with the turn.** Nothing rolled comes back while other lines are still waiting. The sheet holds the
   creature's nature, not a record of what was used.
3. **Whatever is held back from a creature is saved for the Storyteller,** beside what was really so.
4. **A creature is never told that it might misread something.** Dice change what it is given, and it answers that honestly.
5. **For a creature that gathers and scatters, nothing addresses a "you".** Prompts named `<role>-gathers.md`, and lines under
   `[gathers.<section>]` in `prompts/block-text.toml`, are used in place of the usual ones wherever they exist.
6. **The engine never decides anything by a creature's name.** What it needs to know is in `[nature]`, or worked out from the sheet.
   A creature with no `[whereabouts]` lives in the house and is there every evening.
