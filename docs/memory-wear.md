# Screen memory wear

**Question:** how many screen uploads can the keyboard survive, and what breaks if the memory wears out?

**Answer so far (2026-11-28):** unknown. No part number, rewrite rating or wear-out report was found for this model.

## Searched

Web searches, GPT (through Codex), Perplexity, two reference projects, a Chinese teardown review (its text names no chips), and the FCC filing.

## Findings

- **Reported:** main chip is a Sonix SN32F299 with 256 KB of flash.
- **Inferred:** a 140-frame animation is about 9 MB, so screen images are probably on a separate flash chip. Whether firmware or settings share it is unknown.
- [FCC internal photos, 2AY3H-AK980](https://fccid.io/2AY3H-AK980/Internal-Photos/Internal-Photos-7834796): filed November 2024, board dated 2024-07-09, labelled "AK980", so it may differ from the V2.
  - `U6`: 8-pin chip beside the main processor. **Guess:** screen flash. No readable marking, even in the original PDF (photos are 1000×748).
  - `U11`: marked roughly "CHMC D8563F", apparently a clock chip.
  - A small board on a ribbon cable is too blurry to read.
- Comparison only: the AK820 Pro, a different model, reportedly uses a PY25Q128HA, rated 100,000 cycles in its [datasheet](https://www.puyasemi.com/download_path/%E6%95%B0%E6%8D%AE%E6%89%8B%E5%86%8C/Flash/PY25Q128HA_Datasheet_V1.9.pdf) (via GPT).
- Repair: replacing a chip is conceivable for someone skilled at soldering; no documented case, and a blank chip may need the original data.

## Uploads so far

One (the test card, 2026-11-28). `tools/upload_gif.py` records each attempt in `preview/uploads.log` on the computer that sends it; uploads made with the official driver are not counted.

## Rough lifetimes (assumed ratings, not ours)

| Uploads | at 10,000 cycles | at 100,000 cycles |
|---|---|---|
| 3 a day | about 9 years | about 90 years |
| 10 a day | about 2¾ years | about 27 years |
| 20 a day | about 16 months | about 14 years |
| every 5 s | under a day | about 6 days |

The owner is not comfortable with a lifetime under about 3 years.

## Safeguards proposed, not yet agreed

Daily cap, minimum gap (for example 30 minutes), no re-upload of the mood already showing, no automatic retries, test on the computer first. AK980 Manager's own budgets are 8, 24, 48 or 96 a day (its author's choice, not a spec).

## Waiting on: AJAZZ (sent 2026-11-28)

Asked: which chip stores screen images; its rewrite rating; whether it is separate from firmware and key settings; whether typing survives if it wears out and whether it is repairable; whether frequent updates affect the warranty.

## Not planned

Opening the keyboard just to read the chip. If it is ever open, check `U6` and anything near the screen connector.
