#!/usr/bin/env python3
"""Old-vs-new shaping comparison with hb-shape.

Usage: shaping_matrix.py OLD_DIST NEW_DIST
Shapes every cmap code point alone and every ordered pair of cmap code points, for each static at
no features, dlig and ss01-ss05, and for the VF at wght 400/550/700 x ORNM 0/0.49/0.5/1 with the
same feature sets. Output is by glyph name (so glyph-ID shifts do not matter): clusters, advances
and offsets must match exactly. Exit 1 on any difference.
"""
import itertools, subprocess, sys
from pathlib import Path
from fontTools.ttLib import TTFont

old, new = Path(sys.argv[1]), Path(sys.argv[2])
FEATURES = [None, "dlig"] + [f"ss0{i}" for i in range(1, 6)]
STATICS = ["Regular", "Bold", "OrnamentedRegular", "OrnamentedBold"]
VF = "ModernCompactShieldOgham-VF.ttf"
VARS = [f"wght={w},ORNM={o}" for w in (400, 550, 700) for o in (0, 0.49, 0.5, 1)]


def shape(font, lines, feature, variation):
    argv = ["hb-shape", str(font)]
    if feature: argv.append(f"--features={feature}")
    if variation: argv.append(f"--variations={variation}")
    return subprocess.run(argv, input="\n".join(lines) + "\n", capture_output=True, text=True, check=True).stdout.splitlines()


cps = sorted(c for c in TTFont(new / VF).getBestCmap() if c >= 0x20)
singles = [chr(c) for c in cps]
pairs = [a + b for a, b in itertools.product(singles, repeat=2)]
lines = singles + pairs
print(f"{len(cps)} code points, {len(lines)} strings per configuration")
jobs = [(f"ModernCompactShieldOgham-{s}.ttf", None) for s in STATICS] + [(VF, v) for v in VARS]
total = diffs = 0
for name, var in jobs:
    for feat in FEATURES:
        a, b = shape(old / name, lines, feat, var), shape(new / name, lines, feat, var)
        total += 1
        bad = [(l, x, y) for l, x, y in zip(lines, a, b) if x != y]
        if len(a) != len(b) or bad:
            diffs += 1
            print(f"DIFF {name} feat={feat} var={var}: {len(bad)} of {len(lines)} strings; first {bad[:2]}")
print(f"{total} configurations compared, {diffs} with differences")
sys.exit(1 if diffs else 0)
