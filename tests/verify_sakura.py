"""Check the default assembly exports and the uninterrupted sakura loop."""
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

from src.exporter import PREFIX, PRESETS

folder = Path('tests/sakura')
folder.mkdir(exist_ok=True)


def verify(kind):
    name,w,h,fps,_ = PRESETS[kind]
    suffix = '' if kind=='loop' else '-assembly'
    path=Path(str(PREFIX)+name+suffix+'-sakura'+('.gif' if kind=='gif' else '.mp4'))
    metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                        '-show_streams','-of','json',str(path)]))['streams'][0]
    assert (metadata['width'],metadata['height'])==(w,h)
    assert metadata['r_frame_rate']==f'{fps}/1'
    assert float(metadata['duration'])==15 and int(metadata['nb_frames'])==fps*15
    assert metadata['codec_name']==('gif' if kind=='gif' else 'h264')
    # Bound decoder memory even on the full-height 4K portrait.
    v=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    if not v.isOpened():
        v=cv2.VideoCapture(str(path))
    targets={0,3*fps,round(6.1*fps),round(9*fps),round(12.85*fps),round(14.25*fps),15*fps-1}
    sample=[]
    for i in range(fps*15):
        assert v.grab(),(path.name,i)
        if i in targets:
            ok,frame=v.retrieve()
            assert ok
            sample.append(cv2.resize(frame,(540,round(540*h/w)),interpolation=cv2.INTER_AREA))
    v.release()
    first,early,formed,opened,closing,reopened,last=sample
    def pink(image):
        return int(np.count_nonzero(cv2.subtract(image[:,:,2],image[:,:,1])>8))
    assert pink(opened)>40
    if kind=='loop':
        assert cv2.absdiff(first,last).mean()<2
        closing=formed
    else:
        assert first.max()<5 and last.max()<6
        assert pink(early)==0 and pink(formed)>40
    def sclera(image):
        y=image.shape[0]//2
        return image[y+40:y+59,45:64,1].mean()
    assert sclera(closing)<.6*min(sclera(opened),sclera(reopened))
    print(path.name,w,h,fps,len(targets),'samples',*[pink(i) for i in sample],flush=True)
    cv2.imwrite(str(folder/(kind+'-decoded.png')),opened)


if __name__=='__main__':
    for kind in sys.argv[1:] or ['reel','gif','loop','desktop','4k']:
        verify(kind)
