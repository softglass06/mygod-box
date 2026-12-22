import tempfile, unittest
from game import Game
import world
from intent import Reject

class Visit(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.g=Game(tmp.name)
        self.addCleanup(self.g.close)
        self.g.ai.enabled=False
        self.g.ai.key=''
        self.call=self.g.handle
        self.g.world=world.create_world(31,'free',['江照','叶蘅','闻舟','苏砚'])
        self.w=self.g.world
        self.w['speed']=0

    def test_cancel_skip(self):
        with self.g.lock:
            self.call('story',dict(op='away',years=100))
            self.g._journey_step()
            self.assertTrue(self.g.state()['journey'])
            result=self.call('speed',dict(value=3))
            self.assertEqual(result['speed'],3)
            self.assertIsNone(result['journey'])
            self.assertGreater(result['returnNews']['days'],0)
            self.assertLess(result['returnNews']['days'],6000)

    def test_inquiry(self):
        self.call('enter',dict(kind='new'))
        def ask(choice=''):
            return self.call('talk',dict(id='p1',choice=choice))
        self.assertIn('hint',ask()['options'])
        self.assertIn('detail',ask('hint')['options'])
        clues=ask('detail')['clues']
        self.assertEqual(len(clues),2)
        self.g._load()
        self.assertEqual(ask()['clues'],clues)
        for i in range(4):
            result=ask(str(i))
            if 'recall' in result['options']:break
        self.assertIn('recall',result['options'])
        self.assertEqual(ask('recall')['history'][-1]['reply'],result['clues'][-1])

    def test_custom_secret(self):
        self.w['people'][0]['secret']='我藏了一封信。'
        self.call('enter',dict(kind='new'))
        for topic in ['hint','detail','promise']:
            result=self.call('talk',dict(id='p1',choice=topic))
            self.assertEqual('藏了一封信' in str(result),topic=='promise')

    def test_avatar_relations_repaired(self):
        v=self.call("enter",dict(kind="new"))["visit"]["id"]
        self.call("leave",dict(fate="independent"))
        p=world.by_id(self.w,v)
        q=self.w["people"][0]
        self.assertEqual(p["rel"][q["id"]]["hate"],0)
        p["rel"][q["id"]]["love"]=43
        del q["rel"][v]
        world.upgrade(self.w)
        self.assertEqual(q["rel"][v]["hate"],0)
        self.assertEqual(p["rel"][q["id"]]["love"],43)

    def test_foreign(self):
        s=self.call('start',dict(mode='free',origin='foreign',names=['江照','叶蘅','闻舟','苏砚']))
        self.assertEqual(s['day'],241)
        self.assertTrue(any(n['kind']=='faith' for n in self.call('archive',{})['items']))

    def test_sleep_and_memory(self):
        v=self.call('enter',dict(kind='new'))['visit']
        self.call('talk',dict(id='p1',text='我是神'))
        self.assertTrue(self.w['people'][0]['detected'])
        self.call('leave',dict(fate='sleep'))
        self.g._load()
        self.call('enter',dict(kind='wake',id=v['id']))
        self.assertEqual(len(self.call('talk',dict(id='p1'))['history']),1)
        self.call('leave',dict(fate='vanish'))
        self.assertEqual(len(self.g.world['people']),4)

    def test_host(self):
        self.call('enter',dict(kind='host',id='p1',aware=False))
        with self.assertRaises(Reject): self.call('talk',dict(id='p1',text='在吗'))
        self.call('leave',{})
        self.call('enter',dict(kind='host',aware=True,id='p1'))
        self.g.ai.configured=lambda:True
        self.g.ai.chat_json=lambda *a,**k:{'reply':'听见了'}
        self.assertEqual(self.call('talk',dict(id='p1',text='在吗'))['history'][0]['reply'],'听见了')

    def test_combined(self):
        self.w.update(mode='faith',faith_pool=25)
        r=self.call('decree',dict(text='让叶蘅爱上闻舟；让闻舟爱上苏砚'))
        for _ in range(2): r=self.call('answer',dict(token=r['token'],field='layer',value='情感'))
        self.assertEqual(r['preview']['cost'],30)
        with self.assertRaises(Reject):self.call('confirm',dict(token=r['token']))
        self.assertFalse(self.w['people'][1]['twists'])
        self.w['faith_pool']=35
        self.call('confirm',dict(token=r['token']))
        self.assertEqual(self.w['faith_pool'],5)
        for _ in range(4):world.advance_day(self.w)
        self.assertTrue(self.w['people'][1]['decision'])

    def test_decision(self):
        p=self.w['people'][1]
        p['watched']=True
        r=self.call('intent',dict(intent=dict(action='twist_love',person='p2',target='p3',layer='情感')))
        self.g.ai.configured=lambda:True
        self.g.ai.chat_json=lambda *a,**k:{'decision':'追随'}
        self.call('confirm',dict(token=r['token']))
        self.assertEqual(p['partner'],'p1')
        for _ in range(4):world.advance_day(self.w)
        self.assertIsNone(p['partner'])
        self.assertIn('闻舟',p['decision'])
        for i in range(50):world.add_memory(p,6,str(i))
        self.assertGreater(len(self.call('journal',dict(id='p2'))['items']),50)


    def test_slow_clock_and_reading(self):
        from game import day_rate
        self.assertEqual(day_rate(1,False),2)
        for speed, seconds in [(1,120),(3,40),(10,12)]:
            self.assertAlmostEqual(day_rate(speed,True)*seconds,1)
        self.call('enter',dict(kind='host',aware=True,id='p1'))
        for action in ('archive','talk'):
            self.call('speed',{'value':10})
            self.call(action,{'id':'p1'})
            self.assertEqual(self.w['speed'],0)
        self.call('leave',{})
        self.call('speed',{'value':1})
        self.call('journal',{'id':'p1'})
        self.assertEqual(self.w['speed'],0)


    def test_scene(self):
        for _ in range(8):world.advance_day(self.w)
        a,b=self.w['people'][1:3]
        world.apply_twist(self.w,a,b,'情感',9)
        self.assertEqual(a['echo']['mood'],'心乱')
        self.assertEqual(b['echo']['mood'],'欣喜若狂')
        for _ in range(65):world.advance_day(self.w)
        scenes=[n['text'] for n in self.w['notices'] if n['kind']=='scene']
        self.assertTrue(all(any(k in s for s in scenes) for k in ('靠近','争执','和解')),scenes)
        for p in (a,b):
            self.assertTrue(any('对不起' in m['text'] for m in p['journal']))

    def test_silence(self):
        for _ in range(8):world.advance_day(self.w)
        pr=self.g.state()['prayers'][0]
        self.call('silence',{'id':pr['id']})
        self.assertFalse(self.g.state()['prayers'])
        self.call('silence',{'all':True})
        self.g._load()
        for _ in range(30):world.advance_day(self.g.world)
        self.assertTrue(self.g.state()['silent'])
        self.assertFalse(self.g.state()['prayers'])
        self.assertTrue(any(x.get('dismissed') and x['day']>9 for x in self.g.world['prayers']))

    def test_only_correct_wish(self):
        import random
        a,b,c=self.w['people'][1:]
        for p in (b,c):world.start_prayer(self.w,p,1,random.Random(1),'love',a['id'])
        world.apply_twist(self.w,a,b,'情感',1)
        self.assertIsNone(b['prayer'])
        self.assertIsNotNone(c['prayer'])


    def cast(self,**item):
        r=self.call('intent',{'intent':item})
        self.assertEqual(r['status'],'preview',r)
        return self.call('confirm',{'token':r['token']})

    def test_replace_and_release(self):
        p=self.w['people'][1]
        self.cast(action='twist_love',person='p2',target='p3',layer='情感')
        self.cast(action='twist_love',person='p2',target='p4',layer='意志')
        self.assertEqual(p['rel']['p3']['love'],18)
        self.assertEqual(len(p['twists']),1)
        self.assertEqual(p['destined'],'p4')
        self.assertFalse(p.get('echo'))
        self.assertFalse(any(e['a']=='p2' and e['b']=='p3' for e in self.w['encounters']))
        self.call('land',{'op':'release','id':'p2'})
        self.assertFalse(p['twists'])
        self.assertIsNone(p['destined'])
        self.assertEqual(p['rel']['p4']['love'],28)
        for _ in range(100):world.advance_day(self.w)

    def test_disaster_undo_save(self):
        self.w.update(mode='faith',faith_pool=50)
        s=self.cast(action='disaster',disaster='洪水')
        self.assertTrue(s['land']['undo'])
        self.g._load()
        s=self.call('land',{'op':'undo'})
        self.assertEqual(s['stockpile'],60)
        self.assertEqual(s['faith'],50)
        self.assertEqual(s['weather']['flood_until'],0)
        self.assertTrue(all(p['alive'] for p in s['people']))

    def test_woods(self):
        s=self.cast(action='terraform',shape='育林',tile=[28,12])
        mark=s['land']['marks'][0]
        import land
        from unittest.mock import patch
        logged=[]
        original=land.step
        def measure(w,d,busy):
            before=w.get('wood',0)
            original(w,d,busy)
            logged.append(w.get('wood',0)-before)
        instrument=patch.object(land,'step',measure)
        instrument.start()
        self.addCleanup(instrument.stop)
        for policy in ['守护','荒野','采伐']:
            self.call('land',dict(op='policy',id=mark['id'],policy=policy))
            for _ in range(80):world.advance_day(self.w)
            remaining=sum(world.tile_at(self.w,*t)==3 for t in mark['cells'])
            if policy=='采伐':self.assertLess(remaining,len(mark['cells']))
            else:self.assertEqual(remaining,len(mark['cells']))
        self.assertTrue(any(p['job']=='伐木工' for p in self.w['people']))
        # 记录实际采伐，避免同期营建或互市消耗干扰产量。
        self.assertGreaterEqual(sum(logged),12)
        self.assertGreaterEqual(self.w['wood'],0)

    def test_overlapping_land(self):
        before=world.tile_at(self.w,30,18)
        self.cast(action='terraform',shape='拔山',tile=[30,18])
        s=self.cast(action='terraform',shape='引水成湖',tile=[30,18])
        m,n=s['land']['marks']
        with self.assertRaises(Reject):self.call('land',dict(op='restore',id=m['id']))
        self.call('land',dict(op='restore',id=n['id']))
        self.assertEqual(world.tile_at(self.w,30,18),9)
        self.call('land',dict(op='restore',id=m['id']))
        self.assertEqual(world.tile_at(self.w,30,18),before)

    def test_erosion(self):
        s=self.cast(action='terraform',shape='拔山',tile=[30,18])
        for _ in range(180):world.advance_day(self.w)
        self.assertEqual(len(self.g.state()['land']['marks'][0]['cells']),8)
        self.assertNotIn('undo',self.w)

    def test_no_delegate(self):
        with self.assertRaises(Reject):self.call('enter',dict(kind='shared',id='p1'))


    def test_names_and_prayer(self):
        w=world.create_world(31)
        self.assertEqual([p['name'] for p in w['people']],list('abcd'))
        for _ in range(8):world.advance_day(w)
        self.assertEqual(world.prayer_entries(w)[0]['summary'],'（c祈祷让b爱上c）')
        self.assertEqual(world.person_view(w,w['people'][2])['prayer']['summary'],'（c祈祷让b爱上c）')
        self.assertEqual(world.prayer_summary(w,w['people'][1],{'kind':'food'}),'（b祈祷丰收）')
        old=world.create_world(31,'free',['江照','叶蘅','小岚','苏砚'])
        world.upgrade(old)
        self.assertEqual([p['name'] for p in old['people']],['a','b','小岚','d'])
        self.assertIn('b',old['people'][0]['memory'][0]['text'])
