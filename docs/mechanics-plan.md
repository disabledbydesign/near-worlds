# Plan: the mechanics still to build

Draft, 2026-12-07, for the owner to go through one piece at a time. The agreed design is in [story-machinery.md](story-machinery.md); this page lists what that design still needs before it can run a night, what is open in each piece, and the order to take them in.

**What exists.** Prompt assembly for all six residents (system prompt plus evening, round, exchange and journal turns), the four reply shapes, the dice mechanism with agreed starting thresholds (piece 1, `rules/dice.toml`), the single-resident Evening + Catching + Round 1 live test (piece 2, `tools/venus_night.py try`), and the memory mechanism (piece 6). No full night has run yet: narrator, chronicler, and runner remain to build.

**Model:** `gemma4:26b` through Ollama for every role, as for the currents and the diviner.

**First:** the owner's review of the Cat's prompts. Everything below builds on what she changes there.

## The pieces

Each piece below gives: what it does for the story, what is already agreed, what is still open, and the size of the build.

### 1. The dice

**For the story.** Characters choose and dice settle what is uncertain: whether a resident catches something, whether its nerve holds, whether what it tries works. The dice stop a model from quietly smoothing every attempt into success.

**Agreed.** d20 plus stat, good-at and poor-at as strong exceptions, the three kinds of roll (catching, holding, attempting), the difficulty ladder (very easy 5 … all but impossible 20), the four outcome bands, natural 20 and 1, contests, closeness on rapport toward someone, the neighbour edge roll at −4, saving every roll with its seed.

**Built** (`tools/venus_dice.py`, tests in `tests/test_venus_dice.py`). Every roll above, plus the mood roll, the evening order, a happening's turn, whereabouts and draw-in. Each roll is logged in order (natural, stat, which good-at or poor-at applied and where it came from, each modifier, total, target, outcome) and saved with the night's seed, so a night's dice can be read back and repeated. A good-at or poor-at the narrator names must be on the resident's sheet or in a condition it carries, or the roll stops. A condition that bears works as a temporary good-at or poor-at, by the same override rule. No library needed.

**Starting thresholds agreed (2026-12-08, set in `rules/dice.toml`):**
- `catching.full_at = 14`, `catching.edge_at = 8`, `catching.keen_on`: `yes = 2`, `somewhat = 1`, `no = 0`.
- `holding.target = 10`.
- `contest.close_within = 2`.
- `draw_in.chance_by_closeness`: `+1 → 0.25`, `+2 → 0.50`, `+3 → 0.75`.
- `exceptions.when_several_apply = "strongest"`.
- `turns`: equal weights (`1` each) to start, to tune after 5–10 real nights.

**Still open:** whether a natural 20 or 1 changes the outcome band or only flavours it (logged as a flag for now), how long each condition lasts, and who decides that something could unsettle a resident (the narrator, presumably).

### 2. A resident's first live turns

**For the story.** We see how a local model actually plays a resident before building anything around it.

**Open.** Whether `gemma4:26b` holds the reply shapes (including exact place names and `null` for staying put) and stays strictly non-verbal.

**Built** (`tools/venus_night.py try <resident> --day YYYY-MM-DD | --sample [--dry-run]`): runs one Evening call, real Catching rolls from `rules/dice.toml` (including neighbouring-place edge rolls), and Round 1 in the same conversation thread, saving verbatim inputs, verbatim replies, annotated provenance, and the seeded dice log. Ready to run on real data.

### 3. The narrator

**For the story.** It runs the night: it tells each resident what reaches it and who is there, calls for rolls, reads a roll and a happening's turn together into what each resident experiences, and judges when the night has settled.

**Agreed.** Its own role, never sees the owner's day; rounds where everyone answers at once; the happening turns (deepens, shifts, fades, hides …); relational dynamics come from mechanics, not narrator instructions.

**Open.** This is the largest design piece. It needs the same treatment the resident context had:
- what the narrator receives and in what order;
- what it returns each round (rolls requested, what each resident perceives);
- how it reads a roll and a turn together;
- the keen-on judgement call;
- when the night ends;
- a cap on runtime.

**Build.** Large. Design one question at a time first.

### 4. Exchanges

