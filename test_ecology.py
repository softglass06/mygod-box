import random
import unittest
import world as W
import wild
import town
import ecology as E
import souls

class Ecology(unittest.TestCase):
    def setUp(self):
        self.w=W.create_world(31)
        self.z=wild.init(self.w)
        self.a,self.b=self.w['people'][:2]
        self.r=random.Random(9)

    def beast(self,uid):
        return next(a for a in self.z['animals'] if a['id']==uid)

    def take(self,uid,p):
        self.z['animals'].remove(self.beast(uid))
        wild.transfer(self.w,uid,p)

    def test_clan_teaching(self):
        beasts=[a for a in self.z['animals'] if a.get('species')]
        before=dict(self.z['spirits'])
        for d in range(15,61,15):E.learn(self.w,beasts,d)
        for a in beasts:self.assertIn(a['element'],E.arts(self.z,a))
        a=self.beast('水1')
        a['hp']-=1
        E.learn(self.w,beasts,75)
        self.assertEqual(a['hp'],a['maxHp'])
        self.assertEqual(before,self.z['spirits'])

    def test_highlights(self):
        self.w['speed']=3
        souls.spotlight(self.w,self.a,'首创','发现新种')
        self.assertEqual(self.w['speed'],3)
        e=self.w['letters'][-1]
        souls.guide(self.w,e)
        W.upgrade(self.w)
        self.assertTrue(any(x['id']==e['id'] for x in self.w['archive']))
        souls.spotlight(self.w,self.a,'围攻','群兽来袭')
        self.assertEqual(self.w['speed'],3)
        self.assertTrue(self.w['letters'][-1]['urgent'])

    def test_distribution(self):
        for width in [80,160,320,640]:
            w=W.create_world(9)
            town.init(w,dict(size=width))
            z=wild.init(w)
            beasts=[a for a in z['animals'] if a.get('species')]
            self.assertEqual(len(beasts),len(z['spirits']))
            self.assertEqual(len({(int(a['x']>=width/2),int(a['y']>=width*.3)) for a in beasts}),4)
            self.assertTrue(all(W.walkable(w,a['x'],a['y']) for a in beasts))

    def test_species_forms_and_flight(self):
        wolf=self.beast('风1')
        self.assertEqual(wolf['kind'],'风狼')
        self.assertFalse(wolf['flying'],'风狼是走兽，不该因为风元素就飞成鸟')
        bird=self.beast('风4')
        self.assertEqual(bird['kind'],'风鸟')
        self.assertTrue(bird['flying'])
        self.assertEqual(self.beast('雷1')['kind'],'雷狼')
        self.assertFalse(self.beast('雷1')['flying'])
        self.assertTrue(self.beast('雷4')['flying'])
        for uid in ['风2','风3']:E.bite(self.w,wolf,self.beast(uid))
        self.assertEqual(wolf['kind'],'巨风狼')
        self.assertFalse(wolf['flying'])
        for uid in ['风4','风5']:E.bite(self.w,wolf,self.beast(uid))
        self.assertEqual(wolf['kind'],'裂空风龙')
        self.assertTrue(wolf['flying'])
        kinds={a['kind'] for a in self.z['animals'] if a.get('species')}
        for k in kinds:
            if k.endswith('鸟') or k in ('土枭',):self.assertNotIn('狼',k)

    def test_mixed_wind_thunder_apex(self):
        a=self.beast('雷5')
        self.assertEqual(a['kind'],'雷狼')
        for uid in ['风1','风2','风3','风4']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['strength'],5)
        self.assertEqual(a['kind'],'风雷隼')
        self.assertTrue(a['flying'])

    def test_evolve_and_air(self):
        for e,kind in [('火','火凤凰'),('风','裂空风龙')]:
            a=self.beast(e+'1')
            for uid in [e+'2',e+'3',e+'4',e+'5']:E.bite(self.w,a,self.beast(uid))
            self.assertTrue(a['flying'])
            self.assertEqual(a['kind'],kind)
            self.z['hunt']=dict(target=a['id'],party=['p1','p2'],until=300)
            wild.step(self.w,200,set())
            self.assertNotIn('hunt',self.z)
            self.assertEqual(a['strength'],5)
        E.bite(self.w,a,self.beast('火1'))
        self.assertEqual(a['strength'],10)
        self.assertEqual(len(self.z['spirits']),60)

    def test_real_lesson(self):
        self.take('火1',self.a)
        self.assertNotIn('lesson',self.z)
        self.take('水1',self.a)
        self.assertIn(self.a['name'],self.z['lesson']['text'])
        self.assertEqual(E.rank(self.z,self.a,'水'),0)
        busy=set()
        E.daily(self.w,2,busy,W.alive_people(self.w))
        self.assertIn('p1',busy)

    def test_siege_rescue(self):
        self.take('风1',self.a)
        self.z['losses']['风狼']=3
        self.a['watched']=True
        for a in self.z['animals']:
            if a.get('species'):a.update(x=self.a['x'],y=self.a['y'])
        E.ecology(self.w,180,self.r)
        self.assertTrue(self.w['danger'])
        souls.resolve(self.w,dict(id=self.w['danger'][0]['id'],save=True))
        self.assertEqual(self.z['spirits']['风1'],'p1')
        self.assertNotIn('beastKiller',self.a)

    def test_beast_inherits(self):
        self.take('火1',self.a)
        self.a['beastKiller']='雷1'
        W.kill(self.w,self.a,1,'围攻')
        self.assertEqual(self.z['spirits']['火1'],'雷1')
        W.do_resurrect(self.w,self.a,1)
        self.assertEqual(self.beast('雷1')['strength'],2)

    def test_meat(self):
        before=W.forage_gain(self.w,self.a,1)
        for i in range(1,32):E.daily(self.w,i,set(),[self.a])
        self.assertLess(W.forage_gain(self.w,self.a,32),before)
        self.z['meat']=1
        E.daily(self.w,32,set(),[self.a])
        self.assertEqual(self.a['meatDays'],0)
        self.assertEqual(self.z['meat'],0)

    def test_plant(self):
        x,y=next((x,y) for x in range(10,30) for y in range(5,20)
                 if W.tile_at(self.w,x,y)==0 and W.walkable(self.w,x-1,y)
                 and not town.taken(self.w,x,y) and not any(a[:2]==[x,y] for a in self.z['rocks']))
        self.a.update(x=x-1,y=y)
        self.z['stumps']=[[x,y,1]]
        wild.step(self.w,222,set())
        self.assertEqual(W.tile_at(self.w,x,y),0)
        self.z['planting']=[x,y]
        E.plant(self.w,[self.a],set(),223)
        self.assertEqual(W.tile_at(self.w,x,y),3)

    def test_earth(self):
        for i in range(1,6):self.take('土'+str(i),self.a)
        self.w['town']['stone']=5
        n=sum(row.count(9) for row in W._tiles(self.w))
        E.daily(self.w,180,set(),[self.a])
        self.assertEqual(self.z['gold'],1)
        self.assertGreater(sum(row.count(9) for row in W._tiles(self.w)),n)
