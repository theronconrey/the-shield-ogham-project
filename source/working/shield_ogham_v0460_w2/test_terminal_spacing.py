# SPDX-License-Identifier: GPL-3.0-or-later
from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
from shapely.geometry import box
from shapely.affinity import translate
import numpy as np
import build as b, spacing, terminals as t
p=spacing.terminal_pairs(b); chars={k:chr(0x1681+i) for i,k in enumerate(b.G)}; chars.update({v:chr(k) for k,v in t.CMAP.items() if k<128})
shapes={k:b.shape(k,4.25,True).intersection(box(-100,3,250,200)) for k in chars}
allpairs=[(term,k) if term.endswith('.open') else (k,term) for term in t.NAMES for k in b.G]
minclear=1e6
for a,c in allpairs:
 adv=70 if a in t.NAMES else 140
 before=shapes[a].distance(translate(shapes[c],xoff=adv)); after=shapes[a].distance(translate(shapes[c],xoff=adv+p.get((a,c),0)))
 assert after>=min(27.75,before)-1e-7
 minclear=min(minclear,after)
count=0
for path in sorted(b.OUT.glob('*.ttf')):
 f=TTFont(path,checkChecksums=2); f.ensureDecompiled(); variants=[(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)] if 'fvar' in f else [None]
 for v in variants:
  ft=ImageFont.truetype(str(path),160,layout_engine=ImageFont.Layout.RAQM)
  if v: ft.set_variation_by_axes(list(v))
  for a,c in allpairs:
   text=chars[a]+chars[c]; delta=ft.getlength(text)-ft.getlength(text,features=['-kern']); expect=p.get((a,c),0)*12*160/2048
   assert abs(delta-expect)<.04,(path.name,v,a,c,delta,expect)
   im=Image.new('L',(400,250)); ImageDraw.Draw(im).text((20,20),text,font=ft,fill=255)
   arr=np.asarray(im); # terminal outer edges can have empty stemline; sample only connecting interval
   join=20+ft.getlength(chars[a])+delta
   start=int(join)-4; end=int(join)+5
   crop=arr[:,start:end]; row=crop[crop.sum(axis=1).argmax()]; assert row.min()>0,(path.name,v,a,c)
   count+=1
  for tag,pair in [('ss01','< >'),('ss02','( )'),('ss03','{ }'),('ss04','` |'),('ss05','[ ]')]:
   op,cl=pair.split(); src='[N]' if tag=='ss01' else '\u169b\u1685\u169c'
   assert bytes(ft.getmask(src,features=[tag]))==bytes(ft.getmask(op+('N' if tag=='ss01' else '\u1685')+cl)),(path.name,v,tag,ft.getlength(src,features=[tag]),ft.getlength(op+('N' if tag=='ss01' else '\u1685')+cl))
print(f'PASS: {count} terminal pair shaping/continuity tests; {len(p)} of {len(allpairs)} pairs adjusted; minimum clearance {minclear:.2f} units. All five stylistic aliases checked.')
# Compare actual fonts, no change to approved geometry.
old=b.ROOT.parent/'shield_ogham_v0450'/'dist'
if not (old/(b.PS+'-VF.ttf')).exists():
 print('Previous build unavailable; comparison proof skipped.')
 raise SystemExit(0)
phrase='THERON MAQI THERON AVI THERON'; size=180
label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',24)
fonts=[ImageFont.truetype(str(x/(b.PS+'-VF.ttf')),size,layout_engine=ImageFont.Layout.RAQM) for x in [old,b.OUT]]
for ft in fonts: ft.set_variation_by_axes([700,1])
W=int(fonts[0].getlength('['+phrase+']'))+80
im=Image.new('RGB',(W,5*250+35),'white'); d=ImageDraw.Draw(im)
for j,(style,pair) in enumerate(zip(t.STYLES,t.KEYS)):
 op,cl=pair.split(); text=op+phrase+cl
 for i,ft in enumerate(fonts):
  y=15+j*250+i*120; d.text((20,y),f'{style.title()} — v0.{450+i*10:03d}',font=label,fill='black'); d.text((20,y+24),text,font=ft,fill='black')
im.save(b.OUT/'terminal-spacing-proof.png')