**For the story.** When residents turn to each other, they act in turn and each reads the other through its own perception. This is where relationships happen.

**Open.** How the narrator opens and closes one, and how many calls it can take.

**Build.** Medium, once the narrator exists. The resident side (prompt and reply shape) is built.

### 5. Journals and the chronicler

**For the story.** Journals are each resident's own version of the night, misreadings included. The chronicler carries the story forward: standing state, relationships, conditions, mood weights, places, new characters, open mysteries. It records and never settles meanings.

**Open.**
- What the chronicler reads.
- What it may change on its own, and what is checked by code.
- How it rewrites rather than appends.
- The diviner-facing state record versus each resident's state file.

**Build.** Large. Design first.

### 6. Memory

**For the story.** Past nights come back to a resident when something tonight echoes them, and only what that resident lived or saw.

**Built** (`tools/venus_memory.py`, tests in `tests/test_venus_memory.py`).
- **An append-only store**: `world/story/memories/episode-NNN.jsonl`. A record is never rewritten; a batch with a repeated id writes nothing.
- **Two kinds of record, each one resident's own.** Its journal, kept verbatim. And what it caught of something: one record per resident, holding the full or edge text its catching roll gave it, visible to it alone. Who may recall a moment comes straight from that night's rolls, with no separate tagging.
- **A turn's search** is built from the turn itself: the text that reached the resident, its place and who is there. The inspect tool now uses this instead of hand-picked keywords.
- **Three recall modes**, set in `config.toml` `[memory]`: `search`, `recent` (its own last few journals, no search) or `both`. The privacy gate applies in every mode.
- New records are embedded as they are written, when the embedder is running.

**Still to decide (owner).** Which recall mode, and how many recent journals (now `search` and 3, as before). What the chronicler adds to the store beyond journals and caught moments, if anything.

**Not wired yet.** Nothing calls the writers until a night runs (piece 8).

### 7. The supporting cast

**For the story.** The Axolotl, Anglerfish and Jellyfish live in their places, met by chance until a relationship grows.

**Agreed.** Whereabouts rolls by range, doubled odds where a happening calls to them, a draw-in roll once a relationship has grown, the Anglerfish's extra sight of the deep.

**Open.** Their whereabouts weights are a first draft.

**Build.** Small (rolls) once pieces 1–3 exist. The Anglerfish's prompt pieces are built.

### 8. The runner

**For the story.** It puts one night together: diviner, evening order, rounds, exchanges, journals, chronicler. It saves every input, reply and roll, so a night can be read back exactly.

**Build.** Medium, last. Each step above is built to run alone first.

## Existing tools

Following the owner's rule (2026-12-06), off-the-shelf tools are weighed on whether their storytelling fits, not on whether their prompts are visible.

- **Concordia** ([Google DeepMind](https://github.com/google-deepmind/concordia)): a Python library for agents run by a "game master" that turns players' actions into what each observes. That is close to our narrator and residents, and it has its own memory. It is built for social simulation (experiments, scenarios), not slow lyrical fiction, and its core does not appear to include Ollama support. Its licence appears to be Apache-2.0 (from a third-party listing; check the repository). **Worth a look** before designing the narrator (piece 3), mainly to borrow how it structures a game master's turn.
- **AI game-master projects** (for example ink & bone, Personal Dungeon Master, AiChatTrpg): single-narrator D&D-style play for a human player. They are a poor fit for residents who are each played separately with private perception. Several of them reach the same lesson we did: deterministic code for dice and state, because small local models struggle with long context and structured replies.
- **Dice libraries:** not needed (piece 1).
- **Memory frameworks** (vector databases, retrieval frameworks): not needed at this size; see piece 6.

## Proposed order

1. Review the Cat's prompts (owner).
2. The dice's open numbers (piece 1), one at a time with real rolls shown. The mechanism is built.
3. The Cat's first live evening and round (piece 2).
4. A look at Concordia, then the narrator design (piece 3).
5. Exchanges, journals, chronicler (pieces 4, 5).
6. Memory: choose the recall mode and wire the writers into the night (piece 6). The mechanism is built.
7. The Octopus and the Inkblob, then the supporting cast (piece 7).
8. The runner (piece 8).

Each step is built, run on real data, and shown verbatim before the next.
