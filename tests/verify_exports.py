"""Run with .venv/bin/python -m tests.verify_exports after the default export."""
from pathlib import Path
import json
import subprocess

import cv2
from PIL import Image
import numpy as np

from src.exporter import PRESETS, PREFIX, OUT

frames = []
for preset, (name,w,h,fps,cols) in PRESETS.items():
    isgif = preset=='gif'
    path = Path(str(PREFIX)+name+('.gif' if isgif else '.mp4'))
    meta = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(path)
    ]))['streams'][0]
    seconds = 15
    assert (meta['width'], meta['height']) == (w,h)
    assert meta['r_frame_rate'] == str(fps)+'/1'
    assert float(meta['duration']) == seconds
    assert int(meta['nb_frames']) == fps*seconds
    assert meta['codec_name'] == ('gif' if isgif else 'h264')
    if not isgif:
        assert meta['pix_fmt']=='yuv420p'
    print(path.name, w,h,fps,seconds,meta['nb_frames'], flush=True)
    v=cv2.VideoCapture(str(path))
    samples={}
    targets={0, 3*fps, round(6.1*fps), 9*fps, round(13.5*fps), fps*seconds-1}
    for i in range(seconds*fps):
        assert v.grab(),(name,i)
        if i in targets:
            ok,b=v.retrieve()
            assert ok
            if h>w:
                assert b[:h//4].max()<5
            b=b[:,:,1]
            samples[i]=b
    v.release()
    first,opened,closed,reopened,second,last=samples.values()
    # Measure the visible white of the eye between the iris and outer corner.
    def whites(frame):
        return frame[h//2+round(.074*w):h//2+round(.109*w),round(.084*w):round(.119*w)].mean()
    levels = list(map(whites,samples.values()))
    print('Sclera brightness', np.round(levels,1))
    assert min(map(whites,[first,opened,reopened,last]))>1.5*max(map(whites,[closed,second]))
    print('Mean seam difference',cv2.absdiff(first,last).mean())
    assert cv2.absdiff(first,last).mean()<2
    for b in [opened,closed]:
        half=round(w*9/32)
        preview=cv2.resize(b[h//2-half:h//2+half],(800,450),interpolation=cv2.INTER_AREA)
        frames.append(preview[185:391])
png=Image.open(str(PREFIX)+'ascii.png')
assert png.size==(3840,2160)
txt=Path(str(PREFIX)+'ascii.txt').read_text('ascii').splitlines()
assert all(len(row)==352 for row in txt) and len(txt)==113
print('Text',len(txt),len(txt[0]),'PNG',png.size)
(OUT.parent/'tests/inspection').mkdir(exist_ok=True)
cv2.imwrite(str(OUT.parent/'tests/inspection/export-check.png'),np.vstack(frames))
