# Ideas

## The pet (first framing; episodes are now the main direction, see [story-machinery.md](story-machinery.md))

A reacting Tamagotchi-style creature. The owner wants to test with a looping version and develop a system that changes. No creature or design chosen yet.

- The pet's logic runs on the computer; the keyboard only displays it.
- Candidate moods: content, busy, sleepy, wants a break.
- Candidate triggers: writing progress, long work stretches, time of day, deadlines.
- Possible interaction: feed or play with it through hotkeys.
- Preview window on the computer first.

## Creature and world brainstorm (2026-11-28, nothing decided)

**Creatures liked so far:** octopus, axolotl, jellyfish, cat, inkblob.

**Idea: shapeshifting inkblob.** Cute-gothy, amorphous, takes different forms, sometimes opens a big toothy mouth to chomp. One version: it shifts into the other liked creatures in a dark starry sea. The owner is unsure (maybe too much of a kitchen sink) but wants it kept.

**Idea: preset moods, open-ended world (owner's proposal).**

- Regular preset moods with existing animations give the structure; some respond to time of day.
- A local AI model builds the world and other characters around them, and keeps a simple ongoing story.
- The model may also create new moods or main-character animations, as long as the pet's core style stays constant.
- Example only: a small house by a lake, with scenes indoors, out front, by the water, swimming and underwater.
- Needs: scenes staying in rotation, and a world that makes basic spatial sense.
- Wear depends on how many uploads there are, not on how different they are (inferred), so variety adds no wear.

**Chosen additional direction: episodes.** A story that unfolds over time, with changes that have reasons (for example, a moth appears because of a late work night). Far fewer uploads than reacting to every mood change. The owner is keen and wants to start building while waiting on AJAZZ.

**Colour: works** (tested with `tools/make_test_card.py`). Reds look flatter than on a monitor. Stepped motion could be smoothed with more frames or used as part of the style.

**Style direction:** fit both the desktop and the keyboard.

- Desktop: dark neon theme (soft glow on near-black; teal, pink, violet).
- Keyboard: pink gradient colourway. Exact shades not yet checked.

## Delivery and archive (owner, 2026-11-29)

- **Chosen:** an episode waits on the computer until the keyboard is available on USB ("the pet gets its mail"). A slow pace is fine; longer loops are an option.
- Live lighting is worth looking into, including for dimming the lights when idle.
- **Wanted:** keep every GIF after it cycles out, and all text made along the way (script, worldbuilding documents and so on).
- **Undecided:** whether the story goes to a GitHub remote. Needs more thought; do not commit story material to this repo until decided.

## Live key lighting for moods (to design; owner wants this documented)

**Split:** the screen tells the slow story in episodes; the key lights carry quick moods without a screen upload.

**What is known** (details in [protocol.md](protocol.md), none tested by us): reported working on the cable for our USB ID, about 20 updates a second, one colour per key, and the keyboard returns to its built-in effect when the stream stops.

**Unknown:** whether streaming touches flash; how it behaves on our unit; effect on typing and battery. Test these before relying on it.

**Ideas, not decided:**

- Moods and time of day as colour washes that match the scene.
- The local AI model uses the lights in less predictable ways, for example for the pet to express a need.
- Needs tied to play and feed actions: the pet asks through the lights, a computer shortcut answers, and the lights respond at once.

**Open questions:** how often the pet may ask; how a need is shown without nagging; what happens when it is ignored; what the model may control (colour, pattern, timing) and what code limits (brightness, flashing, frequency).

## Colour and motion notes (owner, from the first test card)

- All colours lose some vibrancy compared with the monitor. Reds lose the most; blue seemed the most vibrant, and the loss in greens was a bit more noticeable than in blue.
- So boost by hue: most on the red side, less for green, least for blue.
- The stepped, 16-bit feel is welcome. A higher frame rate than the card's 5 a second is still of interest.

## Low-wear approaches

- **Real-time key lighting shows the mood** while the screen animation stays the same. The owner is keen; to explore at the design stage. Unconfirmed on this keyboard.
- Several moods inside one looping animation, uploaded once. No reaction, but seems alive.
- The reacting pet lives in a desktop window; the keyboard shows a fixed loop.

## Host computer

Windows PC or MacBook. Not decided. The keyboard needs to be cabled to whichever sends updates. ajazz-control already runs on macOS.

## Other things the screen or keys could show

NAS or sync status, CPU/memory, deadline countdown, word count, focus timer, next calendar event, weather, current song, time-of-day GIF. Anything on screen is visible to people nearby, so nothing sensitive.

## GIF guidelines

240×135, up to 140 frames, short loops, large bold shapes, little small text.
