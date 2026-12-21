import unittest, tempfile, random
import world as W
import souls, town, mortal
from game import Game
from intent import Reject

class Lives(unittest.TestCase):
    def setUp(self):
        self.w=w=W.create_world(31,'faith',list('abcd'))
        self.a,self.b,self.c,self.d=w['people']

    def test_memory_marriage(self):
        w=self.w
        child=W.spawn_child(w,self.a,self.b,1,random.Random(1))
        W.apply_twist(w,self.b,self.c,'情感',1)
        line=souls.reply(w,self.b,'你丈夫和孩子呢？')
        self.assertIn('a是我的丈夫',line)
        self.assertIn(child['name'],line)
        self.assertIn('c',line)
        W.apply_twist(w,self.b,self.c,'意志',1)
        self.assertIn('曾是伴侣',souls.reply(w,self.b,'你丈夫呢？'))

    def test_meeting(self):
        w,p,q=self.w,self.b,self.c
        p.update(x=2,y=2)
        q.update(x=6,y=6)
        souls.suggest(w,dict(id=p['id'],target=q['id'],words='他笑起来很美',repeat=True,strong=True))
        self.assertEqual(w['faith_pool'],17)
        souls.daily(w,1)
        self.assertNotIn('impression',p)
        p.update(x=6,y=5)
        old=p['rel'][q['id']]['love']
        souls.daily(w,2)
        self.assertGreater(p['rel'][q['id']]['love'],old)
        self.assertIn('笑起来',W.local_thought(w,p)['thought'])
        self.assertEqual(p['partner'],'p1')
        self.assertEqual(p['ideas'][0]['remaining'],3)

    def test_death_queue(self):
        w=self.w
        w['speed']=10
        for p in (self.a,self.b):
            p['watched']=True
            W.kill(w,p,1,'意外离世')
        W.advance_day(w)
        self.assertEqual((w['day'],w['speed']),(1,0))
        souls.resolve(w,dict(id=w['danger'][0]['id'],save=True))
        W.kill(w,self.a,1,'意外离世')
        self.assertEqual(len(w['danger']),1)
        souls.resolve(w,dict(id=w['danger'][0]['id'],save=False))
        self.assertIn('b',self.b['epitaph'])
        self.assertFalse(self.b['alive'])
        for _ in range(5):W.advance_day(w)
        self.assertTrue(any(e['kind']=='谢' for e in w['letters']))
        if self.a.get('gratitude'):
            W.answer_prayer(w,self.a)
            W.advance_day(w)
        self.assertTrue(any(pr['kind']=='thanks' for pr in w['prayers']))

    def test_guidance(self):
        w,p=self.w,self.a
        p.update(watched=True,faith=0,abilities=['医术','静心'],ability_src={'医术':'赐','静心':'悟'})
        souls.daily(w,30)
        self.assertNotIn('问',[e['kind'] for e in w['letters']])
        self.assertIn('医术',p['abilities'])
        souls.guide(w,dict(id=next(e['id'] for e in w['letters'] if e['kind']=='异心'),punish=True))
        self.assertEqual(p['abilities'],['静心'])

    def test_village(self):
        w=W.create_world(1)
        for _ in range(400):W.advance_day(w)
        t=town.view(w)
        self.assertEqual({a['kind'] for a in t['sites'] if a['hp']},set(town.COST))
        self.assertTrue(any(p.get('mined') for p in w['people']))
        self.assertTrue(any(p.get('cuts') for p in w['people']))
        self.assertEqual({'图书馆','教堂'},{b['kind'] for b in t['books']})
        for i,j in next(a for a in t['sites'] if a['kind']=='木桥')['cells']:
            self.assertTrue(W.walkable(w,i,j))
        self.assertTrue(any(e['kind']=='大事' for e in w['letters']))

    def test_wonder(self):
        w=self.w
        town.build(w,dict(kind='教堂',wonder=True))
        self.assertEqual(w['faith_pool'],13)
        town.damage(w)
        town.damage(w)
        self.assertEqual(w['town']['sites'][0]['hp'],3)
        with self.assertRaises(Reject):town.build(w,dict(kind='工坊',wonder=True))

    def test_load_crisis(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=Game(tmp)
            try:
                g.ai.enabled=False
                g.handle('start',dict(mode='free',fate='strangers',size=160))
                g.handle('speed',dict(value=0))
                self.assertFalse(g.world['people'][0]['partner'])
                g.handle('watch',dict(id='p1',aware=False))
                g.handle('watch',dict(id='p1'))
                g.handle('watch',dict(id='p1',aware=True))
                W.kill(g.world,g.world['people'][0],1,'意外离世')
                g._save()
                g._load()
                s=g.state()
                self.assertTrue(s['people'][0]['awareWatch'])
                self.assertEqual(s['map']['w'],160)
                with self.assertRaises(Reject):g.handle('speed',dict(value=10))
                g.handle('story',dict(op='rescue',id=s['danger'][0]['id'],save=True))
                self.assertEqual(g.state()['speed'],0)
            finally:g.close()
