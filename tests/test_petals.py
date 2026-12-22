import unittest

import cv2
import numpy as np

from src.ascii_art import SETTINGS
from src.exporter import Movie
from src.petals import Petals, PERIOD, entrance, texture, composite, gif_frame


class SakuraTest(unittest.TestCase):
    def setUp(self):
        self.cfg=SETTINGS['petals']
        self.flow=Petals(self.cfg)

    def test_loop_and_determinism(self):
        # Compare normalized tracks, including orientation and opacity.
        for t in (0,1.4,9.1,14.94):
            np.testing.assert_allclose(list(self.flow.motion(t)),
                                       list(self.flow.motion(t+PERIOD)),atol=1e-10)
        data=self.flow.tracks()
        self.assertEqual(data.shape,(450,self.cfg['count'],9))
        np.testing.assert_allclose(data[189],list(self.flow.motion(6.3)),atol=1e-6)

    def test_density_and_center(self):
        for w,h in [(1000,550),(1080,1920)]:
            for i in range(900):
                seen=list(self.flow.visible(i/60,w,h))
                self.assertTrue(12<=sum(row[-1]>.14 for row in seen)<=20)
                for _,_,x,y,side,*_ in seen:
                    fit=min(w,h*16/9)
                    for center in (.179,.79):
                        dx=x-(w/2+fit*(center-.5))
                        dy=y-(h/2+fit*9/16*.157)
                        self.assertGreater(np.hypot(dx,dy),side*.42+.048*fit)

    def test_intro_composition_and_off(self):
        self.assertEqual(entrance(4,5.5),0)
        self.assertTrue(0<entrance(5,5.5)<1)
        self.assertEqual(entrance(6,5.5),1)
        movie=Movie(640,360,140,15,SETTINGS)
        for t in (0,3.7,6,11,12.8):
            gray=movie.frame(t)
            actual=movie.with_petals(t,360,self.flow)
            blank=composite(gray,360,[])
            np.testing.assert_array_equal(blank,cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR))
            if t<4:
                np.testing.assert_array_equal(actual,blank)
            else:
                self.assertTrue(np.any(actual[:,:,2]>actual[:,:,1]))
                for x in (114,506):
                    sl=np.s_[210:255,x-54:x+54]
                    np.testing.assert_array_equal(actual[sl],blank[sl])
            self.assertEqual(len(gif_frame(actual)),640*360+1024)

    def test_variants(self):
        self.assertIs(texture(0),texture(0))
        self.assertFalse(np.array_equal(texture(0),texture(12)))
        other=Petals({**self.cfg,'windDirection':-1,'foregroundBlur':False,'size':.5})
        for a,b in zip(self.flow.motion(4),other.motion(4)):
            if a[0]>0:
                self.assertEqual(a[1]-b[1],12)
            self.assertNotEqual(a[2],b[2])
            self.assertAlmostEqual(a[4],b[4]*2)
        self.assertEqual(list(Petals({**self.cfg,'count':0}).motion(0)),[])
