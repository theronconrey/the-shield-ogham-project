#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
import math, tempfile, hashlib
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont,newTable
from fontTools.ttLib.tables._g_l_y_f import flagOverlapSimple
from fontTools.ttLib.tables._f_v_a_r import Axis,NamedInstance
from fontTools.designspaceLib import DesignSpaceDocument,AxisDescriptor,SourceDescriptor
from fontTools.varLib import build as varbuild
from fontTools.varLib.featureVars import addFeatureVariations
from fontTools.otlLib.builder import buildStatTable
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from shapely.geometry import LineString, Point, Polygon
import build as base
import terminals as term
import separators as sep
import spacing
ROOT=base.ROOT; PS=base.PS; FAMILY=base.FAMILY; SCALE=base.SCALE; VERSION='0.460'
ANGULAR_KEYS=base.ANGULAR_KEYS
LETTER_TOP=base.LETTER_TOP
TERMINAL_FEATHER_TOP=base.TERMINAL_FEATHER_TOP
TERMINAL_FEATHER_BOTTOM=base.TERMINAL_FEATHER_BOTTOM

def ring(pen,pts):
    # Fixed point count at every weight, all contours clockwise.
    if sum(x*v-u*y for (x,y),(u,v) in zip(pts,pts[1:]+pts[:1]))>0: pts=pts[::-1]
    pts=[(round(x*SCALE),round(y*SCALE)) for x,y in pts]
    pen.moveTo(pts[0]); [pen.lineTo(p) for p in pts[1:]]; pen.closePath()

def stroke_polygon(pts,w):
    # Analytic parallel offsets, with round outer joins and mitered inner joins.
    r=w/2; sides=[]
    normals=[]
    for (x,y),(u,v) in zip(pts,pts[1:]):
        d=math.hypot(u-x,v-y); normals.append((-(v-y)/d,(u-x)/d))
    for side in (1,-1):
        q=[]
        for i,(x,y) in enumerate(pts):
            a=normals[max(0,i-1)]; b=normals[min(i,len(normals)-1)]
            if i==0 or i==len(pts)-1:
                n=b if i==0 else a; q.append((x+side*r*n[0],y+side*r*n[1])); continue
            cross=a[0]*b[1]-a[1]*b[0]; dot=a[0]*b[0]+a[1]*b[1]
            if cross*side<0 and len(pts)==3:
                start=math.atan2(side*a[1],side*a[0]); turn=math.atan2(cross,dot)
                for j in range(17):
                    t=start+turn*j/16; q.append((x+r*math.cos(t),y+r*math.sin(t)))
            else:
                q.append((x+side*r*(a[0]+b[0])/(1+dot),y+side*r*(a[1]+b[1])/(1+dot)))
        sides.append(q)
    return sides[0]+sides[1][::-1]



def clip_poly_y(poly, y_min=None, y_max=None):
    def clip_against(poly, inside, intersect):
        if not poly: return []
        out=[]
        prev=poly[-1]; prev_in=inside(prev)
        for cur in poly:
            cur_in=inside(cur)
            if cur_in:
                if not prev_in: out.append(intersect(prev, cur))
                out.append(cur)
            elif prev_in:
                out.append(intersect(prev, cur))
            prev,prev_in=cur,cur_in
        return out
    if y_max is not None:
        def inside(p): return p[1] <= y_max + 1e-9
        def intersect(a,b):
            (x1,y1),(x2,y2)=a,b
            if abs(y2-y1)<1e-9: return (x2,y_max)
            t=(y_max-y1)/(y2-y1)
            return (x1+t*(x2-x1), y_max)
        poly=clip_against(poly, inside, intersect)
    if y_min is not None:
        def inside(p): return p[1] >= y_min - 1e-9
        def intersect(a,b):
            (x1,y1),(x2,y2)=a,b
            if abs(y2-y1)<1e-9: return (x2,y_min)
            t=(y_min-y1)/(y2-y1)
            return (x1+t*(x2-x1), y_min)
        poly=clip_against(poly, inside, intersect)
    return poly

