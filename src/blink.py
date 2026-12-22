"""Source-space calibration and inverse mapping. Coordinates are viewer left to right."""
import json
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PHOTO = ROOT / "assets" / "aritri-eyes.jpeg"
CUSTOM = ROOT / "config/custom.json"


def photograph():
    gray = cv2.imread(str(PHOTO), cv2.IMREAD_GRAYSCALE)
    if gray is None or gray.shape != (900, 1600):
        raise ValueError("Expected the original 1600 × 900 aritri-eyes.jpeg")
    return gray


def landmarks():
    return json.loads((CUSTOM if CUSTOM.exists() else ROOT / "config/landmarks.json").read_text())


def detect_irises(gray):
    circles = []
    for x in (300, 1255):
        patch = gray[470:690, x-135:x+135]
        found = cv2.HoughCircles(patch, cv2.HOUGH_GRADIENT, 1, 120,
                                 param1=60, param2=22, minRadius=85, maxRadius=105)
        if found is not None:
            cx, cy, r = found[0, 0]
            circles.append([float(cx+x-135), float(cy+470), float(r)])
    return circles


def smooth(v):
    t = np.clip(v, 0, 1)
    return t*t*(3-2*t)


def curves(points, x):
    """Cubic Hermite interpolation, with tangents from adjacent landmarks."""
    xs, *ys = np.asarray(points, dtype=np.float32).T
    if len(xs) != 13 or len(ys) != 4 or not np.all(np.diff(xs) > 0):
        raise ValueError("Invalid landmark columns")
    i = np.clip(np.searchsorted(xs, x)-1, 0, len(xs)-2)
    dx = xs[i+1]-xs[i]
    t = (x-xs[i])/dx
    for y in ys:
        m = np.gradient(y, xs)
        yield y[i]+smooth(t)*(y[i+1]-y[i])+dx*t*(1-t)*((1-t)*m[i]-t*m[i+1])


class Lid:
    def __init__(self, image, points):
        a, b = points[0][0], points[-1][0]+1
        self.region = np.s_[390:780, a:b]
        self.original = image[self.region]
        self.x, self.y = np.meshgrid(np.arange(a, b, dtype='f'), np.arange(390, 780, dtype='f'))
        self.upper, self.lower, self.fold, self.lash = curves(points, self.x[:1])
        self.gap = np.maximum(self.lower-self.upper, 0)
        self.shift = self.gap * 0.145
        self.soft = cv2.GaussianBlur(self.original, (0, 0), 9)
        # Use the clear central forehead for fine texture, avoiding hair at the temples.
        offset = 350 if a < 800 else 754
        sample = image[0:200, offset:offset+b-a].astype('f')
        self.grain = np.tile(sample-cv2.GaussianBlur(sample, (0, 0), 4), (2, 1))[:390]
        self.x -= a

    def render(self, amount):
        if amount <= 0:
            return self.original
        p = min(1, amount)
        down = (self.gap-self.shift)*p
        up = self.shift*p
        u, l = self.upper+down, self.lower-up
        # Keep the lash band moving with the lid. Unfold the skin between
        # that band and the crease. Never sample a compressed iris.
        travel = smooth(self.gap/95)*p
        width = self.lash*(1-.20*travel)
        distance = u-self.y
        skin = distance-width
        span = np.maximum(1, u-width-self.fold)
        src_upper = np.where(skin < 0, self.upper-distance*self.lash/width,
                             self.y-(down+self.lash-width)*np.maximum(0, 1-skin/span))
        # Reserve native texture for the first few pixels above the lash root.
        # Transfer most of the extension to the smoother center of the eyelid.
        fraction = np.clip(skin/span,0,1)
        reserve = np.minimum(12, .32*(self.upper-self.lash-self.fold))
        src_upper -= reserve * travel * (1-np.exp(-np.maximum(0,skin)/12)) * (1-fraction)
        src_lower = self.y+up*smooth((self.lower+58-self.y)/(58+up))

        def remap(data, coords):
            return cv2.remap(data, self.x, coords-390, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE).astype('f')

        top = remap(self.original, src_upper)
        # Soften stretched makeup and add a little shading along the lash root.
        interior = smooth((skin+2)/32)*smooth((self.y-self.fold)/28)*smooth(travel*1.8)
        top += interior*(.91*(remap(self.soft, src_upper)-top)-5+.88*self.grain)
        bottom = remap(self.original, src_lower+7*travel*smooth((self.lower+35-self.y)/38))
        bottom *= 1-.46*travel*smooth(1-(self.y-l)/24)
        feather = 4
        low = smooth((self.y-l)/feather+.5)
        # A small overlap at contact hides the last bright row of sclera.
        contact = smooth((p-.92)/.08)*smooth(self.gap/25)
        high = smooth((u+1.8*contact-self.y)/feather+.5)
        top *= 1-.68*contact*smooth((4-distance)/5)
        return np.rint((self.original*(1-low)+bottom*low)*(1-high)+top*high).clip(0,255).astype('uint8')


class Portrait:
    def __init__(self, points=None):
        self.gray = photograph()
        self.lids = [Lid(self.gray, pts) for pts in (points or landmarks())]

    def pose(self, left=0, right=None):
        out = self.gray.copy()
        for lid, p in zip(self.lids, [left, left if right is None else right]):
            out[lid.region] = lid.render(p)
        return out
