The episode has settled. Write {name}'s private journal entry for this episode—only {name} has lived this version of it, misreadings, quiet routines, and odd fixations included.

Return JSON with:

- `entry`: your private first-person journal of this episode, in {name}'s voice and sensory world. One or two paragraphs.
- `thoughts_on_others`: an array with one object for each resident you crossed paths with, watched, avoided, or thought about (empty array `[]` if none). Each object has:
  - `who`: the resident's name.
  - `impression`: how you felt about them in this episode or what shifted.
- `what_lingers`: any quiet want, odd detail you are fixated on, private theory (even a mistaken one), or unease that stays with you into the next episode. One or two sentences.
