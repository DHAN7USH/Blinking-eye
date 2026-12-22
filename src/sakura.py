"""Video-only sakura shading and flight. All times are presentation seconds."""
from functools import lru_cache
import math

import cv2
import numpy as np

from .petals import Petals, TILE, PERIOD, fade, texture


@lru_cache(maxsize=18)
def curved_texture(index):
    # Bend the existing six notched petals along the fold, preserving premultiplied alpha.
    original = texture(index%6)
    y,x = np.mgrid[:TILE,:TILE].astype('f')
    u,v = (x-TILE/2)/TILE,(y-TILE/2)/TILE
    bend = (.12+.035*(index%3))*(-1 if index%2 else 1)
    sx = x+TILE*bend*(.21-3.6*v*v)
    sy = y+TILE*(.42*u*u+.045*u)
    petal = cv2.remap(original,sx,sy,cv2.INTER_LINEAR).astype('f')
    rim = cv2.distanceTransform((petal[:,:,3]>16).astype('uint8'),cv2.DIST_L2,3)
    opacity = .52+.48*np.minimum(1,rim/9)
    petal *= opacity[:,:,None]
    # A pale crest and a shaded curl on opposite sides of the midrib.
    fold = (sx-TILE/2)/TILE-.038*np.sin(7*v)
    crest = np.exp(-((fold-.093)/.081)**2)
    shade = np.exp(-((fold+.062)/.055)**2)
    ink = petal[:,:,:3]
    ink += (petal[:,:,3:]-ink)*(.42*crest[:,:,None])
    ink *= (1-.17*shade[:,:,None])
    sigma = .64 if index<6 else 1.9 if index<12 else 5.1
    return cv2.GaussianBlur(petal,(0,0),sigma).round().clip(0,255).astype('uint8')


class Sakura(Petals):
    def motion(self,t,period=PERIOD):
        cfg = self.cfg
        wind = cfg['windSpeed']*cfg['windDirection']
        # Different fall rates keep the three planes from repeating in lockstep.
        for layer,phase,lane,a,b,scale,index in self.seeds:
            z = layer*cfg['depth']
            age = (phase+t*(.91+.10*math.cos(a)+.15*z)/period)%1
            phi = math.tau*age
            gust = .028*math.sin(.53*t+lane*2)+.012*math.sin(.91*t+lane*3)
            flutter = 2*phi+b+.26*math.sin(3*phi+a)
            slip = math.sin(flutter)
            y = age+.014*math.sin(2*phi+a)+.006*math.cos(3*phi+b)
            drift = .215*(age-.5)+gust+.018*math.sin(2*phi+a)
            x = .044+.912*lane+wind*(1+.24*z)*drift+.018*slip
            # The petal rolls, then briefly shows its edge as the slip reverses.
            turn = a+phi*math.copysign(1,math.cos(b))+.43*slip+.21*math.sin(3*phi+a)
            tilt = 1.31*math.sin(flutter+.8)+.27*math.cos(4*phi+b)
            face = math.hypot(.23,.973*math.cos(tilt))
            shear = .29*math.sin(tilt)*math.cos(phi+a)
            side = .068*scale*cfg['size']*1.55**z
            # Keep a little of the folded surface visible even when edge-on.
            alpha = (.95 if layer==0 else .62 if layer<0 else .59)
            alpha *= (.76+.24*face)*cfg['brightness']
            alpha *= fade(min(age,1-age)/.08)*fade(min(x,1-x,y,1-y)/.061)
            if layer<0:
                index += 6
            elif layer>0 and cfg['foregroundBlur']:
                index += 12
            yield layer,index,x,y,side,turn,face,shear,min(1,alpha)
