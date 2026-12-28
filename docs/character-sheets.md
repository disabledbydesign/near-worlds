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
kind = "reading"                 # reading | wondering | feeling | action | thread: how the Storyteller treats it. With turn writing on, a thread is told without its part's name in front, so ask for whole sentences
place = "before_action"          # before_notices | before_action | after_action
ask = "..."                      # may hold a few words for the form only, or for turn writing only, between `[[form:` or `[[steps:` and `]]`
instead_of = "notices"           # optional: a shared box, or a list of them, that this one stands in for
per = "part"                     # optional: asked once for each part that is awake
when = "whole"                   # optional: only when the whole body gathers ("whole") or a busy part comes back ("returns")
on_page = false                  # optional: kept for the record, and never placed in a story
ask_for_all = "..."              # optional, with per = "part": the same question asked once for all the awake parts, when turn writing is on (docs/turn-writing.md). The form never shows it
may_be_empty = true              # optional: the creature may have nothing to say; its `ask` has to say when to answer `null`, and, for turn writing, in words that can be answered in prose: "...[[form:; or `null`, when nothing reaches you]].[[nothing: If nothing reaches you, write only: nothing.]]"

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
awake = { 1 = 3, 2 = 2, 3 = 1 }  # odds for how many are awake, when it is still on dry ground
awake_moving = { 1 = 1 }         # optional: partway along a journey on dry ground (left out: `awake`)
awake_in_water = { 3 = 1 }       # optional: floating or still in open water (left out: `awake`)
awake_on_the_bed = { 2 = 1 }     # optional: underwater, resting on the bottom (left out: `awake_in_water`)
awake_swimming = { 0 = 1 }       # optional: partway along a journey through water; 0 is none (left out: `awake_in_water`)
separate_things = { 1 = 1, 2 = 3 }   # centre_with_parts only. How many things the awake parts are at between them, so that
                                 # several can work at one together. Left out: each part is at a thing of its own
lost_part_feels = "..."          # optional, with lost_part_asked. When a busy part slips the creature's mind, it gets a small call of
lost_part_asked = "..."          # its own. The first line tells the Narrator how {part} feels a thing; the second is what the part
                                 # is asked, with {part}, {near}, {felt}, {held}, {did}, {way} and {remembered}. A line left empty is dropped.
                                 # It answers `what_i_feel`, `what_i_do` and `in_the_beak`
lost_part_ways = ["..."]         # optional: what a part might get up to with a thing it has hold of, one rolled for each turn into {way}
lost_part_ways_fast = ["..."]    # the same, for a thing that stays put. Each should keep hold of it, or there is nothing to notice
comes_back = { lost_track = 1, forgotten = 1, never_knew = 1 }   # what a part has been at: something the creature lost track of,
                                 # something clean forgotten, or something it was never told of. The last two need `small_things` or
                                 # `holds_fast` in places.toml, and go on unnoticed: the part has a turn each round until a roll
                                 # ([own_parts] in rules/dice.toml) says its creature notices. The beak, or a tug when the creature
                                 # leaves and the part has hold of something that stays put, is noticed at once. Then the creature
                                 # inquires, says what it makes of the thing, and only then what it does (tools/venus_own_parts.py).
                                 # The Storyteller only ever has what the creature says of it
brushed = ["the edge"]             # parts others touch by accident. One that is touched and left keeps it as its own memory, and learns over the nights
whole_chance = { 1 = 0.25, 2 = 0.375, 3 = 0.5 }    # chance that a pulse takes in the whole body, by parts awake
gatherings = { no_self = 1, hint = 1, i = 1 }      # what a whole body holds when it gathers

[rolls]                          # for the rolls code makes by itself, where no Narrator says what bears
startled = ["..."]               # phrases from its own [stats.nerve] that always bear when another resident startles it
being_understood = ["..."]       # phrases from its own [stats.rapport] that always bear when it signals to anyone
noticing_its_own_parts = ["..."]   # phrases from its own [stats.perception] that always bear on noticing what one of its parts is at
knowing_by_touch = ["..."]       # phrases from its own [stats.perception] that always bear on knowing a thing by touch or taste alone
noticing_someone_leave = ["..."]   # phrases from its own [stats.perception] that always bear on noticing, while engrossed, that somebody leaves
every_gesture = false            # true: every signal it makes in a meeting is rolled for, not only the first of one side

[mysteries]                      # for one that Venus can reach with a vision. All nine, or leave the table out
vision_of_others = """..."""     # one happening as others met it: two or more lines with {reading}, one for each body (tools/venus_mysteries.py)
vision_of_a_moment = "... {ordinarily} ... {instead} ..."   # when nobody has met anything: an open mystery from another night, with both its sides
vision_of_what_is_known = "... {known} ..."                 # when there is none of those either: one of `knows`
showed = "what it was to be ..." # the box for it, `what_venus_showed_me`, first in the reply on that one turn. The Storyteller always keeps it
knows = ["...", "..."]           # what it has always known
ask = "... {choices} ..."        # asked in a meeting, only after a vision and until it has shared some of it that night: what its gesture is for
plain = ["a greeting", "..."]    # everyday answers, so that filling the box in need not make a mystery
share = "some of what ..."       # the answer that means sharing some of the vision. Code sets it among the others, last but one
tell = "..."                     # asked only once it has chosen that: which piece went out, returned as `what_i_know`. The gesture then takes the ordinary roll. A strong one carries all it said of its vision, not only this piece. Put [[form: ]] around the asking, so that a night told in prose keeps only what happened

[storytelling]
nights_needed = 3                # evenings it must have been present for before it tells a story
journal_ending = { woven = 1, alone = 0 }   # woven: what is new in a journal line comes back into the story where it belongs. alone: a closing scene of its own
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

## Being carried

`[drift] needs` is for a creature the water can move. In a round where it chose to go nowhere, a d20 is rolled; on that number or more it is carried to a place beside the one it is in. Only the Jellyfish has it.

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
