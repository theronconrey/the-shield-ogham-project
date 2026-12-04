# SPDX-License-Identifier: GPL-3.0-or-later
from shapely.geometry import box
from shapely.affinity import translate
import json
from pathlib import Path

def pairs(base):
    shapes={k:base.shape(k,4.25,True).intersection(box(-100,3,250,200)) for k in base.G}
    out={}
    for a,g in shapes.items():
        for b,h in shapes.items():
            # Conservative optical proxy: reduce excess closest-ink separation.
            gap=g.distance(translate(h,xoff=140))
            n=min(16,max(0,round((gap-30)*.8)))
            while n and g.distance(translate(h,xoff=140-n))<27: n-=1
            if n: out[a,b]=-n
    return out

def features(base, variable=False):
    # Explicit glyph pairs also cover ornamented alternates; no separator changes.
    lines=[]
    for (a,b),v in pairs(base).items():
        aa=[a]+([a+'.orn'] if variable and base.G[a]['dots'] else [])
        bb=[b]+([b+'.orn'] if variable and base.G[b]['dots'] else [])
        for x in aa:
            for y in bb: lines.append(f'pos {x} {y} {v*base.SCALE};')
    return '\nfeature kern {\n'+'\n'.join(lines)+'\n} kern;\n'
