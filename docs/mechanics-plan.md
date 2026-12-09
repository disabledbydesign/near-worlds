# Plan: the mechanics still to build

Draft, 2026-12-07, for the owner to go through one piece at a time. The agreed design is in [story-machinery.md](story-machinery.md); this page lists what that design still needs before it can run a night, what is open in each piece, and the order to take them in.

**What exists (as of 2026-12-09).** Pieces 1, 2, 3, 4, 6, and 7 are built and live-tested on `gemma4:26b`: single-source prompt assembly for all six residents + Diviner + Narrator (`prompts/context-map.toml`, `tools/venus_context.py`), full dice & critical roll rules (`rules/dice.toml`, `tools/venus_dice.py`), CPU-pinned hybrid RAG (`tools/venus_memory.py`), and the full episode engine (`tools/venus_narrator.py`) running Openings, Catching rolls, Sealed Rounds, Narrator Judge/Resolve (`room_events`, happening updates), multi-party Exchanges (including group environmental inquiry), Supporting Cast whereabouts (`70–75%` away weights, no hard cap), Sealed Journals (with final-round context & Anglerfish `deep_signal`), enriched memory records, and grouped Roll Summary Audit Tables in `EPISODE-TRANSCRIPT.md`. **Remaining to build:** Piece 5 (the Chronicler) and Piece 8 (the daily automated runner).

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

**For the story.** It runs the episode: it tells each resident what reaches it and who is there, calls for rolls, reads a roll and a happening's turn together into what each resident experiences, emits real-time `room_events` for dramatic visible shifts, and judges when the episode has settled.

**Built & live-tested** (`tools/venus_narrator.py`, `prompts/roles/narrator-{job,judge,resolve}.md`, `tests/test_venus_narrator.py`). Split cleanly into Narrator Step A (`narrator.judge`: action roll judgments, holding checks, multi-party exchanges, contests, `keen_on`) → deterministic Python rolls (`tools/venus_dice.py`) → Exchanges sub-loop → Narrator Step C (`narrator.resolve`: 2nd-person outcomes, `room_events`, `visible_activity`, condition changes, happening updates, `episode_settled`). Outputs a full verbatim author-labelled `EPISODE-TRANSCRIPT.md` with grouped Roll Summary Audit Tables at the top.

### 4. Exchanges

**For the story.** When two or more residents in the same place turn to one another—or gather around a shared happening/object—they act in turn and each reads the others strictly through their own visible perception. This is where relationships happen.

**Built & live-tested** (`tools/venus_narrator.py` Step 2e, `prompts/roles/narrator-exchange.md`, `prompts/roles/resident-exchange.md`). Supports 2+ `participants` and a shared `focus`. Core housemates read everyday cues without a roll; strangers/acquaintances roll Rapport (+ closeness). Narrator mediates strictly visible cues (no speaker intent or metanarration), optional Holding rolls fire on startling gestures, pulling away logs a visible retreat in `room_events`, and per-resident `exchange` memories are saved cleanly for RAG.

### 5. Journals and the chronicler (NEXT UP)

**For the story.** Sealed private journals (`5-journal`, already built and wired with final-round `last_outcome`, `holding_reaction`, `room_events`, `others_here`, and Anglerfish `deep_signal`) capture each resident's own version of the episode, misreadings included. The **Chronicler** carries the story forward between episodes without ever settling open mysteries.

**Agreed Chronicler responsibilities to wire in Piece 5:**
- **Append memory records** from the completed episode into `world/story/memories/episode-NNN.jsonl` (and embed via CPU-pinned `nomic-embed-text`).
- **Rewrite standing state files** (steady size, not append-only): `world/story/state/world.md` (for Diviner: lingering traces, open threads, `emerging_themes` proposed only after ≥3 episodes, and any Anglerfish `deep_signal` for Episode N+1) and per-resident `world/story/state/<char>.md` (recent arc + short-lived *lingering pulls* lasting 1–3 episodes + `pending_deep_reply` for Anglerfish if away).
- **Update `<char>.toml` with code-checked guardrails:**
  - Two-stage personality growth: promote recurring *lingering pulls* or turning points into `[personality].emergent_traits` (cap ~6), and make small targeted arc-level edits to `[personality].voice` when personality shifts (logging voice changes in archive).
  - Update pairwise `[relationships.<other>]` (`regard`, learned `ways`, `closeness` in `[-2, +3]`), `[world].knowledge` (cap ~6–8), `[world].known_places` (when learned from others), Inkblob `[body].form_vocabulary` (cap ~10), and gradual `[moods]` / `good_at` / `poor_at` nudges over ~5-episode arcs.
  - Manage cross-episode conditions (`emboldened`, `uneasy`) and rare new map thresholds in `places.toml` (soft cap ~10–12 exterior/threshold zones, never indoor nooks) or newcomer sheets when residents keep engaging with a glimpsed creature.

**Open to design first in Piece 5:**
- Exact Chronicler input assembly (`chronicler.update` context in `context-map.toml`) and structured JSON output schema.
- Which TOML updates apply automatically with strict Python validation vs. flag for review.
- Archive format for historical episode snapshots and voice/trait evolution logs.

**Build.** Large. Design first.

### 6. Memory

**For the story.** Past episodes come back to a resident when something now echoes them, and only what that resident lived or saw.

**Built & wired into `venus_narrator.py`** (`tools/venus_memory.py`, `tests/test_venus_memory.py`). Produces three visibility-gated per-resident record kinds (`journal`, enriched `perceived` combining sensory cue + resident's `how_i_read_it`/`why` + co-present `characters`, and multi-party `exchange`). Verified locally with `nomic-embed-text` (`768` dims, `num_gpu = 0`). Writing episode batches into `world/story/memories/` will be triggered by Piece 5 (the Chronicler).

### 7. The supporting cast

**For the story.** The Axolotl, Anglerfish and Jellyfish live in their places, met by chance until a relationship grows.

**Built & live-tested** (`tools/venus_narrator.py` `roll_supporting_cast`, `world/worldbuilding/characters/{axolotl,anglerfish,jellyfish}.toml`). High `away` weights (`70–75%`) with no hard cap, `2×` weight on places reached by happenings, `draw-in` rolls once `closeness >= +1`, per-character spatial horizons (`known_places`), and Anglerfish deep sight + `deep_signal`. Production Episode 1 uses `--residents cat,octopus,inkblob` to start with the core trio only.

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
