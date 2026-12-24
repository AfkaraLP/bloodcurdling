# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==12.0.0", "numpy==2.3.4", "scipy==1.16.3"]
# ///
"""Turns a font into panel/src/font.blood: a distance field per character, sharp at any size.

    uv run scripts/font.py /usr/share/fonts/noto/NotoSans-Medium.ttf > panel/src/font.blood
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

EM, PAD, OVER = 28, 3, 8            # pixels per em, margin, and how finely the outline is sampled
CHARS = [chr(c) for c in range(32, 127)] + ["°", "–", "−", "·", "…", "µ", "∞", "×"]
font = ImageFont.truetype(sys.argv[1], EM * OVER)
ascent, descent = font.getmetrics()
top = min(font.getbbox(c)[1] for c in CHARS if c != " ")
bottom = max(font.getbbox(c)[3] for c in CHARS if c != " ")
rows = (bottom - top + OVER - 1) // OVER + 2 * PAD

glyphs, field = [], []
for c in CHARS:
    l, _, r, _ = font.getbbox(c)
    if c == " ": l = r = 0
    cols = (r - l + OVER - 1) // OVER + 2 * PAD if r > l else 0
    at = len(field)
    if cols:
        img = Image.new("L", (cols * OVER, rows * OVER), 0)
        ImageDraw.Draw(img).text((PAD * OVER - l, PAD * OVER - top), c, font=font, fill=255)
        ink = np.asarray(img) > 127
        d = (distance_transform_edt(ink) - distance_transform_edt(~ink)) / OVER     # pixels inside the edge
        d = d.reshape(rows, OVER, cols, OVER).mean(axis=(1, 3))
        field += [int(v) for v in np.clip(np.round((d / (2 * PAD) + 0.5) * 63), 0, 63).ravel()]
    glyphs.append((ord(c), at, cols, l / OVER / EM, font.getlength(c) / OVER / EM))

print("""/// Noto Sans Medium as distance fields. Written by `scripts/font.py`: don't edit it by hand.
///
/// Copyright 2022 The Noto Project Authors (https://github.com/notofonts/latin-greek-cyrillic).
/// Used under the SIL Open Font License 1.1, https://openfontlicense.org.
namespace panel

/// Where a character is in [[FIELD]], and how it sits on the line. Lengths are in ems.
@derive(Copy)
struct Glyph { code: u32, at: u64, cols: u64, left: f32, advance: f32 }
""")
print(f"const FONT_EM: f32 = {EM}.0\nconst FONT_PAD: f32 = {PAD}.0\nconst FONT_ROWS: u64 = {rows}")
print(f"/// From the top of the field's box to the baseline, in ems.\nconst FONT_ASCENT: f32 = {(ascent - top) / OVER / EM:.4f}")
print(f"const GLYPHS: [Glyph; {len(glyphs)}] = [")
for g in glyphs: print("    Glyph { code: %d, at: %d, cols: %d, left: %.4f, advance: %.4f }" % g)
print("]\n/// How far inside the outline each point is, from `0` (outside) to `o`, one character each.")
print('const FIELD: str = r"' + "".join(chr(48 + v) for v in field) + '"')
