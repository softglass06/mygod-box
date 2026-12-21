import unittest
import world as W
import souls


class CompactTest(unittest.TestCase):
    def setUp(self):
        self.w=W.create_world(31,'free',['甲','乙','丙','丁'])
        self.p,self.q=self.w['people'][:2]

    def test_bridge_and_reroute(self):
        tiles=[[0]*9 for _ in range(10)]
        for row in tiles:row[4]=1
        tiles[8][4]=10
        self.w['map']=dict(w=9,h=10,tiles=tiles)
        self.p.update(x=2,y=2)
        W.set_go(self.p,'wander',6,2)
        W.move_toward(self.w,self.p,None)
        tiles[8][4]=1
        tiles[9][4]=10
        crossed=False
        for _ in range(45):
            W.move_toward(self.w,self.p,None)
            x,y=round(self.p['x']),round(self.p['y'])
            self.assertTrue(W.walkable(self.w,x,y))
            crossed |= (x,y)==(4,9)
        self.assertTrue(crossed)
        self.assertEqual((x,y),(6,2))
        tiles[9][4]=1
        W.set_go(self.p,'wander',2,2)
        W.move_toward(self.w,self.p,None)
        self.assertEqual(self.p['state'],'idle')
        self.assertGreater(self.p['_blocked'][2],self.w['day'])

    def test_conflicting_feelings(self):
        r=self.p['rel'][self.q['id']]
        r.update(love=60,hate=40)
        for kind in ('憎恨','恐惧','情感'):
            W.apply_twist(self.w,self.p,self.q,kind,1)
            self.assertGreaterEqual(r['love'],60)
            self.assertGreaterEqual(r['hate'],40)
            W.release_twist(self.w,self.p)
            self.assertEqual((r['love'],r['hate']),(60,40))

    def test_independent_messenger(self):
        self.p['watched']=False
        self.q['hunger']=88
        souls.empower(self.w,dict(id=self.p['id'],right='神使'))
        souls.act_for_god(self.w,self.p,5)
        self.assertEqual(self.q['hunger'],53)
