#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib, json, ctypes, ctypes.util
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw,features
from fontTools.ttLib import TTFont,TTCollection
from fontTools.varLib.instancer import instantiateVariableFont
import build as b
P=b.OUT; phrase='THERON MAQI THERON AVI THERON'; vf=P/(b.PS+'-VF.ttf'); f=TTFont(vf)
assert [a.axisTag for a in f['fvar'].axes]==['wght','ORNM']; assert len(f['fvar'].instances)==4
assert len(TTCollection(P/(b.PS+'.ttc')).fonts)==4
raw=(b.ROOT/'alphabet.json').read_bytes()
for path in P.glob('*.ttf'):
 t=TTFont(path); assert t['meta'].data['GEOM']==raw; assert t['meta'].data['HASH']==hashlib.sha256(raw).hexdigest().encode(); assert t['name'].getDebugName(8)=='Fimbul Foundry'; assert t['name'].getDebugName(12)=='https://conrey.org'; assert t['name'].getDebugName(11)=='https://fimbulfoundry.com'
 for i,k in enumerate(b.G): assert t.getBestCmap()[0x1681+i]==k; assert t['hmtx'][k][0]==1680
 assert t['hmtx']['space'][0]==420
 assert t.getBestCmap()[ord('V')]=='F'
 assert t['head'].unitsPerEm==2048
assert not b.audit()
# FreeType rasterization through Pillow with HarfBuzz/RAQM shaping.
assert features.check('raqm')
size=160; W=3500; im=Image.new('RGB',(W,1020),'white'); d=ImageDraw.Draw(im); label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',24)
plain={}; decorated={}; native=''.join(chr(0x1681+list(b.G).index('F' if c=='V' else c)) if c!=' ' else '\u1680' for c in phrase)
for j,(w,o) in enumerate([(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)]):
 ft=ImageFont.truetype(str(vf),size,layout_engine=ImageFont.Layout.RAQM); ft.set_variation_by_axes([w,o]); bbox=ft.getbbox(phrase); assert abs(ft.getlength(phrase)-ft.getlength(native))<0.01
 mask=bytes(ft.getmask(phrase)); (decorated if o else plain)[w]=mask
 d.text((25,j*160+3),f'Weight {w} | '+('Ornamented' if o else 'Plain'),font=label,fill='black'); d.text((25,j*160+35),phrase,font=ft,fill='black')
 # Pin axes and check outline and metrics can be serialized.
 inst=instantiateVariableFont(TTFont(vf),{'wght':w,'ORNM':o},inplace=True); assert 'fvar' not in inst; assert inst['hmtx']['T'][0]==1680
for w in plain: assert plain[w]!=decorated[w]
assert plain[400]!=plain[550]!=plain[700]
im.save(P/'variable-proof.png')
print('PASS: four static TTFs, TTC (4 faces), variable axes and named instances, metadata and source checksum, 20 Unicode glyphs, Latin V alias, fixed advances, Bold dot-clearance audit, six weight/ornament rasterizations, native/Latin advances, six pinned variable instances.')
print('Not tested: full FontBakery, macOS/Windows, historical glyph audit, tattoo-size proof. Variable contours overlap intentionally; static contours use union. Variable proof uses FreeType and HarfBuzz via Pillow RAQM.')
