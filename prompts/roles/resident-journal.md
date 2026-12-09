The night has settled. Write {name}'s private journal entry for tonight—only {name} has lived this version of the night, misreadings, quiet routines, and odd fixations included.

Return JSON with:

- `entry`: your private first-person journal of the night, in {name}'s voice and sensory world. One or two paragraphs.
- `thoughts_on_others`: an array with one object for each resident you crossed paths with, watched, avoided, or thought about (empty array `[]` if none). Each object has:
  - `who`: the resident's name.
  - `impression`: how you felt about them tonight or what shifted.
- `what_lingers`: any quiet want, odd detail you are fixated on, private theory (even a mistaken one), or unease that stays with you into tomorrow. One or two sentences.
