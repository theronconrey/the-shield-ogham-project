#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from statistics import median
from fontTools.ttLib import TTFont
import build as b
sizes=(16,24,32,48,64,96,160)
phrase='N N N N N N N N'
rows=[]
for p in sorted(b.OUT.glob('*.ttf')):
    t=TTFont(p)
    for key in ['space',*b.G]:
        g=t['glyf'][key]; adv,lsb=t['hmtx'][key]
        assert g.xMin==-60 and g.xMax==adv+60 and lsb==-60, (p.name,key,g.xMin,g.xMax,adv,lsb)
    variants=[(400,0),(550,0),(700,0),(400,1),(550,1),(700,1)] if 'fvar' in t else [None]
    for v in variants:
        for sz in sizes:
            f=ImageFont.truetype(str(p),sz)
            if v: f.set_variation_by_axes(list(v))
            im=Image.new('L',(2000,250)); ImageDraw.Draw(im).text((10,10),phrase,font=f,fill=255)
            end=int(10+f.getlength(phrase))-1
            crop=im.crop((11,0,end,250)); w,h=crop.size; data=list(crop.getdata()); sums=[sum(data[r*w:(r+1)*w]) for r in range(h)]; r=max(range(h),key=lambda r:sums[r]); values=data[r*w:(r+1)*w]
            assert min(values)>0,(p.name,v,sz)
            rows.append(f'{p.stem}, {v}, {sz}px: min={min(values)}, median={median(values):g}, max={max(values)}')
report=f'PASS: {len(rows)} raster checks; no zero-coverage pixels on selected stemline row. All base letter and space outlines overlap adjacent advance boundaries by 60 font units on each side.\nSmall-size grayscale uniformity is not guaranteed.\n'+'\n'.join(rows)+'\n'
(b.OUT/'stemline-validation.txt').write_text(report); print(report.splitlines()[0])
