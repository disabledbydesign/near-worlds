"""Make a 240x135 single-frame red/pink & RGB565 calibration test card.

Writes files only; never talks to the keyboard.
Run from machinery/:  python tools/make_red_calibration_card.py

Layout (240x135 native pixels, 4 columns x 5 rows):
  Columns compare 4 RGB565 encoding/compensation profiles on identical source swatches:
    0: RAW   - current direct RGB565 truncation (baseline)
    1: G1.25 - rounded RGB565 + gamma 1.25 deepening (reduces TFT midtone washout)
    2: R-SAT - rounded RGB565 + gamma 1.20 + warm red/magenta push (pulls green down in reds)
    3: DEEP  - rounded RGB565 + gamma 1.30 + stronger crimson/magenta saturation boost

  Rows test the colors that matter most on the AK980 1.14" display:
    Row 0: Pure & deep reds      (#FF0000, #E00020, #B80028, #800024)
    Row 1: Current kit pinks     (#FFB8E2, #FF76C8, #FF40A6, #E43494)  <- current Octopus/Venus
    Row 2: Low-green crimson     (#FF4A7E, #F5145C, #C8104E, #7D1044)  <- proposed Octopus A/C
    Row 3: Moody plum-berry      (#E01658, #9E124E, #5E1048, #2B0A33)  <- proposed Octopus B
    Row 4: Darks + Teal/Lilac    (#0D0716, #180B30, #2A124A, #19E6D2)  <- shadow separation & cyan check
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

W, H = 240, 135
OUT = Path(__file__).resolve().parent.parent / "preview"

BG = (11, 6, 20)

ROWS = [
    ("PURE RED",   [(255, 0, 0),   (224, 0, 32),  (184, 0, 40),  (128, 0, 36)]),
    ("OLD PINK",   [(255, 184, 226), (255, 118, 200), (255, 64, 166), (228, 52, 148)]),
    ("NEW CRIM",   [(255, 74, 126),  (245, 20, 92),   (200, 16, 78),  (125, 16, 68)]),
    ("PLUM WNE",   [(224, 22, 88),   (158, 18, 78),   (94, 16, 72),   (43, 10, 51)]),
    ("DRK+TEAL",   [(13, 7, 22),     (24, 11, 48),    (42, 18, 74),   (25, 230, 210)]),
]

PROFILES = [
    "0:RAW",
    "1:G1.25",
    "2:R-SAT",
    "3:DEEP",
]


def clamp8(v: float) -> int:
    return max(0, min(255, int(round(v))))


def quantize_rgb565_trunc(r: int, g: int, b: int) -> tuple[int, int, int]:
    """Simulate current upload_gif.py truncation."""
    r5, g6, b5 = r >> 3, g >> 2, b >> 3
    return (r5 * 255 // 31, g6 * 255 // 63, b5 * 255 // 31)


def quantize_rgb565_round(r: int, g: int, b: int) -> tuple[int, int, int]:
    """Rounded RGB565 packing."""
    r5 = min(31, int(round(r * 31 / 255)))
    g6 = min(63, int(round(g * 63 / 255)))
    b5 = min(31, int(round(b * 31 / 255)))
    return (r5 * 255 // 31, g6 * 255 // 63, b5 * 255 // 31)


def apply_profile(rgb: tuple[int, int, int], profile_idx: int) -> tuple[int, int, int]:
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    if profile_idx == 0:
        return quantize_rgb565_trunc(*rgb)

    if profile_idx == 1:
        # Gamma deepening to counter washed-out TFT midtones
        gamma = 1.25
        r, g, b = r ** gamma, g ** gamma, b ** gamma
        return quantize_rgb565_round(clamp8(r * 255), clamp8(g * 255), clamp8(b * 255))

    if profile_idx == 2:
        # Gamma 1.20 + reduce green/blue contamination in red-dominant hues
        gamma = 1.20
        r, g, b = r ** gamma, g ** gamma, b ** gamma
        red_dom = max(0.0, r - max(g, b * 0.85))
        if r > g and r > 0.25:
            r = min(1.0, r * 1.12 + 0.04 * red_dom)
            g = g * 0.72
            b = b * 0.86
        return quantize_rgb565_round(clamp8(r * 255), clamp8(g * 255), clamp8(b * 255))

    # profile_idx == 3: Stronger crimson/magenta compensation for cool-backlight TFT
    gamma = 1.30
    r, g, b = r ** gamma, g ** gamma, b ** gamma
    if r > g and r > 0.20:
        r = min(1.0, r * 1.18 + 0.05 * (r - g))
        g = g * 0.55
        b = b * 0.78
    return quantize_rgb565_round(clamp8(r * 255), clamp8(g * 255), clamp8(b * 255))


def draw_tiny_text(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, color=(235, 220, 245)) -> None:
    draw.text((x, y), text, fill=color)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    header_h = 15
    label_w = 0  # Keep full 240px clean for 4 columns of 60px; put tiny labels cleanly at top
    col_w = W // len(PROFILES)  # 60px per column
    row_h = (H - header_h) // len(ROWS)  # 24px per row

    # Column headers
    for ci, name in enumerate(PROFILES):
        x0 = ci * col_w
        draw.rectangle([x0, 0, x0 + col_w - 2, header_h - 2], fill=(22, 12, 42))
        draw_tiny_text(draw, x0 + 4, 2, name, (240, 228, 255))

    # Swatch grid: each cell has 4 vertical sub-swatches (14px wide each, 2px gutter between columns)
    for ri, (row_label, swatches) in enumerate(ROWS):
        y0 = header_h + ri * row_h
        y1 = y0 + row_h - 3
        for ci in range(len(PROFILES)):
            cx0 = ci * col_w
            sw_w = (col_w - 4) // len(swatches)  # 14px each
            for si, base_rgb in enumerate(swatches):
                adj = apply_profile(base_rgb, ci)
                sx0 = cx0 + 1 + si * sw_w
                sx1 = sx0 + sw_w - 1
                draw.rectangle([sx0, y0, sx1, y1], fill=adj)
            # Small subtle divider between profiles
            draw.line([(cx0 + col_w - 1, header_h), (cx0 + col_w - 1, H - 1)], fill=(6, 3, 12))

    # Save exact 240x135 single-frame GIF (<=256 colors, no dithering)
    gif_path = OUT / "red-calibration-card.gif"
    pal = img.quantize(colors=256, dither=Image.Dither.NONE)
    pal.save(gif_path, save_all=True, duration=200, loop=0, optimize=False)

    # Save an annotated 4x enlarged desktop guide showing row names + hex codes
    scale = 4
    margin_l = 170
    margin_b = 46
    guide = Image.new("RGB", (margin_l + W * scale + 16, H * scale + margin_b), (14, 9, 26))
    guide.paste(img.resize((W * scale, H * scale), Image.Resampling.NEAREST), (margin_l, 0))
    gd = ImageDraw.Draw(guide)

    gd.text((10, 14), "ROW SWATCHES", fill=(240, 228, 255))
    gd.text((10, 32), "(4 shades left->right)", fill=(165, 145, 195))
    for ri, (row_label, swatches) in enumerate(ROWS):
        gy = (header_h + ri * row_h) * scale + 12
        gd.text((10, gy), f"R{ri}: {row_label}", fill=(255, 220, 240))
        hexes = " ".join(f"#{r:02X}{g:02X}{b:02X}" for r, g, b in swatches[:2])
        hexes2 = " ".join(f"#{r:02X}{g:02X}{b:02X}" for r, g, b in swatches[2:])
        gd.text((10, gy + 18), hexes, fill=(185, 165, 210))
        gd.text((10, gy + 34), hexes2, fill=(155, 135, 185))

    gd.text(
        (10, H * scale + 10),
        "Columns: 0:RAW (current) | 1:G1.25 (gamma deepen) | 2:R-SAT (gamma+low-green red push) | 3:DEEP (strong crimson push)",
        fill=(220, 205, 240),
    )
    gd.text(
        (10, H * scale + 26),
        "Single-frame 240x135 GIF (1 flash write if you choose to upload it later via upload_gif.py).",
        fill=(155, 190, 200),
    )
    guide_path = OUT / "red-calibration-card-large.png"
    guide.save(guide_path)

    print(f"Wrote {gif_path} ({img.size}, 1 frame) and {guide_path}")


if __name__ == "__main__":
    main()
