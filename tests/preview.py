"""Encode and re-read the first slow blink at 60 fps, with handles on both sides."""
from pathlib import Path
import subprocess
import cv2
import numpy as np
from src.exporter import Movie, SETTINGS

folder = Path(__file__).parent/'inspection'
folder.mkdir(exist_ok=True)
preview = folder/'slow-preview.mp4'
movie = Movie(1440,810,304,15,SETTINGS)
print(movie.events)
start = round(movie.events[0][0]*60)-18
cmd = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-s','1440x810','-pix_fmt','gray',
       '-r','60','-i','-','-vcodec','libx264','-crf','12','-pix_fmt','yuv420p',str(preview)]
with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
    for i in range(180):
        p.stdin.write(movie.frame((start+i)/60).tobytes())
    p.stdin.close()
    assert p.wait()==0
v=cv2.VideoCapture(str(preview))
strip=[]
for i in range(180):
    ok, frame=v.read()
    assert ok
    if i in (0,36,45,55,77,109,120,162):
        strip.append(cv2.resize(frame[370:690,:,0],(990,220),interpolation=cv2.INTER_AREA))
cv2.imwrite(str(folder/'slow-preview.png'),np.vstack(strip))
