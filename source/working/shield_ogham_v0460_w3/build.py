#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
import json,re,math,hashlib,sys
import terminals as term
import separators as sep
import spacing
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont,TTCollection,newTable
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from shapely.geometry import LineString,Point,box,Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parent
DATA=json.loads((ROOT/'alphabet.json').read_text()); G=DATA['glyphs']; SCALE=12; ADV=1680
FAMILY='Modern Compact Shield Ogham'; PS='ModernCompactShieldOgham'; VERSION='0.460'
NUM=r'[-+]?(?:\d*\.\d+|\d+)'; OUT=ROOT/'dist'
ANGULAR_KEYS={'H','D','T','C','Q','M','G','NG','Z','R','A','O','U','E','I'}
LETTER_TOP=85
TERMINAL_FEATHER_TOP=25
TERMINAL_FEATHER_BOTTOM=-25
def points(path):
    a=list(map(float,re.findall(NUM,path))); return [(a[i],-a[i+1]) for i in range(0,len(a),2)]
def notdef_geometry(w):
    # Hollow rectangle: 1680 advance, sidebearings 120, extent -300..996 font units, stroke about 65 (Regular) to 79 (Bold).
    t=w*1.55
    return box(10,-25,130,83).difference(box(10+t,-25+t,130-t,83-t))
def shape(key,w,decor):
    if key=='.notdef': return notdef_geometry(w)
    if key in term.NAMES:
        paths,(a,b)=term.paths(key)
        parts=[box(a,-w/2,b,w/2)]
        for p in paths:
            g=LineString(p).buffer(w/2,quad_segs=8,cap_style=2,join_style=1)
            if key.startswith(('feather','double')):
                g=g.intersection(box(-1e6,TERMINAL_FEATHER_BOTTOM,1e6,TERMINAL_FEATHER_TOP))
            parts.append(g)
        return unary_union(parts)
    width=35 if key in ('space',*sep.NAMES) else 140
    line=box(-5,-w/2,width+5,w/2)
    if key=='space': return line
    if key in sep.NAMES: return unary_union([line]+[Polygon(p) for p in sep.contours(key,w)])
    if key not in G: return None
    parts=[line]
    for p in G[key]['strokes']:
        g=LineString([(x+70,y) for x,y in points(p)]).buffer(w/2,quad_segs=8,cap_style=2,join_style=1)
        if key in ANGULAR_KEYS:
            g=g.intersection(box(-1e6,-1e6,1e6,LETTER_TOP))
        parts.append(g)
    if decor:
        parts += [Point(x+70,-y).buffer(7,quad_segs=16) for x,y in G[key]['dots']]
    return unary_union(parts)
def outline(geom):
    pen=TTGlyphPen(None)
    if geom is not None:
        for poly in ([geom] if geom.geom_type=='Polygon' else geom.geoms):
            p=orient(poly,sign=-1)
            for ring in [p.exterior,*p.interiors]:
                pts=[(round(x*SCALE),round(y*SCALE)) for x,y in list(ring.coords)[:-1]]
                pts=[v for i,v in enumerate(pts) if i==0 or v!=pts[i-1]]
                if len(set(pts))<3: continue
                pen.moveTo(pts[0]); [pen.lineTo(v) for v in pts[1:]]; pen.closePath()
    return pen.glyph()

def finish_tables(font):
    # Metadata finishing shared by static and variable builds (plan A1-A3).
    from fontTools.ttLib.tables import ttProgram
    font['name'].names=[n for n in font['name'].names if n.platformID!=1]   # A1: no Mac records
    os2=font['OS/2']; os2.version=4; os2.fsSelection|=1<<7; os2.usWinDescent=327   # A2
    prep=newTable('prep'); prep.program=ttProgram.Program(); prep.program.fromBytecode(bytes.fromhex('B801FF85B0048D')); font['prep']=prep   # A3
    gasp=newTable('gasp'); gasp.version=1; gasp.gaspRange={0xFFFF:0x000F}; font['gasp']=gasp
    font['maxp'].maxStackElements=max(font['maxp'].maxStackElements,2)
