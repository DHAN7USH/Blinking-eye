"""Antique-gold corner sprays. All geometry is in local illustration units."""
from bisect import bisect_left
from functools import lru_cache
from math import cos, sin, pi, radians, tau

import cairo

from .petals import fade


def rgb(value):
    return tuple(c/255 for c in bytes.fromhex(value))


SHADOW, BRONZE, GOLD, SILK, LIGHT = map(rgb, ('80601C','B88630','D4AF37','F1D28B','FFE4A3'))


def gradient(x,y,u,v,*colors):
    g = cairo.LinearGradient(x,y,u,v)
    for i,color in enumerate(colors):
        g.add_color_stop_rgb(i/(len(colors)-1),*color)
    return g


def mix(a,b,t):
    return a+(b-a)*t


class Vine:
    """Cubic segments with cached chord lengths and exact partial Bézier strokes."""
    def __init__(self, start, curves, begin, span, width):
        self.start,self.begin,self.span,self.width = start,begin,span,width
        self.cubics = []
        self.distance = [0.]
        a = complex(*start)
        for coords in curves:
            b,c,d = [complex(*coords[i:i+2]) for i in (0,2,4)]
            self.cubics.append((a,b,c,d))
            previous = a
            for i in range(1,33):
                t = i/32
                s = 1-t
                point = s**3*a+3*t*s*s*b+3*t*t*s*c+t**3*d
                self.distance.append(self.distance[-1]+abs(point-previous))
                previous = point
            a = d
        self.length = self.distance[-1]
        self.complete = self.path(1.)

    def split(self,f):
        length = self.length*f
        k = max(0,min(len(self.distance)-2,bisect_left(self.distance,length)-1))
        lo,hi = self.distance[k:k+2]
        t = (k%32+(length-lo)/(hi-lo))/32
        i = k//32
        a,b,c,d = self.cubics[i]
        p,q,r = mix(a,b,t),mix(b,c,t),mix(c,d,t)
        u,v = mix(p,q,t),mix(q,r,t)
        return i,(p,u,mix(u,v,t))

    def point(self,f):
        tip = self.split(f)[1][-1]
        return tip.real,tip.imag

    def arrival(self,f):
        lo,hi = 0.,1.
        for _ in range(16):
            mid = (lo+hi)*.5
            if fade(mid)<f:
                lo=mid
            else:
                hi=mid
        return self.begin+self.span*hi

    def path(self,f):
        pen = path_pen()
        pen.move_to(*self.start)
        i,tail = self.split(f)
        for _,b,c,d in self.cubics[:i]:
            pen.curve_to(b.real,b.imag,c.real,c.imag,d.real,d.imag)
        b,c,d = tail
        pen.curve_to(b.real,b.imag,c.real,c.imag,d.real,d.imag)
        return pen.copy_path()

    def draw(self,ctx,t):
        f = fade((t-self.begin)/self.span)
        if f<=0:
            return
        ctx.append_path(self.complete if f>=1 else self.path(f))
        ctx.set_line_width(self.width)
        ctx.stroke()


def path_pen():
    return cairo.Context(cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA,None))


@lru_cache(maxsize=1)
def leaves():
    # Curved lanceolate blades, with a folded half and etched veins.
    pen = path_pen()
    pen.move_to(0,0)
    pen.curve_to(.24,-.25,.61,-.26,1,-.13)
    pen.curve_to(.68,-.087,.4,.22,0,0)
    shape = pen.copy_path()
    pen.new_path()
    pen.move_to(0,0)
    pen.curve_to(.28,-.055,.64,-.155,1,-.13)
    pen.curve_to(.68,-.087,.4,.22,0,0)
    fold = pen.copy_path()
    pen.new_path()
    pen.move_to(0,0)
    pen.curve_to(.28,-.055,.64,-.155,1,-.13)
    for x in (.22,.38,.53):
        pen.move_to(x,-.19*x)
        pen.rel_curve_to(.07,-.025,.10,-.07,.145,-.115)
        pen.move_to(x,-.19*x)
        pen.rel_curve_to(.035,.035,.087,.066,.126,.073)
    return shape,fold,pen.copy_path()


