"""Make a 240x135 animated colour test card. Writes files only; never talks to the keyboard.

Run from anywhere:  python tools/make_test_card.py
Needs Pillow.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 240, 135
FRAMES, FRAME_MS = 12, 200
OUT = Path(__file__).resolve().parent.parent / "preview"

VOID = "#0D0716"
BASIC = [("R", "#FF0000"), ("G", "#00FF00"), ("B", "#0000FF"), ("W", "#FFFFFF")]
THEME = ["#FF2D95", "#B026FF", "#C875FF", "#19E6D2", "#4DFF9A", "#F4E9FF"]
DARKS = ["#000000", VOID, "#100412", "#170A24", "#38062E", "#1F0E33"]


def gradient(draw, box, start, end):
    x0, y0, x1, y1 = box
    a = tuple(int(start[i : i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(end[i : i + 2], 16) for i in (1, 3, 5))
    for x in range(x0, x1):
        t = (x - x0) / (x1 - x0 - 1)
        draw.line([(x, y0), (x, y1 - 1)], fill=tuple(round(p + (q - p) * t) for p, q in zip(a, b)))


def strip(draw, colours, y0, y1):
    step = W / len(colours)
    for i, colour in enumerate(colours):
        draw.rectangle([round(i * step), y0, round((i + 1) * step) - 1, y1 - 1], fill=colour)


def frame(n):
    img = Image.new("RGB", (W, H), VOID)
    draw = ImageDraw.Draw(img)

    # Row 1: pure colours with their letters, to catch swapped channels.
    strip(draw, [c for _, c in BASIC], 0, 24)
    for i, (letter, _) in enumerate(BASIC):
        draw.text((i * 60 + 27, 6), letter, fill="#000000" if letter in "GW" else "#FFFFFF")

    # Row 2: theme colours. Rows 3-4: smooth blends, to show banding.
    strip(draw, THEME, 24, 48)
    gradient(draw, (0, 48, W, 66), "#FFB3D9", "#8A5CFF")  # pink to violet
    gradient(draw, (0, 66, W, 84), VOID, "#FF2D95")  # dark to hot pink

    # Row 5: near-black shades, to see which stay distinct.
    strip(draw, DARKS, 84, 100)

    # Bottom: a soft violet glow around a small shape that moves, to check animation.
    x = 20 + n * 200 // (FRAMES - 1)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([x - 13, 105, x + 13, 131], fill=200)
    glow = glow.filter(ImageFilter.GaussianBlur(5))
    img.paste(Image.new("RGB", (W, H), "#B026FF"), (0, 0), glow)
    draw = ImageDraw.Draw(img)
    draw.ellipse([x - 8, 110, x + 8, 126], fill="#F4E9FF")
    draw.rectangle([x - 4, 115, x - 3, 118], fill="#170A24")
    draw.rectangle([x + 3, 115, x + 4, 118], fill="#170A24")
    return img


def main():
    OUT.mkdir(exist_ok=True)
    frames = [frame(n) for n in range(FRAMES)]

    # One shared palette without dithering, so colours do not shimmer between frames.
    sheet = Image.new("RGB", (W, H * FRAMES))
    for n, img in enumerate(frames):
        sheet.paste(img, (0, H * n))
    palette = sheet.quantize(colors=256, dither=Image.Dither.NONE)
    indexed = [img.quantize(palette=palette, dither=Image.Dither.NONE) for img in frames]

    indexed[0].save(OUT / "test-card.gif", save_all=True, append_images=indexed[1:],
                    duration=FRAME_MS, loop=0, optimize=False)
    frames[0].resize((W * 4, H * 4), Image.Resampling.NEAREST).save(OUT / "test-card-large.png")

    with Image.open(OUT / "test-card.gif") as gif:
        print(f"{OUT / 'test-card.gif'}: {gif.size[0]}x{gif.size[1]}, {gif.n_frames} frames")


if __name__ == "__main__":
    main()
