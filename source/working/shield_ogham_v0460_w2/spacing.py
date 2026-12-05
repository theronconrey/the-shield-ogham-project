# SPDX-License-Identifier: GPL-3.0-or-later
from shapely.geometry import box
from shapely.affinity import translate
import json
from pathlib import Path

def pairs(base):
    from shapely.geometry import LineString
    from statistics import median
    from functools import lru_cache
    shapes={k:base.shape(k,4.25,True).intersection(box(-100,3,250,200)) for k in base.G}
    # Use the average of the plain and decorated median scanline gaps.
    # The largest weight defines the safety limit; no positive kerning.
    profiles={}
    for decorated in (False,True):
        for k in base.G:
            g=base.shape(k,4.25,decorated)
            rows=[]
            for y in range(5,85,2):
                v=g.intersection(LineString([(-100,y),(250,y)]))
                rows.append((v.bounds[0],v.bounds[2]) if not v.is_empty else None)
            profiles[decorated,k]=rows
    out={}
    for a,g in shapes.items():
        for b,h in shapes.items():
            med=[]
            for decorated in (False,True):
                gaps=[140+r[0]-l[1] for l,r in zip(profiles[decorated,a],profiles[decorated,b]) if l is not None and r is not None]
                med.append(median(gaps))
            optical=sum(med)/2
            n=min(16,max(0,round((optical-55)*.65)))
            while n and g.distance(translate(h,xoff=140-n))<27.75-1e-8: n-=1
            if n: out[a,b]=-n
    return out

def terminal_pairs(base):
    from shapely.geometry import LineString
    from statistics import median
    import terminals as term
    keys=list(base.G)+term.NAMES
    shapes={k:base.shape(k,4.25,True).intersection(box(-100,3,250,200)) for k in keys}
    profiles={}
    for decorated in (False,True):
        for k in keys:
            g=base.shape(k,4.25,decorated)
            rows=[]
            for y in range(5,25,2):
                v=g.intersection(LineString([(-100,y),(250,y)]))
                rows.append((v.bounds[0],v.bounds[2]) if not v.is_empty else None)
            profiles[decorated,k]=rows
    out={}
    for t in term.NAMES:
        for k in base.G:
            a,b=(t,k) if t.endswith('.open') else (k,t)
            advance=70 if a in term.NAMES else 140
            g,h=shapes[a],shapes[b]
            baseline=g.distance(translate(h,xoff=advance))
            floor=min(27.75,baseline)
            med=[]
            for decorated in (False,True):
                gaps=[advance+r[0]-l[1] for l,r in zip(profiles[decorated,a],profiles[decorated,b]) if l is not None and r is not None]
                if gaps: med.append(median(gaps))
            n=min(16,max(0,round((sum(med)/len(med)-40)*.65))) if med else 0
            while n and g.distance(translate(h,xoff=advance-n))<floor-1e-8: n-=1
            if n: out[a,b]=-n
    return out

def features(base, variable=False):
    # Explicit glyph pairs also cover ornamented alternates; no separator changes.
    lines=[]
    for (a,b),v in (pairs(base)|terminal_pairs(base)).items():
        aa=[a]+([a+'.orn'] if variable and a in base.G and base.G[a]['dots'] else [])
        bb=[b]+([b+'.orn'] if variable and b in base.G and base.G[b]['dots'] else [])
        for x in aa:
            for y in bb: lines.append(f'pos {x} {y} {v*base.SCALE};')
    return '\nfeature kern {\n'+'\n'.join(lines)+'\n} kern;\n'