@lru_cache(maxsize=1)
def petals():
    pen = path_pen()
    pen.move_to(.03,0)
    pen.curve_to(.25,-.14,.46,-.49,.84,-.35)
    pen.curve_to(1.04,-.29,1.06,-.07,.94,0)
    pen.curve_to(1.04,.14,.94,.38,.72,.37)
    pen.curve_to(.43,.4,.27,.1,.03,0)
    shape = pen.copy_path()
    pen.new_path()
    for s in (-1,1):
        pen.move_to(.16,0)
        pen.curve_to(.4,.02*s,.49,.19*s,.83,.22*s)
    return shape,pen.copy_path()


# Gradients are defined in the local coordinates of each folded blade or petal.
BLADE = gradient(.2,-.23,.65,.14,BRONZE,SILK,LIGHT,GOLD)
FOLD = gradient(0,0,.98,-.1,SHADOW,BRONZE,GOLD,SILK)
BLOOM = gradient(.12,0,1,0,SHADOW,BRONZE,GOLD,SILK,LIGHT)
STEM = gradient(0,0,146,57,BRONZE,LIGHT,GOLD,BRONZE,SILK,GOLD)
BUD = gradient(0,-.35,.1,.3,BRONZE,LIGHT,GOLD,SHADOW)


def blade(ctx,length,angle,unfold,flip,shine):
    if unfold<=.001:
        return
    ctx.save()
    ctx.rotate(angle+flip*.55*(1-unfold))
    ctx.scale(length*unfold,length*unfold*flip*(.24+.76*unfold))
    shape,fold,veins = leaves()
    ctx.append_path(shape)
    ctx.set_source(BLADE)
    ctx.fill()
    ctx.append_path(fold)
    ctx.set_source(FOLD)
    ctx.fill()
    ctx.append_path(veins)
    ctx.set_line_width(.023)
    ctx.set_source_rgba(*SHADOW,.79)
    ctx.stroke()
    if shine>.01:
        ctx.append_path(shape)
        ctx.set_source_rgba(*LIGHT,shine*.6)
        ctx.fill()
    ctx.restore()


def flower(ctx,radius,angle,age,count):
    # A closed calyx lengthens first. Individual petals fan out from its axis.
    swelling = fade(age/.62)
    if swelling<=.001:
        return
    ctx.save()
    ctx.rotate(angle)
    ctx.scale(radius*swelling,radius*swelling)
    opening = fade((age-.47)/1.75) if count else 0.
    ctx.scale(1 if count else 1.25,1 if count else 1.25)
    ctx.move_to(-.21,0)
    ctx.curve_to(.03,-.36,.5,-.32,.75,0)
    ctx.curve_to(.53,.24,.12,.37,-.21,0)
    ctx.set_source(BUD)
    ctx.fill()
    ctx.set_source_rgb(*BRONZE)
    for sign in (1,-1):
        ctx.move_to(-.33,0)
        ctx.curve_to(-.04,sign*.32,.17,sign*.18,.23,sign*.33)
        ctx.curve_to(.14,sign*.06,-.05,sign*.02,-.33,0)
        ctx.fill()
    if opening>0:
        shape,veins = petals()
        for i in range(count):
            u = fade((age-.47-.035*i)/1.54)
            if u<.001:
                continue
            ctx.save()
            theta = (i-(count-1)*.5)*tau/count
            ctx.rotate(theta*(.14+.86*u))
            ctx.scale(.38+.62*u,.11+.86*u)
            ctx.append_path(shape)
            ctx.set_source(BLOOM)
            ctx.fill_preserve()
            ctx.set_line_width(.035)
            ctx.set_source_rgb(*BRONZE)
            ctx.stroke()
            ctx.append_path(veins)
            ctx.set_line_width(.026)
            ctx.set_source_rgba(*SHADOW,.68)
            ctx.stroke()
            ctx.restore()
        ctx.arc(0,0,.25*opening,0,tau)
        ctx.set_source_rgb(*SHADOW)
        ctx.fill()
        for i in range(8):
            a = i*tau/8
            ctx.new_sub_path()
            ctx.arc(.205*cos(a)*opening,.205*sin(a)*opening,.05*opening,0,tau)
        ctx.set_source_rgb(*LIGHT)
        ctx.fill()
        ctx.arc(0,0,.109*opening,0,tau)
        ctx.set_source_rgb(*GOLD)
        ctx.fill()
    ctx.restore()