def notdef_glyph(w):
    # Same rectangle as build.notdef_geometry: outer clockwise, inner counter-clockwise, 8 points at every weight.
    pen=TTGlyphPen(None); k=w*1.55
    outer=[(10,-25),(10,83),(130,83),(130,-25)]
    inner=[(10+k,-25+k),(130-k,-25+k),(130-k,83-k),(10+k,83-k)]
    for pts in (outer,inner):
        pts=[(round(x*SCALE),round(y*SCALE)) for x,y in pts]
        pen.moveTo(pts[0]); [pen.lineTo(q) for q in pts[1:]]; pen.closePath()
    return pen.glyph()

def glyph(key,w):
    if key=='.notdef': return notdef_glyph(w)
    pen=TTGlyphPen(None); decor=key.endswith('.orn'); key=key.removesuffix('.orn')
    if key in term.NAMES:
        paths,(a,b)=term.paths(key)
        ring(pen,[(a,-w/2),(a,w/2),(b,w/2),(b,-w/2)])
        for p in paths:
            if p[0]==p[-1]:
                # Closed shapes: independent overlapping segment contours, fixed topology.
                for i in range(len(p)-1):
                    x,y=p[i]; u,v=p[i+1]; d=math.hypot(u-x,v-y); e=w/4
                    ring(pen,stroke_polygon([(x-e*(u-x)/d,y-e*(v-y)/d),(u+e*(u-x)/d,v+e*(v-y)/d)],w))
            else:
                poly=stroke_polygon(p,w)
                if key.startswith(('feather','double')):
                    poly=clip_poly_y(poly, y_min=TERMINAL_FEATHER_BOTTOM, y_max=TERMINAL_FEATHER_TOP)
                ring(pen,poly)
    if key in base.G or key in ('space',*sep.NAMES):
        width=35 if key in ('space',*sep.NAMES) else 140
        ring(pen,[(-5,-w/2),(-5,w/2),(width+5,w/2),(width+5,-w/2)])
    if key in sep.NAMES:
        for p in sep.contours(key,w): ring(pen,p)
    if key in base.G:
        for p in base.G[key]['strokes']:
            poly=stroke_polygon([(x+70,y) for x,y in base.points(p)],w)
            if key in ANGULAR_KEYS:
                poly=clip_poly_y(poly, y_max=LETTER_TOP)
            ring(pen,poly)
        if decor:
            for x,y in base.G[key]['dots']:
                ring(pen,[(70+x+7*math.cos(2*math.pi*j/64),-y+7*math.sin(2*math.pi*j/64)) for j in range(64)])
    g=pen.glyph()
    if g.numberOfContours>1: g.flags[0]|=flagOverlapSimple
    return g

