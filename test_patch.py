import random
import unittest
import ecology as E
import world as W
import souls
import wild
from intent import Reject

class Patch(unittest.TestCase):
    def setUp(self):
        self.w=W.create_world(92)
        self.z=wild.init(self.w)
        self.a,self.b=self.w['people'][:2]
        self.a['watched']=True

    def beast(self,key):
        return next(a for a in self.z['animals'] if a['id']==key)

    def test_flight(self):
        for k in ('风4','雷4'):
            a=self.beast(k)
            self.assertLess(a['hp'],self.beast('火1')['hp'])
            a.update(x=5,y=5)
            W._tiles(self.w)[5][6]=9
            E.approach(self.w,a,dict(x=8,y=5),random.Random(3))
            self.assertEqual(a['x'],6)

    def test_mixed(self):
        a=self.beast('火1')
        self.assertEqual(a['kind'],'火狐')
        for k in ('雷1','雷2'):E.bite(self.w,a,self.beast(k))
        self.assertEqual(a['kind'],'赤焰火狐')
        self.assertFalse(a['flying'],'混了雷的火狐三阶仍是走兽，不会凭空长翅膀')
        for k in ('雷3','雷4'):E.bite(self.w,a,self.beast(k))
        # 火+雷 两属性 → 混系顶点「炎雷兽」（地面）
        self.assertEqual(a['kind'],'炎雷兽')
        self.assertFalse(a['flying'])
        self.assertEqual(a['element'],'雷')

    def test_pack(self):
        self.w['speed']=10
        for i in (1,2):
            a=self.beast('水'+str(i))
            self.z['animals'].remove(a)
            E.family_loss(self.w,a,self.a,random.Random(2))
            wild.transfer(self.w,a['id'],self.a)
        leader=next(q for q in self.z['animals'] if q.get('vengeance'))
        self.assertEqual(leader['strength'],4)
        self.assertEqual(self.w['speed'],10)
        self.assertTrue(self.w['letters'][-1]['urgent'])
        self.assertEqual(len(self.z['spirits']),90)
        self.assertTrue(all(q in {a['id'] for a in self.z['animals']}|{'p1','mote'} for q in self.z['spirits'].values()))

    def test_mail(self):
        for pick in ('A','B',''):
            souls.event(self.w,self.a,'问','我该继续探矿，还是留下照顾家人？')
            e=self.w['letters'][-1]
            souls.guide(self.w,dict(id=e['id'],pick=pick))
            if pick:self.assertEqual(self.a.pop('guidance'),e['options'][pick=='B'])
            else:self.assertIn('我决定',self.a['plan'])
        souls.event(self.w,self.a,'问','我该怎么办？')
        self.w.update(mode='faith',faith_pool=2)
        reply=dict(id=self.w['letters'][-1]['id'],dream=True,answer='先救人')
        with self.assertRaises(Reject):souls.guide(self.w,reply)
        self.w['faith_pool']=8
        with self.assertRaises(Reject):souls.guide(self.w,reply)
        self.assertEqual(self.w['faith_pool'],8)

    def test_mandate(self):
        with self.assertRaises(Reject):souls.empower(self.w,dict(id='p2',right='赈粮'))
        self.b['hunger']=90
        souls.empower(self.w,dict(id='p1',right='赈粮'))
        for d in (2,3):souls.act_for_god(self.w,self.a,d)
        self.assertEqual(self.b['hunger'],55)
        souls.empower(self.w,dict(id='p1',right=''))
        souls.act_for_god(self.w,self.a,35)
        self.assertEqual(self.b['hunger'],55)