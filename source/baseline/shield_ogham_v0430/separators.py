# SPDX-License-Identifier: GPL-3.0-or-later
import math
CMAP={ord(':'):'colon',ord(';'):'semicolon',ord('x'):'cross',ord('X'):'cross'}
NAMES=list(dict.fromkeys(CMAP.values()))
def contours(key,w):
    # All marks fit the 35-unit space cell; baseline stays independent.
    if key=='colon':
        return [[(17.5+7*math.cos(j*math.tau/64),y+7*math.sin(j*math.tau/64)) for j in range(64)] for y in (29.5,56)]
    result=[]
    for y in ((29.5,56) if key=='semicolon' else (42.5,)):
        h=w/math.sqrt(2)
        for s in (-1,1):
            result.append([(17.5-s*7-h,y-7),(17.5-s*7+h,y-7),(17.5+s*7+h,y+7),(17.5+s*7-h,y+7)])
    return result