class Spray:
    def __init__(self,alternate):
        self.stems,self.details = [],[]
        self.phase = 2.1 if alternate else 0.
        root = (12,13)
        def stem(start,curves,begin,span,width):
            branch = Vine(start,curves,begin,span,width)
            self.stems.append(branch)
            return branch

        def offshoot(parent,u,curves,duration=.9,width=.95):
            return stem(parent.point(u),curves,parent.arrival(u)+.045,duration,width)

        def leaf(parent,u,angle,size,flip=1):
            self.details.append((parent.point(u),parent.arrival(u)+.08,radians(angle),size,flip,None))

        def bud(parent,r,angle,count=0):
            self.details.append((parent.point(1),parent.arrival(1)+.04,radians(angle),r,1,count))

        # Two asymmetric whiplash curves grow from one knot at the corner.
        top = stem(root,[(35,41,57,7,91,17 if alternate else 21),
                         (121,30,135,6,165,15),(172,17,177,20,182,18)],0,2.53,1.48)
        side = stem(root,[(34,38,8,52,18,72),(25,84,17,92,14,99)],.09,2.1,1.48)
        scroll = offshoot(top,.23,[(70,18,72,49,92,42),(109,36,94,22,86,31),
                                    (81,37,89,40,90,35)],1.82,1.02)
        curl = offshoot(side,.36,[(22,50,44,43,42,64),(40,80,22,70,30,60),
                                  (33,56,38,62,34,64)],1.66,1.02)
        middle = offshoot(top,.12,[(39,24,36,35,52,37 if alternate else 40)],1.32,1.18)
        outer = offshoot(top,.58,[(123,24,124,40,144,34)],1.04)
        crown = offshoot(top,.42,[(92,17,96,10,109,12)],.83)
        droop = offshoot(side,.69,[(24,80,35,75,37,86)],.98)
        twig = offshoot(middle,.69,[(55,33,57,56,65,55)],1.17,.82)
        for pos,ang,length,flip in [(.055,-49,11,1),(.135,-49,16,-1),(.22,-28,16,1),
                                    (.32,-24,18,1),(.47,36,13,-1),(.64,-46,17,-1),
                                    (.77,28,17,1),(.83,-16,13,-1),(.92,32,15,1)]:
            leaf(top,pos,ang,length,flip)
        for pos,ang,length,flip in [(.18,36,15,-1),(.29,136,15,1),(.49,60,14,-1),
                                    (.62,124,16,1),(.79,53,12,1),(.87,140,12,1)]:
            leaf(side,pos,ang,length,flip)
        leaf(middle,.22,2,13,1)
        leaf(middle,.49,90,12,-1)
        leaf(scroll,.29,43,14,-1)
        leaf(scroll,.38,20,15,1)
        leaf(curl,.35,53,12,1)
        leaf(outer,.42,-3,14,-1)
        leaf(outer,.7,24,15,1)
        leaf(twig,.53,57,12,1)
        leaf(droop,.65,-5,11,-1)
        bud(middle,12.8 if alternate else 13.8,34,6 if alternate else 7)
        bud(outer,5.8 if alternate else 7.9,-16,0 if alternate else 6)
        bud(droop,8.2 if alternate else 5.8,65,6 if alternate else 0)
        bud(crown,6.6,8,5)
        bud(twig,5.4,9)
        bud(top,5,2)
        bud(side,4.8,128)
        if alternate:
            extra = offshoot(outer,.75,[(143,31,150,44,157,42)],.68,.77)
            bud(extra,4.6,15)

    def draw(self,ctx,t,shimmer,layer):
        # Paths enter the retained layer individually once they stop growing.
        # Flexible tips remain live, as does the travelling specular accent.
        for i,stem in enumerate(self.stems):
            pen = layer.pen(i,t>=stem.begin+stem.span)
            if pen is not None:
                pen.set_source(STEM)
                stem.draw(pen,t)
        sweep = (t*.14+self.phase)%1
        if shimmer and t>2.53:
            ctx.append_path(self.stems[0].complete)
            x = sweep*222-20
            glint = cairo.LinearGradient(x-16,0,x+16,0)
            for stop,alpha in ((0,0),(.5,.8),(1,0)):
                glint.add_color_stop_rgba(stop,*LIGHT,alpha*fade(t-2.53))
            ctx.set_source(glint)
            ctx.set_line_width(.9)
            ctx.stroke()
        for i,((x,y),start,angle,size,flip,count) in enumerate(self.details):
            if t<=start:
                continue
            age = t-start
            flexible = count is None and i%4==1
            duration = .8 if count is None else 2.23 if count else .62
            pen = layer.pen(i+len(self.stems),age>=duration and not flexible)
            if pen is None:
                continue
            pen.save()
            pen.translate(x,y)
            if count is None:
                wind = .026*sin(t*.89+x*.062+y*.043+self.phase) if flexible else 0
                strength = max(0,1-abs((sweep*222-20)-x)/24)**2 if shimmer and flexible else 0
                blade(pen,size,angle+wind,fade(age/.8),flip,strength)
            else:
                flower(pen,size,angle,age,count)
            pen.restore()


