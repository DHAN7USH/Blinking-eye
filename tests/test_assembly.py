import unittest
import cv2
import numpy as np

from src.assembly import LENGTH, Assembly, plan, accelerator
from src.ascii_art import Grid, SETTINGS, atlas, raster
from src.blink import photograph
from src.exporter import Movie


class AssemblyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = Grid(140).levels(photograph())
        cls.tiles = atlas(4)[0]
        cls.intro = Assembly(cls.levels,cls.tiles)

    def test_seed_and_flight(self):
        a=self.intro
        np.testing.assert_array_equal(a.tracks,plan(*self.levels.shape))
        self.assertTrue(np.all(a.tracks[:,4]<a.tracks[:,5]))
        x,y,opacity,_,_=a.positions(1.5)
        self.assertGreater(np.count_nonzero(opacity),500)
        self.assertLess(np.count_nonzero(opacity),len(x)/3)
        u,v,*_=a.positions(3.2)
        self.assertGreater(np.count_nonzero(np.hypot(x-u,y-v)>1),2000)
        self.assertGreater(np.ptp(a.tracks[:,5]),1)

    def test_boundaries(self):
        a=self.intro
        self.assertFalse(a.render(0).any())
        original=raster(self.levels,self.tiles)
        np.testing.assert_array_equal(a.render(LENGTH),original)
        self.assertLess(cv2.absdiff(a.render(LENGTH-1/60),original).mean(),.01)
        self.assertFalse(np.array_equal(a.render(4.1),original))

    def test_native_matches_numpy(self):
        fn=accelerator()
        if not fn:
            self.skipTest('No C compiler')
        for t in (0,1.25,2.8,3.6,4.7,LENGTH):
            a=self.intro
            diff=cv2.absdiff(a.render(t),a.render(t,fn))
            self.assertLess(diff.mean(),.01)
            self.assertLessEqual(diff.max(),1)

    def test_transition(self):
        movie=Movie(640,360,140,15,{**SETTINGS,'camera':False,'intro':True})
        self.assertEqual(len(movie.events),1)
        start,duration=movie.events[0]
        self.assertTrue(5<=start-LENGTH<=7)
        self.assertEqual(duration,2.3)
        self.assertTrue(start+duration<15-movie.fade)
        for t in (5.5,7,start,start+duration):
            np.testing.assert_array_equal(movie.frame(t),movie.base)
        self.assertFalse(np.array_equal(movie.frame(start+1),movie.base))
        self.assertFalse(movie.frame(0).any())
