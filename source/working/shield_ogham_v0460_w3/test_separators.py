from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
from pathlib import Path
import numpy as np
import build as b, separators as s
count=0
for p in b.OUT.glob('*.ttf'):
 f=TTFont(p)
 assert all(f.getBestCmap()[k]==v for k,v in s.CMAP.items())
 assert all(f['hmtx'][k][0]==420 for k in s.NAMES)
 for axes in ([(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)] if 'fvar' in f else [None]):
  for size in (32,64,160):
   ft=ImageFont.truetype(str(p),size)
   if axes: ft.set_variation_by_axes(list(axes))
   for c in ':;xX':
    assert ft.getlength(c)==ft.getlength(' ')
    im=Image.new('L',(500,200)); ImageDraw.Draw(im).text((20,10),'N'+c+'N',font=ft,fill=255)
    a=np.asarray(im); crop=a[:,22:int(20+ft.getlength('N'+c+'N'))-2]; assert crop[crop.sum(axis=1).argmax()].min()>0
    count+=1
print(f'PASS: {count} separator render/advance/continuity checks; all mappings verified.')
ft=ImageFont.truetype(str(b.OUT/(b.PS+'-VF.ttf')),180)
label=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',23)
im=Image.new('RGB',(1200,420),'white'); d=ImageDraw.Draw(im)
for i,(w,o) in enumerate([(400,0),(700,1)]):
 ft.set_variation_by_axes([w,o]); y=i*205
 d.text((25,y+5), 'Regular' if i==0 else 'Bold Ornamented',font=label,fill='black')
 for j,c in enumerate(' :;x'):
  x=25+j*295; d.text((x,y+40),'N'+c+'N',font=ft,fill='black'); d.text((x+85,y+165),repr(c),font=label,fill='black')
im.save(b.OUT/'separator-proof.png')
