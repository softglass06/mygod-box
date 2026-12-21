import unittest
from unittest.mock import Mock
import world as W
import wild
import defense as D

class Defense(unittest.TestCase):
    def setUp(self):
        self.w=w=W.create_world(31)
        self.z=z=wild.init(w)
        self.a=next(a for a in z['animals'] if a.get('species') and not a['flying'])
        self.p=w['people'][0]
        self.a.update(x=21,y=12)
        self.p.update(x=21,y=12)
        z['raiders']=[self.a['id']]
        w.update(stockpile=100,wood=5)
        w['logging']=dict(pid=self.p['id'])

    def test_protect(self):
        w,z=self.w,self.z
        child=w['people'][-1]
        child.update(born_day=w['day']-120,x=21,y=12,parents=[self.p['id']])
        busy=D.mobilize(w,1)
        self.assertNotIn('logging',w)
        self.assertEqual(len(busy),len(w['people']))
        self.assertEqual(child['escort'],self.p['id'])
        self.assertIs(D.protect(w,child),self.p)
        self.assertEqual(w['wood'],4)
        self.assertTrue(any(p.get('militia')=='投矛手' for p in w['people']))
        z['raiders']=[]
        self.assertFalse(D.mobilize(w,2))
        self.assertNotIn('duty',child)

    def test_shot(self):
        w,z,a,p=self.w,self.z,self.a,self.p
        p['militia']='投矛手'
        z['spears']=3
        a.update(strength=3,hp=2)
        rng=Mock()
        rng.random.return_value=0
        D.shoot(w,p,a,1,rng)
        self.assertEqual(a['hp'],1)
        D.shoot(w,p,a,2,rng)
        self.assertEqual(z['spears'],2)
        D.shoot(w,p,a,4,rng)
        self.assertNotIn(a,z['animals'])
        self.assertEqual(z['spirits'][a['id']],p['id'])
        self.assertTrue(any(f['kind']=='击杀' for f in w['fx']))

    def test_archer(self):
        self.a['flying']=True
        self.z['spears']=1
        self.p['militia']='投矛手'
        D.shoot(self.w,self.p,self.a,1,None)
        self.assertEqual(self.z['spears'],1)
        self.z['bows']=True
        D.mobilize(self.w,2)
        self.assertTrue(any(p.get('militia')=='弓箭手' for p in self.w['people']))
