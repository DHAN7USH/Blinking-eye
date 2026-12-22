"""Live video checks. Decode only into memory and never write a frame to disk."""
import json
import subprocess
import unittest

import cv2
import numpy as np

from src.ascii_art import SETTINGS, atlas, raster
from src.desktop import VideoPlayer
from src.video import VIDEO, Playback, VideoGrid


class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.player = VideoPlayer(SETTINGS)
        cls.clip = cls.player.clip

    def test_source_timestamps(self):
        data = json.loads(subprocess.check_output([
            'ffprobe','-v','error','-select_streams','v:0','-show_entries',
            'frame=best_effort_timestamp_time:stream=duration','-of','json',str(VIDEO)]))
        times = [float(frame['best_effort_timestamp_time']) for frame in data['frames']]
        np.testing.assert_allclose(times,self.clip.pts,atol=1e-6)
        self.assertEqual((self.clip.width,self.clip.height,self.clip.fps,len(times)),(1280,720,24,240))
        self.assertAlmostEqual(float(data['streams'][0]['duration']),self.clip.duration)
        for i,t in enumerate(self.clip.pts):
            self.assertEqual(self.clip.index(t),i)
            self.assertEqual(self.clip.index(t+.02),i)

    def test_every_frame(self):
        columns = SETTINGS['video']['columns']
        grid = VideoGrid(columns,self.clip.aspect,SETTINGS)
        cap = cv2.VideoCapture(str(VIDEO),cv2.CAP_FFMPEG)
        codes = atlas(SETTINGS['quality'],SETTINGS['size'])[1]
        raw_changes = actual_changes = 0
        previous = prev_raw = None
        try:
            for tones in self.clip.frames:
                ok,frame = cap.read()
                self.assertTrue(ok)
                raw = grid.levels(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY))
                if previous is None:
                    np.testing.assert_array_equal(raw,tones)
                else:
                    diff = cv2.absdiff(raw,previous)
                    moving = (diff>2)|(cv2.dilate(diff,None)>6)
                    np.testing.assert_array_equal(raw[moving],tones[moving])
                    self.assertLessEqual(cv2.absdiff(raw,tones).max(),2)
                    raw_changes += np.count_nonzero(codes[prev_raw]!=codes[raw])
                    actual_changes += np.count_nonzero(codes[previous]!=codes[tones])
                previous,prev_raw = tones,raw
            self.assertFalse(cap.read()[0])
        finally:
            cap.release()
        self.assertLess(actual_changes,raw_changes)
        print(f'Glyph swaps reduced by {1-actual_changes/raw_changes:.1%}')

    def test_assembly_and_render(self):
        p = self.player
        p.restart()
        self.assertEqual(p.frame(1000).max(),0)
        p.update(p.lead-1e-6)
        final = p.frame(1000)
        self.assertEqual(p.position,0)
        p.update(2e-6)
        np.testing.assert_array_equal(final,p.frame(1000))
        self.assertEqual(p.last,0)
        self.assertEqual(p.view,(0,0,0,1))
        for i in (0,30,60,66,75,135,166,239):
            p.position = self.clip.pts[i]
            actual = p.frame(1280)
            expected = p.finish(raster(self.clip.frames[i],p.tiles))
            np.testing.assert_array_equal(actual,expected)
            self.assertEqual(p.last,i)

    def test_playback(self):
        clock = Playback(self.clip,SETTINGS['video'])
        clock.update(clock.lead)
        for i in range(1801):
            self.assertEqual(self.clip.index(clock.position),i*24//60%240)
            clock.update(1/60)
        clock.control('space')
        at,petals = clock.position,clock.time
        clock.update(.73)
        self.assertEqual(clock.position,at)
        self.assertGreater(clock.time,petals)
        clock.control('right')
        self.assertAlmostEqual(clock.position,at+1)
        clock.control('left')
        self.assertAlmostEqual(clock.position,at)
        clock.control('space')
        clock.control('l')
        clock.update(14)
        self.assertEqual(self.clip.index(clock.position),239)
        clock.control('l')
        clock.update(.125)
        self.assertEqual(self.clip.index(clock.position),3)
        clock.restart()
        clock.speed=.5
        clock.update(clock.lead+2)
        self.assertAlmostEqual(clock.position,1.)
