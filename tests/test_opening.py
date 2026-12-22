"""Validate the opening and localized red ink entirely in memory."""
import unittest

import cairo
import cv2
import numpy as np

from src.bindi import BindiTracker
from src.desktop import SETTINGS, VideoPlayer
from src.opening import MESSAGE, reveal
from src.video import VIDEO


class OpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.player = VideoPlayer(SETTINGS)

    def test_typography(self):
        self.assertEqual(MESSAGE,'Of all the things I could code,\nI chose her eyes.')
        def draw(t):
            surface = cairo.ImageSurface(cairo.FORMAT_A8,1000,550)
            reveal(cairo.Context(surface),t,1000,550)
            return np.frombuffer(surface.get_data(),np.uint8).reshape(550,1000).copy()
        self.assertFalse(draw(0).any())
        first = draw(2.21)
        self.assertTrue(first[:275].any())
        self.assertFalse(first[275:].any())
        complete = draw(3.51)
        self.assertTrue(complete[275:].any())
        np.testing.assert_array_equal(complete,draw(4))
        self.assertFalse(draw(4.6).any())

    def test_transition(self):
        p = self.player
        p.restart()
        self.assertEqual(p.lead,9)
        p.update(4.32)
        self.assertTrue(p.frame(1000).any())
        p.update(.68)
        self.assertTrue(p.frame(1000).any())
        p.update(4)
        self.assertEqual(p.position,0)
        self.assertTrue(p.frame(1000).any())
        p.update(10)
        self.assertEqual(p.time,19)
        self.assertEqual(p.clip.index(p.position),0)
        self.assertIsNone(p.ending)

    def test_color(self):
        p = self.player
        p.prepare(1280)
        cap = cv2.VideoCapture(str(VIDEO))
        try:
            for i,mark in enumerate(p.clip.bindis):
                self.assertIsNotNone(mark)
                ok,frame = cap.read()
                self.assertTrue(ok)
                x,y,patch = mark.patch((1280,720),(1280,720),p.first.shape,p.tiles)
                h,w = patch.shape[:2]
                b,g,r = cv2.split(frame[y:y+h,x:x+w].astype('i'))
                red = patch[:,:,2]>patch[:,:,1]
                self.assertTrue((r[red]-g[red]>76).all(),i)
                self.assertTrue((r[red]-b[red]>68).all(),i)
                self.assertFalse(red[mark.mask==0].any())
                self.assertGreater(patch[:,:,2].max(),220)
                self.assertGreater(red.sum(),250)
        finally:
            cap.release()

    def test_obscured(self):
        cap = cv2.VideoCapture(str(VIDEO))
        ok,frame = cap.read()
        cap.release()
        self.assertTrue(ok)
        tracker = BindiTracker()
        self.assertIsNotNone(tracker.detect(frame))
        gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        self.assertIsNone(tracker.detect(cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)))
        self.assertIsNotNone(tracker.detect(frame))
