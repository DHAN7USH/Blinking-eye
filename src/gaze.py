"""Photo-space eye motion sampled into a sparse table shared by both live players."""
from functools import lru_cache

import cv2
import numpy as np

from .ascii_art import Grid
from .blink import Portrait, smooth

# Calibrated to the supplied photo (centres of the two limbal arcs).
IRISES = ((304.5, 555.5, 98), (1254.5, 563.5, 95))
STEP, NX, NY = 3, 21, 9


class Eye:
    def __init__(self, lid, iris):
        cx, cy, self.radius = iris
        x0, y0 = int(cx)-176, int(cy)-68
        self.region = np.s_[y0:y0+224, x0:x0+352]
        cols = slice(x0-lid.region[1].start, x0+352-lid.region[1].start)
        self.upper, self.lower = lid.upper[:,cols], lid.lower[:,cols]
        self.shift = lid.shift[:,cols]
        self.x, self.y = np.meshgrid(np.arange(x0,x0+352,dtype='f'),
                                     np.arange(y0,y0+224,dtype='f'))
        self.rx, self.ry = self.x-cx, self.y-cy
        self.dist = np.hypot(self.rx,self.ry)
        # Preserve the wet lower rim and the shadow at the lash roots.
        self.inside = smooth((self.y-self.upper-2)/11)*smooth((self.lower-self.y-9)/9)
        self.lashes = smooth((self.dist-self.radius)/10)*smooth((self.upper+34-self.y)/20)
        self.x0, self.y0 = x0, y0
        self.old = lid.original[y0-390:y0-390+224,cols].astype('f')
        clear = cv2.GaussianBlur(self.old,(0,0),5)
        below = cv2.remap(clear,self.x-x0,np.maximum(self.y,self.upper+32)-y0,cv2.INTER_LINEAR)
        self.source = self.old + self.lashes*np.maximum(0,below-self.old)
        self.transmission = np.minimum(1,(self.old+1)/(self.source+1))

    def aperture(self, p):
        # Same moving boundaries as Lid.render, including the contact at closure.
        upper = self.upper + (self.lower-self.upper-self.shift)*p
        lower = self.lower - self.shift*p
        return smooth((self.y-upper)/4+.5)*smooth((lower-self.y)/4+.5)

    def move(self, dx, dy):
        # One rigid inverse translation throughout the iris and its catchlights.
        # Continue it into adjacent whites, easing back to stationary tissue.
        dist = np.minimum(self.dist, np.hypot(self.rx-dx,self.ry-dy))
        weight = smooth((self.radius+53-dist)/48)
        sx, sy = self.x-dx*weight, self.y-dy*weight
        # Sample just inside the visible globe where the source is occluded.
        ix = np.rint(sx-self.x0).astype(np.int32)
        sy = np.clip(sy, np.minimum(self.y,self.upper[0,ix]+8),
                     np.maximum(self.y,self.lower[0,ix]-12))
        # Under the lashes continue the local sclera from just below them.
        # The original foreground lash shadows remain fixed at the destination.
        moved = cv2.remap(self.source, sx-self.x0, sy-self.y0, cv2.INTER_LINEAR)
        return np.rint(self.old+(moved-self.source)*self.inside*self.transmission).astype('uint8')


class Gaze:
    def __init__(self, cols):
        photo = Portrait()
        eyes = [Eye(lid,iris) for lid,iris in zip(photo.lids,IRISES)]
        grid = Grid(cols)
        original = grid.levels(photo.gray)
        moved = photo.gray.copy()
        mask = np.zeros_like(moved)
        aperture = []
        for p in range(49):
            for eye in eyes:
                mask[eye.region] = np.rint(eye.aperture(p/48)*255)
            aperture.append(cv2.resize(mask,(cols,grid.h),interpolation=cv2.INTER_AREA).ravel())
        aperture = np.asarray(aperture)
        self.index = np.flatnonzero(aperture[0]).astype('<u4')
        # A boundary cell may be only part white even with fully open lids.
        # Its photographed contribution is already weighted by that fraction.
        visibility = aperture[:,self.index].astype('f')
        self.visibility = np.rint(255*visibility/visibility[0]).astype('uint8')
        self.visibility[-1] = 0
        self.samples = np.empty((NY,NX,len(self.index)),'uint8')
        for j in range(NY):
            for i in range(NX):
                dx, dy = STEP*(i-NX//2), STEP*(j-NY//2)
                for eye in eyes:
                    moved[eye.region] = eye.move(dx,dy)
                levels = grid.levels(moved) if dx or dy else original
                self.samples[j,i] = levels.ravel()[self.index]
        self.origin = original.ravel()[self.index].astype('f')

    def pack(self):
        header = np.array([len(self.index), STEP, NX, NY],dtype='<u4')
        return b''.join(a.tobytes() for a in (header,self.index,self.visibility,self.samples))

    def apply(self, levels, amount, gaze):
        if gaze == (0,0) or amount >= 48:
            return levels
        x = min(NX-1,max(0,NX//2+gaze[0]/STEP))
        y = min(NY-1,max(0,NY//2+gaze[1]/STEP))
        i, j = min(int(x),NX-2), min(int(y),NY-2)
        u, v = x-i, y-j
        a,b = self.samples[j:j+2,i:i+2].astype('f')
        delta = (1-v)*((1-u)*a[0]+u*a[1])+v*((1-u)*b[0]+u*b[1])-self.origin
        if amount:
            k = int(amount)
            lo,hi = self.visibility[k:k+2].astype('f')
            delta *= (lo+(hi-lo)*(amount-k))/255
        out = levels.copy()
        out.ravel()[self.index] = np.rint(out.ravel()[self.index]+delta).clip(0,255)
        return out


@lru_cache(maxsize=3)
def gaze_table(cols):
    return Gaze(cols)
