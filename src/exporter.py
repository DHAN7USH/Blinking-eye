"""Deterministic frame clock, ASCII animation and streaming offline exports."""
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np

from .ascii_art import Grid, atlas, raster, adjust, exposure, SETTINGS
from .blink import ROOT, Portrait, smooth
from .timing import blink, schedule
from .assembly import Assembly, LENGTH
from .petals import Petals, PERIOD, composite, gif_frame

OUT = ROOT / 'output'
PREFIX = OUT / 'aritri-eyes-'
# file stem, width, height, frame rate, default columns
PRESETS = {
    'reel': ('reel-1080p', 1080, 1920, 60, 244),
    '4k': ('reel-4k', 2160, 3840, 60, 352),
    'desktop': ('desktop', 1920, 1080, 60, 328),
    'loop': ('loop', 1080, 1920, 60, 280),
    'gif': ('blinking', 960, 540, 50, 244),
}


class Movie:
    def __init__(self, w, h, cols, seconds, cfg, fps=60):
        self.cfg, self.seconds = cfg, seconds
        self.lead = LENGTH/cfg['speed'] if cfg['intro'] else 0
        # Reserve the existing closing fade without cutting a blink short.
        self.fade = .65 if self.lead and seconds>=self.lead+.65 else 0
        available = max(0,seconds-self.lead-self.fade)
        self.events = [(start+self.lead, length) for start,length in
                       schedule(available, cfg, fps)]
        self.w, self.h = w, h
        self.pic = Portrait()
        self.grid = Grid(cols)
        self.open = adjust(self.grid.levels(self.pic.gray),cfg)
        self.tiles, _ = atlas(max(8,cfg['quality']),cfg['size'])
        self.full = raster(self.open, self.tiles)
        self.base = exposure(self.full,w,h,cfg['glow'])
        self.phase = np.random.default_rng(127).random(self.open.shape, dtype='f')
        self.assembly = Assembly(self.open,self.tiles) if self.lead else None

    def with_petals(self, t, height, field):
        # Keep the original monochrome renderer untouched. Petals fill the
        # complete canvas including the black space above and below vertical art.
        cfg = self.cfg
        scale = cfg['zoom']*(1-.0035*(1+math.cos(math.tau*t/self.seconds)) if cfg['camera'] else 1)
        clock = t*cfg['speed']
        period = PERIOD
        if not self.lead:
            # Match both sides of a custom loop with an integral number of flights.
            length = self.seconds*cfg['speed']
            period = length/max(1,round(length/PERIOD))
        sprites = field.visible(clock,self.w,height,self.lead*cfg['speed'],scale,period)
        gain = smooth((self.seconds-t)/self.fade) if self.fade else 1
        return composite(self.frame(t),height,sprites,gain)

    def frame(self, t):
        cfg = self.cfg
        tau = math.tau*t/self.seconds
        amount = 0
        for start, length in self.events:
            if start < t < start+length:
                amount = blink(t-start, length)
                break
        a = self.open
        if amount:
            a = adjust(self.grid.levels(self.pic.pose(amount)),cfg)
        if t < self.lead:
            raw = self.assembly.render(t*cfg['speed'])
        else:
            raw = self.full if a is self.open else raster(a,self.tiles)
        # Work at a fixed sampling rate, then move the camera at subpixel
        # precision to avoid a change of glyph pitch at integer resize steps.
        out = self.base if raw is self.full else exposure(raw, self.w, self.h, cfg['glow'])
        if cfg['shimmer']:
            light = 1+.035*np.sin(math.tau*self.phase+tau*5)
            out = cv2.multiply(out, cv2.resize(light,(self.w,self.h)),dtype=cv2.CV_8U)
        scale = cfg['zoom']*(1-.0035*(1+math.cos(tau)) if cfg['camera'] else 1)
        if scale != 1:
            mat = cv2.getRotationMatrix2D((self.w/2,self.h/2),0,scale)
            out = cv2.warpAffine(out, mat, (self.w,self.h), flags=cv2.INTER_CUBIC)
        if self.fade and self.seconds-t < self.fade:
            out = cv2.convertScaleAbs(out,alpha=smooth((self.seconds-t)/self.fade))
        return out


def still(cfg, columns=None):
    grid = Grid(columns or 352)
    levels = adjust(grid.levels(Portrait().gray),cfg)
    glyphs, chars = atlas(14,cfg['size'])
    art = exposure(raster(levels,glyphs),3840,2160,cfg['glow'])
    if not cv2.imwrite(str(PREFIX)+'ascii.png',art):
        raise IOError("PNG export failed")
    lines = [''.join(row) for row in chars[levels]]
    Path(str(PREFIX)+'ascii.txt').write_text('\n'.join(lines)+'\n', encoding='ascii')


def export(kind, seconds=None, columns=None, loop=False, cfg=SETTINGS, intro=False):
    OUT.mkdir(exist_ok=True)
    if kind == 'still':
        return still(cfg,columns)
    name, w, h, fps, cols = PRESETS[kind]
    gif = kind == 'gif'
    seconds = seconds or 15
    n = round(seconds*fps)
    if n < 1:
        raise ValueError('Duration must be at least one frame')
    cfg = {**cfg, 'intro': (intro or cfg.get('exportIntro',False)) and not loop and kind != 'loop'}
    if cfg['intro']:
        name += '-assembly'
    if gif:
        cfg.update(camera=False, shimmer=False)
    field = Petals(cfg['petals']) if cfg.get('petals',{}).get('enabled') else None
    if field:
        name += '-sakura'
    active = round(w*9/16/4)*4
    movie = Movie(w,active,columns or cols,n/fps,cfg,fps)
    path = Path(str(PREFIX)+name+('.gif' if gif else '.mp4'))
    temp = path.with_suffix('.partial'+path.suffix)
    fmt = ('pal8' if gif else 'bgr24') if field else 'gray'
    cmd = ['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt',fmt,
           '-s',f'{w}x{h if field else active}','-r',str(fps),'-i','pipe:0','-an']
    if gif:
        cmd += ['-vf','format='+fmt,'-loop','0']
    else:
        cmd += ['-vf',f'format=yuv420p,pad={w}:{h}:0:(oh-ih)/2:black',
                '-c:v','libx264','-threads','5','-preset','veryfast','-crf', '11' if kind == 'desktop' else '14',
                '-pix_fmt','yuv420p','-movflags','+faststart']
        # Full-frame fine glyphs make quantization at a loop cut more visible.
        # Match the two ends with independently coded frames and finer steps.
        if kind == 'desktop':
            cmd += ['-force_key_frames', f'expr:eq(n,{n-1})']
    print('Encoding',path.name,n,'frames',flush=True)
    with subprocess.Popen(cmd+[str(temp)], stdin=subprocess.PIPE) as proc:
        for index in range(n):
            if field:
                image = movie.with_petals(index/fps,h,field)
                data = gif_frame(image) if gif else image.tobytes()
            else:
                data = movie.frame(index/fps).tobytes()
            proc.stdin.write(data)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('FFmpeg encoding failed')
    temp.replace(path)
    print('Saved', path.name, flush=True)
