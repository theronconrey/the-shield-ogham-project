# SPDX-License-Identifier: GPL-3.0-or-later
import math
STYLES=('diamond','feather','circle','double','minimal')
KEYS=('[ ]','< >','( )','{ }','` |')
NAMES=[f'{s}.{end}' for s in STYLES for end in ('open','close')]
CMAP={ord(k):f'{s}.{end}' for s,pair in zip(STYLES,KEYS) for k,end in zip(pair.split(),('open','close'))}
CMAP.update({0x169b:'feather.open',0x169c:'feather.close'})
SS_NAMES={'ss01':('feather','diamond','Feather brackets instead of diamond brackets'),'ss02':('circle','feather','Circle brackets instead of feather brackets'),'ss03':('double','feather','Double-feather brackets instead of feather brackets'),'ss04':('minimal','feather','Minimal brackets instead of feather brackets'),'ss05':('diamond','feather','Diamond brackets instead of feather brackets')}
def _ss(tag):
    to,frm,desc=SS_NAMES[tag]
    return f'feature {tag} {{ featureNames {{ name "{desc}"; }}; sub {frm}.open by {to}.open; sub {frm}.close by {to}.close; }} {tag};'
# Feature order is kept from v0.460: ss02..ss05, then ss01 (restores feathers when using the keyboard diamond pair).
FEATURES='\n'.join(_ss(t) for t in ('ss02','ss03','ss04','ss05','ss01'))
def paths(key):
 s,end=key.split('.'); tip={'diamond':55,'feather':50,'circle':55,'double':55,'minimal':35}[s]
 if s=='diamond': p=[[(5,0),(30,25),(55,0),(30,-25),(5,0)]]
 elif s=='circle': p=[[(30+25*math.cos(2*math.pi*j/96),25*math.sin(2*math.pi*j/96)) for j in range(97)]]; p[0][-1]=p[0][0]
 elif s=='feather': p=[[(25,25),(50,0),(25,-25)]]
 elif s=='double': p=[[(30,25),(55,0),(30,-25)],[(14,25),(39,0),(14,-25)]]
 else: p=[[(35,25),(35,-25)]]
 if end=='close': p=[[(70-x,y) for x,y in q] for q in p]; bounds=(-5,70-tip)
 else: bounds=(tip,75)
 return p,bounds
