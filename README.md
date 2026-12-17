# ak980-pet

A perspectival story engine: a pet whose story unfolds in episodes, for the 240×135 screen of an AJAZZ AK980 V2 keyboard.

The residents' worlds draw on Donna Haraway's *Situated Knowledges* and Eduardo Viveiros de Castro's *Cosmological Deixis and Amerindian Perspectivism*, adapted freely as art: many kinds of felt relationship, not predation alone, and felt, multisensory experience, with sight one sense among many. `config.toml` `[story] perspective_mode` chooses `multinatural` (the default: each resident's body and relationships shape a reality that is materially theirs) or `situated_knowledge` (residents read one shared material situation from their own vantage). Switching happens only between episodes, going forward. See [docs/diviner-continuity-and-multinaturalism-plan.md](docs/diviner-continuity-and-multinaturalism-plan.md).

**Stage.** Cable upload works ([docs/protocol.md](docs/protocol.md)). The private world repository has a seed, selected visual references, and a reviewed desktop pilot. The [episode workflow](docs/story-machinery.md#episode-workflow) is agreed. The runner remains to build.

## Waiting on

- **AJAZZ's reply** to an email about the screen memory (sent 2026-11-28). Questions are in [docs/memory-wear.md](docs/memory-wear.md).
- **Story rules:** the opening cast and setting are agreed. The starting rules for specific scenes still need testing. See [docs/story-machinery.md](docs/story-machinery.md).

## Next (start here)

Read the [episode workflow](docs/story-machinery.md#episode-workflow) and the current seed in the private world repository. The [first writing test](docs/story-machinery.md#first-writing-test) pairs a narrator assignment with the exact world material it receives and shows the proposed opening for review.

To review the saved Pilot 5 episodes, run `python tools/review_pilot.py --open` from this folder. The reader opens a local HTML file in the ignored pilot archive. It includes transcripts, filters, and links to the model inputs and excerpts that were saved. Run the same command after the archive changes. For a browser preview in Codex, run `python tools/review_pilot.py --serve` and open the local URL it prints.

With the local viewer running, **Episode notes** and the **Note** button by each passage save automatically to `review-notes.json` in the ignored pilot archive. The browser keeps drafts until the viewer confirms the save. **Save note** saves immediately and confirms intentional clears. Notes written in the standalone HTML file stay in the browser that opened it.

Later: live key lighting for moods (read the code closely; test before relying on it), mail-style delivery, triggers.

Ready but not sent: `preview/axolotl.gif` (regenerate with `python tools/make_axolotl.py`). Ask before sending.

## Code and folders

- `tools/upload_gif.py`: cable upload, rehearsal by default (optional `--profile ak980` non-linear red calibration).
- `tools/make_test_card.py`, `tools/make_red_calibration_card.py`, `tools/make_axolotl.py`: test and calibration pictures.
- `tools/venus_pilot.py`: run isolated, one-episode pilots against a copy of the world.
- `tools/venus_replay.py`: replay a finished pilot's saved episodes with the current code, on a world rebuilt from the pilot's per-episode snapshots, writing only under `private/replays/<name>/`. `chronicle` chains the real chronicler over episodes; `swap` resends one saved model input (Diviner, storyteller, first contact) with only the changed prompt lines replaced, and reports which edits landed; `narrate` reruns the narrator for one episode with its saved divination and dice seed. Tests in `tests/test_venus_replay.py`.
- `tools/venus_measures.py`: code-only counts for prompt tuning, read from a pilot or replay folder (`report`, `compare`): "can" and "When…, you…" lines, present-tense world entries, stale entries, sheet changes, mysteries and either/or framings, developing notes started, quieted and extended, holding checks, Diviner-question leakage into resident views, repeated views, and per-resident repeated images and phrases (spaCy, wordfreq, lexicalrichness). Tests in `tests/test_venus_measures.py`.
- `tools/venus_activity.py`: step 1 of the episode pipeline, collects a brief account of work on this computer (AI session titles, requests and final replies, memory files, commits, Controlled Drift tasks) into a private, git-ignored record and day-by-day report (`--days 7` to look back a week). Tests in `tests/test_venus_activity.py`.
- `tools/venus_currents.py`: step 2, one local model call per day: the life around the work, a plain account and Venus's currents (`prompts/venus-currents.md`).
- `tools/venus_diviner.py`: step 3, the diviner: sets things in motion in the world from a day's reading and the seed, assembled via `prompts/context-map.toml` (saving both `model-input.txt` and `annotated-input.txt`).
- `tools/venus_context.py`: single-source prompt assembler and visibility enforcer executing `prompts/context-map.toml`. Pulls verbatim subsections from the world's `worldbuilding/seed.md`, `places.toml`, and `worldbuilding/characters/`, enforces per-role/character visibility rules (`VisibilityError`), and produces side-by-side verbatim prompts, annotated provenance views (with a withheld audit computed from the seed lines each prompt actually used), and manifests. The wording code puts around generated content (labels, sub-headings, defaults) is in `prompts/block-text.toml`; conditions are in `prompts/conditions.toml`. Tests in `tests/test_venus_context.py`.
- Resident continuing views include their own experiences and open questions, without the Diviner's hidden happening titles. Character-sheet revisions that duplicate a surviving entry after case and whitespace normalization are held for review. Transcript opening summaries use resolved places when available; literal model replies remain intact.
- `tools/venus_dice.py`: every roll the night makes (catching, holding, attempting, contests, natural 20 and 1, mood, evening order, a happening's turn, whereabouts, draw-in), each logged and saved with its seed. Thresholds live in `rules/dice.toml` (starting thresholds agreed 2026-12-08; any blank key still stops loudly). `python tools/venus_dice.py demo cat --seed 7`. Tests in `tests/test_venus_dice.py`.
- `tools/venus_memory.py`: residents' memory. An append-only store (`world/story/memories/episode-NNN.jsonl`) of each resident's own records: their journal, what they caught of something, and multi-party exchanges, visible to them alone. Recall builds a turn's search from the turn's own place, company and text, applies the `visible_to` gate first, then ranks by tag/BM25 + CPU-pinned Ollama embeddings (`num_gpu = 0`, SHA-256 disk cache). Recall mode (search, recent journals, or both) is set in `config.toml` `[memory]`. Tests in `tests/test_venus_memory.py`.
- Recall grows with the story: a resident's recall slots start at 3 and gain one per 20 nights they have lived (distinct episodes with their own journal in the store), up to 8, at 800 characters per slot (`config.toml` `[embeddings]` `slots_start`, `slots_step`, `slots_cap`, `chars_per_slot`; a fixed `max_items` or `max_chars` still overrides its half).
- `tools/venus_narrator.py`: the full episode engine (Pieces 3, 4 & 7) — runs supporting-cast whereabouts & draw-in rolls, mood rolls, sealed Openings, Catching rolls, Sealed Rounds, Narrator Judge/Resolve (`room_events`, happening updates), multi-party Exchanges, and Sealed Journals, saving `episode.json`, `dice-rolls.json`, `memory-records.jsonl`, and author-labelled `EPISODE-TRANSCRIPT.md` (optional `--chronicle [--apply]`). Tests in `tests/test_venus_narrator.py`.
- Openings: later choosers see who left before them, when they set out from the same or a neighbouring place. They see the destination if it is in view, otherwise only the first place on the route, in their own words. A watcher who is engrossed (`rules/dice.toml` `[departures]`) notices only on an edge-strength Catching roll. A leaver's optional `parting_gesture` is translated for each watcher by one `narrator.parting` call. Held holding rolls drop any narrated reaction, carried-in conditions can't be cleared by the narrator, and exchange prompts never show a happening's Diviner title.
- `tools/venus_chronicler.py`: the Chroniclers (Piece 5) — two sequential world passes (`tools/venus_world_passes.py`) tend standing `world_entries` (`tools/venus_world_entries.py`, anchored to places, reaches, or residents via `tools/venus_reach.py`) and then `open_mysteries` (which can fade), Pass 2's own `world_developing_notes` (`start`, `append_experience`, `set_status`; kept in the ledger and never shown to the Diviner, narrator or residents), `emerging_themes` (a change must cite three or more distinct episodes), deep signals, and rare `world_proposals` (including `happening_turn`, shown against the current turns in `rules/dice.toml`, for the Human's review in the episode report); each active resident's sealed Chronicler maintains that resident's arc and proposes evidence-backed changes to standing character sheets and private `developing_notes` (three operations: `start`, `append_experience`, which never rewrites a note's text, and `set_status`; world knowledge does not use notes). `[continuity].recent_episodes` in `config.toml` sets the automatic window (default three) for the Diviner's recent world digests, residents' own journals, and the Chroniclers' recent records. The separate Storyteller writes the human-readable episode; its internal `chronicler.story` identifier remains for compatibility. Rehearsals stage under `private/night/episode/<run>/chronicler/`; `--apply` snapshots the prior world state before writing and requires reviewed resident-map migration (`tools/migrate_resident_maps.py`). `tools/venus_cap_monitor.py` warns when a soft cap stays exceeded without reduction for three active observations, without deleting content. Ollama requests disable context truncation and shifting. Tests in `tests/test_venus_chronicler.py`, `tests/test_chronicler_continuity.py`, `tests/test_world_entries.py`, and `tests/test_world_passes.py`.
- World entries shown to the Diviner and the narrator (story and each round's scene) end with how long ago they were last seen, counted in world episodes since the entry's newest `experiences` episode (`[world_entry_age]` in `prompts/block-text.toml`; "long ago" past `[continuity] entry_age_long_ago_after`, default 10). The Chroniclers' own numbered lists carry no age.
- The world Chronicler passes write `world_entries`, notes and `experiences` in the past tense, and mysteries and signals in the present (Track D G1).
- `tools/venus_night.py`: the residents' night — four-turn JSON schemas (`evening`, `round`, `exchange`, `journal`), the `inspect` CLI (`inspect cat`, `inspect all`, `inspect cat --fixture night-n`, `inspect diviner-diff`, `sheet cat`), and the `try` CLI (`try cat --day YYYY-MM-DD` / `--sample [--dry-run]`) to run a resident's real Evening turn, Catching rolls, and Round 1 via Ollama. Inspect inputs are synthetic, non-canon fixtures in the world's `fixtures/`. Shared framing and explanations live once in `prompts/shared/`, `prompts/explain/`, `prompts/roles/`, `prompts/block-text.toml`, and `prompts/conditions.toml`. Tests in `tests/test_venus_night.py`.
- `tools/venus_residents.py` (first draft, superseded by `venus_night.py`; its helpers are reused): steps 4 and 5, rolls which happenings arrive tonight (the rest wait), then plays each resident in two local model calls (where it spends the night; what it makes of what it perceives and what it does) with a perception roll between. Prompts `prompts/resident*.md`; stats from the world's `worldbuilding/characters/`. Tests in `tests/test_venus_residents.py`.
- `config.toml` and `tools/config.py`: where the private story folders are (default `../world`, a separate private repository beside this one).

## Documents

| File | Contents |
|---|---|
| [docs/keyboard.md](docs/keyboard.md) | What the keyboard is, its controls, and the official driver |
| [docs/protocol.md](docs/protocol.md) | How a computer talks to it, existing projects, cautions |
| [docs/memory-wear.md](docs/memory-wear.md) | The flash wear question: findings, estimates, open items |
| [docs/ideas.md](docs/ideas.md) | Ideas talked through so far |
| [docs/story-machinery.md](docs/story-machinery.md) | How episodes are made, triggered, delivered and shared |
| [docs/mechanics-plan.md](docs/mechanics-plan.md) | What is built of the mechanics, the numbers still to decide, and what is left (narrator, chronicler, runner) |
| [docs/research-episodes.md](docs/research-episodes.md) | Research on animation steps, drawing models and story mechanics |

## Confidence labels used in the docs

- **Observed:** seen on this keyboard or computer.
- **Reported:** claimed by a third party and not verified by us.
- **Inferred:** our reasoning from the above.
