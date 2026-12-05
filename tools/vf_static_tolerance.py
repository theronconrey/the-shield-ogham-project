#!/usr/bin/env python3
"""Static vs variable-font equivalence as a tolerance test (the two come from different stroke generators).

Usage: vf_static_tolerance.py DIST [--adv 0] [--bbox 3] [--area 0.12]
For each static (Regular/Bold x plain/Ornamented) compares every cmap glyph with the VF pinned at
the matching wght (400/700) and ORNM (0/1; ORNM=1 uses the '.orn' glyph the rvrn feature would swap in):
advance must match within --adv units, each bounding-box edge within --bbox units, and shape difference (area of the symmetric difference of the two fills, as a fraction of the static's
ink area) within --area. Fills use nonzero winding (all outlines here are straight-line polygons). Prints the worst offenders; exit 1 if any glyph exceeds a tolerance.
"""
import argparse, sys
from pathlib import Path
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

ap = argparse.ArgumentParser(); ap.add_argument("dist"); ap.add_argument("--adv", type=float, default=0)
ap.add_argument("--bbox", type=float, default=3); ap.add_argument("--area", type=float, default=0.12); a = ap.parse_args()
dist = Path(a.dist)


def ink(glyphset, name):
    """Nonzero-winding fill of the glyph's straight-line contours, as a shapely geometry."""
    pen = RecordingPen(); glyphset[name].draw(pen)
    contours, cur = [], []
    for op, args in pen.value:
        if op == "moveTo": cur = [args[0]]
        elif op == "lineTo": cur.append(args[0])
        elif op in ("closePath", "endPath"):
            if len(cur) >= 3: contours.append(cur)
            cur = []
        elif op in ("qCurveTo", "curveTo"): raise SystemExit("curves present; this tool assumes polygons")
    if not contours: return Polygon()
    polys = [(Polygon(c).buffer(0), -1 if sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1])) > 0 else 1) for c in contours]  # clockwise = +1
    faces = polygonize(unary_union([LineString(c + [c[0]]) for c in contours]))
    keep = [f for f in faces if sum(w for poly, w in polys if poly.contains(f.representative_point())) != 0]
    return unary_union(keep) if keep else Polygon()


bad_total = 0
for style, wght, orn in (("Regular", 400, 0), ("Bold", 700, 0), ("OrnamentedRegular", 400, 1), ("OrnamentedBold", 700, 1)):
    st = TTFont(dist / f"ModernCompactShieldOgham-{style}.ttf")
    vf = instantiateVariableFont(TTFont(dist / "ModernCompactShieldOgham-VF.ttf"), {"wght": wght, "ORNM": 0}, inplace=False)
    sg, vg = st.getGlyphSet(), vf.getGlyphSet()
    rows = []
    for name in st.getGlyphOrder():
        if name == ".notdef": pass
        vname = name + ".orn" if orn and name + ".orn" in vg else name
        if vname not in vg: rows.append((name, "missing in VF")); continue
        sa, va = ink(sg, name), ink(vg, vname)
        adv = abs(st["hmtx"][name][0] - vf["hmtx"][vname][0])
        if sa.is_empty and va.is_empty: continue
        sb, vb = sa.bounds, va.bounds
        bb = max(abs(x - y) for x, y in zip(sb, vb)) if sb and vb else float("inf")
        ar = sa.symmetric_difference(va).area / sa.area if sa.area else float("inf")
        rows.append((name, adv, bb, ar))
    bad = [r for r in rows if len(r) == 2 or r[1] > a.adv or r[2] > a.bbox or r[3] > a.area]
    bad_total += len(bad)
    worst = max((r for r in rows if len(r) == 4), key=lambda r: r[3])
    print(f"{style}: {len(rows)} glyphs compared, {len(bad)} outside tolerance; worst shape difference {worst[0]} {worst[3]:.1%}; "
          f"max bbox {max(r[2] for r in rows if len(r)==4):.1f}; max advance {max(r[1] for r in rows if len(r)==4):.0f}")
    for r in sorted(bad, key=lambda r: -(r[3] if len(r) == 4 else 9))[:8]:
        print("   ", r if len(r) == 2 else f"{r[0]}: adv {r[1]:.0f}, bbox {r[2]:.1f}, area {r[3]:.1%}")
sys.exit(1 if bad_total else 0)
