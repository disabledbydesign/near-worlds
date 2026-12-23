# Save and resume for long model runs

**Status:** Requested by the owner, 2026-12-22. **First part built the same day:** every script now runs inside `resumable()` (`tools/venus_currents.py`), so rerunning the same command after a halt reuses the saved replies and dice seed; a normal finish deletes them. Replies go to the configured `[venus].test_outputs_dir` (or `VENUS_TEST_OUTPUTS_DIR`) when set. Tested with a killed run against a stand-in server, not with a whole real episode. **Also built (2026-12-22):** a pilot night that was cut off (killed, or the model out of reach) is continued by the same command. The pilot's world goes back to how the night found it, the day's activity record is reused, and the half-finished folder is kept as `cut-off-…`. This also covers a kill during the pilot's chronicler `--apply`. **To watch:** a night that stops on a bad model reply, not a cut-off, gets that same saved reply again if the same command is rerun; clear that run's saved replies first (`test_outputs.py list` shows them). **Still open:** `venus_replay.py` refusing a non-empty folder (a new folder means a new command, so nothing is reused), scripts still deleting the previous run's folder, and a kill during a chronicler `--apply` run outside a pilot. The table below describes the code before this change.

**Why now:** the PC these runs use can now pause local model calls while someone else needs the GPU. Pausing stays switched off until these scripts survive being stopped halfway. The owner's rule for all long tests: save each output as soon as it is complete, and have a rerun skip what is already saved.

## What the code does today (read 2026-12-22, not run)

| Script (`tools/`) | Saves each reply | On a rerun |
|---|---|---|
| `venus_narrator.py` | **Mostly no.** Opening, round, judge, exchange, resolve and journal replies stay in memory until the end | A killed run has lost nearly the whole episode |
| `venus_currents.py`, `venus_diviner.py`, `venus_night.py` (`try`) | Yes, after each call | **Deletes the previous run's folder** (currents and diviner: unless `--snapshot`) |
| `venus_chronicler.py` | Mostly | Keeps the old folder, repeats every call. A kill during `--apply` might leave `world/` partly updated (inferred, not tested) |
| `venus_residents.py` | Yes | New folder, starts over |
| `venus_replay.py` | Depends on the mode | Refuses a folder that is not empty. `chronicle --reuse` reuses only applied episodes, for pass groups left out with `--passes` |
| `venus_pilot.py` | Partly; its narrator stage is all or nothing | After a hard kill, refuses the same day ("Day already used") |

The trial copies under `private/` were not checked.

## Suggested approach

1. **One place.** Every script's model calls go through `call_ollama` in `venus_currents.py`. Save each completed reply there through an optional configured `test_outputs` helper (`[venus].test_outputs_dir` in `config.local.toml` or `VENUS_TEST_OUTPUTS_DIR`), and reuse it when the same run is started again.
2. **The key** is a hash of the full request plus how many times that same request has already occurred in this run. Deliberate repeat samples then stay separate instead of all getting the first reply.
3. **Same inputs on a rerun.** A saved reply is found only if the request is identical, so dice seeds and any timestamps in prompts must be saved with the run and reused.
4. **Never reuse across runs.** Reuse only within a run that is being continued. A new trial must always ask the model again.
5. **Keep earlier output.** Stop deleting the previous run's folder, and let the pilot continue a day that was cut short.
6. **Finish.** Once the final output is saved, call the helper's `finish` so the temporary copies are deleted.
7. **The new Storyteller passes** (`storyteller-design-plan.md`) should use the same path from the start.

**To decide with the owner:** saved replies contain story text, and the shared folder is outside `world/`. Either accept that (temporary, on the same PC, left out of backups) or keep them in a private folder here.

## Tests

- Kill a run midway, start it again: finished calls are not repeated, and the final output matches an uninterrupted run with the same saved replies.
- Two identical requests in one run keep two separate replies.
- A new run never picks up an old run's replies.
- A pilot day stopped midway can be continued.
- Nothing from an earlier run is deleted by a rerun.
