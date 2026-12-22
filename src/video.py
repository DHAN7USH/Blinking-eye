"""Local video -> timestamped ASCII cells. No synthetic motion or frame blending."""
from bisect import bisect_right
import math

import cv2
import numpy as np

from .ascii_art import adjust, atlas
from .blink import ROOT, smooth
from .bindi import BindiTracker

VIDEO = ROOT / 'assets' / 'eye.mp4'
MAX_CACHE = 96 * 1024 * 1024


class VideoGrid:
    """Fixed area sampling and local contrast, with optional glyph hysteresis."""
    def __init__(self, columns, aspect, cfg):
        self.cols = columns
        self.rows = max(1,round(columns/aspect/1.75))
        self.shades = adjust(np.arange(256),cfg)
        self.codes = atlas(cfg['quality'],cfg['size'])[1]
        self.stabilize = cfg['video']['stabilize']
        # Fade only the outer border. Keep both outer lash lines visible.
        y = (np.arange(self.rows,dtype='f')[:,None]+.5)/self.rows
        x = (np.arange(self.cols,dtype='f')+.5)/self.cols
        self.edge = smooth(np.minimum(x,1-x)/.042)*smooth(np.minimum(y,1-y)/.105)
        # Continuous weights in frame coordinates. No tracking, cropping or grid shifts.
        distance = np.minimum(abs(x-.19),abs(x-.79))
        self.focus = smooth((.27-distance)/.105)*smooth((.39-abs(y-.54))/.15)

    def levels(self, gray, previous=None):
        size = (self.cols,self.rows)
        a = cv2.resize(gray,size,interpolation=cv2.INTER_AREA).astype('f')
        fine = cv2.GaussianBlur(a,(5,5),1.1,sigmaY=.72)
        broad = cv2.GaussianBlur(a,(15,9),3.1,sigmaY=1.8)
        # Subcell light and dark strokes can cancel in the average. Measure the
        # local range before reduction, then recover only well-supported detail.
        lo,hi = cv2.erode(gray,None),cv2.dilate(gray,None)
        spread = cv2.resize(hi-lo,size,interpolation=cv2.INTER_AREA).astype('f')
        detail = smooth((spread-7)/34)*(.42+.58*self.focus)
        ridge = a-fine
        # Reserve extra gain for small specular reflections on dark irises.
        glint = smooth((ridge-12)/42)*smooth((108-broad)/62)
        value = (a-7)*1.055 + (.49+.39*detail)*ridge
        value += self.focus*(.14*(fine-broad)+.12*np.maximum(0,72-a))
        value += glint*np.minimum(spread*.24,26)
        value = np.maximum(value,.91*a-5)
        tones = self.shades[np.rint(value*self.edge).clip(0,255).astype('uint8')]
        if self.stabilize and previous is not None:
            # Hysteresis only at a glyph boundary in a quiet 3x3 neighbourhood.
            # A moving edge immediately uses the current sample. Never blend frames.
            diff = cv2.absdiff(tones,previous)
            quiet = (diff<=2) & (cv2.dilate(diff,None)<=6)
            hold = quiet & (self.codes[tones]!=self.codes[previous])
            tones[hold] = previous[hold]
        return tones


class Clip:
    """Cache one byte per cell per source frame before entering the GTK draw loop."""
    def __init__(self, path, cfg):
        cap = cv2.VideoCapture(str(path),cv2.CAP_FFMPEG)
        if not cap.isOpened():
            raise ValueError(f'Cannot decode {path}. Use --photo for the original portrait.')
        try:
            self.fps = cap.get(cv2.CAP_PROP_FPS)
            if not math.isfinite(self.fps) or self.fps <= 0:
                raise ValueError('Video has no valid frame rate.')
            count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self.frames, self.pts, self.bindis = [], [], []
            tracker = BindiTracker()
            used = 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                stamp = cap.get(cv2.CAP_PROP_POS_MSEC)/1000
                if not self.frames:
                    self.height,self.width = frame.shape[:2]
                    self.aspect = self.width/self.height
                    grid = VideoGrid(cfg['columns'],self.aspect,cfg)
                    origin = stamp
                bindi = tracker.detect(frame)
                used += grid.cols*grid.rows
                if bindi is not None:
                    used += bindi.mask.nbytes+bindi.tone.nbytes
                if used > MAX_CACHE:
                    raise ValueError('ASCII cache exceeds 96 MiB. Reduce --columns or use a shorter clip.')
                pts = stamp-origin
                if not math.isfinite(pts) or (self.pts and pts<=self.pts[-1]):
                    raise ValueError('Missing or non-increasing video presentation timestamps.')
                self.pts.append(pts)
                self.bindis.append(bindi)
                gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
                self.frames.append(grid.levels(gray,self.frames[-1] if self.frames else None))
            if not self.frames or (count>0 and len(self.frames)!=count):
                raise ValueError(f'Incomplete video decode ({len(self.frames)} of {count} frames).')
            self.duration = self.pts[-1]+1/self.fps
        finally:
            cap.release()

    def index(self, seconds):
        return max(0,bisect_right(self.pts,seconds+1e-9)-1)


class Playback:
    """Separate the presentation clock and petal drift from the source PTS clock."""
    def __init__(self, clip, settings):
        self.clip = clip
        self.speed = settings['speed']
        self.loop = settings['loop']
        self.seek_step = settings['seekSeconds']
        self.assembly_start = 5.
        self.lead = self.assembly_start+settings['assemblySeconds']
        if not (0 < self.speed <= 8 and self.seek_step > 0 and self.lead > self.assembly_start):
            raise ValueError('Check video speed, seek step and assembly duration.')
        self.restart()

    def restart(self):
        self.time = self.position = 0.
        self.paused = self.video_paused = False
        self.last = None

    def update(self, elapsed):
        if self.paused or (self.video_paused and self.time < self.lead):
            return
        remaining = max(0,self.lead-self.time)
        self.time += elapsed
        if self.video_paused or self.time < self.lead:
            return
        self.position += max(0,elapsed-remaining)*self.speed
        if self.position >= self.clip.duration-1e-9:
            if self.loop:
                self.position = 0. if self.position < self.clip.duration else self.position%self.clip.duration
            else:
                self.position = self.clip.duration

    def seek(self, direction):
        if self.time >= self.lead:
            self.position = min(self.clip.pts[-1],max(0,self.position+direction*self.seek_step))

    def control(self, key):
        if key=='space':
            if self.position >= self.clip.duration:
                self.position = 0.
                self.video_paused = False
            else:
                self.video_paused = not self.video_paused
        elif key=='l':
            self.loop = not self.loop
        elif key in ('left','right'):
            self.seek(1 if key=='right' else -1)
