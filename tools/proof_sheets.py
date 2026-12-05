#!/usr/bin/env python3
"""Render review proof sheets (PNG) from a dist directory with Pillow + Raqm (HarfBuzz shaping).

Usage: proof_sheets.py DIST OUTDIR
Sheets: 1 statics (Regular, Bold, Ornamented), 2 terminals and stylistic sets, 3 variable font weights and ORNM,
4 .notdef and unmapped characters. These are for human review; they decide nothing.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

dist, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
N = "ModernCompactShieldOgham-"
LATIN = "ABCDEFGHILMNOQRSTUVXZ"
OGHAM = "".join(chr(c) for c in range(0x1681, 0x1695))
NAME = "THERON MAQI THERON AVI THERON"
BG, FG, MUTED = (252, 250, 245), (20, 24, 32), (120, 120, 130)
label = ImageFont.load_default(size=18) if hasattr(ImageFont, "load_default") else ImageFont.load_default()


def sheet(rows, width, name, title):
    """rows: (caption, font_path, size, text, features, variation) -> one PNG."""
    img = Image.new("RGB", (width, 40 + sum(r[2] + 70 for r in rows)), BG); d = ImageDraw.Draw(img); y = 14
    d.text((20, y), title, font=label, fill=FG); y += 40
    for cap, path, size, text, feats, var in rows:
        f = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
        if var: f.set_variation_by_axes(var)
        d.text((20, y), cap, font=label, fill=MUTED); y += 28
        d.text((20, y), text, font=f, fill=FG, features=feats or None); y += size + 42
    img.save(out / name); print("wrote", out / name, img.size)


S = lambda s: dist / f"{N}{s}.ttf"
sheet([(f"{s}: Latin keys", S(s), 62, NAME, None, None) for s in ("Regular", "Bold", "OrnamentedRegular", "OrnamentedBold")] +
      [(f"{s}: Ogham alphabet U+1681-1694", S(s), 80, OGHAM, None, None) for s in ("Regular", "OrnamentedBold")] +
      [(f"{s}: A-Z keys present", S(s), 80, LATIN, None, None) for s in ("Regular", "OrnamentedBold")],
      1500, "1-statics.png", "Sheet 1: static faces")
sheet([(f"OrnamentedBold, features {f or 'none'}: {t}", S("OrnamentedBold"), 62, t, [f] if f else None, None)
       for f in (None, "ss01", "ss02", "ss03", "ss04", "ss05") for t in ("(THERON) [MAQI] <AVI> {THERON} `NG|",)] +
      [("dlig: N+G -> NG", S("Regular"), 90, "NG ANG", ["dlig"], None)], 1500, "2-terminals-features.png", "Sheet 2: terminals and stylistic sets")
V = dist / f"{N}VF.ttf"
sheet([(f"VF wght={w} ORNM={o}", V, 62, NAME, None, [w, o]) for w in (400, 550, 700) for o in (0, 1)], 1500, "3-variable.png", "Sheet 3: variable font (rvrn applies ORNM if the shaper supports FeatureVariations)")
sheet([(".notdef (unmapped U+E000, U+4E00, U+2603)", S("Regular"), 110, "一☃ A", None, None), (".notdef Bold", S("Bold"), 110, "一☃ A", None, None)], 1500, "4-notdef.png", "Sheet 4: .notdef")
rows = []
for face in ("Regular", "Bold", "OrnamentedBold"):
    rows.append((f"{face}: ordinary spaces", S(face), 62, "THERON MAQI AVI THERON", None, None))
    rows.append((f"{face}: colon (:), semicolon (;) and x as separators", S(face), 62, "THERON:MAQI;AVIxTHERON", None, None))
sheet(rows, 1500, "5-separators.png", "Sheet 5: ornamental word separators (colon = two dots, semicolon = two crosses, x = one cross)")
