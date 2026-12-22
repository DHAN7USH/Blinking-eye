"""Seeded cherry petals. Positions use the same elapsed animation seconds as the eyes."""
from functools import lru_cache
import math
import random

import cv2
import numpy as np

PERIOD = 15.
TILE = 128
PALETTE = ('FFB7C5','FFC0CB','F8C8DC','E89CB5','FFE4EC')


def fade(t):
    t = min(1.,max(0.,t))
    return t*t*(3-2*t)


def entrance(t, lead):
    return fade((t-lead+1.15)/1.6) if lead else 1.


@lru_cache(maxsize=24)
def texture(index):
    """Premultiplied BGRA. A curved stem, two unequal lobes and a shallow apical notch."""
    variant = index%6
    size = TILE*3
    skew = (-.10,.08,-.18,.12,-.05,.04)[variant]
    width = (.95,.86,.74,1.,.8,.91)[variant]
    # Four connected cubic segments, from the base around the split lip.
    knots = np.array([[.02,.96],[-.17,.72],[-.76,.20],[-.65,-.45],
                      [-.58,-.91],[-.26,-1.12],[-.035,-.71],
                      [.10,-1.09],[.56,-.98],[.63,-.49],
                      [.74,.14],[.25,.76],[.02,.96]])
    t = np.linspace(0,1,100)[:,None]
    weights = np.hstack(((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3))
    shape = np.vstack([weights@knots[i:i+4] for i in range(0,12,3)])
    x,y = shape.T
    x[:] = x*width+skew*(1-y*y)
    shape[:,1] += .11*x+.06*np.sin(4*x+variant)
    mask = np.zeros((size,size),'uint8')
    cv2.fillPoly(mask,[np.rint((.5+.355*shape)*size).astype('i')],255,lineType=cv2.LINE_AA)
    y,x = (np.mgrid[:size,:size].astype('f')/size-.5)/.355
    u = (x-skew*(1-y*y))/width
    v = np.clip((1-y)*.53,0,1)
    pink = [np.array(list(bytes.fromhex(c))[::-1],dtype='f') for c in PALETTE]
    root, body, lip = pink[3], pink[(0,1,2,0,2,1)[variant]], pink[4]
    # Cool translucent edges, a darker folded side and fine radiating veins.
    tint = np.clip(.10+v+.16*np.sin(5*u+variant)-.11*u,0,1)[...,None]
    color = root+(body-root)*tint
    rim = np.maximum(0,(v-.50)*1.22)+.24*np.exp(-((u+.29-.13*y)/.16)**2)
    color += (lip-color)*np.minimum(1,rim[...,None])
    veins = np.cos(24*np.arctan2(u,.19+v)+.55*np.sin(4*y))
    fold = np.exp(-((u-.07*np.sin(3*y+variant))/.075)**2)
    color *= (1-.055*fold-.04*(1-v)*veins**6)[...,None]
    alpha = mask.astype('f')/255
    rgba = np.dstack([color*alpha[...,None],mask])
    rgba = cv2.resize(rgba,(TILE,TILE),interpolation=cv2.INTER_AREA)
    if index>=6:
        # Defocus premultiplied color and coverage together to avoid black fringes.
        sigma = 5.4 if index>=12 else 2.1
        rgba = cv2.GaussianBlur(rgba,(0,0),sigma)
    return np.clip(np.rint(rgba),0,255).astype('uint8')


@lru_cache(maxsize=1)
def sheet():
    atlas = np.vstack([texture(i) for i in range(18)])
    # PNG and Canvas use straight alpha.
    rgb = atlas[:,:,:3].astype('f')*255/np.maximum(1,atlas[:,:,3:4])
    atlas[:,:,:3] = np.clip(np.rint(rgb),0,255)
    return cv2.imencode('.png',atlas)[1].tobytes()


class Petals:
    def __init__(self, cfg):
        self.cfg = cfg
        self.count = int(cfg['count'])
        if not 0<=self.count<=100:
            raise ValueError('Petal count must be between 0 and 100')
        r = random.Random(30451)
        self.seeds = []
        for i in range(self.count):
            z = (-1 if i%4==1 else 1 if i%7==0 else 0)
            phase = (i+.18+r.random()*.64)/self.count
            lane = (.19+i*.618034+r.uniform(-.065,.065))%1
            self.seeds.append((z,phase,lane,r.random()*math.tau,r.random()*math.tau,
                               r.uniform(.82,1.14),r.randrange(6)))
        self.seeds.sort()

    def motion(self,t,period=PERIOD):
        """Evaluate a full flight analytically, independent of dropped frames or seeks."""
        cfg = self.cfg
        wind = cfg['windSpeed']*cfg['windDirection']
        depth = cfg['depth']
        for layer,phase,lane,a,b,scale,index in self.seeds:
            z = layer*depth
            age = (phase+t/period)%1
            angle = age*math.tau
            # Positive vertical velocity with slow changes in terminal speed.
            y = age+.016*math.sin(angle*2+a)+.009*math.sin(angle*3+b)
            drift = .22*(age-.5)+.031*math.sin(angle*2+a)+.014*math.sin(angle*3+b)
            x = .042+.916*lane + (1+.25*z)*wind*drift + .018*math.sin(angle*3+a)
            # Round the turn at the frame edge instead of clipping a drifting petal.
            if x<.045:
                x=.015+.03*math.exp((x-.045)/.03)
            if x>.955:
                x=.985-.03*math.exp((.955-x)/.03)
            opacity = fade(age/.075)*fade((1-age)/.075)
            opacity *= fade(min(x,1-x)/.048)*fade(min(y,1-y)/.056)
            turn = a + angle*(1 if math.sin(b)>0 else -1) + .53*math.sin(3*angle+b)
            tilt = .36+1.06*math.sin(2*angle+b)+.14*math.sin(5*angle+a)
            face = math.sqrt(.09+.91*math.cos(tilt)**2)
            shear = .26*math.sin(tilt)*math.cos(angle+a)
            side = .071*scale*cfg['size']*1.58**z
            alpha = (.94 if layer==0 else .68 if layer<0 else .64)
            alpha *= opacity*(.82+.18*face)*cfg['brightness']
            if layer<0:
                index += 6
            if layer>0 and cfg['foregroundBlur']:
                index += 12
            yield layer,index,x,y,side,turn,face,shear,min(1,alpha)

    def visible(self,t,w,h,lead=0,zoom=1,period=PERIOD,aspect=16/9):
        gain = entrance(t,lead)
        if not gain:
            return
        fit = min(w,h*aspect)*zoom
        for layer,index,x,y,side,turn,face,shear,alpha in self.motion(t,period):
            x,y = x*w,y*h
            # Protect both eye openings and their lash margins in artwork coordinates.
            u,v = (x-w/2)/fit+.5,(y-h/2)/(fit/aspect)+.5
            d = math.hypot(min(abs(u-.179),abs(u-.79))/.164,(v-.657)/.142)
            # A large defocused petal can extend across the iris even when
            # its center is clear of the eyelid. Include the projected radius.
            gap = math.hypot(min(abs(u-.179),abs(u-.79)),(v-.657)/aspect)
            margin = .064+.52*side*min(w,h)/fit
            alpha *= gain*fade((d-1.05)/.46)*fade((gap-margin)/.037)
            if alpha>.001:
                yield layer,index,x,y,side*min(w,h),turn,face,shear,alpha

    def tracks(self):
        # Browser samples the same flight every 1/30 second and interpolates at display rate.
        return np.array([list(self.motion(i/30)) for i in range(int(PERIOD*30))],dtype='<f4')


@lru_cache(maxsize=72)
def mip(index, size):
    return cv2.resize(texture(index),(size,size),interpolation=cv2.INTER_AREA)


def composite(gray, height, sprites, fade_out=1.):
    """Pad the portrait, then touch just the sprite footprints. Return BGR for FFmpeg."""
    active,w = gray.shape
    top = (height-active)//2
    out = np.zeros((height,w,3),'uint8')
    cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR,dst=out[top:top+active])
    for layer,index,x,y,side,turn,face,shear,alpha in sprites:
        if side<=0:
            continue
        size = min(TILE, max(16, 2**math.ceil(math.log2(side))))
        patch = mip(index,size)
        r = math.ceil(.77*side)
        x0,x1 = max(0,int(x)-r),min(w,int(x)+r+1)
        y0,y1 = max(0,int(y)-r),min(height,int(y)+r+1)
        if x1<=x0 or y1<=y0:
            continue
        c,s = math.cos(turn)*side/size,math.sin(turn)*side/size
        transform = np.array([[c*face,c*shear-s,x-x0-.5],
                              [s*face,s*shear+c,y-y0-.5]],'f')
        transform[:,2] -= transform[:,:2].sum(1)*((size-1)*.5)
        tile = cv2.warpAffine(patch,transform,(x1-x0,y1-y0)).astype('f')
        roi = out[y0:y1,x0:x1]
        if layer<0:
            # White glyphs occlude the distant layer, as in the Cairo mask.
            light = roi+tile[:,:,:3]*(alpha*fade_out)*(1-roi/255.)
        else:
            light = roi*(1-tile[:,:,3:]*(alpha/255))+tile[:,:,:3]*(alpha*fade_out)
        roi[:] = np.rint(light).clip(0,255).astype('uint8')
    return out


@lru_cache(maxsize=1)
def gif_palette():
    # Retain a long grayscale ramp plus two pink ramps for the translucent petals.
    ramp = np.linspace(0,255,160)
    gray = np.repeat(ramp[:,None],3,axis=1)
    shades = np.linspace(0,255,48)[:,None]
    bgr = np.vstack((gray,shades*[.76,.68,1.],shades*[.88,.82,1.]))
    return np.column_stack((bgr,np.full(256,255))).round().astype('uint8').tobytes()


def gif_frame(bgr):
    _,green,red = cv2.split(bgr)
    delta = cv2.subtract(red,green)
    indices = cv2.convertScaleAbs(green,alpha=159/255)
    colored = delta>2
    tone = red[colored].astype('f')
    indices[colored] = 160+np.rint(tone*(47/255))+48*(delta[colored]<.245*tone)
    return indices.tobytes()+gif_palette()