class CornerLayer:
    """Native-resolution Cairo buffers bounded to the corner, rebuilt on resize."""
    def __init__(self,scale):
        self.scale = scale
        self.last = -1
        self.shimmer = None
        self.complete = set()
        self.fixed,self.live = self.canvas(),self.canvas()

    def canvas(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,int(202*self.scale)+1,int(111*self.scale)+1)
        pen = cairo.Context(surface)
        pen.scale(self.scale,self.scale)
        pen.set_line_cap(cairo.LINE_CAP_ROUND)
        pen.set_line_join(cairo.LINE_JOIN_ROUND)
        return pen

    def pen(self,index,settled):
        if index in self.complete:
            return None
        if settled:
            self.complete.add(index)
            return self.fixed
        return self.live

    def paint(self,ctx,spray,t,shimmer,limited):
        if t < self.last:
            self.complete.clear()
            self.clear(self.fixed)
        if not (limited and 0<=t-self.last<.044 and self.shimmer==shimmer):
            self.last,self.shimmer = t,shimmer
            self.clear(self.live)
            spray.draw(self.live,t,shimmer,self)
        for pen in (self.fixed,self.live):
            surface = pen.get_target()
            ctx.save()
            ctx.rectangle(0,0,surface.get_width(),surface.get_height())
            ctx.clip()
            ctx.set_source_surface(surface,0,0)
            ctx.paint()
            ctx.restore()

    @staticmethod
    def clear(pen):
        pen.set_operator(cairo.OPERATOR_CLEAR)
        pen.paint()
        pen.set_operator(cairo.OPERATOR_OVER)


@lru_cache(maxsize=1)
def sprays():
    return Spray(False),Spray(True)


def draw_corners(ctx,w,h,elapsed,shimmer,layers=None,limited=False):
    if elapsed<=0:
        return
    scale = min(w/1000,h/550)
    if layers is None:
        layers = []
    if not layers or layers[0].scale!=scale:
        layers[:] = [CornerLayer(scale),CornerLayer(scale)]
    for i,spray in enumerate(sprays()):
        ctx.save()
        if i:
            ctx.translate(w,h)
            ctx.rotate(pi)
        layers[i].paint(ctx,spray,elapsed-.11*i,shimmer,limited)
        ctx.restore()


@lru_cache(maxsize=4)
def corner_shade(w,h):
    """Soft falloff for foreground ink where the two background sprays grow."""
    import numpy as np

    scale = min(w/1000,h/550)
    y,x = np.ogrid[:int(110*scale),:int(200*scale)]
    u,v = x/scale,y/scale
    diagonal = (u/212+v/115-.68)/.39
    along_top = np.maximum((u-151)/49,(v-34)/34)
    along_side = np.maximum((u-32)/32,(v-79)/31)
    ramp = np.clip(np.minimum(diagonal,np.minimum(along_top,along_side)),0,1)
    return np.rint(237*(1-ramp*ramp*(3-2*ramp))).astype('uint8')


def frame_ink(pixels,viewport,strength):
    """Attenuate just the corner ink in the fitted viewport, preserving letterboxing."""
    import cv2

    w,h = viewport
    height,width = pixels.shape
    x0,y0 = (w-width)//2,(h-height)//2
    shade = corner_shade(w,h)[y0:,x0:]
    if not shade.size:
        return
    sh,sw = shade.shape
    weight = cv2.convertScaleAbs(shade,alpha=-strength,beta=255)
    for corner,alpha in ((pixels[:sh,:sw],weight),(pixels[-sh:,-sw:],weight[::-1,::-1])):
        cv2.multiply(corner,alpha,dst=corner,scale=1/255)
