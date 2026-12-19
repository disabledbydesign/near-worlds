# Notes for the next session

Read `README.md` first, then the file in `docs/` that matches the task. When tuning prompts, JSON schemas, or pipelines for `gemma4:26b`, read `docs/gemma-tuning-guide.md` first.

## Rules for this project

- **Ask before sending anything to the keyboard**, including a clock sync or lighting change.
- **Screen uploads write to flash memory.** Never loop, auto-retry or upload on a timer without a hard daily cap that the owner has agreed to.
- Never send firmware updates or reset commands.
- Creative story material belongs in the private story folder (`python tools/config.py` shows where), never in this repo.
- Do not install or run third-party keyboard tools without asking. Read the code first.
- This repo is likely to be pushed to GitHub. Keep personal details, local user paths, serial numbers and anything from other work out of it. Do not copy in third-party code without checking its licence (one reference project is GPL-3.0, another MIT).
- **Align all model-facing language with the tone of the world.** Every prompt, block label, section heading, turn cue, and retry message that reaches `gemma4:26b` must be drafted—and self-audited—in the world's damp, dusk-lit, tactile, quietly strange (and occasionally dryly silly) voice (`../world/worldbuilding/seed.md`, *Vibe and Tone*, and `docs/gemma-tuning-guide.md`). Strip clinical, textbook, legal, detective, ledger, or meta-code phrasing even in narrow labels and retry messages, rewrite inherited dry phrases when touching them, and say what to reach for rather than quoting clichés to avoid.
- Commit or push only when asked.

## How the owner likes to work

- Staged: test each piece before building on it.
- Wants the new keyboard to keep working for years, so wear risk matters.
