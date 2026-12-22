import unittest
import json
import random
import world as W
import wild
import beastfolk as B

class Beastfolk(unittest.TestCase):
    def setUp(self):
        self.w=w=W.create_world(31)
        self.z=z=wild.init(w)
        self.kin=[a for a in z['animals'] if a.get('pack')=='火狐0']
        self.a=self.kin[0]
        self.p=W.alive_people(w)[0]
        self.c=z.setdefault('clans',{})['火狐0']=dict(days=60,arts=['火'])
        B.awaken(w,self.a,60)
        self.a['strength']=3
        self.a.update(x=self.p['x'],y=self.p['y'])
        self.turn(60,[])

    def turn(self,d,people):
        self.w['day']=d
        B.council(self.w,'火狐0',self.c,self.kin,people,d)

    def test_isolated_settlement(self):
        self.turn(75,[])
        self.assertEqual(self.c['level'],1)
        for d in range(90,661,15):self.turn(d,[])
        self.assertEqual(self.c['level'],3)
        self.assertIsNone(self.c['contact'])
        self.assertTrue(self.c['path'])
        saved=W.upgrade(json.loads(json.dumps(self.w)))
        self.assertEqual(saved['wild']['clans']['火狐0']['memory'],self.c['memory'])

    def test_language_learning_and_barter(self):
        w,c,a,p=self.w,self.c,self.a,self.p
        w.update(stockpile=50,wood=14)
        for d in (75,90,105):B.contact(w,c,a,p,d)
        self.assertEqual(c['words'],2)
        self.assertEqual(c['craft'],'储粮')
        self.assertIn('熏肉',p['beastLore'])
        total=c['stores']+self.z['meat']
        B.contact(w,c,a,p,120)
        self.assertEqual(c['deals'],1)
        self.assertEqual(c['stores']+self.z['meat'],total)
        self.assertEqual(c['timber']+w['wood'],14)
        B.contact(w,c,a,p,135)
        self.assertEqual(w['wood'],12)
        self.assertTrue(B.protected(self.z,a,120))

    def test_grain_raid_war_and_truce(self):
        w,c,a,p=self.w,self.c,self.a,self.p
        w['stockpile']=0
        c.update(words=2,stores=20)
        a['mind']['traits']=[0,0,2]
        B.contact(w,c,a,p,75)
        self.assertEqual(w['stockpile'],4)
        before=w['speed']
        self.turn(90,[p])
        self.assertEqual(c['war'],90)
        self.assertEqual(w['speed'],before)
        for q in self.kin:q.update(x=p['x'],y=p['y'])
        self.turn(105,[p])
        self.assertEqual(w['stockpile'],0)
        self.turn(150,[p])
        self.assertFalse(c['war'])
        self.assertTrue(B.protected(self.z,a,151))

    def test_experience_can_change_direction(self):
        m=self.a['mind']
        born=list(m['born'])
        m['traits']=[1,-1,3]
        self.turn(120,[])
        self.assertEqual(self.c['path'],'战团')
        for _ in range(3):B.change(self.a,'经历战乱',(0,2,-2))
        self.turn(180,[])
        self.assertEqual(self.c['path'],'共济')
        self.assertEqual(m['born'],born)
