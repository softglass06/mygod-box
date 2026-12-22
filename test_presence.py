import tempfile
import unittest
from unittest.mock import Mock

import world
from ai import AI
from game import Game
from intent import Reject


class Presence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.g=Game(tmp.name)
        self.addCleanup(self.g.close)
        self.g.ai.enabled=False
        self.w=self.g.world=world.create_world(31,'free',['江照','叶蘅','闻舟','苏砚'])
        self.w['speed']=0
        self.call=self.g.handle
        self.call('enter',dict(kind='new'))
        self.p=world.by_id(self.w,self.w['visit']['id'])
        self.q=self.w['people'][0]
        self.x,self.y=world.camp(self.w)
        self.q.update(x=self.x,y=self.y)

    def ask(self,q,choice=None,text=''):
        return self.call('talk',dict(id=q['id'],choice=choice,text=text))

    def test_fog(self):
        other=self.w['people'][1]
        other.update(x=0,y=0)
        s=self.g.state()
        self.assertEqual(s['map']['tiles'][0][0],-1)
        self.assertNotIn(other['id'],[a['id'] for a in s['people']])
        self.assertTrue(all('secret' not in a and 'memory' not in a for a in s['people']))
        with self.assertRaises(Reject):self.ask(other,'news')
        self.ask(self.q,'introduce')
        self.assertIn(self.q['name'],[a['name'] for a in self.g.state()['people']])

    def test_witnesses(self):
        a,b=self.w['people'][1:3]
        a.update(x=self.x,y=self.y)
        b.update(x=self.x+1,y=self.y)
        self.q.update(faith=90,x=self.x+1)
        r=self.ask(self.q,text='我是神')
        self.assertIn('叩拜',r['history'][-1]['event'])
        self.assertIn('祈求',self.ask(a,'report')['history'][-1]['reply'])
        self.assertIn('跪',self.ask(b,'verify')['history'][-1]['reply'])

    def test_ambush(self):
        a=next(i for i in self.w['wild']['animals'] if i.get('species'))
        a.update(x=self.x,y=self.y,mind=dict(name='岩',traits=[5,0,0],events=[],day=1,born=[5,0,0]))
        self.ask(a,'reveal')
        self.call('leave',dict(fate='independent'))
        self.call('enter',dict(kind='new',name='夏河'))
        self.g._load()
        self.assertIn('借别人',self.ask(a,'years')['history'][-1]['reply'])
        self.ask(a,'reveal')
        walk=dict(x=self.x+1,y=self.y)
        self.assertEqual(self.call('walk',walk)['visit']['bound'],a['id'])
        with self.assertRaises(Reject):self.call('walk',walk)
        self.ask(a,'free')
        self.assertNotIn('bound',self.call('walk',walk)['visit'])

    def test_attack(self):
        self.q['born_day']=-30*world.YEAR_DAYS
        self.q['secret']='河边藏着一把刀'
        for key in ('hint','detail','promise','expose'):r=self.ask(self.q,key)
        self.assertIn('受伤',r['history'][-1]['event'])
        self.assertTrue(self.ask(self.q,'press')['ended'])
        self.assertIsNone(self.w['visit'])

    def test_direct_secret(self):
        self.q.update(secret='粮食藏在桥底。',faith=0,traits=dict(label='倔强'),born_day=-30*world.YEAR_DAYS)
        r=self.ask(self.q,text='我知道粮食藏在桥底')
        self.assertIn('受伤',r['history'][-1]['event'])

    def test_vanish(self):
        a=next(i for i in self.w['wild']['animals'] if i.get('species'))
        a.update(x=self.x,y=self.y)
        self.call('leave',dict(fate='vanish'))
        self.call('enter',dict(kind='new'))
        self.assertIn('消失',self.ask(a,'years')['history'][-1]['reply'])

    def test_ai(self):
        ai=self.g.ai
        ai.configure(dict(key='mock-local-only',enabled=True))
        self.g.ai=AI(ai.path)
        self.assertTrue(self.g.ai.configured())
        self.g.ai.chat_json=Mock(side_effect=[dict(reply='有人在听。'),None])
        self.q['secret']='未告人的秘密'
        r=self.ask(self.q,text='昨晚呢？')
        self.assertEqual(r['history'][-1]['reply'],'有人在听。')
        self.assertNotIn(self.q['secret'],str(self.g.ai.chat_json.call_args))
        self.assertIn('本地',self.ask(self.q,'life')['history'][-1]['source'])
        self.assertNotIn('mock-local-only',str(self.g.state()))
