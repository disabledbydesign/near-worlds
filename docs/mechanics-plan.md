# Plan: the mechanics still to build

Draft, 2026-12-07, for the owner to go through one piece at a time. The agreed design is in [story-machinery.md](story-machinery.md); this page lists what that design still needs before it can run a night, what is open in each piece, and the order to take them in.

**What exists.** Pieces 1–7 include single-source prompt assembly, dice, CPU-pinned hybrid memory, the episode engine and the Chroniclers. The Chroniclers now have separate world and sealed resident record/arc and growth passes; the Storyteller is a distinct human-readable role. Earlier versions were live-tested on `gemma4:26b`; the revised continuity mechanics still need qualitative multi-episode review. **Remaining to build:** Piece 8 (the daily automated runner, plus a separate future session for the shareable human-reader literary edition).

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

### 5. Journals and the chroniclers

**For the story.** Sealed private journals (`5-journal`, wired with final-round `last_outcome`, `holding_reaction`, `room_events`, `others_here`, and Anglerfish `deep_signal`) capture each resident's own version of the episode, misreadings included. Separate **Chroniclers** carry world and resident perspectives forward; the **Storyteller** writes for a human reader.

The resident journal prompt invites a fuller account of the moments, choices and exchanges the resident experienced, in their own voice. At journal time it receives that resident's own visibility-gated perceived and exchange notes from this episode, in addition to their ongoing conversation and the final situation. Those notes contain no other resident's private journal or interpretation. This is a prompt and input change; review a live journal before assuming it improves the memories. The separate world Chronicler, resident historical arc and resident growth pass remain in place; recent personal accounts now come from the journals rather than a second resident-written episode summary.

**Implemented; qualitative multi-episode review pending** (`tools/venus_chronicler.py`, `tools/venus_continuity.py`, `tools/venus_cap_monitor.py`, `prompts/roles/chronicler-*.md`):
- **Two passes per perspective:** the world Chronicler records the episode and updates the world arc; each active resident's sealed Chronicler updates that resident's historical arc. A second pass tends the resident's private developing notes and proposes evidence-backed changes to standing fields, then reviews its staged result. Resident calls use only that resident's own material. The world record uses outward events and Diviner strands, not private journals. Away residents receive no resident pass.
- **Recent context and history:** the continuity ledger retains episode records, permitted source detail and historical arcs. The next Diviner receives recent world records and world arc via `state/world.md`; each resident receives their own recent played journals and historical arc via `state/<resident>.md`. `[continuity].recent_episodes` sets both windows and the Chroniclers' automatic recent-history window (default three); the resident journal window is refreshed from available archived journals when assembling context. The resident arc pass receives the current journal and that many prior journals, while the world arc pass continues to receive detailed world records. This setting is separate from `[memory].recent_count`, which controls the optional memory-recall mode. During either pass, a Chronicler may request earlier permitted episodes repeatedly; no fixed number of older episodes is imposed. Resident lookups return only that resident's permitted episode details. Arc entries retain episode IDs so earlier sources can be identified. Rehearsal stages the updated state and ledger; `--apply` is needed to make them the next episode's actual state. An existing pre-continuity ledger is held for an explicit migration, not automatically rewritten.
- **Developing responses:** Private growth notes track potential changes to world knowledge, emergent traits and relationships across episodes. All active notes are supplied to the growth Chronicler, not the resident. Quiet notes can resurface through recalled-episode links or resident-scoped semantic and lexical search. The model decides when to quiet or reactivate a note; soft guides are eight world-knowledge notes, eight trait notes and three relationship notes per other resident. Known places and Inkblob form vocabulary are maintained directly. World knowledge, traits and relationships can also change directly: a single event can have a lasting impact without a repeated pattern. The search and lifecycle still need qualitative multi-episode rehearsal.
- **Resident growth:** Traits, relationships, knowledge and other standing fields carry change without routine human approval. Per-change episode–experience pairs support additions, revisions and selected removals. The model can submit changes while requesting older material, then submit further changes without repeating those already staged; it reviews the resulting sheet and notes before confirming. Staged changes can be withdrawn by their IDs. Form vocabulary retains append/revise only; resident `arc_proposals` are removed. Possible automatic evolution of mood weights, stats, stat exceptions and perhaps baseline voice remains future work. Regard is rewritten as a coherent whole only when it changes; concrete `ways` can be added, revised or removed individually.

