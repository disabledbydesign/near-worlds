# The keyboard

## Identity

- Sold as: AJAZZ AK980 V2, tri-mode (USB cable, Bluetooth, 2.4 GHz dongle), with screen and RGB.
- **Observed:** reports itself over USB as `AK980 PRO`, ID `0C45:8009`; the dongle reports `AJAZZ AK980 PRO 2.4G`, ID `0C45:FEFE`.
- **Observed:** the AJAZZ site's barcode lookup pointed to the "AK980 V2 Tri-mode Screen version RGB" driver (barcode ends 987267).
- **Reported:** another owner's V2 also calls itself `AK980 PRO` with the same ID, which likely explains the naming mismatch.

## Controls (observed by the owner)

| Keys | Effect |
|---|---|
| Fn + knob click | Toggles the knob between volume and the screen menu (GIF and other pages) |
| Fn + Del | Screen on/off |
| Fn + Z | Logo light |
| Fn + X | All lights |

The screen menu was in Chinese until the owner found the language option; it is now in English. Those pages are basically keyboard light settings.

**Reported, do not try casually:** Fn + Space is a factory reset (AK980 Manager project).

## Sleep

- **Observed:** unplugged, the keyboard went to sleep. Plugged in and set to USB, the lights stayed on.
- **Observed:** plugged in but set to 2.4G, the display dims. Windows then listed only the dongle, not the cable connection (`8009`), so pictures cannot be sent in that state.
- So the cable can stay in: type on 2.4G, switch to USB to send an episode, switch back.
- Fn + X (lights) and Fn + Del (screen) also work as manual off switches.
- No read-back of the sleep setting was found for `0C45:8009` in the reference projects.

## Official driver

- Official site: <https://www.a-jazz.com/en/> (Client Driver page: `h-col-159.html`).
- **Observed:** the matching download is `AJAZZ_AK980 V2_Tri-mode Screen version_RGB_Keyboard driver(986604&987267&987472&987571&987588).rar`, SHA-256 `50B5338F846DCF81DE56F5DED8D4941BA57216468626BF63BFA9B32E5B16EA44`. The numbers in the name are barcode endings. The owner ran its installer; its signature was not checked.
- A first download from `ajazzstore.com` (labelled non-V2, V1.0.0.6) was unsigned and should not be used. Defender found no threats in it, which does not prove it is genuine.
- Use the USB cable for setup and uploads; the 2.4 GHz dongle is fine for typing.
