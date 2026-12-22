from pathlib import Path
import hashlib
import json
import unittest
from unittest.mock import patch
import cv2
import numpy as np

import main
from src.ascii_art import Grid, atlas, adjust, raster, SETTINGS
from src.blink import PHOTO, ROOT, Portrait, detect_irises
from src.exporter import blink, Movie, schedule


class PortraitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points = json.loads((ROOT/'config/landmarks.json').read_text())
        cls.portrait = Portrait(cls.points)

    def test_source(self):
        self.assertEqual(hashlib.sha256(PHOTO.read_bytes()).hexdigest(),
                         'b217541e60e577bf6bd87be92f0ba07f55f71368b46f1ab9ab0366e261a48d6d')
        g = self.portrait.gray
        self.assertEqual(g.shape,(900,1600))
        self.assertTrue(np.array_equal(self.portrait.pose(0),g))
        centers = detect_irises(g)
        self.assertEqual(len(centers),2)
        for circle,x in zip(centers,[305,1255]):
            self.assertLess(abs(circle[0]-x),10)
            self.assertLess(abs(circle[1]-560),12)

    def test_blink_locality(self):
        p=self.portrait
        for amount in [.1,.35,.58,.9,1]:
            diff=p.gray!=p.pose(amount)
            for lid in p.lids:
                roi=diff[lid.region]
                self.assertFalse(roi[lid.y<=lid.fold].any())
                self.assertFalse(roi[lid.y>=lid.lower+58].any())
                self.assertTrue(roi.any())
                roi[:]=False
            self.assertFalse(diff.any())

    def test_iris_and_brow(self):
        p=self.portrait
        for x in [305,1255]:
            self.assertTrue(np.array_equal(p.pose(.5)[605:630,x-30:x+30],p.gray[605:630,x-30:x+30]))
            self.assertTrue(np.array_equal(p.pose(1)[:405],p.gray[:405]))
            self.assertGreater(abs(int(p.pose(1)[580,x])-int(p.gray[580,x])),20)

    def test_blink_clock(self):
        values = np.array([blink(t/60,2.3) for t in range(139)])
        self.assertEqual(values[0],0)
        self.assertEqual(values[-1],0)
        self.assertTrue(np.allclose(values[54:67],1))
        self.assertTrue(np.all(np.diff(values[:55])>0))
        self.assertTrue(np.all(np.diff(values[66:])<0))
        self.assertLess(max(abs(np.diff(values))),.03)
        self.assertAlmostEqual(values[27],.5)
        self.assertAlmostEqual(values[102],.5)

    def test_intervals(self):
        for fps in [50,60]:
            events=schedule(15,SETTINGS,fps)
            self.assertEqual(len(events),2)
            self.assertTrue(5<=events[0][0]<=7)
            self.assertTrue(all(d==2.3 for _,d in events))
            self.assertLessEqual(sum(events[-1]),15)
            gaps=np.diff([t for t,_ in events]+[15+events[0][0]])-2.3
            self.assertTrue(all(5<=gap<=7 for gap in gaps))
            self.assertGreater(np.ptp(gaps),0)
        self.assertEqual(schedule(6,SETTINGS),[])
        self.assertEqual(schedule(15,{**SETTINGS,'auto':False}),[])
        self.assertEqual(schedule(20,{**SETTINGS,'interval':7,'variation':0,'duration':3}),
                         [(7,3),(17,3)])

    def test_stable_characters(self):
        grid=Grid(304)
        original=grid.levels(self.portrait.gray)
        for amount in [.25,.5,.75,1]:
            other=grid.levels(self.portrait.pose(amount))
            self.assertTrue(np.array_equal(original[:43],other[:43]))
            self.assertTrue(np.array_equal(original[:,110:184],other[:,110:184]))

    def test_loop_boundary(self):
        movie=Movie(720,404,220,15,{**SETTINGS,'intro':False})
        self.assertLess(cv2.absdiff(movie.frame(0),movie.frame(15)).mean(),.01)

    def test_calibration(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=ROOT/'tests') as folder:
            file=Path(folder)/'custom.json'
            with patch.object(main,'CUSTOM',file):
                main.save_points(self.points)
                self.assertEqual(json.loads(file.read_text()),self.points)
                self.assertRaises(ValueError,main.save_points,[[1,2]])

    def test_ascii(self):
        g=Grid(280)
        a=adjust(g.levels(self.portrait.gray),SETTINGS)
        tiles,chars=atlas()
        self.assertTrue(''.join(chars).isascii())
        self.assertEqual(len(set(chars))>20,True)
        self.assertEqual(raster(a,tiles).shape,(90*14,280*8))
        self.assertFalse(tiles[0].any())
        self.assertGreater(np.corrcoef(a.flatten(),tiles.mean(axis=(1,2))[a].flatten())[0,1],.99)