- **Separate Storyteller:** the human-readable role receives the episode material and writes `episode_story` for the transcript; its legacy internal `chronicler.story` identifier remains. Its prose and any possible connection to the Deep are for a later design session.
- **Resident episode context:** each new episode records the resident-scoped chronological inputs and outputs, with recalled memories at the points they were presented. Both resident Chroniclers receive this record; the record pass also receives the current and recent prior journals. Earlier episodes without turn-level capture cannot reconstruct the exact sequence.
- **Prompt capacity:** Ollama requests disable automatic context truncation and shifting. A request that cannot fit needs attention rather than silently discarding earlier material.
- **Numbered `append` + `revise` (`replace: [1-based ints]`) + soft consolidation cues (no hard Python truncation):** Standing lists (`world.knowledge` soft threshold `25`, Inkblob `form_vocabulary` `25`, relationship `ways` `15`, `emergent_traits` `15`, world `threads_and_traces` `15` with `fade` for spent physical traces, `open_mysteries` `12`, `emerging_themes` `8`) and world and resident historical arcs (soft threshold `15` each) retain untouched items. When a list exceeds its soft threshold, a consolidation cue invites the Chronicler to weave overlapping entries together via `revise`. The ledger's cap monitor records counts and warns after three active observations above a cap without a reduction; an away resident does not accrue observations. The warning does not delete entries or automatically change a cap.
- **Watch-items for early production tuning:**
  - **Record and knowledge framing:** An initial `gemma4:26b` rehearsal still generalized one episode into resident arc language, and focused Axolotl growth probes promoted one-off sensory events into `world.knowledge` despite the instructions. Evidence IDs show which episode a proposal cites; they do not prove that the proposed generalization follows. Do not treat a passed structural check as a successful qualitative review. Further prompt tuning and a reviewed multi-episode rehearsal are needed.
  - **Diviner `"chaos ordered into neat rows"` recurrence:** Keep a close eye on fresh Diviner runs across upcoming episodes to make sure `gemma4:26b` does not keep falling back on `"order vs. chaos"` / `"sorting debris into neat, parallel rows"` / `"filing away"` tropes despite the `Organic stillness over neat order` guardrail in `prompts/roles/diviner-job.md` (note: the `2026-11-29_gemma4-26b_193631` artifact used in early Episode 1 tests was generated on 2026-12-05, prior to that Diviner prompt fix and the visual-kit rose-pink Venus color fix).
  - **World Chronicler journal boundary:** `world.md` should contain outward events, physical traces and world threads, not private journals or unobservable thoughts. Check actual multi-episode outputs and assembled prompts for leaks; the Storyteller's richer material is separate.
- **Deterministic checks & pure-Python TOML writer:** First relationships start at closeness 0, later changes are at most one step and remain within `[-2, +3]`; `emerging_themes` are deferred until Episode 3. A significant turning point may produce an enduring trait in the first episode. Existing archived pulls are preserved for reference, not injected into play. World structural proposals remain separate. Hard errors such as malformed JSON or unknown IDs after retry, leaked dates/clock times, or a TOML round-trip failure hold the run and refuse `--apply`.
- **Rehearsal by default & `--apply` rollback archive:** Writes explicitly tagged `chronicler-*` diagnostics and previews under `private/night/episode/<run>/chronicler/` by default; `--apply` snapshots pre-update files to `world/story/archive/episode-NNN/before/`, logs `evolution-log.jsonl`, commits & CPU-embeds `world/story/memories/episode-NNN.jsonl`, updates `world/story/state/{world,<char>,ledger}` and `<char>.toml`, and renders a top-of-transcript **Chronicler and Episode Overview** with verbatim replies and diffs. Reapplying an already-applied episode with `--force` is temporarily disabled: the former implementation could rewind live state before validation. The archive remains available for a deliberate recovery procedure.
- **Separate future design session:** Assembling a shareable human-reader literary edition (`world/episodes/0001-name/script.md` + attributed `journals/` in characters' own voices) is kept distinct from the Chronicler's behind-the-scenes continuity and tuning overview.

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