def build(bold,decor):
    w=4.25 if bold else 3.5; style='Bold' if bold else 'Regular'; suffix=('Ornamented' if decor else '')+style
    fam=FAMILY+(' Orn' if decor else ''); full=FAMILY+' '+('Ornamented ' if decor else '')+style
    order=['.notdef','space']+list(G)+term.NAMES+sep.NAMES; glyphs={}; metrics={}
    for k in order:
        geo=shape(k,w,decor); glyphs[k]=outline(geo); adv=420 if k in ('space',*sep.NAMES) else 840 if k in term.NAMES else ADV
        metrics[k]=(adv, glyphs[k].xMin if hasattr(glyphs[k],'xMin') else (round(geo.bounds[0]*SCALE) if geo is not None else 0))
    cmap={32:'space',0x1680:'space',0xa0:'space'}
    for i,k in enumerate(G):
        cmap[0x1681+i]=k
        if len(k)==1: cmap[ord(k)]=k; cmap[ord(k.lower())]=k
    cmap.update(term.CMAP)
    cmap.update(sep.CMAP)
    cmap.update({ord('V'):'F',ord('v'):'F'})
    fb=FontBuilder(2048,isTTF=True); fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(metrics); fb.setupHorizontalHeader(ascent=1200,descent=-200)
    fb.setupNameTable({'copyright':'Copyright 2026 Theron Conrey, with Reserved Font Name "Modern Compact Shield Ogham".','familyName':fam,'styleName':style,'uniqueFontIdentifier':f'{VERSION};FMBL;{PS}-{suffix}','fullName':full,'psName':PS+'-'+suffix,'version':'Version '+VERSION,'manufacturer':'Fimbul Foundry','vendorURL':'https://fimbulfoundry.com','designer':'Theron Conrey','designerURL':'https://conrey.org','description':'Contemporary geometric interpretation of Ogam Airenach; Book of Ballymote, folio 170r. Development specimen.','licenseDescription':'SIL Open Font License 1.1','licenseInfoURL':'https://openfontlicense.org/','sampleText':'THERON MAQI THERON AVI THERON','typographicFamily':FAMILY,'typographicSubfamily':('Ornamented ' if decor else '')+style},mac=False)
    fb.setupOS2(version=4,achVendID='FMBL',sTypoAscender=1200,sTypoDescender=-200,sTypoLineGap=0,usWinAscent=1200,usWinDescent=327,usWeightClass=700 if bold else 400,fsType=0,fsSelection=(32 if bold else 64)|128,sCapHeight=1020)
    fb.setupPost(); fb.setupMaxp(); fb.font['head'].macStyle=1 if bold else 0; fb.font['head'].fontRevision=float(VERSION)
    addOpenTypeFeaturesFromString(fb.font,'languagesystem DFLT dflt; languagesystem latn dflt; languagesystem ogam dflt;\nfeature dlig { sub N G by NG; } dlig;\n'+term.FEATURES+spacing.features(sys.modules[__name__]))
    meta=newTable('meta'); raw=(ROOT/'alphabet.json').read_bytes(); meta.data={'GEOM':raw,'HASH':hashlib.sha256(raw).hexdigest().encode(),'dlng':'Ogam','slng':'Ogam, Latn'}; fb.font['meta']=meta
    finish_tables(fb.font)
    file=OUT/(PS+'-'+suffix+'.ttf'); fb.save(file); return file

def audit():
    findings=[]
    for k,g in G.items():
        lines=[LineString(points(p)) for p in g['strokes']]; ds=[Point(x,-y) for x,y in g['dots']]
        assert len(lines)+len(ds)==5
        for i,d in enumerate(ds):
            gap=min([d.distance(l)-7-4.25/2 for l in lines]+[d.y-7-4.25/2]+[d.distance(q)-14 for j,q in enumerate(ds) if i!=j])
            if gap<3.5: findings.append(f'{k} dot {i+1}: {gap:.2f} units')
    return findings
if __name__=='__main__':
    OUT.mkdir(exist_ok=True); files=[build(b,d) for d in (False,True) for b in (False,True)]
    c=TTCollection(); c.fonts=[TTFont(p) for p in files]; c.save(OUT/(PS+'.ttc'))
    for p in files:
        f=TTFont(p); assert f.getBestCmap()[0x1681]=='B'; assert f['hmtx']['space'][0]==420; assert f['hmtx']['T'][0]==ADV; assert f['name'].getDebugName(11)=='https://fimbulfoundry.com'; f.close()
    issues=audit(); report='Static compilation and basic mapping/metric checks passed.\nDot clearances below 3.5 units at Bold (negative = overlap):\n'+'\n'.join(issues)+'\n'
    (OUT/'validation.txt').write_text(report); print(report)
