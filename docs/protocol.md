# Talking to the keyboard

Most of this comes from reading documentation and parts of the source. What we have tested is marked **Observed**; so far that is cable screen upload with `tools/upload_gif.py`.

## Reference projects

| Project | Notes |
|---|---|
| [d991d/ajazz-control](https://github.com/d991d/ajazz-control) | macOS, Swift, MIT. Read at commit `4ca834b`: README, `docs/PROTOCOL.md`, `TFT.swift`, `Keyboard.swift`, `DeviceProfile.swift`. `Wire.swift` not yet read. |
| [j0p3s/AK980-Manager](https://github.com/j0p3s/AK980-Manager) | Windows, Python, GPL-3.0. Read at commit `9d9b257`: README, `docs/PROTOCOL.md` and parts of `ak980.py`; code not audited, never run. Updates itself without asking, so do not install casually. |
| [Aiacos/ajazz-control-center](https://github.com/Aiacos/ajazz-control-center) | Cross-platform. Not read by us (found by search). |

## What they report

- Commands go over a vendor HID interface, usage page `0xFF13` (64-byte feature reports). Screen pixel blocks go to `0xFF68` (4096-byte output reports).
- **Observed:** this keyboard exposes both of those on Windows, so a Windows tool looks feasible.
- Screen: 240×135, RGB565 little-endian, up to 140 frames, 256-byte frame table first. Per-frame delay is one byte in 2 ms units (max about 0.5 s), so longer holds need repeated frames.
- ajazz-control waits for an acknowledgement after each 4 KiB block. AK980 Manager instead paces blocks about 140 ms apart; our uploader does the same, and it worked (**Observed**).
- Cable only for screen uploads. The 2.4 GHz screen protocol is unknown and Bluetooth has no configuration interface.
- ajazz-control's `docs/PROTOCOL.md` still calls the screen path unverified, while its code comments and README say it works.

## Cautions (written before the first upload; results further down)

- **Every upload writes flash.** See [memory-wear.md](memory-wear.md).
- Do not unplug or switch modes mid-upload (a [Reddit report](https://www.reddit.com/r/keyboards/comments/1vghj91/fix_ajazz_ak980_ak980_pro/), seen via GPT's search, describes a corrupted GIF page).
- ajazz-control reports that unplugging or switching connection mode brings back the startup animation, losing the custom picture.
- AK980 Manager's protocol notes, in a section about a different firmware (769, ID `0C45:8039`), say uploading replaces the factory clock page and only a full reset restores it, which also clears remaps, macros and lighting. **Unknown whether this applies to our unit; find out before uploading.**
- Close the official driver while testing. AK980 Manager reports that it polls the keyboard and re-applies its own profile.
- Back up any custom screen image first.

## Checked before our first upload (2026-11-28)

- **Observed:** over the cable the keyboard is `0C45:8009`, revision `0106`.
- **Reported:** the lost-clock-page warning above is written about `0C45:8039`. We found no such report for `8009`; that is not proof.
- **Reported:** on `8009`, uploading a 135-frame animation "restored the original animation" (AK980 Manager protocol notes).
- **Observed:** the official driver's install folder has `gif\<model>\0.gif`: 240×135, 135 frames, all frame durations 0.
- **Inferred:** `0.gif` is the factory animation, an upload overwrites it, and sending it again restores it. Its original playback speed is unknown.
- `tools/upload_gif.py` is our own uploader. It rehearses by default, sends only the `04 18` and `04 72` commands, and never retries. Rehearsals pass.
- **Observed (first upload, 2026-11-28):** 12-frame test card, 190 blocks, 40.6 s. Replies `04 18 00 01` and `04 72 02 01`; all blocks written without a Windows error. 
- **Observed (owner):** the card displayed and animated. Colours work but look flatter than on the monitor, especially reds. Banding in blends is visible up close and fine at normal distance. At 200 ms a frame the motion visibly steps, which is acceptable. Everything else on the keyboard still works.
- **Observed (red calibration card, 2026-12-02):** 1-frame swatch comparison (`preview/red-calibration-card.gif`, 16 blocks, 4.9 s) tested `0:RAW` vs linear gamma (`1:G1.25`) vs linear red-saturation pushes (`2:R-SAT`, `3:DEEP`):
  - `0:RAW` keeps the clearest shade separation and preserves near-black dark indigos when viewed straight-on (at an angle, very dark indigos blur toward black), while light pinks stay crisp (close to white) and mid-reds feel washed out.
  - `1:G1.25` keeps good shade separation and deepens dark reds.
  - `2:R-SAT` and `3:DEEP` produce the purest, least washed-out reds (`3:DEEP` most pure), but linear red multiplication clips adjacent bright reds (`#FF0000` / `#E00020`) and deepest pinks together, and global gamma crushes dark indigos.
  - **Inferred calibration rule:** Display compensation must be **non-linear** — keep low-luminance darks untouched (`0:RAW` behavior so dark indigos stay distinct), and apply a smooth soft-knee midtone red/magenta purity boost (pulling green down in red-dominant midtones without clipping peak reds). Implemented as optional `--profile ak980` in `tools/upload_gif.py` (`--profile raw` remains the default).
- **Observed:** the card stayed on screen while the cable was unplugged and after plugging it back in. This differs from the ajazz-control report below.
- **Observed:** the card was still there after switching between USB and 2.4G.
- **Not yet tested:** a full power loss (the keyboard has a battery, so unplugging may not cut power; the owner found no off switch), Bluetooth, and whether typing works during an upload.
- A local copy of `0.gif` is in `preview/` (not committed; it is AJAZZ's file).

## Dongle interfaces

**Observed (2026-11-28, capabilities read, nothing sent):** the 2.4G dongle has vendor interfaces `0xFF60` (33-byte reports) and `0xFF59` (65-byte). It has neither the `0xFF68` 4 KiB picture interface nor the `0xFF13` command interface that the cable has. Pictures therefore stay cable only; we do not send guessed packets to the dongle.

## Real-time lighting

**Reported (AK980 Manager `docs/PROTOCOL.md`, read 2026-11-28):** decoded and working on the cable for `0C45:8009`, about 20 frames a second, one colour per key, falling back to the built-in effect when the stream stops. The note does not say whether it touches flash. The dongle has no per-key stream, only equaliser bars. The keyboard does not report key presses on the vendor interfaces.

**Upload time (inferred from one observation):** 190 blocks took 40.6 s, so a 40-frame loop is about 2¼ minutes and 135 frames about 7½ minutes.

Earlier note:

**Reported** (via Perplexity, unverified): a "real-time lighting stream" command exists for music or ambient effects. AK980 Manager lists CPU and memory gauges on the key lights and a focus timer (cable only). Unknown whether these avoid flash writes.
