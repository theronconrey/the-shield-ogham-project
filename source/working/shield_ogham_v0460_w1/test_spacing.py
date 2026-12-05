# SPDX-License-Identifier: GPL-3.0-or-later
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from shapely.geometry import box
from shapely.affinity import translate
import build as b, spacing
import numpy as np
pairs=spacing.pairs(b); chars={k:chr(0x1681+i) for i,k in enumerate(b.G)}
shapes={k:b.shape(k,4.25,True).intersection(box(-100,3,250,200)) for k in b.G}
minimum=min(shapes[a].distance(translate(shapes[c],xoff=140+pairs.get((a,c),0))) for a in b.G for c in b.G)
assert minimum>=27
count=0
for p in sorted(b.OUT.glob('*.ttf')):
 t=TTFont(p); variants=[(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)] if 'fvar' in t else [None]
 for v in variants:
  ft=ImageFont.truetype(str(p),160,layout_engine=ImageFont.Layout.RAQM)
  if v: ft.set_variation_by_axes(list(v))
  for a in b.G:
   for c in b.G:
    text=chars[a]+chars[c]; delta=ft.getlength(text)-ft.getlength(text,features=['-kern']); expect=pairs.get((a,c),0)*12*160/2048
    assert abs(delta-expect)<.04,(p.name,v,a,c,delta,expect)
    im=Image.new('L',(400,250)); ImageDraw.Draw(im).text((20,20),text,font=ft,fill=255)
    crop=np.asarray(im)[:,21:int(20+ft.getlength(text))-1]; row=crop[crop.sum(axis=1).argmax()]; assert row.min()>0,(p.name,v,a,c)
    count+=1
print(f'PASS: {count} pair shaping and stemline checks; {len(pairs)} adjusted pairs, minimum measured Bold ornamented clearance above stemline {minimum:.2f} units.')
phrase='[THERON MAQI THERON AVI THERON]'; vf=b.OUT/(b.PS+'-VF.ttf'); ft=ImageFont.truetype(str(vf),128,layout_engine=ImageFont.Layout.RAQM); label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',26)
W=int(ft.getlength(phrase,features=['-kern']))+80; im=Image.new('RGB',(W,680),'white'); d=ImageDraw.Draw(im)
for j,(w,o) in enumerate([(400,0),(700,1)]):
 ft.set_variation_by_axes([w,o])
 for i,enabled in enumerate([False,True]):
  y=15+(j*2+i)*165; fs=[] if enabled else ['-kern']; length=ft.getlength(phrase,features=fs)
  d.text((20,y),f'{"Regular" if j==0 else "Bold Ornamented"} — {"optical spacing" if enabled else "fixed spacing"} — {length:.1f} px',font=label,fill='black'); d.text((20,y+34),phrase,font=ft,fill='black',features=fs)
im.save(b.OUT/'spacing-proof.png')
for word in phrase.strip('[]').split(): print(word,[(a+c,pairs.get(('F' if a=='V' else a,'F' if c=='V' else c),0)) for a,c in zip(word,word[1:])])
