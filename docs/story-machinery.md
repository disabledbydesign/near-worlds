# Story machinery

How episodes get made, triggered, delivered and shared. The pet's actual story material is kept out of this repo (see "Folders"). Research behind this: [research-episodes.md](research-episodes.md). Last updated 2026-11-29.

## Direction the owner has agreed

- Episodes arrive like mail and wait until the keyboard is on USB. A slow story is fine.
- Local models run the character and the world **separately**, with dice mechanics.
- The pet's "vicarious existence" framing: a model writes an existence it would be interested in imagining for itself.
- Triggered events stay special (the moth, below).
- The pet is tired if the owner was up late on the computer, as a signal to them.
- Every GIF and all text made along the way is kept.
- The story is private to start; publishing some of it later is possible.

## Roles (proposed)

| Role | Does | Does not |
|---|---|---|
| Narrator (model) | Decides what the world offers: weather, visitors, finds | Roll dice or change state itself |
| Character (model) | Decides what the pet wants and does; keeps its diary | Rewrite the world |
| Artist (model) | Turns a storyboard into drawing instructions | Redesign the pet |
| Code | Rolls dice, keeps stats and map, checks rules, renders, archives | Invent |
| Owner | Helps write the seed; may revise or retire things afterwards | Approve each episode |

## Mechanics (proposed, to design)

- **Events as storylets:** each has content, conditions, and effects on the world.
- **Stats:** a few only, for the pet. Candidates: energy, curiosity, courage, cosiness. Rolls are modified by them.
- **Late nights:** a yes/no "up late" flag lowers energy, which shows as tiredness and affects rolls.
- **The moth:** being up late raises the odds, a roll decides, a rest period stops repeats, and it appears in a later episode.
- **Signals and surprises differ:** tiredness should be dependable and timely to work as a signal; the moth should be neither. Mail delivery can delay a signal, so the desktop or key lights may need to carry it sooner (open).

## Episode steps (proposed first version)

1. **State in:** map, stats, open threads, flags.
2. **Offer:** code picks the events allowed now; the narrator chooses or elaborates; dice decide outcomes.
3. **Response:** the character says what the pet does and why, as text.
4. **Premise and beats:** one sentence, then three to five beats.
5. **Storyboard:** one still per beat, readable without sound at 240x135. Cut what cannot be shown.
6. **Rough cut:** the stills held in sequence, to check pacing before any detail.
7. **Animate:** key poses first, in-between frames only where needed.
8. **Look and revise:** render, have a model that can see images (if one works locally) check it, fix, limited rounds.
9. **Checks:** size, frame count, character sheet, nothing private on screen.
10. The episode is archived and waits as mail. No per-episode approval.

## Running without per-episode approval (owner, 2026-11-29)

The owner will not approve each episode, so canon is not top-down: we build the seed, local models build the world out as they tell the story, and we see what happens.

What then has to hold it together (inferred, to design):

- Code checks every episode: map and rules, character sheet, size and frame count.
- **Model output is data that our code renders.** Do not run model-written programs unattended.
- Nothing from the owner's work or files reaches the models; triggers are yes/no flags.
- Everything is archived, so an unwanted turn can be retired later.
- Still to agree: a daily upload cap, and whether each delivery asks before writing. Until then, ask before every write.

**Writing should attend to (proposed):** one clear want, one small change, feeling shown through pose and place. The text may hold more than the GIF shows.

**Drawing (proposed):** the pet and places are drawn once as reusable parts. Models arrange them and add props or visitors, instead of redrawing the pet each time.

## Folders

Paths come from `config.toml` through `tools/config.py`; override per computer in `config.local.toml`.

```
<story root>/
  worldbuilding/   map, character sheet, rules, tone
  story/           running log, diary, chapters
  episodes/
    0001-name/
      episode.gif
      script.md
      storyboard.md
      scene.json     what is in the scene
      notes.json     story reasons and model used; no dates or times
```

Nothing is overwritten. The story root is its own git repository with no remote. A local folder is not a backup: pick a second home for it (open).

## Local model context

Build each model input from explicit files. For story tasks, choose the current seed and the relevant continuity or episode entries. For art tasks, select the matching files from the private visual kit catalog. Put generated previews in a workspace outside these input folders. Keep the private world's `archive/` and review checkpoints outside the model's readable context.

## Sharing and privacy

- Two kinds of thing: the **machinery** (technical, plot, worldbuilding and art systems; this repo) and the **creative material** (the story root).
- **Requirement:** no record of *when* the owner was up. Rules like the moth's are fine to publish.
- Keep trigger signals as short-lived flags, not logs. No times in episode files.
- Git commits and file details carry timestamps. Publish by copying chosen episodes with clean details, not by pushing the story history.
- `preview/uploads.log` records upload times; it is local and ignored by git.

## Open questions

- Should the model *be* the character, or write it? Try both.
- Which model for which role? Installed candidates include `gemma4:26b` and `qwen3.6:35b-a3b` (and a coding preset). Gemma for writing and Qwen for code is the owner's hunch; drawing is unknown. Untested.
- Can these models load and swap fast enough, and can one of them judge a rendered image?
- Mail: one episode per connection, or a mailbox the owner opens?
- How often is a new episode made?
- Who is the resident? (Liked so far: axolotl, octopus, jellyfish, cat, inkblob.)

## Order of work (proposed)

1. **Thin world:** one page of seed (place, tone, resident, what never happens) and the smallest mechanics (a few places, two stats, one die, the moth).
2. **One pilot episode by hand**, treated as disposable, to find what the world and steps are missing.
3. Revise the world and mechanics.
4. Give one step at a time to local models, comparing them on the same input.

**Who builds the world:** the owner and Claude write the seed and the mechanics; local models grow it from there.
