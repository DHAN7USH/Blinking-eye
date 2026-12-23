"""Area-filtered cells and a measured-ink, antialiased monospace atlas."""
import json
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .blink import ROOT, smooth

RAMP = " .,:;-~+irsxvXoa253hAHMGS#9B8&%@"
SETTINGS = json.loads((ROOT / 'config/settings.json').read_text())
cv2.setNumThreads(2)


class Grid:
    def __init__(self, columns):
        self.reference = None
        self.w = columns
        self.h = round(columns*9/16/1.75)
        y, x = np.mgrid[:self.h, :self.w].astype('f')
        x = (x+.5)/self.w
        y = (y+.5)/self.h
        # Lose the rectangular border in black but retain the brow ends.
        self.vignette = (smooth(x/.054)*smooth((1-x)/.054) *
                         smooth((y-.035)/.25)*smooth((1-y)/.18))
        self.noise = np.random.default_rng(15).uniform(-1, 1, x.shape).astype('f')

    def levels(self, gray):
        a = cv2.resize(gray, (self.w, self.h), interpolation=cv2.INTER_AREA).astype('f')
        # Grid instances start with the open frame. Hold local exposure steady
        # so the moving whites never cause brightness changes in the brow.
        if self.reference is None:
            self.reference = cv2.GaussianBlur(a, (0,0), self.w*.032, sigmaY=self.h*.055)
        wide = self.reference
        fine = cv2.GaussianBlur(a, (5,5), 1.15, sigmaY=.72)
        # Local adaptation plus small-scale edge contrast. Lift catchlights.
        b = (a-11)*1.065+.28*(a-wide)+.73*(a-fine)
        b = np.maximum(b, (a-3)*.94)
        # Keep isolated window reflections within very dark irises.
        b += np.maximum(0,a-wide-36)*.32
        return np.rint((b+self.noise*4)*self.vignette).clip(0,255).astype('uint8')


@lru_cache(maxsize=16)
def atlas(width=8, size=1., ramp=RAMP):
    height = round(width*1.75)
    # Build once at 4x resolution. Use a shared baseline, including punctuation.
    font = ImageFont.truetype("C:Windows/Fonts/consolab.ttf", round(width*6.5*size))
    masks = []
    for ch in ramp:
        im = Image.new("L", (width*4, height*4))
        ImageDraw.Draw(im).text((width*2, height*2), ch, 255, font, anchor='mm')
        masks.append(np.asarray(im.resize((width, height), Image.Resampling.LANCZOS)))
    masks = np.array(masks)
    ink = masks.mean(axis=(1,2))
    order = np.argsort(ink)
    # Ink coverage drives the ramp. Modulate intensity continuously between steps.
    target = (np.arange(256)/255)**1.22 * ink.max()
    pick = order[np.searchsorted(ink[order], np.minimum(ink.max(), target*1.12))]
    gain = target / np.maximum(.01, ink[pick])
    glyphs = np.rint(masks[pick]*gain[:,None,None]).clip(0,255).astype('uint8')
    return glyphs, np.array(list(ramp))[pick]


def adjust(levels, settings):
    v = levels.astype('f')
    # A power curve preserves pure black at every contrast setting.
    return np.rint(255*settings['brightness']*(v/255)**settings['contrast']).clip(0,255).astype('uint8')


def raster(levels, glyphs, alpha=None):
    h, w = levels.shape
    _, gh, gw = glyphs.shape
    blocks = glyphs[levels]
    if alpha is not None:
        blocks = np.clip(blocks*alpha[:,:,None,None], 0, 255).astype('uint8')
    return blocks.transpose(0,2,1,3).reshape(h*gh,w*gw)


def exposure(art, w, h, glow):
    art = cv2.resize(art, (w,h), interpolation=cv2.INTER_AREA if w<art.shape[1] else cv2.INTER_CUBIC)
    if glow:
        blur = cv2.GaussianBlur(art, (0,0), max(1,w/850))
        art = cv2.addWeighted(art, 1, blur, glow, 0)
    return art
