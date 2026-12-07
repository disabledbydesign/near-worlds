# ak980-pet

A pet whose story unfolds in episodes, for the 240×135 screen of an AJAZZ AK980 V2 keyboard.

**Stage.** Cable upload works ([docs/protocol.md](docs/protocol.md)). The private world repository has a seed, selected visual references, and a reviewed desktop pilot. The [episode workflow](docs/story-machinery.md#episode-workflow) is agreed. The runner remains to build.

## Waiting on

- **AJAZZ's reply** to an email about the screen memory (sent 2026-11-28). Questions are in [docs/memory-wear.md](docs/memory-wear.md).
- **Story rules:** the opening cast and setting are agreed. The starting rules for specific scenes still need testing. See [docs/story-machinery.md](docs/story-machinery.md).

## Next (start here)

Read the [episode workflow](docs/story-machinery.md#episode-workflow) and the current seed in the private world repository. The [first writing test](docs/story-machinery.md#first-writing-test) pairs a narrator assignment with the exact world material it receives and shows the proposed opening for review.

Later: live key lighting for moods (read the code closely; test before relying on it), mail-style delivery, triggers.

Ready but not sent: `preview/axolotl.gif` (regenerate with `python tools/make_axolotl.py`). Ask before sending.

## Code and folders

- `tools/upload_gif.py`: cable upload, rehearsal by default (optional `--profile ak980` non-linear red calibration).
- `tools/make_test_card.py`, `tools/make_red_calibration_card.py`, `tools/make_axolotl.py`: test and calibration pictures.
- `tools/venus_activity.py`: step 1 of the episode pipeline, collects a brief account of work on this computer (AI session titles, requests and final replies, memory files, commits, Controlled Drift tasks) into a private, git-ignored record and day-by-day report (`--days 7` to look back a week). Tests in `tests/test_venus_activity.py`.
- `tools/venus_currents.py`: step 2, one local model call per day: the life around the work, a plain account and Venus's currents (`prompts/venus-currents.md`).
- `tools/venus_diviner.py`: step 3, the diviner: sets things in motion in the world from a day's reading and the seed, assembled via `prompts/context-map.toml` (saving both `model-input.txt` and `annotated-input.txt`).
- `tools/venus_context.py`: single-source prompt assembler and visibility enforcer executing `prompts/context-map.toml`. Pulls verbatim subsections from the world's `worldbuilding/seed.md`, `places.toml`, and `worldbuilding/characters/`, enforces per-role/character visibility rules (`VisibilityError`), and produces side-by-side verbatim prompts, annotated provenance views (with withheld-items audits), and manifests. Tests in `tests/test_venus_context.py`.
- `tools/venus_memory.py`: visibility-gated hybrid memory RAG (`visible_to` gate first, then tag/BM25 + CPU-pinned Ollama embeddings via `num_gpu = 0` with SHA-256 disk caching). Tests in `tests/test_venus_memory.py`.
- `tools/venus_night.py`: the residents' night — four-turn JSON schemas (`evening`, `round`, `exchange`, `journal`), mood rolling, stat exception override helper, and `inspect` CLI (`inspect cat`, `inspect cat --fixture night-n`, `inspect diviner-diff`, `sheet cat`) built on `venus_context.py` and `venus_memory.py`. Shared framing and explanations live once in `prompts/shared/`, `prompts/explain/`, and `prompts/roles/`. Tests in `tests/test_venus_night.py`.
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
| [docs/research-episodes.md](docs/research-episodes.md) | Research on animation steps, drawing models and story mechanics |

## Confidence labels used in the docs

- **Observed:** seen on this keyboard or computer.
- **Reported:** claimed by a third party and not verified by us.
- **Inferred:** our reasoning from the above.
