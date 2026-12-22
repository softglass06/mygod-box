import unittest
import world as W
import regions
import legacy
import wild
import town
from collections import Counter


class FiveRegions(unittest.TestCase):
    def make(self,name,seed=81):
        w=W.create_world(seed)
        town.init(w,dict(size=80))
        legacy.setup(w,dict(region=name,groups=2))
        return w

    def test_birth(self):
        for name in regions.CENTRES:
            w=self.make(name)
            cx,cy=W.camp(w)
            self.assertEqual(regions.region(w['map'],cx,cy),name)
            self.assertTrue(all(abs(p['x']-cx)+abs(p['y']-cy)<10 for p in w['people']))
            self.assertTrue(w['forage_spots'])
            for _ in range(50):W.advance_day(w)
            self.assertTrue(W.alive_people(w))

    def test_habitat(self):
        w=self.make('中州')
        m=w['map']
        tiles={k:Counter() for k in regions.CENTRES}
        for y,row in enumerate(m['tiles']):
            for x,t in enumerate(row):tiles[regions.region(m,x,y)][t]+=1
        for zone,t in [('北原',11),('东海',1),('西漠',12),('南疆',3),('中州',0)]:
            self.assertEqual(tiles[zone].most_common(1)[0][0],t)
        self.assertGreater(tiles['西漠'][13],0)
        self.assertGreater(tiles['南疆'][9],0)
        beasts=[a for a in wild.init(w)['animals'] if a.get('species')]
        self.assertGreater(sum(regions.region(m,a['x'],a['y'])==a['preferred'] for a in beasts),len(beasts)*.7)

    def test_grave_corridor(self):
        w={'map':dict(w=3,h=1,tiles=[[0,8,0]])}
        self.assertEqual(W.walking_path(w,(0,0),(2,0)),[[1,0],[2,0]])
