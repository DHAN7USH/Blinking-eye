"""Live motion in animation seconds. The web player reads the same sampled curves."""
import math

import numpy as np

from .blink import smooth

RATE = 30
PERIOD = 180
DIRECTIONS = {'left': (-1,0), 'right': (1,0), 'up': (0,-1), 'down': (0,1)}


def tracks(cfg):
    # Periodic band-limited noise. A few faster components are subpixel.
    rng = np.random.default_rng(612)
    t = np.arange(PERIOD*RATE)/RATE
    def noise(bands):
        values = sum(weight*np.sin(t*(math.tau*cycles/PERIOD)+rng.uniform(0,math.tau))
                     for cycles,weight in bands)
        return values/max(abs(values))

    x = 5*noise([(11,1),(23,.45),(41,.19),(93,.08),(157,.028)])
    y = 10*noise([(9,1),(16,.58),(37,.22),(79,.055),(133,.02)])
    roll = math.radians(.15)*noise([(8,1),(15,.46),(32,.22),(75,.05)])
    zoom = .0075*(1+noise([(7,1),(12,.35),(21,.08)]))
    gx, gy = np.zeros_like(t), np.zeros_like(t)
    speed = max(.1,cfg['gazeSpeed'])
    delay = max(0,cfg['gazeDelay'])
    first = True
    while delay < PERIOD:
        travel = rng.uniform(.42,.61)/speed
        hold = max(.1,cfg['gazeHold'])*rng.uniform(.75,1.25)
        # Leave time for the first slow blink before returning to centre.
        if first and cfg['auto']:
            hold = max(hold, cfg['interval']+cfg['variation']+cfg['duration']+.18-delay-travel)
        back = delay+travel+hold
        end = back+1.32*travel
        if end > PERIOD-.5:
            break
        weight = smooth((t-delay)/travel)*smooth((end-t)/(end-back))
        right = first or rng.random()>.32
        gx += weight*(.92 if first else rng.uniform(.64,.98) if right else -rng.uniform(.48,.79))
        gy += weight*rng.uniform(-.18,.12)
        delay = end+max(.5,cfg['gazeInterval'])*rng.uniform(.64,1.36)
        first = False

    # Sub-pixel fixation drift, gated off for the initial still gaze and the loop seam.
    gate = smooth((t-cfg['gazeDelay'])/1.4)*smooth((PERIOD-t)/1.2)
    gx += .032*gate*noise([(29,1),(71,.73),(148,.51),(243,.19)])
    gy += .041*gate*noise([(23,1),(57,.62),(127,.36)])
    return np.column_stack((x,y,roll,zoom,gx,gy)).astype('<f4')


class Motion:
    def __init__(self,cfg):
        self.cfg = cfg
        self.path = tracks(cfg)
        self.camera = cfg['camera']
        self.auto = cfg['gaze']
        self.restart()

    def restart(self):
        self.gain = 0.
        self.mix = 0.
        self.look = (0.,0.)
        self.manual = None
        self.view = (0.,0.,0.,1.)

    def key(self,key,t):
        if key == 'm':
            self.camera = not self.camera
        elif key == 'g':
            self.auto = not self.auto
        else:
            self.manual = (max(0,t),self.look,DIRECTIONS[key])

    def update(self,t,dt):
        if t < 0:
            return
        pos = t*RATE % len(self.path)
        i = int(pos)
        x,y,roll,zoom,gx,gy = (float(v) for v in
            self.path[i]+(self.path[(i+1)%len(self.path)]-self.path[i])*(pos-i))
        self.gain = min(1,max(0,self.gain+(dt if self.camera else -dt)/1.65))
        gain = self.gain**2*(3-2*self.gain)*self.cfg['cameraIntensity']
        self.view = x*gain,y*gain,roll*gain,1+zoom*gain
        rx = min(30,max(0,self.cfg['gazeRange']))
        ry = min(12,max(0,self.cfg['verticalRange']))
        speed = max(.1,self.cfg['gazeSpeed'])
        if self.manual:
            start,origin,(dx,dy) = self.manual
            age = (t-start)*speed
            if age < 2.8:
                u = float(smooth(age/.45))
                v = float(smooth((2.14-age)/.64))
                self.look = ((origin[0]*(1-u)+dx*rx*u)*v,
                             (origin[1]*(1-u)+dy*ry*u)*v)
                self.mix = 0.
                return
            self.manual = None
        self.mix = min(1,max(0,self.mix+(dt if self.auto else -dt)*speed/.6))
        blend = self.mix**2*(3-2*self.mix)
        self.look = gx*rx*blend,gy*ry*blend
