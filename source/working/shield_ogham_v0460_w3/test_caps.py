# SPDX-License-Identifier: GPL-3.0-or-later
from fontTools.ttLib import TTFont
from pathlib import Path
import build as b
import variable as v

# Verify top clipping rules on glyph outlines in source geometry.
ANG=b.ANGULAR_KEYS
TERMS=['feather.open','feather.close','double.open','double.close']
for key in ['H','T','Q','A','E','M','R']:
    g=b.shape(key,4.25,False)
    assert g.bounds[3] <= b.LETTER_TOP + 1e-6, (key,g.bounds)
for key in TERMS:
    g=b.shape(key,4.25,False)
    y0,y1=g.bounds[1],g.bounds[3]
    assert y0 >= b.TERMINAL_FEATHER_BOTTOM - 1e-6 and y1 <= b.TERMINAL_FEATHER_TOP + 1e-6, (key,g.bounds)
print('PASS: horizontal cap clipping verified for angular letters and feather terminals.')
