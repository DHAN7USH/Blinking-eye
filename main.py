#!/usr/bin/env python3
"""Aritri • offline player and export entry point."""
import argparse
from datetime import datetime
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import webbrowser
from urllib.parse import urlsplit, parse_qs

import numpy as np

from src.gaze import gaze_table
from src.motion import tracks, RATE
from src.assembly import plan, LENGTH
from src.petals import Petals, sheet, PERIOD
from src.blink import ROOT, PHOTO, CUSTOM, Portrait, landmarks, detect_irises, photograph
from src.ascii_art import Grid, SETTINGS, atlas
from src.exporter import export, PRESETS, OUT

LOCK = threading.Lock()
STATIC = {'/motion.js': ('motion.js','text/javascript'), '/petals.js': ('petals.js','text/javascript'), '/assembly.js': ('assembly.js','text/javascript'), '/': ('index.html', 'text/html'), '/app.js': ('app.js','text/javascript'),
          '/styles.css': ('styles.css','text/css')}


@lru_cache(maxsize=3)
def poses(columns):
    portrait = Portrait()
    grid = Grid(columns)
    return b''.join(grid.levels(portrait.pose(i/48)).tobytes() for i in range(49))


def save_points(points):
    base = np.array(json.loads((ROOT/'config/landmarks.json').read_text()))
    data = np.array(points, dtype=float)
    if (data.shape != base.shape or not np.isfinite(data).all() or
            np.any(data[:,:,[0,4]] != base[:,:,[0,4]]) or
            np.any(np.abs(data-base)>36) or np.any(data[:,:,1] < data[:,:,3]+data[:,:,4]+4)
            or np.any(data[:,:,1] > data[:,:,2])
            or np.any(data[:,[0,-1],1] != data[:,[0,-1],2])):
        raise ValueError('Check the lid positions and crease spacing.')
    with LOCK:
        temp = CUSTOM.with_suffix('.tmp')
        temp.write_text(json.dumps(data.tolist()))
        temp.replace(CUSTOM)
        poses.cache_clear()
        gaze_table.cache_clear()


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, mime='application/octet-stream', status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def local(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        url = urlsplit(self.path)
        key = url.path
        args = parse_qs(url.query)
        if key == '/favicon.ico':
            return self.reply(b'',status=204)
        if key in STATIC:
            name, mime = STATIC[key]
            return self.reply((ROOT/'web'/name).read_bytes(),mime)
        if key == '/photo':
            return self.reply(PHOTO.read_bytes(),'image/jpeg')
        if key == '/petals.png':
            return self.reply(sheet(),'image/png')
        if key == '/flights':
            return self.reply(Petals(SETTINGS['petals']).tracks().tobytes())
        if key == '/motion':
            return self.reply(tracks(SETTINGS).tobytes())
        if key == '/config':
            cfg = dict(settings=SETTINGS, motionRate=RATE, assemblyLength=LENGTH, petalPeriod=PERIOD, points=landmarks(), irises=detect_irises(photograph()),
                       initial=json.loads((ROOT/'config/landmarks.json').read_text()))
            return self.reply(json.dumps(cfg).encode(),'application/json')
        try:
            if key == '/assembly':
                n = int(args['n'][0])
                if 140 <= n <= 420:
                    return self.reply(plan(Grid(n).h,n).tobytes())
            if key in ('/poses','/gaze'):
                n = int(args['n'][0])
                if 140 <= n <= 420:
                    with LOCK:
                        data = poses(n) if key == '/poses' else gaze_table(n).pack()
                    return self.reply(data)
            if key == '/tiles':
                q, size = int(args['q'][0]), float(args['size'][0])
                if q in (6,8,10) and .65 <= size <= 1.12:
                    return self.reply(atlas(q,size)[0].tobytes())
        except (KeyError,ValueError):
            return self.send_error(400)
        self.send_error(404)

    def do_POST(self):
        if not self.local() or self.headers.get('Origin') != 'http://'+self.headers['Host']:
            return self.send_error(403)
        try:
            length = int(self.headers['Content-Length'])
            if not 0 < length <= 24_000_000:
                raise ValueError('Invalid size')
            data = self.rfile.read(length)
            if self.path == '/calibrate':
                save_points(json.loads(data))
                return self.reply(b'Calibration saved','text/plain')
            if self.path == '/snapshot' and data.startswith(b'\x89PNG\r\n\x1a\n'):
                OUT.mkdir(exist_ok=True)
                path = OUT/datetime.now().strftime('frame-%Y%m%d-%H%M%S-%f.png')
                with path.open('xb') as f:
                    f.write(data)
                return self.reply(path.name.encode(),'text/plain')
        except (TypeError,ValueError) as exc:
            return self.reply(str(exc).encode(),'text/plain',400)
        self.send_error(400)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['play','export','analyze'],nargs='?',default='play')
    p.add_argument('preset',nargs='?',choices=['still',*PRESETS,'all'],default='all')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--windowed',action='store_true',help='Open a floating GTK window')
    mode.add_argument('--fullscreen',action='store_true',help='Start the native player fullscreen')
    p.add_argument('--photo',action='store_true',help='Use the original still-photo animation')
    p.add_argument('--presentation',choices=['pure','sakura','signature'],help='Video presentation preset')
    p.add_argument('--speed',type=float,help='Video playback multiplier (default 1)')
    mode.add_argument('--browser',action='store_true',help='Open the original photo player in a browser')
    p.add_argument('--always-on-top',action='store_true')
    p.add_argument('--borderless',action='store_true')
    p.add_argument('--width',type=int,default=1000)
    p.add_argument('--height',type=int,default=550)
    p.add_argument('--seconds',type=float)
    p.add_argument('--columns',type=int)
    p.add_argument('--interval',type=float,help='Mean fully open time in seconds')
    p.add_argument('--variation',type=float,help='Allowed variation in the open interval, in seconds')
    p.add_argument('--blink-duration',type=float,help='Full close, hold and reopen time in seconds')
    p.add_argument('--intro',action='store_true',help='Include the 5.5-second character assembly')
    p.add_argument('--no-petals',action='store_true',help='Use the original monochrome presentation or export')
    p.add_argument('--loop',action='store_true',help='Omit the assembly')
    p.add_argument('--port',type=int,default=0)
    p.add_argument('--no-browser',action='store_true')
    args = p.parse_args()
    if args.no_petals:
        SETTINGS['petals']['enabled'] = False
    if args.command == 'analyze':
        gray = photograph()
        print('Dimensions',gray.shape[::-1], 'Luminance percentiles', np.percentile(gray,[0,5,50,95,100]))
        print('Iris candidates (x, y, radius)',detect_irises(gray))
        print('Lid control points',landmarks())
    elif args.command == 'export':
        if args.seconds is not None and not .05 <= args.seconds <= 3600:
            p.error('Choose 0.05 to 3600 seconds')
        if args.columns is not None and not 100 <= args.columns <= 600:
            p.error('Choose 100 to 600 columns')
        options = SETTINGS.copy()
        for key, value, limit in [('duration',args.blink_duration,1.2),('interval',args.interval,3),
                                  ('variation',args.variation,0)]:
            if value is not None:
                if not limit <= value <= 60:
                    p.error(f'Choose {limit} to 60 seconds for {key}')
                options[key] = value
        if options['interval']-options['variation'] < 1:
            p.error('Leave at least one second of open time')
        for kind in (['still',*PRESETS] if args.preset == 'all' else [args.preset]):
            export(kind,args.seconds,args.columns,args.loop,options,intro=args.intro)
    elif args.windowed or args.fullscreen or not (args.browser or args.no_browser or args.port):
        if args.width < 1 or args.height < 1:
            p.error('Window width and height must be positive')
        try:
            from src.desktop import run
        except (ImportError, ValueError) as exc:
            p.error(f'{exc}. Desktop mode needs python3-gi, python3-gi-cairo and gir1.2-gtk-3.0.')
        run(args, poses)
    else:
        with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
            url = f'http://127.0.0.1:{server.server_port}/'
            print(f'{url}   H controls · F fullscreen · Ctrl+C stops the server',flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