def master(w,path):
    order=['.notdef','space']+list(base.G)+term.NAMES+sep.NAMES+[k+'.orn' for k in base.G if base.G[k]['dots']]
    glyphs={k:glyph(k,w) for k in order}; metrics={}
    for k,g in glyphs.items():
        if g.numberOfContours: g.recalcBounds(None)
        metrics[k]=(420 if k in ('space',*sep.NAMES) else 840 if k in term.NAMES else 1680,getattr(g,'xMin',0))
    cmap={32:'space',0x1680:'space',0xa0:'space'}
    for i,k in enumerate(base.G):
        cmap[0x1681+i]=k
        if len(k)==1: cmap[ord(k)]=k; cmap[ord(k.lower())]=k
    cmap.update(term.CMAP)
    cmap.update(sep.CMAP)
    cmap.update({ord('V'):'F',ord('v'):'F'})
    bold=w>4; style='Bold' if bold else 'Regular'
    fb=FontBuilder(2048,isTTF=True); fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(metrics); fb.setupHorizontalHeader(ascent=1200,descent=-200)
    fb.setupNameTable({'copyright':'Copyright 2026 Theron Conrey, with Reserved Font Name "Modern Compact Shield Ogham".','familyName':FAMILY,'styleName':style,'uniqueFontIdentifier':f'{VERSION};FMBL;{PS}-VF','fullName':FAMILY+' '+style,'psName':PS+'-'+style,'version':'Version '+VERSION,'manufacturer':'Fimbul Foundry','vendorURL':'https://fimbulfoundry.com','designer':'Theron Conrey','designerURL':'https://conrey.org','description':'Contemporary geometric interpretation of Ogam Airenach; Book of Ballymote, folio 170r. Development specimen.','licenseDescription':'SIL Open Font License 1.1','licenseInfoURL':'https://openfontlicense.org/','sampleText':'THERON MAQI THERON AVI THERON','typographicFamily':FAMILY,'typographicSubfamily':style},mac=False)
    fb.setupOS2(version=4,achVendID='FMBL',sTypoAscender=1200,sTypoDescender=-200,sTypoLineGap=0,usWinAscent=1200,usWinDescent=327,usWeightClass=700 if bold else 400,fsType=0,fsSelection=(32 if bold else 64)|128,sCapHeight=1020)
    fb.setupPost(); fb.setupMaxp(); fb.font['head'].macStyle=1 if bold else 0; fb.font['head'].fontRevision=float(VERSION)
    addOpenTypeFeaturesFromString(fb.font,'languagesystem DFLT dflt; languagesystem latn dflt; languagesystem ogam dflt;\nfeature dlig { sub N G by NG; sub N G.orn by NG.orn; } dlig;\n'+term.FEATURES+spacing.features(base,True))
    fb.save(path)

def compile_variable():
    base.OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ds=DesignSpaceDocument(); ax=AxisDescriptor(); ax.name='Weight'; ax.tag='wght'; ax.minimum=400; ax.default=400; ax.maximum=700; ds.addAxis(ax)
        for w,loc in [(3.5,400),(4.25,700)]:
            p=Path(tmp)/f'{loc}.ttf'; master(w,p)
            s=SourceDescriptor(); s.path=str(p); s.name=str(loc); s.location={'Weight':loc}; ds.addSource(s)
        font,_,_=varbuild(ds)
    names=font['name']; names.setName(PS,25,3,1,0x409)
    a=Axis(); a.axisTag='ORNM'; a.minValue=0; a.defaultValue=0; a.maxValue=1; a.flags=0; a.axisNameID=names.addName('Ornamentation'); font['fvar'].axes.append(a)
    font['fvar'].instances=[]
    for w,orn,label in [(400,0,'Regular'),(700,0,'Bold'),(400,1,'Ornamented Regular'),(700,1,'Ornamented Bold')]:
        ins=NamedInstance(); ins.subfamilyNameID=names.addName(label); ins.coordinates={'wght':w,'ORNM':orn}; ins.postscriptNameID=names.addName(PS+'-'+label.replace(' ','')); font['fvar'].instances.append(ins)
    addFeatureVariations(font,[([{'ORNM':(0.5,1.0)}],{k:k+'.orn' for k in base.G if base.G[k]['dots']})],featureTag='rvrn')
    buildStatTable(font,[dict(tag='wght',name='Weight',ordering=1,values=[dict(value=400,name='Regular',flags=2,linkedValue=700),dict(value=700,name='Bold')]),dict(tag='ORNM',name='Ornamentation',ordering=0,values=[dict(value=0,name='Plain',flags=2),dict(value=1,name='Ornamented')])])
    raw=(ROOT/'alphabet.json').read_bytes(); meta=newTable('meta'); meta.data={'GEOM':raw,'HASH':hashlib.sha256(raw).hexdigest().encode(),'dlng':'Ogam','slng':'Ogam, Latn'}; font['meta']=meta
    base.finish_tables(font)
    out=base.OUT/(PS+'-VF.ttf'); font.save(out); print('Built',out.name); return out
if __name__=='__main__': compile_variable()
