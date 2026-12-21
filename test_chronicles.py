import json
import random
import unittest
import beastfolk as B
import chronicles as C
import world as W
import wild

class Diplomacy(unittest.TestCase):
    def setUp(self):
        w=self.w=W.create_world(31)
        z=self.z=wild.init(w)
        self.p=w['people'][0]
        self.kin=[a for a in z['animals'] if a.get('pack')=='火狐0']
        self.a=self.kin[0]
        self.c=z.setdefault('clans',{})['火狐0']=dict(days=60,arts=['火'])
        self.a.update(x=40,y=32)
        B.awaken(w,self.a,60)
        w['day']=60
        B.council(w,'火狐0',self.c,self.kin,[],60)
        self.c['stores']=20

    def test_no_remote_discovery(self):
        w,c,p,a=self.w,self.c,self.p,self.a
        p.update(x=1,y=1)
        for i in self.kin:i.update(x=40,y=32)
        c.update(trust=-8,policy='探路')
        B.council(w,'火狐0',c,self.kin,[p],75)
        self.assertFalse(c['relations']['known'])
        self.assertFalse(c['war'])
        self.assertFalse(C.copies(w))
        other=json.loads(json.dumps(w))
        other['people'][0].update(x=75,y=1)
        for world in (w,other):
            B.step(world,[b for b in world['wild']['animals'] if b.get('species')],78,random.Random(0))
        self.assertEqual(self.z['animals'],other['wild']['animals'])

    def test_both_can_declare(self):
        w,c,p,a=self.w,self.c,self.p,self.a
        C.meet(w,c,p,a,60)
        c.update(words=2,trust=0)
        c['relations']['human']=-6
        self.assertTrue(C.diplomacy(w,c,a,self.kin,[p],p,75))
        self.assertEqual(c['relations']['initiator'],'人族')
        c.update(war=False,trust=-8)
        c['relations']['human']=0
        self.assertTrue(C.diplomacy(w,c,a,self.kin,[p],p,90))
        self.assertEqual(c['relations']['initiator'],'兽族')

    def test_fractional_front(self):
        w,c,p=self.w,self.c,self.p
        c.update(war=60,enemy=p['id'])
        c['relations'].update(known=True,initiator='人族',front=[32.5,16.25])
        wild.step(w,61,set())
        self.assertEqual(p['speech']['kind'],'出征')

    def test_memory_and_limits(self):
        w,c,p,a=self.w,self.c,self.p,self.a
        e=C.remember(w,c,p,'抢粮','四份肉','救荒','劫掠',-1,-2)
        heir=w['people'][1]
        for d in range(240,3001,60):C.retell(w,c,d,[heir],self.kin[1:])
        self.assertEqual(e['fact'],'四份肉')
        self.assertGreater(len(e['versions']['human']),2)
        self.assertLess(C.attitudes(c)[0],-1)
        self.assertNotEqual(e['versions']['human'][0]['text'],e['versions']['beast'][0]['text'])
        self.assertTrue(any('长者' in x['text'] for x in heir['journal']))
        self.assertEqual(C.copies(json.loads(json.dumps(w))),C.copies(w))
        w['visit']={'id':heir['id']}
        self.assertNotIn('fact',C.copies(w)[0])
        self.assertNotIn('versions',C.copies(w)[0])
        self.assertNotIn('劫掠',str(C.copies(w)))

    def test_treaty_and_correction(self):
        w,c,a,p=self.w,self.c,self.a,self.p
        a.update(x=p['x'],y=p['y'])
        c.update(words=2,trust=5)
        e=C.remember(w,c,p,'贸易','成交','换肉','换木',4,1)
        self.assertTrue(C.diplomacy(w,c,a,self.kin,[p],p,75))
        self.assertTrue(B.protected(self.z,a,100))
        self.assertEqual(c['relations']['pact'],375)
        c.update(peace=800,trust=-5)
        e['versions']['beast'].append(dict(day=400,text='祖训',score=3))
        self.assertTrue(C.diplomacy(w,c,a,self.kin,[p],p,435))
        self.assertFalse(c['war'])
        self.assertEqual(w['annals'][-1]['kind'],'校史')
