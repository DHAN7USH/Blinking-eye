"""In-memory presentation checks for the live GTK video modes."""
import unittest

import cairo
import numpy as np

from src.desktop import SETTINGS, VideoPlayer, reveal
from src.botanical import draw_corners, sprays


class SignatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.player = VideoPlayer(SETTINGS)

    def setUp(self):
        self.p = self.player
        self.p.restart()
        self.p.control('2')

    def test_presets_do_not_move_video(self):
        p = self.p
        p.update(p.lead+2.7)
        state = (p.time,p.position)
        p.control('1')
        clean = p.frame(1280)
        self.assertEqual(p.sprites(1000,550),[])
        p.control('2')
        cinema = p.frame(1280)
        self.assertTrue(p.sprites(1000,550))
        self.assertTrue(np.all(cinema>=clean))
        self.assertGreater(np.count_nonzero(cinema-clean),1000)
        p.control('3')
        np.testing.assert_array_equal(cinema,p.frame(1280))
        self.assertEqual((p.time,p.position),state)
        self.assertFalse(p.knee[:20].any())
        p.update(50)
        self.assertIsNone(p.ending)

    def test_decorative_budget(self):
        p = self.p
        p.control('3')
        p.update(p.lead)
        for _ in range(8):
            p.update(.035)
        self.assertGreater(p.reduce_until,p.time)
        self.assertAlmostEqual(p.position,.28)
        for _ in range(120):
            p.update(1/60)
        self.assertLess(p.reduce_until,p.time)
        self.assertAlmostEqual(p.position,2.28)

    def test_assembly_and_dispersal(self):
        p = self.p
        self.assertEqual(p.frame(1000).max(),0)
        p.update(p.lead-1e-6)
        assembled = p.frame(1000)
        p.update(.00001)
        np.testing.assert_array_equal(assembled,p.frame(1000))
        p.update(2.5)
        before = p.frame(1000)
        p.control('e')
        np.testing.assert_array_equal(before,p.frame(1000))
        p.update(p.ending_duration)
        self.assertEqual(p.frame(1000).max(),0)
        self.assertEqual(p.sprites(1000,550),[])
        p.control('space')
        np.testing.assert_array_equal(before,p.frame(1000))

    def test_petals(self):
        self.p.control('3')
        self.assertEqual(self.p.sprites(1280,720),[])
        self.p.update(12)
        self.assertLessEqual(len(self.p.sprites(1280,720)),SETTINGS['petals']['count'])
        for t in np.arange(0,60,.1):
            for _,_,x,y,side,*_ in self.p.petals.visible(t,1280,720):
                for cx in (.179,.79):
                    radius = np.hypot((x/1280-cx)/.164,(y/720-.657)/.142)
                    self.assertGreater(radius,1.05)

    def test_growth(self):
        def corners(t):
            surface = cairo.ImageSurface(cairo.FORMAT_RGB24,1000,550)
            draw_corners(cairo.Context(surface),1000,550,t,True)
            return np.frombuffer(surface.get_data(),np.uint8).reshape(550,1000,4)[:,:,:3].copy()
        frames = [corners(t) for t in (0,.75,2,3.25,5,15)]
        self.assertFalse(frames[0].any())
        areas = [np.count_nonzero(x) for x in frames[:5]]
        self.assertEqual(areas,sorted(areas))
        self.assertGreater(areas[4],areas[3])
        self.assertTrue(frames[-1][:110,:200].any() and frames[-1][-110:,-200:].any())
        self.assertFalse(frames[-1][110:440].any() or frames[-1][:,200:800].any())
        self.assertGreater(np.count_nonzero(frames[-1]),.9*areas[-1])
        for spray in sprays():
            for stem in spray.stems:
                points = np.array([stem.point(u) for u in np.linspace(0,1,101)])
                distances = np.linalg.norm(np.diff(points,axis=0),axis=1)
                self.assertLess(np.std(distances)/np.mean(distances),.035)

    def test_message(self):
        for w,h in [(580,326),(1000,550),(1920,1080)]:
            def draw(t):
                surface = cairo.ImageSurface(cairo.FORMAT_RGB24,w,h)
                reveal(cairo.Context(surface),t,w,h)
                return np.frombuffer(surface.get_data(),np.uint8).reshape(h,w,4)[:,:,:3].copy()
            self.assertFalse(draw(0).any())
            result = draw(3.6)
            self.assertFalse(draw(5).any())
            self.assertGreater(result.sum(),draw(2).sum())
            self.assertFalse(result[:,:w//12].any() or result[:,-w//12:].any())
            np.testing.assert_array_equal(result[:,:,0],result[:,:,2])
