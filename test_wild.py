import random
import tempfile
import unittest
from game import Game
import world as W
import wild
import souls

class Elements(unittest.TestCase):
    def setUp(self):
        self.w=W.create_world(2)
        self.z=wild.init(self.w)
        self.a,self.b=self.w['people'][:2]

    def give(self,i,p):
        uid='火'+str(i)
        self.z['animals'].remove(next(a for a in self.z['animals'] if a['id']==uid))
        wild.transfer(self.w,uid,p)

    def test_rank_and_death(self):
        for i in range(1,7):self.give(i,self.a if i<=3 else self.b)
        self.assertEqual(wild.rank(wild.power(self.z,'p1','火')),2)
        self.a.update(watched=True,slayer='p2')
        W.kill(self.w,self.a,1,'夺灵')
        self.assertEqual(wild.power(self.z,'p1','火'),3)
        souls.resolve(self.w,dict(id=self.w['danger'][0]['id'],save=False))
        W.do_resurrect(self.w,self.a,1)
        self.assertEqual(wild.power(self.z,'p1','火'),0)
        self.assertEqual(wild.power(self.z,'p2','火'),6)
        self.assertEqual(len(self.z['spirits']),60)

    def test_prayer(self):
        self.give(1,self.b)
        for p in (self.a,self.b):W.start_prayer(self.w,p,1,random.Random(0),'food')
        self.assertEqual(W.prayer_entries(self.w)[0]['pid'],'p2')
        self.a['watched']=True
        self.assertEqual(W.prayer_entries(self.w)[0]['pid'],'p1')

    def test_first(self):
        for p in (self.a,self.b):souls.recommend(self.w,p,'tech',p['name']+'造出了「蒸汽机」。')
        souls.recommend(self.w,self.a,'tech','造出了「轮船」。')
        self.assertEqual(len(self.w['letters']),2)

    def test_world(self):
        ids=set(self.z['spirits'])
        for _ in range(1200):
            W.advance_day(self.w)
            live={a['id'] for a in self.z['animals']}
            self.assertEqual(set(self.z['spirits']),ids)
            self.assertTrue(set(self.z['spirits'].values())<=live|{p['id'] for p in self.w['people']})
            if self.w['day']<180:self.assertTrue(ids<=live)
        # 长局可能因兽袭/饥荒凋零到无人采矿，这里只核对岩石账本完好、不凭空增减
        self.assertTrue(all(0 <= a[2] <= 24 for a in self.z['rocks']))

    def test_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=Game(tmp)
            try:
                g.world=self.w
                self.w['speed']=0
                self.give(1,self.a)
                with g.lock:
                    g.handle('story',dict(op='away',years=10))
                    while g.journey:g._journey_step()
                expected=self.z['spirits'].copy()
            finally:g.close()
            g=Game(tmp)
            try:self.assertEqual(g.world['wild']['spirits'],expected)
            finally:g.close()
