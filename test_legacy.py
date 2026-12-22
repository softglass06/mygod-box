import random
import unittest
import json
import legacy as L
import world as W
import town

class LegacyTests(unittest.TestCase):
    def make(self,**opts):
        w=W.create_world(12)
        town.init(w,opts)
        L.setup(w,opts)
        return w

    def test_maps(self):
        for size in (80,160,320,640):
            w=self.make(size=size)
            rows=W._tiles(w)
            self.assertEqual(len(rows),size*3//5)
            self.assertTrue(all(len(row)==size for row in rows))
            self.assertTrue(any(1 in row for row in rows))
            self.assertTrue(W.walkable(w,21,12))
            self.assertFalse(any(5 in row for row in rows))

    def test_terrain_seed(self):
        def tiles(seed):
            w=W.create_world(seed)
            L.setup(w,{})
            return W._tiles(w)
        self.assertEqual(tiles(3),tiles(3))
        waters={tuple(x for x,v in enumerate(tiles(i)[11]) if v==1) for i in range(12)}
        self.assertGreater(len(waters),4)

    def test_empty(self):
        w=self.make(count=0)
        w['stockpile']=600
        W.do_harvest(w,1)
        self.assertGreater(w['stockpile'],600)
        for _ in range(300):W.advance_day(w)
        self.assertEqual(w['stockpile'],0)
        self.assertEqual(W.snapshot(W.upgrade(json.loads(json.dumps(w))))['people'],[])

    def test_kin(self):
        w=self.make()
        a,b=w['people'][:2]
        kids=[W.spawn_child(w,a,b,1,random.Random(i)) for i in range(2)]
        self.assertFalse(L.allowed(w,*kids))
        self.assertFalse(L.allowed(w,a,kids[0]))
        for option in ('free','risk'):
            w['legacy']['kin']=option
            self.assertTrue(L.allowed(w,*kids))

    def test_inheritance_and_school(self):
        w=self.make()
        a,b=w['people'][:2]
        p=W.spawn_child(w,a,b,1,random.Random(2))
        w['day']=481
        a['tools']=3
        W.kill(w,a,481,'测试',confirmed=True)
        W.kill(w,b,481,'测试',confirmed=True)
        L.daily(w,481,random.Random(3),W.alive_people(w))
        self.assertIn('master',p)
        self.assertIn('guardian',p)
        self.assertGreater(p['tools'],0)

    def test_farm(self):
        w=self.make(pace=0)
        w['legacy']['progress']=31
        W.advance_day(w)
        w['day']=61
        L.daily(w,61,random.Random(3),W.alive_people(w))
        self.assertTrue(w['legacy']['fields'][0]['sown'])
        for _ in range(30):W.advance_day(w)
        self.assertGreater(w['legacy']['harvest'],0)
        self.assertEqual(L.summary(w)['season'],'秋')
        self.assertFalse(w['steam']['inventions'])

    def test_grandchildren(self):
        w=self.make(groups=2)
        for _ in range(60*55):W.advance_day(w)
        self.assertTrue(any(any(W.by_id(w,i).get('parents') for i in p.get('parents',[])) for p in w['people']))
        self.assertTrue(any(p.get('master') for p in w['people']))
        self.assertGreater(len(W.alive_people(w)),4)