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
            self.assertEqual(len(beasts)+len(z['motes']),len(z['spirits']))
            self.assertEqual(len([k for k,v in z['spirits'].items() if v=='mote']),len(z['motes']))
            self.assertGreater(len(z['motes']),0,'应有一部分无主特性散落在地图上')
            self.assertGreater(len(beasts),60,'特性总量应比旧版多投一些')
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
        # 风狼一路走到五份仍是狼王，不会变成鸟或龙
        for uid in ['风4','风5']:E.bite(self.w,wolf,self.beast(uid))
        self.assertEqual(wolf['kind'],'苍风狼王')
        self.assertFalse(wolf['flying'])
        # 火狐不能进化成凤凰：走的是九尾炎狐
        fox=self.beast('火1')
        for uid in ['火2','火3','火4','火5']:E.bite(self.w,fox,self.beast(uid))
        self.assertEqual(fox['kind'],'九尾炎狐')
        self.assertFalse(fox['flying'])
        # 火鸟五份才是凤凰
        firebird=self.beast('火8')
        self.assertEqual(firebird['kind'],'火鸟')
        for uid in ['火6','火7','火9','火10']:E.bite(self.w,firebird,self.beast(uid))
        self.assertEqual(firebird['kind'],'火凤凰')
        self.assertTrue(firebird['flying'])

    def test_all_ten_mixed_apexes(self):
        self.assertEqual(len(E.MIXED_APEX),10)
        for combo,(name,flying) in E.MIXED_APEX.items():
            species=E.BASE_SPECIES[combo[0]][0]
            types={combo[0]:4,combo[1]:1}
            self.assertEqual(E.species_form(species,5,types),(name,flying),combo)
        # 混系只限两种属性：三种元素不触发混血顶点
        self.assertEqual(E.species_form('火狐',5,{'火':3,'风':1,'雷':1}),('九尾炎狐',False))

    def test_mixed_wind_thunder_apex(self):
        a=self.beast('雷5')
        self.assertEqual(a['kind'],'雷狼')
        for uid in ['风1','风2','风3','风4']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['strength'],5)
        self.assertEqual(a['kind'],'风雷隼')
        self.assertTrue(a['flying'])

    def test_evolve_and_air(self):
        for base,kind in [('火4','火凤凰'),('风4','裂空风龙')]:
            a=self.beast(base)
            e=base[0]
            others=[e+str(i) for i in range(1,7) if e+str(i)!=base][:4]
            for uid in others:E.bite(self.w,a,self.beast(uid))
            self.assertTrue(a['flying'])
            self.assertEqual(a['kind'],kind)
            self.z['hunt']=dict(target=a['id'],party=['p1','p2'],until=300)
            wild.step(self.w,200,set())
            self.assertNotIn('hunt',self.z)
            self.assertEqual(a['strength'],5)
        # 风5份 + 火1份：两属性混系顶点
        E.bite(self.w,a,self.beast('火6'))
        self.assertEqual(a['strength'],6)
        self.assertEqual(a['kind'],'焚风鸢')
        self.assertEqual(len(self.z['spirits']),90)

    def test_motes_absorb_human_beast_and_ordinary_animal(self):
        z=self.z
        w=self.w
        # 人拾取
        uid,pos=next((k,v) for k,v in z['motes'].items() if k[0]=='火')
        self.a['x'],self.a['y']=pos[0],pos[1]
        E.process_motes(w,5,random.Random(1),[self.a])
        self.assertNotIn(uid,z['motes'])
        self.assertEqual(z['spirits'][uid],'p1')
        self.assertEqual(self.a.get('pathElement'),'火')
        # 超凡兽吞下，聚合数增加
        before=self.beast('水1')
        self.assertEqual(before['strength'],1)
        uid,pos=next((k,v) for k,v in z['motes'].items() if k[0]=='水')
        before.update(x=pos[0],y=pos[1])
        E.process_motes(w,6,random.Random(1),[self.b])
        self.assertEqual(before['strength'],2)
        self.assertEqual(z['spirits'][uid],before['id'])
        # 普通动物吸收特性 → 化作超凡动物
        normal=next(a for a in z['animals'] if not a.get('species') and a['kind']=='羊')
        uid,pos=next((k,v) for k,v in z['motes'].items() if k[0]=='土')
        normal.update(x=pos[0],y=pos[1])
        E.process_motes(w,7,random.Random(1),[self.b])
        self.assertIn(normal.get('species'),E.SPECIES)
        self.assertEqual(normal['kind'],'岩羊')
        self.assertTrue(normal['id'][0] in '火水风土雷')
        self.assertEqual(z['spirits'][uid],normal['id'])
        self.assertEqual(normal['strength'],1)

    def test_earth_beast_moves_mountain(self):
        a=self.beast('土1')
        for uid in ['土2','土3']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['kind'],'磐岩羊')
        cx,cy=60,24
        for i in range(-5,6):
            for j in range(-5,6):W._tiles(self.w)[cy+j][cx+i]=0
        a.update(x=cx,y=cy)
        mountains=lambda:sum(row.count(9) for row in W._tiles(self.w))
        before=mountains()
        E._earth_move(self.w,a,30,random.Random(4))
        self.assertGreater(mountains(),before)
        self.assertTrue(any('搬山' in m[1] for m in self.z['log']))

    def test_water_beast_floods(self):
        a=self.beast('水1')
        for uid in ['水2','水3']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['strength'],3)
        a.update(x=self.a['x']+2,y=self.a['y'])
        # 水兽须在自己的领地（近水）才能兴风作浪
        for dx in range(-3,4):
            for dy in range(-3,4):
                if abs(dx)+abs(dy)<=3 and (dx or dy):W._tiles(self.w)[int(a['y'])+dy][int(a['x'])+dx]=1
        self.assertTrue(E.territory(self.w,a))
        self.w['weather']['flood_until']=0
        stock=self.w['stockpile']
        E._water_flood(self.w,a,60,random.Random(1),lv=2)
        self.assertGreater(self.w['weather']['flood_until'],60)
        self.assertLess(self.w['stockpile'],stock)
        self.assertTrue(any('大水' in m[1] for m in self.z['log']))

    def test_thunder_beast_steals_traits(self):
        a=self.beast('雷1')
        for uid in ['雷2','雷3']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['strength'],3)
        victim=self.beast('雷9')
        victim.update(x=a['x']+3,y=a['y'])
        self.z['animals']=[a,victim]
        before=len(self.z['spirits'])
        E._thunder_strike(self.w,a,30,random.Random(1))
        self.assertNotIn(victim,self.z['animals'])
        self.assertEqual(a['strength'],4)
        self.assertEqual(len(self.z['spirits']),before)
        self.assertTrue(any('落雷' in m[1] for m in self.z['log']))

    def test_third_element_becomes_dormant(self):
        a=self.beast('火1')
        for uid in ['火2','火3']:E.bite(self.w,a,self.beast(uid))
        self.assertEqual(a['strength'],3)
        E.bite(self.w,a,self.beast('风1'))
        self.assertEqual(sorted(a['activeElements']),['火','风'])
        E.bite(self.w,a,self.beast('雷1'))
        # 只走两条路径：火3 + 风1 在修，雷1 沉寂，不计力量与形态
        self.assertEqual(sorted(a['activeElements']),['火','风'])
        self.assertEqual(a['strength'],4)
        self.assertEqual(a['dormant'],1)
        self.assertEqual(a['kind'],'赤焰火狐')

    def test_territory_and_scaled_feats(self):
        water=self.beast('水1')
        for dx in range(-3,4):
            for dy in range(-3,4):
                if abs(dx)+abs(dy)<=3 and (dx or dy):W._tiles(self.w)[int(water['y'])+dy][int(water['x'])+dx]=1
        self.assertTrue(E.territory(self.w,water))
        self.assertEqual(E.eff_strength(self.w,water),water['strength']+2)
        self.assertEqual(E._feat_level(self.w,water,'水'),2)  # 1份在领地内超出一阶 → 1+1=2
        for uid in ['水2','水3']:E.bite(self.w,water,self.beast(uid))
        self.assertEqual(E._feat_level(self.w,water,'水'),3)  # 3份=2阶，领地内再超出一阶 → 3
        wind=self.beast('风1')
        self.assertFalse(E.territory(self.w,wind))
        wx,wy=int(wind['x']),int(wind['y'])
        for i,(dx,dy) in enumerate(((1,0),(0,1),(-1,0))):W._tiles(self.w)[wy+dy][wx+dx]=9
        self.assertTrue(E.territory(self.w,wind),'风系靠近高山应得到增强')

    def test_beast_feat_is_taken_as_miracle(self):
        a=self.beast('土1')
        for uid in ['土2','土3']:E.bite(self.w,a,self.beast(uid))
        cx,cy=60,24
        for i in range(-5,6):
            for j in range(-5,6):W._tiles(self.w)[cy+j][cx+i]=0
        a.update(x=cx,y=cy)
        self.a.update(x=cx+2,y=cy)
        before=self.a['memory'][-1]['text'] if self.a['memory'] else ''
        E._earth_move(self.w,a,90,random.Random(4),lv=2)
        self.assertIn('神迹',self.a['memory'][-1]['text'])
        self.assertNotEqual(before,self.a['memory'][-1]['text'])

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
