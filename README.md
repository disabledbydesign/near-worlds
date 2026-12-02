# ak980-pet

A Tamagotchi-style pet whose story unfolds in episodes, for the 240×135 screen of an AJAZZ AK980 V2 keyboard.

**Stage (2026-11-29): cable upload works ([docs/protocol.md](docs/protocol.md)); story machinery sketched, not built; world seed not yet written. The test card is on the keyboard. Nothing is committed.**

## Waiting on

- **AJAZZ's reply** to an email about the screen memory (sent 2026-11-28). Questions are in [docs/memory-wear.md](docs/memory-wear.md).
- **The pet design:** resident, world, mechanics. See [docs/ideas.md](docs/ideas.md) and [docs/story-machinery.md](docs/story-machinery.md).

## Next (start here)

The direction is now an episodic story: see [docs/story-machinery.md](docs/story-machinery.md).

1. Write the one-page world seed with the owner (`worldbuilding/seed.md` in the story folder), **including themes and visual style, which the owner flags as important**, and the smallest mechanics.
2. Make one disposable pilot episode by hand, previewed on the computer.
3. Revise, then hand one step at a time to local models.

Later: live key lighting for moods (read the code closely; test before relying on it), mail-style delivery, triggers.

Ready but not sent: `preview/axolotl.gif` (regenerate with `python tools/make_axolotl.py`). Ask before sending.

## Code and folders

- `tools/upload_gif.py`: cable upload, rehearsal by default.
- `tools/make_test_card.py`, `tools/make_axolotl.py`: test pictures.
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
