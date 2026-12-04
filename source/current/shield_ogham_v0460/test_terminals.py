# SPDX-License-Identifier: GPL-3.0-or-later
from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
import build as b, terminals as t
import numpy as np
phrase='THERON MAQI THERON AVI THERON'
paths=sorted(b.OUT.glob('*.ttf')); total=0
for p in paths:
 f=TTFont(p); cmap=f.getBestCmap(); assert all(cmap[k]==v for k,v in t.CMAP.items()); assert all(f['hmtx'][k][0]==840 for k in t.NAMES)
 variants=[(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)] if 'fvar' in f else [None]
 for v in variants:
  for sz in (32,64,160):
   ft=ImageFont.truetype(str(p),sz,layout_engine=ImageFont.Layout.RAQM)
   if v: ft.set_variation_by_axes(list(v))
   for pair in t.KEYS:
    a,z=pair.split(); text=a+'N N'+z; im=Image.new('L',(1000,300)); ImageDraw.Draw(im).text((20,20),text,font=ft,fill=255)
    arr=np.asarray(im); start=int(20+ft.getlength(a))-2; end=int(20+ft.getlength(a+'N N'))+2
    crop=arr[:,start:end]; row=crop[crop.sum(axis=1).argmax()]; assert row.min()>0,(p.name,v,sz,pair,row.min()); total+=1
   # Check exact rendered aliases for default native marks and stylistic sets.
   assert bytes(ft.getmask('\u169b\u1685\u169c'))==bytes(ft.getmask('<\u1685>'))
   for tag,pair in [('ss01','< >'),('ss02','( )'),('ss03','{ }'),('ss04','` |'),('ss05','[ ]')]:
    a,z=pair.split(); src='[N]' if tag=='ss01' else '\u169b\u1685\u169c'
    assert bytes(ft.getmask(src,features=[tag]))==bytes(ft.getmask(a+('N' if tag=='ss01' else '\u1685')+z)),(p.name,v,sz,tag)
print(f'PASS: {total} terminal join raster checks, all mappings and advances, native aliases and five stylistic substitutions across all tested sizes and configurations.')
# Actual rendered specimen: all terminal pairs with the full phrase, Regular and Bold ornamented.
vf=b.OUT/(b.PS+'-VF.ttf'); sz=112; label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',25)
ft=ImageFont.truetype(str(vf),sz); W=int(ft.getlength('['+phrase+']'))+100; im=Image.new('RGB',(W,5*260+40),'white'); d=ImageDraw.Draw(im)
for j,(s,pair) in enumerate(zip(t.STYLES,t.KEYS)):
 a,z=pair.split(); y=20+j*260; d.text((25,y),f'{s.title()}  {a} {z}  — Regular / Bold Ornamented',font=label,fill='black')
 for i,v in enumerate([(400,0),(700,1)]):
  ft.set_variation_by_axes(list(v)); d.text((25,y+30+i*105),a+phrase+z,font=ft,fill='black')
im.save(b.OUT/'terminal-proof.png')
