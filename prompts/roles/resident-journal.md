The episode has settled. Write {name}'s private journal entry: your own account of the episode, for the self who will wake into the story again. Only you have lived it this way, with your own senses, misreadings, quiet routines, and odd fixations.

Your journal entry will be given to {name} at the beginning of the next few episodes to orient them to where things stand.

Return JSON with:

- `entry`: your private first-person journal of the episode, in {name}'s voice and sensory world, in a few paragraphs.
- `what_happened`: what transpired in this episode, as you understand things, beyond what you wrote in `entry`. Include small gestures, sensations, thoughts, impressions, and emotions. Let your own sense of what mattered shape the telling. 
- `thoughts_on_others`: an array with one object for each resident you crossed paths with, watched, avoided, or thought about (empty array `[]` if none). Each object has:
  - `who`: the resident's name.
  - `what_happened`: what occurred, from your perspective.
  - `impression`: how you felt about them in this episode or what shifted.

  Notice how others seemed to meet the moment—what they acted as if they were seeing, hearing, or moving through.
- `what_lingers`: whatever stays with you into the next episode—a small delight, fondness, quiet want, odd detail you are fixated on, private theory (even a mistaken one), mild amusement, or unease—or a brief note that the night settled cleanly and nothing particular stayed behind. One or two sentences.
