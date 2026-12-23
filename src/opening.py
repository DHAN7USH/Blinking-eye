"""The two-line title and the ink coordinates used by the eye assembly."""
from functools import lru_cache
import math

import cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .petals import fade

MESSAGE = 'Of all the things I could code,\nI chose her eyes.'
DISSOLVE = 4.


def layout(width,height):
    size = max(1,round(min(width/27,height/9)))
    for row,line in enumerate(MESSAGE.splitlines()):
        start = .08 if not row else 2.34
        center = height/2+(row-.5)*size*1.6
        for i,ch in enumerate(line):
            if ch!=' ':
                x = width/2+(i-(len(line)-1)/2)*size*.65
                yield ch,x,center,size,start+i*(.061 if not row else .058)


@lru_cache(maxsize=4)
def letter_masks(size):
    font = ImageFont.truetype("C:Windows/Fonts/consolab.ttf",size*4)
    tile = 4*math.ceil(2*size/4)
    glyphs = {}
    for ch in set(MESSAGE)-set(' \n'):
        image = Image.new('L',(4*tile,4*tile))
        ImageDraw.Draw(image).text((2*tile,2*tile+.34*size*4),ch,255,font,anchor='ms')
        mask = np.array(image.resize((tile,tile),Image.Resampling.LANCZOS))
        halo = cv2.GaussianBlur(mask,(0,0),max(.8,size*.095))
        ink = cv2.addWeighted(mask,.93,halo,.28,0)
        glyphs[ch] = cairo.ImageSurface.create_for_data(ink,cairo.FORMAT_A8,tile,tile)
    return glyphs


def reveal(ctx,seconds,width,height):
    if seconds<=0 or seconds>=DISSOLVE+.51:
        return
    ctx.save()
    for ch,x,y,size,start in layout(width,height):
        if seconds<start:
            break
        amount = fade((seconds-start)/.19)
        dissolve = fade((seconds-DISSOLVE-.055*start)/.38)
        glyph = letter_masks(size)[ch]
        r = glyph.get_width()/2
        ctx.set_source_rgba(1,1,1,amount*(1-dissolve))
        ctx.mask_surface(glyph,x-r,y+size*.14*(1-amount)-r)
    ctx.restore()


@lru_cache(maxsize=3)
def title_origins(aspect):
    # Sample the same glyph masks as the displayed words. The positions are
    # normalized in artwork space, so window resizing does not restart the flow.
    w,h = 1600,round(1600/aspect)
    surface = cairo.ImageSurface(cairo.FORMAT_A8,w,h)
    reveal(cairo.Context(surface),3.75,w,h)
    ink = np.frombuffer(surface.get_data(),np.uint8).reshape(h,w)
    y,x = np.nonzero(ink>95)
    rng = np.random.default_rng(729)
    ids = rng.choice(len(y),min(len(y),1460),replace=False)
    return np.column_stack(((x[ids]+.5)/w,(y[ids]+.5)/h)).astype('f')
