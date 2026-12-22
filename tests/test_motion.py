"""Live motion checks. No movie renderer or encoder required."""
import unittest

import numpy as np

from src.ascii_art import Grid, SETTINGS, raster
from src.assembly import accelerator
from src.blink import Portrait
from src.gaze import Eye, IRISES, gaze_table
from src.motion import Motion, PERIOD, RATE, tracks


class LivingPortrait(unittest.TestCase):
    def test_camera_and_gaze(self):
        path = tracks(SETTINGS)
        self.assertFalse(path[:2*RATE,4:].any())
        self.assertTrue((path[4*RATE:9*RATE,4]>.8).all())
        self.assertLess(path[:,4].min(),-.4)
        self.assertTrue((np.abs(path[:,:3]) <= [5,10,np.deg2rad(.1501)]).all())
        self.assertTrue((path[:,3]>=0).all() and path[:,3].max()<=.01501)
        step = np.abs(np.diff(path,axis=0,append=path[:1]))
        self.assertTrue((step[:,:4].max(axis=0)<[.15,.25,.00006,.00008]).all())
        self.assertEqual(len(path),PERIOD*RATE)

    def test_control_easing_and_clock(self):
        motion = Motion(SETTINGS)
        motion.update(-1,1)
        self.assertEqual(motion.view,(0,0,0,1))
        motion.update(4,4)
        self.assertGreater(motion.look[0],19)
        motion.key('m',4)
        motion.key('g',4)
        motion.update(4.1,.1)
        self.assertGreater(motion.look[0],15)
        motion.update(6,1.9)
        self.assertEqual(motion.look,(0,0))
        self.assertEqual(motion.view,(0,0,0,1))
        motion.key('left',6)
        motion.update(6.6,.6)
        self.assertEqual(motion.look,(-24,0))
        motion.key('up',6.6)
        motion.update(6.6,0)
        self.assertEqual(motion.look,(-24,0))
        motion.update(7.4,.8)
        self.assertEqual(motion.look,(0,-9))
        motion.update(9,1.6)
        self.assertEqual(motion.look,(0,0))
        motion.restart()
        self.assertIsNone(motion.manual)
        self.assertFalse(motion.auto or motion.camera)

    def test_rigid_reflections_and_fixed_skin(self):
        photo = Portrait()
        for lid,iris in zip(photo.lids,IRISES):
            eye = Eye(lid,iris)
            np.testing.assert_array_equal(eye.move(0,0),eye.old)
            for dx,dy in ((-24,0),(24,0),(0,-9),(0,9)):
                moved = eye.move(dx,dy)
                fixed = (eye.y<eye.upper)|(eye.y>eye.lower)
                np.testing.assert_array_equal(moved[fixed],eye.old[fixed])
                # The bright reflected window moves with its surrounding texture.
                patch = eye.old[63:108,160:207]
                self.assertGreater(patch.max(),180)
                np.testing.assert_array_equal(moved[63+dy:108+dy,160+dx:207+dx],patch)

    def test_ink_matches_numpy(self):
        blit = accelerator()
        if blit is None:
            self.skipTest('Compiler unavailable')
        rng = np.random.default_rng(527)
        ink = rng.integers(0,1280,(98,304),dtype='uint16')
        for tw in [4,5,6,7,8,10]:
            th = round(1.75*tw)
            tiles = rng.integers(0,256,(1280,th,tw),dtype='uint8')
            expected = raster(ink,tiles)
            actual = np.empty_like(expected)
            blit.grid_ink(*ink.shape,tw,th,tiles,ink,actual)
            np.testing.assert_array_equal(actual,expected)

    def test_lid_occlusion(self):
        table = gaze_table(304)
        photo = Portrait()
        grid = Grid(304)
        for k in (0,18,30,42,48):
            base = grid.levels(photo.pose(k/48))
            self.assertIs(table.apply(base,k,(0,0)),base)
            result = table.apply(base,k,(22.5,-1.2))
            mask = np.zeros(base.size,bool)
            mask[table.index] = table.visibility[k]>0
            np.testing.assert_array_equal(result.ravel()[~mask],base.ravel()[~mask])
            if k==0:
                self.assertGreater(np.count_nonzero(result!=base),400)
            if k==48:
                np.testing.assert_array_equal(result,base)
