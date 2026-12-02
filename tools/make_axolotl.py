"""Make a cute 16-bit-style axolotl loop. Writes files only; never talks to the keyboard.

    python tools/make_axolotl.py

Drawn at half size and doubled, for chunky pixels.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

SMALL_W, SMALL_H = 120, 68
FRAMES, FRAME_MS = 40, 80  # 12.5 frames a second, a 3.2 second loop
OUT = Path(__file__).resolve().parent.parent / "preview"

WATER = ["#3A1C71", "#2E1760", "#24124F", "#1B0E3E", "#130A2E"]
BODY, SHADE, BELLY = "#FFB8E0", "#F277C0", "#FFE0F2"
GILL, GILL_TIP = "#FF1F8F", "#FF6FC0"
EYE, SHINE, TEAL, LILAC, SAND = "#170A24", "#FFFFFF", "#19E6D2", "#C875FF", "#4A2470"


def wave(n, cycles=1, offset=0.0):
    """-1..1, completing whole cycles so the loop has no seam."""
    return math.sin(2 * math.pi * (cycles * n / FRAMES + offset))


def frame(n):
    img = Image.new("RGB", (SMALL_W, SMALL_H))
    d = ImageDraw.Draw(img)

    for i, colour in enumerate(WATER):
        d.rectangle([0, i * 14, SMALL_W, i * 14 + 13], fill=colour)
    d.ellipse([-20, 60, 70, 82], fill=SAND)
    d.ellipse([50, 62, 145, 84], fill=SAND)
    for x, height, offset in ((8, 18, 0.0), (14, 11, 0.3), (106, 22, 0.55), (112, 13, 0.8)):
        for step in range(height):
            sway = round(wave(n, 1, offset + step / 40) * step / 8)
            d.rectangle([x + sway, 66 - step, x + sway + 1, 66 - step], fill=TEAL)

    for x, start, offset in ((24, 10, 0.0), (96, 40, 0.4), (101, 5, 0.7), (33, 50, 0.2)):
        y = (start - n * SMALL_H // FRAMES) % SMALL_H
        bx = x + round(wave(n, 2, offset) * 2)
        d.ellipse([bx, y, bx + 3, y + 3], outline=LILAC)

    cx, cy = 60, 31 + round(wave(n) * 3)

    # Tail, swishing.
    for i in range(14):
        tx = cx + 12 + i
        ty = cy + 9 + round(wave(n, 2, -i / 22) * i / 4)
        r = max(1, 5 - i // 3)
        d.ellipse([tx - r, ty - r, tx + r, ty + r], fill=SHADE)

    # Body and feet.
    d.ellipse([cx - 13, cy + 3, cx + 15, cy + 18], fill=BODY)
    d.ellipse([cx - 7, cy + 9, cx + 8, cy + 18], fill=BELLY)
    for foot in (-12, 9):
        paddle = round(wave(n, 2, foot / 30) * 1.5)
        d.ellipse([cx + foot, cy + 14 + paddle, cx + foot + 5, cy + 19 + paddle], fill=SHADE)

    # Three gills a side, fluttering.
    flutter = wave(n, 2)
    for side in (-1, 1):
        for dy, length in ((-10, 9), (-2, 11), (6, 9)):
            x0, y0 = cx + side * 14, cy + dy // 2
            x1 = x0 + side * length
            y1 = cy + dy + round(flutter * (1.5 if dy < 0 else -1 if dy > 0 else 0.5))
            d.line([x0, y0, x1, y1], fill=GILL, width=3)
            d.ellipse([x1 - 2, y1 - 2, x1 + 1, y1 + 1], fill=GILL_TIP)

    # Head and face.
    d.ellipse([cx - 18, cy - 12, cx + 18, cy + 11], fill=BODY)
    blink = n in (30, 31, 32)
    for ex in (cx - 10, cx + 7):
        if blink:
            d.line([ex, cy - 1, ex + 3, cy - 1], fill=EYE)
        else:
            d.ellipse([ex, cy - 4, ex + 3, cy + 1], fill=EYE)
            d.point((ex + 1, cy - 3), fill=SHINE)
    for ex in (cx - 14, cx + 11):
        d.rectangle([ex, cy + 2, ex + 3, cy + 3], fill=GILL_TIP)
    if 12 <= n < 20:  # a little "o" as a bubble leaves
        d.ellipse([cx - 2, cy + 2, cx + 1, cy + 5], fill=EYE)
    else:
        d.line([cx - 3, cy + 2, cx - 1, cy + 4], fill=EYE)
        d.line([cx - 1, cy + 4, cx + 1, cy + 4], fill=EYE)
        d.line([cx + 1, cy + 4, cx + 3, cy + 2], fill=EYE)
    if n >= 14:
        rise = n - 14
        by = cy - rise * 2
        r = 1 + min(rise // 4, 2)
        d.ellipse([cx + 20 - r, by - r, cx + 20 + r, by + r], outline=TEAL)

    return img.resize((SMALL_W * 2, SMALL_H * 2), Image.Resampling.NEAREST).crop((0, 0, 240, 135))


def main():
    OUT.mkdir(exist_ok=True)
    frames = [frame(n) for n in range(FRAMES)]
    sheet = Image.new("RGB", (240, 135 * FRAMES))
    for n, img in enumerate(frames):
        sheet.paste(img, (0, 135 * n))
    palette = sheet.quantize(colors=256, dither=Image.Dither.NONE)
    indexed = [img.quantize(palette=palette, dither=Image.Dither.NONE) for img in frames]
    indexed[0].save(OUT / "axolotl.gif", save_all=True, append_images=indexed[1:],
                    duration=FRAME_MS, loop=0, optimize=False)
    big = [f.convert("RGB").resize((720, 405), Image.Resampling.NEAREST) for f in indexed]
    big[0].save(OUT / "axolotl-large.gif", save_all=True, append_images=big[1:], duration=FRAME_MS, loop=0)
    frames[0].resize((960, 540), Image.Resampling.NEAREST).save(OUT / "axolotl-still.png")
    print("wrote axolotl.gif, axolotl-large.gif and axolotl-still.png to preview/")


if __name__ == "__main__":
    main()
