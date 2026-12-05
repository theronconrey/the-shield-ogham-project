# SPDX-License-Identifier: GPL-3.0-or-later
from fontTools.ttLib import TTFont, TTCollection
from fontTools.varLib.instancer import instantiateVariableFont
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from PIL import Image, ImageDraw, ImageFont
import build as b

def geometry(font,key):
    g=font['glyf'][key]; coords,ends,_=g.getCoordinates(font['glyf']); start=0; polys=[]
    for end in ends:
        p=Polygon([(x/12,y/12) for x,y in coords[start:end+1]])
        assert p.is_valid, key
        polys.append(p); start=end+1
    return unary_union(polys)

def check(f):
    for key,outer,inner in [('double.open',39,55),('double.close',31,15)]:
        geo=geometry(f,key); assert geo.geom_type=='MultiPolygon' and len(geo.geoms)==2,key
        a=next(p for p in geo.geoms if p.covers(Point(outer,0))); z=next(p for p in geo.geoms if p.covers(Point(inner,0)))
        assert not a.equals(z) and a.distance(z)>3.5
        assert z.covers(Point(72 if key.endswith('open') else -2,0))
        assert not geo.covers(Point((inner+outer)/2,0))
    return 2
n=0
for path in sorted(b.OUT.glob('*.ttf')):
    f=TTFont(path)
    if 'fvar' in f:
        for w in (400,475,550,625,700):
            for o in (0,1): n+=check(instantiateVariableFont(f,{'wght':w,'ORNM':o}))
    else: n+=check(f)
for f in TTCollection(b.OUT/(b.PS+'.ttc')).fonts: n+=check(f)
print(f'PASS: {n} double-feather outline checks; outer feather detached, inner feather joined, gap clear.')
old=b.ROOT.parent/'shield_ogham_v0400'/'dist'/(b.PS+'-VF.ttf'); new=b.OUT/(b.PS+'-VF.ttf')
if not old.exists():
    raise SystemExit(0)
label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',24)
im=Image.new('RGB',(1100,550),'white'); d=ImageDraw.Draw(im)
for j,(p,title) in enumerate([(old,'v0.400 — bridged'),(new,'v0.410 — detached outer feathers')]):
    f=ImageFont.truetype(str(p),220); f.set_variation_by_axes([700,0]); d.text((30,20+j*270),title,font=label,fill='black'); d.text((40,50+j*270),'{N H}',font=f,fill='black')
im.save(b.OUT/'double-feather-proof.png')
