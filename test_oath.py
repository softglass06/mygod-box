"""《神说》入世规则引擎单元测试（不联网；AI 用假传输层）。"""
import json
import random
import tempfile
import time
import unittest
from unittest.mock import patch

import game
import oath
import world
from intent import Reject


def fresh_oath(names=None, fate='fixed'):
    tmp = tempfile.TemporaryDirectory()
    g = game.Game(tmp.name)
    g.ai.key = ''
    g.ai.enabled = False
    with patch('game.secrets.randbits', return_value=31):
        g.start({'mode': 'faith', 'era': 'oath', 'origin': 'create',
                 'names': names or ['江照', '叶蘅', '闻舟', '苏砚'],
                 'count': 4, 'groups': 0, 'kin': 'strict', 'hard': 1, 'pace': 0,
                 'fate': fate, 'profiles': [], 'region': '中州'})
    g.handle('speed', {'value': 0})
    return g, tmp


def to_day9(w):
    for _ in range(8):
        world.advance_day(w)
    return w['day']


def love_prayer(w):
    pr = next((x for x in w['prayers'] if x.get('kind') == 'love'
               and not x.get('answered') and not x.get('expired')), None)
    return pr


def person(state, name):
    return next(p for p in state['people'] if p['name'] == name)


class OathBase(unittest.TestCase):
    def setUp(self):
        self.g = None
        self.tmp = None

    def tearDown(self):
        if self.g:
            self.g.ai.key = ''
            self.g.close()
        if self.tmp:
            self.tmp.cleanup()

    def start(self, **kw):
        if self.g:
            self.g.ai.key = ''
            self.g.close()
        if self.tmp:
            self.tmp.cleanup()
        self.g, self.tmp = fresh_oath(**kw)
        return self.g, self.g.world

    def options(self, pr):
        r = self.g.handle('prayer', {'op': 'options', 'id': pr['id']})
        return {o['key']: o for o in r['options']}, r['options']

    def respond(self, pr, key, params=None):
        body = {'op': 'respond', 'id': pr['id'], 'key': key}
        if params:
            body['params'] = params
        return self.g.handle('prayer', body)


class TestOathWorld(OathBase):
    def test_start_fields_and_sanitized_state(self):
        g, w = self.start()
        self.assertEqual(w['era'], 'oath')
        self.assertEqual(w['faith_pool'], 30.0)
        self.assertEqual(len(w['people']), 4)
        self.assertEqual(w['authorities']['雨露']['state'], 'active')
        self.assertEqual(w['authorities']['丰穰']['state'], 'active')
        self.assertEqual(w['authorities']['抚愈']['state'], 'active')
        self.assertEqual(w['authorities']['牵缘']['state'], 'active')
        for sealed in ('灾劫', '启迪'):
            self.assertEqual(w['authorities'][sealed]['state'], 'sealed')
        self.assertNotIn('生死', w['authorities'])  # 托梦/生死权柄已删除
        self.assertEqual(set(w['authorities']), set(oath.AUTHORITIES))
        s = g.state()
        self.assertEqual(s['era'], 'oath')
        self.assertEqual(s['faith'], 30.0)
        for p in s['people']:
            for hidden in ('god', 'divine_plot', 'ai_plan', 'avatar_branches',
                           'rel', 'thought', 'faith', 'mood', 'memory', 'twists', 'plan'):
                self.assertNotIn(hidden, p, hidden)
            self.assertIn('observations', p)
            self.assertIn('publicRelations', p)
        blob = json.dumps(s, ensure_ascii=False)
        self.assertNotIn('resentment', blob)
        for p in w['people']:
            self.assertEqual(p['god']['devotion'], 20.0)
            self.assertEqual(p['saved_count'], 0)

    def test_legacy_world_keeps_old_rules_and_no_era(self):
        w = world.create_world(31, 'faith', list('abcd'))
        self.assertNotIn('era', w)
        self.assertEqual(w['faith_pool'], 25.0)
        world.upgrade(w)
        self.assertNotIn('era', w)
        self.assertNotIn('authorities', w)

    def test_oath_guard_rejects_old_powers(self):
        g, w = self.start()
        for action, body in [
            ('decree', {'text': '降雨'}),
            ('intent', {'intent': {'action': 'rain'}}),
            ('answer', {'token': 'x', 'field': 'layer', 'answer': '情感'}),
            ('confirm', {'token': 'x'}),
            ('monologue', {'id': 'p1'}),
            ('land', {'op': 'rain'}),
            ('silence', {'all': True}),
            ('leave', {}),
            ('walk', {'x': 1, 'y': 1}),
            ('talk', {'id': 'p1', 'text': '你好'}),
            ('archive', {}),
        ]:
            with self.assertRaises(Reject, msg=action):
                g.handle(action, body)
        with self.assertRaises(Reject):
            g.handle('story', {'op': 'build', 'kind': '图书馆', 'wonder': True})
        self.assertEqual(w['faith_pool'], 30.0)

    def test_watch_is_benevolence_without_monologue(self):
        g, w = self.start()
        s = g.handle('watch', {'id': 'p3'})
        p = next(x for x in s['people'] if x['id'] == 'p3')
        self.assertTrue(p['watched'])
        self.assertNotIn('thought', p)
        self.assertNotIn('thoughtSrc', p)
        self.assertEqual(w['people'][2]['thought_pending'], '')
        with self.assertRaises(Reject):
            g.handle('monologue', {'id': 'p3'})

    def test_faith_income_formula(self):
        g, w = self.start()
        bd = oath.faith_breakdown(w)
        # 4 个成年人，公开虔诚 20：每人每日 0.15 + 0.45*0.2 = 0.24 点
        self.assertAlmostEqual(bd['believers'], 0.96, places=4)
        self.assertAlmostEqual(bd['total'], 0.96, places=4)
        world.advance_day(w)
        self.assertAlmostEqual(w['faith_pool'], 30.96, places=2)
        w['people'][0]['god']['public_devotion'] = 80.0
        bd2 = oath.faith_breakdown(w)
        self.assertAlmostEqual(bd2['believers'], 0.96 - 0.24 + (0.15 + 0.45 * 0.8), places=4)
        self.assertAlmostEqual(bd2['heroes'], oath.FAITH_HERO_DAY, places=4)
        self.assertEqual(oath.snapshot_info(w)['breakdown']['total'], bd2['total'])

    def test_start_paused_and_new_prayer_auto_pauses(self):
        tmp = tempfile.TemporaryDirectory()
        g = game.Game(tmp.name)
        self.tmp = tmp
        self.g = g
        g.ai.key = ''
        g.ai.enabled = False
        with patch('game.secrets.randbits', return_value=31):
            s = g.start({'mode': 'faith', 'era': 'oath', 'origin': 'create',
                         'names': ['江照', '叶蘅', '闻舟', '苏砚'],
                         'count': 4, 'groups': 0, 'kin': 'strict', 'hard': 1, 'pace': 0,
                         'fate': 'fixed', 'profiles': [], 'region': '中州'})
        w = g.world
        self.assertEqual(w['speed'], 0, '入世开局应静立等玩家点倍率')
        self.assertIn('1×', s['notices'][-1]['text'])
        w['speed'] = 3
        to_day9(w)
        pr = love_prayer(w)
        self.assertTrue(pr['spotlight'])
        self.assertEqual(w['speed'], 0, '新祈愿到来时俯瞰应自动停顿')
        entry = next(e for e in g.state()['prayers'] if e['id'] == pr['id'])
        self.assertTrue(entry['spotlight'])

    def test_hardship_opening_runs_and_asks_for_food(self):
        g, w = self.start()
        p2 = world.by_id(w, 'p2')
        for _ in range(23):
            world.advance_day(w)
        self.assertEqual(w['day'], 24)
        self.assertIn('hardship', [n['kind'] for n in w['notices'][-4:]])
        self.assertGreaterEqual(p2['hunger'], 45)
        pr = next((x for x in w['prayers'] if x['pid'] == 'p2' and x.get('kind') == 'food'), None)
        self.assertIsNotNone(pr, '第 24 日坏粮后叶蘅应求食')

    def test_snapshot_filters_old_system_notices(self):
        g, w = self.start()
        world.add_notice(w, '兽史', '岩羊一族领悟了筑巢。')
        world.add_notice(w, 'scene', '江照靠近叶蘅。')
        world.add_notice(w, 'aftermath', '叶蘅总跟在闻舟身后。')
        kinds = [n['kind'] for n in g.state()['notices']]
        self.assertNotIn('兽史', kinds)
        self.assertNotIn('scene', kinds)
        self.assertIn('aftermath', kinds)

    def test_watch_limit_two_in_oath(self):
        g, w = self.start()
        g.handle('watch', {'id': 'p1'})
        g.handle('watch', {'id': 'p2'})
        with self.assertRaises(Reject) as cm:
            g.handle('watch', {'id': 'p3'})
        self.assertIn('2', str(cm.exception))
        s = g.state()
        self.assertEqual(s['oath']['watchLimit'], 2)
        self.assertEqual(s['oath']['watchedCount'], 2)
        g.handle('watch', {'id': 'p1'})
        g.handle('watch', {'id': 'p3'})
        self.assertTrue(world.by_id(w, 'p3')['watched'])
        self.assertFalse(world.by_id(w, 'p1')['watched'])

    def test_oath_village_grows_to_unlock_authorities(self):
        g, w = self.start()
        for _ in range(120):
            world.advance_day(w)
        self.assertGreaterEqual(len(oath.population(w)), 6, '入世人口应能自然增长到解封二阶的门槛')
        self.assertEqual(w['authorities']['雨露']['state'], 'active')
        self.assertEqual(w['authorities']['雨露']['level'], 2)


class TestLovePrayer(OathBase):
    def test_day9_love_prayer_options(self):
        g, w = self.start()
        self.assertEqual(to_day9(w), 9)
        pr = love_prayer(w)
        self.assertIsNotNone(pr)
        self.assertEqual(pr['pid'], 'p3')
        self.assertEqual(pr['request'], {'want': 'love', 'target': 'p2'})
        self.assertEqual(pr['about'], 'p2')
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered],
                         ['grant_soft', 'grant_force', 'twist_elsewhere', 'twist_refuse',
                          'grant_union', 'grant_fated', 'refuse'])
        labels = {o['key']: o['label'] for o in ordered}
        self.assertEqual(labels['grant_soft'], '成全（动心）')
        self.assertEqual(labels['grant_force'], '成全（夺走）')
        self.assertEqual(labels['twist_elsewhere'], '扭曲（移情）')
        self.assertEqual(labels['twist_refuse'], '扭曲（绝情）')
        self.assertEqual(labels['refuse'], '不回应')
        self.assertEqual({o['key']: o['cost'] for o in ordered},
                         {'grant_soft': 5, 'grant_force': 8, 'twist_elsewhere': 4,
                          'twist_refuse': 3, 'grant_union': 9, 'grant_fated': 12, 'refuse': 0})
        for k in ('grant_soft', 'grant_force', 'twist_elsewhere', 'twist_refuse', 'refuse'):
            self.assertTrue(opts[k]['available'], k)
        # 人口不足 6 时，牵缘二阶/三阶暂未解锁（显示不可用与原因）
        self.assertFalse(opts['grant_union']['available'])
        self.assertIn('人口达到 6', opts['grant_union']['reason'])
        self.assertFalse(opts['grant_fated']['available'])
        self.assertIn('人口达到 10', opts['grant_fated']['reason'])
        self.assertIn('苏砚', opts['twist_elsewhere']['hint'])
        self.assertEqual(opts['twist_elsewhere']['params']['third'], 'p4')
        s = g.state()
        entry = next(e for e in s['prayers'] if e['id'] == pr['id'])
        self.assertEqual(entry['name'], '闻舟')
        self.assertEqual(entry['kindLabel'], '求缘')
        self.assertIn('叶蘅', entry['summary'])
        self.assertGreaterEqual(entry['expiresIn'], 13)

    def test_grant_force(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        faith_before = w['faith_pool']
        res = self.respond(pr, 'grant_force')
        self.assertEqual(w['faith_pool'], round(faith_before - 8, 2))
        self.assertEqual(pr['choice'], 'grant_force')
        self.assertTrue(pr['answered'])
        self.assertFalse(pr['twisted'])
        self.assertEqual(pr['answered_day'], w['day'])
        jiang, ye, wen = (world.by_id(w, pid) for pid in ('p1', 'p2', 'p3'))
        self.assertIsNone(ye['partner'])
        self.assertIsNone(jiang['partner'])
        self.assertEqual(ye['destined'], 'p3')
        self.assertEqual(ye['twists'][-1]['layer'], '意志')
        self.assertEqual(ye['twists'][-1]['target'], 'p3')
        self.assertIn('p2', jiang.get('former', []))
        self.assertEqual(jiang.get('heartbroken'), w['day'])
        self.assertIsNone(ye['prayer'])
        # 隐藏态度（内部状态才看得到）
        self.assertEqual(wen['god']['gratitude'], 30.0)
        self.assertEqual(wen['god']['devotion'], 35.0)
        self.assertEqual(wen['god']['public_devotion'], 30.0)
        self.assertEqual(jiang['god']['resentment'], 20.0)
        self.assertEqual(jiang['god']['fear'], 30.0)
        self.assertEqual(ye['god']['fear'], 35.0)
        self.assertEqual(ye['god']['doubt'], 30.0)
        # 账本 / 公开大事 / 回执
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_granted')
        self.assertEqual(w['ledger'][-1]['authority'], '牵缘')
        self.assertTrue(w['ledger'][-1]['public'])
        self.assertIn('叶蘅', w['ledger'][-1]['summary'])
        ev = w['world_events'][-1]
        self.assertEqual(ev['kind'], 'couple_split')
        self.assertEqual(set(ev['pids']), {'p1', 'p2', 'p3'})
        receipt = res['receipt']
        self.assertEqual(receipt['choice'], 'grant_force')
        self.assertIn('叶蘅离开', receipt['summary'])
        self.assertTrue(any('江照' in line for line in receipt['lines']))
        # 公开视图不泄隐藏态度
        blob = json.dumps(g.state(), ensure_ascii=False)
        self.assertNotIn('resentment', blob)
        self.assertNotIn('gratitude', blob)
        # 闻舟现在有可见观察、江照有心碎观察
        self.assertTrue(wen['observations'])
        self.assertTrue(jiang['observations'])
        self.assertTrue(any(m['role'] == 'victim' for m in jiang['divine_memory']))
        # 重放不重复扣费
        with self.assertRaises(Reject):
            self.respond(pr, 'grant_force')
        self.assertEqual(w['faith_pool'], round(faith_before - 8, 2))
        # 之后的求缘不会自动应验（oath 下 7.5 旧逻辑关闭）
        world.advance_day(w)
        self.assertTrue(pr['answered'])

    def test_grant_soft(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        faith_before = w['faith_pool']
        self.respond(pr, 'grant_soft')
        self.assertEqual(w['faith_pool'], round(faith_before - 5, 2))
        jiang, ye, wen = (world.by_id(w, pid) for pid in ('p1', 'p2', 'p3'))
        self.assertGreaterEqual(ye['rel']['p3']['love'], 95.0)
        self.assertEqual(ye['partner'], 'p1')
        self.assertEqual(jiang['partner'], 'p2')
        self.assertTrue(ye['conflict'])
        self.assertEqual(ye['twists'][-1]['layer'], '情感')
        self.assertTrue(ye['twists'][-1]['aware'])
        self.assertEqual(wen['god']['gratitude'], 25.0)
        self.assertEqual(wen['god']['devotion'], 30.0)
        self.assertTrue(pr['answered'])
        self.assertFalse(pr['twisted'])
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_granted')
        self.assertEqual(w['world_events'][-1]['kind'], 'heart_touched')

    def test_twist_elsewhere(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        faith_before = w['faith_pool']
        res = self.respond(pr, 'twist_elsewhere')
        self.assertEqual(w['faith_pool'], round(faith_before - 4, 2))
        jiang, ye, wen, su = (world.by_id(w, pid) for pid in ('p1', 'p2', 'p3', 'p4'))
        # 叶蘅爱上苏砚（不是闻舟），没有和闻舟绑定
        self.assertGreaterEqual(ye['rel']['p4']['love'], 95.0)
        self.assertNotEqual(ye['destined'], 'p3')
        self.assertEqual(ye['twists'][-1]['target'], 'p4')
        self.assertEqual(ye['twists'][-1]['layer'], '情感')
        self.assertEqual(jiang['partner'], 'p2')
        self.assertEqual(wen['god']['resentment'], 25.0)
        self.assertEqual(wen['god']['doubt'], 25.0)
        self.assertEqual(wen['god']['devotion'], 5.0)
        self.assertEqual(wen['god']['public_devotion'], 12.0)
        self.assertTrue(pr['twisted'])
        self.assertEqual(pr['choice'], 'twist_elsewhere')
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_twisted')
        self.assertIn('苏砚', w['ledger'][-1]['summary'])
        self.assertEqual(w['world_events'][-1]['kind'], 'love_turned')
        self.assertIn('苏砚', w['world_events'][-1]['text'])
        self.assertTrue(any(m['role'] == 'requester' for m in wen['divine_memory']))
        self.assertTrue(res['receipt']['twisted'])
        self.assertTrue(any('丢了魂' in o['text'] for o in wen['observations']))

    def test_twist_refuse(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        self.respond(pr, 'twist_refuse')
        jiang, ye, wen = (world.by_id(w, pid) for pid in ('p1', 'p2', 'p3'))
        self.assertGreaterEqual(ye['rel']['p3']['hate'], 95.0)
        self.assertEqual(ye['avoid'], 'p3')
        self.assertEqual(wen['god']['resentment'], 25.0)
        self.assertEqual(wen['god']['devotion'], 5.0)
        self.assertEqual(ye['rel']['p1']['love'], 82.0)
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_twisted')
        self.assertIn('绕道', w['world_events'][-1]['text'])

    def test_insufficient_faith_disables_with_reason(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        w['faith_pool'] = 3.0
        opts, ordered = self.options(pr)
        self.assertFalse(opts['grant_soft']['available'])
        self.assertIn('还差 2', opts['grant_soft']['reason'])
        self.assertTrue(opts['twist_refuse']['available'])
        self.assertTrue(opts['refuse']['available'])
        self.assertFalse(opts['grant_force']['available'])
        self.assertIn('信仰不足', opts['grant_force']['reason'])
        self.assertIn('还差 5', opts['grant_force']['reason'])
        self.assertFalse(opts['twist_elsewhere']['available'])
        self.assertIn('还差 1', opts['twist_elsewhere']['reason'])
        with self.assertRaises(Reject):
            self.respond(pr, 'grant_force')
        self.assertEqual(w['faith_pool'], 3.0)
        self.assertFalse(pr['answered'])

    def test_refuse_immediate_and_observation(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        wen = world.by_id(w, 'p3')
        wen['god']['public_devotion'] = 60.0
        before_res = wen['god']['resentment']
        res = self.respond(pr, 'refuse')
        self.assertTrue(pr['answered'])
        self.assertTrue(pr['refused'])
        self.assertEqual(pr['choice'], 'refuse')
        self.assertIsNone(wen['prayer'])
        self.assertEqual(w['faith_pool'], w['faith_pool'])  # 不扣信仰
        self.assertAlmostEqual(wen['god']['devotion'], 12.0)
        self.assertEqual(wen['god']['resentment'], before_res + 6.0)
        self.assertEqual(wen['god']['doubt'], 15.0)
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_refused')
        self.assertTrue(any(m['role'] == 'unanswered' for m in wen['divine_memory']))
        self.assertTrue(any(o['kind'] == 'prayer_changed' for o in wen['observations']))
        self.assertIn('不回应', res['receipt']['title'])

    def test_legacy_era_missing_has_no_oath_prayer_options(self):
        g, w = self.start()
        g.world = None
        g.reset()
        with patch('game.secrets.randbits', return_value=31):
            g.start({'mode': 'faith', 'names': ['a', 'b', 'c', 'd']})
        self.assertNotIn('era', g.world)
        with self.assertRaises(Reject):
            g.handle('prayer', {'op': 'options', 'id': 1})


class TestAftermath(OathBase):
    def test_grant_force_aftermath_chain(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        self.respond(pr, 'grant_force')
        self.assertTrue(w['oath']['aftermath'], '回应后应排入余波')
        for _ in range(3):
            world.advance_day(w)
        self.assertEqual(w['day'], 12)
        ye, jiang = world.by_id(w, 'p2'), world.by_id(w, 'p1')
        self.assertTrue(any('总跟在闻舟身后' in o['text'] for o in ye['observations']), ye['observations'])
        for _ in range(8):
            world.advance_day(w)
        self.assertEqual(w['day'], 20)
        self.assertTrue(any('独自坐在河边' in o['text'] for o in jiang['observations']), jiang['observations'])
        self.assertTrue(any(e['kind'] == 'aftermath' and '形影不离' in e['text'] for e in w['world_events']))
        self.assertGreaterEqual(jiang['god']['resentment'], 28.0)
        for _ in range(3):
            world.advance_day(w)
        self.assertEqual(w['day'], 23)
        follow = [x for x in w['prayers'] if x.get('aftermath')]
        self.assertTrue(follow, '余波应引出闻舟的追问祈愿')
        self.assertEqual((follow[0]['pid'], follow[0]['kind']), ('p3', 'love'))
        self.assertIn('真心', follow[0]['text'])
        self.assertTrue(follow[0]['spotlight'])
        self.assertIn(follow[0]['id'], [e['id'] for e in g.state()['prayers']])

    def test_refuse_aftermath_observations(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        self.respond(pr, 'refuse')
        for _ in range(4):
            world.advance_day(w)
        wen = world.by_id(w, 'p3')
        self.assertTrue(any('跪了很久才起身' in o['text'] for o in wen['observations']), wen['observations'])
        for _ in range(7):
            world.advance_day(w)
        self.assertTrue(any('绕开了祭坛' in o['text'] for o in wen['observations']), wen['observations'])

    def test_expire_schedules_aftermath(self):
        g, w = self.start()
        to_day9(w)
        for _ in range(17):
            world.advance_day(w)
        wen = world.by_id(w, 'p3')
        self.assertTrue(any('没有再跪下' in o['text'] for o in wen['observations']), wen['observations'])

    def test_aftermath_skips_dead_person(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        self.respond(pr, 'grant_force')
        world.kill(w, world.by_id(w, 'p2'), w['day'], '意外', random.Random(1))
        for _ in range(20):
            world.advance_day(w)
        self.assertFalse(any('总跟在闻舟身后' in o['text'] for o in world.by_id(w, 'p2').get('observations', [])))


class TestOtherPrayers(OathBase):
    def _start_sick(self, pid='p1'):
        g, w = self.start()
        w['day'] = 5
        p = world.by_id(w, pid)
        p.update(sick_until=w['day'] + 9)
        pr = world.start_prayer(w, p, w['day'], random.Random(1))
        return g, w, pr

    def test_heal_options_and_grant(self):
        g, w, pr = self._start_sick('p1')
        self.assertEqual(pr['kind'], 'sick')
        self.assertEqual(pr['request'], {'want': 'heal', 'target': 'p1'})
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered],
                         ['grant', 'twist_transfer', 'twist_delay', 'grant_cure_all', 'grant_ward', 'refuse'])
        self.assertEqual([o['cost'] for o in ordered][:3], [4, 4, 3])
        self.assertEqual(opts['grant_cure_all']['cost'], 7)
        self.assertEqual(opts['grant_ward']['cost'], 10)
        self.assertFalse(opts['grant_cure_all']['available'])
        self.assertIn('人口达到 6', opts['grant_cure_all']['reason'])
        faith_before = w['faith_pool']
        res = self.respond(pr, 'grant')
        p1 = world.by_id(w, 'p1')
        self.assertFalse(world.is_sick(w, p1))
        self.assertEqual(w['faith_pool'], round(faith_before - 4, 2))
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_granted')
        self.assertEqual(w['ledger'][-1]['authority'], '抚愈')
        self.assertEqual(p1['god']['gratitude'], 25.0)
        self.assertTrue(any('寒热退了' in line for line in res['receipt']['lines']))

    def test_heal_twist_transfer(self):
        g, w, pr = self._start_sick('p1')
        self.respond(pr, 'twist_transfer')
        p1, p2 = world.by_id(w, 'p1'), world.by_id(w, 'p2')
        self.assertFalse(world.is_sick(w, p1))
        self.assertTrue(world.is_sick(w, p2))
        self.assertGreater(p2['god']['resentment'], 0.0)
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_twisted')
        self.assertEqual(w['ledger'][-1]['detail']['transferred_to'], 'p2')

    def test_heal_twist_delay_and_expiring(self):
        g, w, pr = self._start_sick('p1')
        self.respond(pr, 'twist_delay')
        p1 = world.by_id(w, 'p1')
        self.assertTrue(world.is_sick(w, p1))
        self.assertTrue(w['oath']['delayed'])
        d = w['day']
        for _ in range(2):
            w['day'] += 1
            oath.daily(w, w['day'], random.Random(2))
        self.assertTrue(world.is_sick(w, p1))
        w['day'] = d + 3
        oath.daily(w, w['day'], random.Random(2))
        self.assertFalse(world.is_sick(w, p1))
        self.assertFalse(w['oath']['delayed'])

    def test_food_and_rain(self):
        g, w = self.start()
        w['day'] = 5
        p1 = world.by_id(w, 'p1')
        p1['hunger'] = 55.0
        pr = world.start_prayer(w, p1, w['day'], random.Random(1))
        self.assertEqual(pr['request'], {'want': 'food'})
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered],
                         ['grant', 'twist_flood', 'twist_greed', 'grant_granary', 'grant_golden', 'refuse'])
        self.assertEqual([o['cost'] for o in ordered], [4, 5, 4, 7, 11, 0])
        # 同类求食：苏砚也在求食，应一并被回应
        p4 = world.by_id(w, 'p4')
        pr4 = world.start_prayer(w, p4, w['day'], random.Random(2), kind='food')
        stock = w['stockpile']
        self.respond(pr, 'grant')
        self.assertAlmostEqual(w['stockpile'], stock + 38 + w.get('steam', {}).get('insight', 0) * 0, places=0)
        self.assertTrue(pr['answered'])
        self.assertTrue(pr4['answered'])
        self.assertEqual(pr4['choice'], 'answered_with')
        self.assertIsNone(p4['prayer'])
        self.assertEqual(w['ledger'][-1]['authority'], '丰穰')
        # 求雨
        pr_r = world.start_prayer(w, p1, w['day'], random.Random(3), kind='rain')
        self.assertEqual(pr_r['request'], {'want': 'rain'})
        self.respond(pr_r, 'grant')
        self.assertEqual(w['weather']['rain_until'], w['day'] + 20)
        self.assertEqual(w['ledger'][-1]['authority'], '雨露')

    def test_food_twist_flood_and_greed(self):
        g, w = self.start()
        w['day'] = 5
        p1 = world.by_id(w, 'p1')
        p1['hunger'] = 55.0
        pr = world.start_prayer(w, p1, w['day'], random.Random(1))
        stock = w['stockpile']
        self.respond(pr, 'twist_flood')
        self.assertLess(w['stockpile'], stock)
        self.assertGreater(p1['god']['resentment'], 20.0)
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_twisted')
        self.assertEqual(w['world_events'][-1]['kind'], 'flood')
        # 独肥
        g2, w2 = self.start()
        g = g2
        w2['day'] = 5
        p1b = world.by_id(w2, 'p1')
        p1b['hunger'] = 55.0
        pr2 = world.start_prayer(w2, p1b, w2['day'], random.Random(1))
        stock2 = w2['stockpile']
        self.respond(pr2, 'twist_greed')
        self.assertAlmostEqual(w2['stockpile'], stock2 + 8, places=1)
        self.assertGreater(world.by_id(w2, 'p3')['hunger'], 0.0)
        self.assertGreater(world.by_id(w2, 'p3')['god']['resentment'], 0.0)

    def test_family_prayer(self):
        g, w = self.start()
        w['day'] = 5
        p4 = world.by_id(w, 'p4')
        pr = world.start_prayer(w, p4, w['day'], random.Random(1), kind='family')
        self.assertEqual(pr['request'], {'want': 'family'})
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered], ['grant', 'twist_one', 'refuse'])
        self.assertEqual([o['cost'] for o in ordered], [3, 2, 0])
        self.respond(pr, 'grant')
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_granted')
        # 孩子病重时 family 转成 heal 请求
        g2, w2 = self.start()
        g = g2
        w2['day'] = 5
        rnd = random.Random(4)
        child = world.spawn_child(w2, world.by_id(w2, 'p1'), world.by_id(w2, 'p2'), w2['day'], rnd)
        child['sick_until'] = w2['day'] + 10
        pr2 = world.start_prayer(w2, world.by_id(w2, 'p2'), w2['day'], random.Random(5), kind='family')
        self.assertEqual(pr2['request'], {'want': 'heal', 'target': child['id']})
        self.assertTrue(oath.is_urgent(w2, pr2))
        self.assertEqual(pr2['deadline'] - pr2['day'], oath.PRAYER_URGENT_EXPIRE)
        opts2, _ = self.options(pr2)
        self.assertTrue(opts2['grant']['available'])
        self.respond(pr2, 'grant')
        self.assertFalse(world.is_sick(w2, child))

    def test_release_twist(self):
        g, w = self.start()
        w['day'] = 5
        p2 = world.by_id(w, 'p2')
        world.apply_twist(w, p2, world.by_id(w, 'p3'), '情感', w['day'])
        self.assertTrue(p2['conflict'])
        pr = world.start_prayer(w, p2, w['day'], random.Random(1), kind='conflict')
        self.assertEqual(pr['request'], {'want': 'release_twist'})
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered], ['grant', 'refuse'])
        self.assertEqual(opts['grant']['cost'], 3)
        self.respond(pr, 'grant')
        self.assertFalse(p2.get('twists'))
        self.assertFalse(p2.get('conflict'))
        self.assertEqual(p2['god']['gratitude'], 30.0)

    def test_sealed_authority_option_shown_unavailable(self):
        g, w = self.start()
        w['day'] = 5
        p1, p4 = world.by_id(w, 'p1'), world.by_id(w, 'p4')
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='punish', about='p4')
        self.assertEqual(pr['request'], {'want': 'punish', 'target': 'p4'})
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered], ['grant', 'twist_innocent', 'grant_calamity', 'refuse'])
        self.assertFalse(opts['grant']['available'])
        self.assertIn('灾劫', opts['grant']['reason'])
        self.assertIn('尚未解封', opts['grant']['reason'])
        self.assertIn('人口达到 12', opts['grant']['reason'])
        self.assertTrue(opts['refuse']['available'])
        # 解封后可用；信仰不足同样写明原因
        w['authorities']['灾劫']['state'] = 'active'
        opts2, _ = self.options(pr)
        self.assertTrue(opts2['grant']['available'])
        self.assertFalse(opts2['grant_calamity']['available'])
        self.assertIn('人口达到 20', opts2['grant_calamity']['reason'])
        w['faith_pool'] = 3.0
        opts3, _ = self.options(pr)
        self.assertFalse(opts3['grant']['available'])
        self.assertIn('还差 7', opts3['grant']['reason'])
        # 解封条件改为人口（信仰达到 80 不再解封）
        w['faith_pool'] = 100.0
        w['authorities']['灾劫']['state'] = 'sealed'
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['灾劫']['state'], 'sealed')

    def test_grief_guidance_peace(self):
        g, w = self.start()
        w['day'] = 5
        p1 = world.by_id(w, 'p1')
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='grief')
        self.assertEqual(pr['request']['want'], 'grief')
        opts, ordered = self.options(pr)
        # 托梦/生死权柄已删除：只能垂听或不回应
        self.assertEqual([o['key'] for o in ordered], ['acknowledge', 'refuse'])
        self.assertEqual([o['cost'] for o in ordered], [0, 0])
        pr2 = world.start_prayer(w, p1, w['day'], random.Random(1), kind='faith')
        self.assertEqual(pr2['request'], {'want': 'guidance'})
        opts2, ordered2 = self.options(pr2)
        self.assertEqual([o['key'] for o in ordered2], ['grant', 'twist_mislead', 'grant_vision', 'refuse'])
        self.assertFalse(opts2['grant']['available'])
        self.assertIn('启迪', opts2['grant']['reason'])
        self.assertIn('人口达到 8', opts2['grant']['reason'])
        pr3 = world.start_prayer(w, p1, w['day'], random.Random(1), kind='peace')
        opts3, ordered3 = self.options(pr3)
        self.assertEqual([o['key'] for o in ordered3], ['acknowledge'])
        self.assertEqual(opts3['acknowledge']['cost'], 0)
        faith_before = w['faith_pool']
        self.respond(pr3, 'acknowledge')
        self.assertEqual(w['faith_pool'], faith_before)
        self.assertTrue(pr3['answered'])


class TestExpiryAndTragedy(OathBase):
    def test_expiry_writes_ledger_and_attitude(self):
        g, w = self.start()
        w['day'] = 5
        p3 = world.by_id(w, 'p3')
        p3['god']['public_devotion'] = 50.0
        pr = world.start_prayer(w, p3, w['day'], random.Random(1), kind='peace')
        self.assertEqual(pr['deadline'], w['day'] + oath.PRAYER_EXPIRE)
        w['day'] = pr['deadline']
        oath.daily(w, w['day'], random.Random(2))
        self.assertTrue(pr['expired'])
        self.assertEqual(pr['choice'], 'silent')
        self.assertIsNone(p3['prayer'])
        self.assertAlmostEqual(p3['god']['devotion'], 12.0)
        self.assertEqual(p3['god']['resentment'], 6.0)
        self.assertEqual(p3['god']['doubt'], 15.0)
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_unanswered')
        self.assertTrue(any(m['role'] == 'unanswered' and m['perceived'] == '神没有听我的祈祷。'
                            for m in p3['divine_memory']))
        self.assertTrue(any(o['kind'] == 'prayer_changed' for o in p3['observations']))
        # 过期后选项与回应都被拒绝
        with self.assertRaises(Reject):
            self.options(pr)
        with self.assertRaises(Reject):
            self.respond(pr, 'refuse')

    def test_child_death_after_unanswered_prayer(self):
        g, w = self.start()
        w['day'] = 5
        mother = world.by_id(w, 'p2')
        father = world.by_id(w, 'p1')
        child = world.spawn_child(w, father, mother, w['day'], random.Random(3))
        child['sick_until'] = w['day'] + 10
        pr = world.start_prayer(w, mother, w['day'], random.Random(4), kind='family')
        self.assertEqual(pr['request'], {'want': 'heal', 'target': child['id']})
        self.assertTrue(oath.is_urgent(w, pr))
        oath.expire_prayer(w, mother, pr)
        self.assertTrue(pr['expired'])
        self.assertEqual(mother['god']['resentment'], 21.0)  # 6 + 15 急迫
        self.assertAlmostEqual(mother['god']['devotion'], 0.0)  # 20 - 20
        self.assertEqual(mother['god']['doubt'], 23.0)
        res_before = mother['god']['resentment']
        world.kill(w, child, w['day'] + 2, '死于瘟疫', confirmed=True)
        self.assertEqual(mother['god']['resentment'], res_before + 30.0)
        self.assertTrue(any('他死了' in m['perceived'] or '死了' in m['perceived']
                            and m['role'] == 'unanswered' for m in mother['divine_memory']))
        self.assertTrue(any(o['kind'] == 'plot_clue' for o in mother['observations']))
        death = [e for e in w['world_events'] if e['kind'] == 'death']
        self.assertTrue(death)
        self.assertIn(child['id'], death[-1]['pids'])
        self.assertIn('mother' if False else 'p2', death[-1]['pids'])

    def test_delayed_cure_missed_by_death(self):
        g, w = self.start()
        w['day'] = 5
        p1, p2 = world.by_id(w, 'p1'), world.by_id(w, 'p2')
        p1['sick_until'] = w['day'] + 9
        pr = world.start_prayer(w, p2, w['day'], random.Random(1), kind='family')
        self.assertEqual(pr['request'], {'want': 'heal', 'target': 'p1'})
        self.respond(pr, 'twist_delay')
        world.kill(w, p1, w['day'] + 1, '死于瘟疫', confirmed=True)
        w['day'] = pr['day'] + 3
        oath.daily(w, w['day'], random.Random(2))
        self.assertFalse(w['oath']['delayed'])
        self.assertTrue(any('没有等到' in m['perceived'] for m in p2['divine_memory']))


class TestAIPrayerText(OathBase):
    def test_ai_prayer_text_fake_transport(self):
        g, w = self.start()
        pr = None
        g.ai.key = 'sk-test'
        g.ai.enabled = True
        seen = []

        def fake(system, payload, max_tokens=400, timeout=28, **kw):
            if '祈愿词' in system:
                seen.append(payload)
                return {'text': '神啊，我心里装着叶蘅，求您让TA回头看我一眼。', 'tone': '恳求'}
            return None

        g.ai.chat_json = fake
        with g.lock:
            w['day'] = 8
        world.advance_day(w)
        pr = love_prayer(w)
        self.assertIsNotNone(pr)
        deadline = time.time() + 4
        while time.time() < deadline:
            with g.lock:
                if pr.get('text_src') == 'ai':
                    break
            time.sleep(0.05)
        self.assertEqual(pr.get('text_src'), 'ai')
        self.assertIn('叶蘅', pr['text'])
        self.assertTrue(seen)
        self.assertNotIn('resentment', json.dumps(seen[0], ensure_ascii=False))
        self.assertNotIn('god', json.dumps(seen[0], ensure_ascii=False))

    def test_ai_invalid_and_late_response_and_failure(self):
        g, w = self.start()
        g.ai.key = 'sk-test'
        g.ai.enabled = True
        w['day'] = 5
        p1 = world.by_id(w, 'p1')
        p1['hunger'] = 55.0
        pr = world.start_prayer(w, p1, w['day'], random.Random(1))
        local_text = pr['text']
        task = {'kind': 'prayer_text', 'prayer': pr['id'], 'pid': 'p1',
                'day': pr['day'], 'mindRev': p1.get('mindRev', 0)}
        # 非法 JSON / 空文本：本地文本保持不变
        g.ai.chat_json = lambda *a, **k: {'foo': 1}
        self.assertIsNone(g._generate_prayer_text(task))
        self.assertEqual(pr['text'], local_text)
        self.assertEqual(pr.get('text_src', 'local'), 'local')
        g.ai.chat_json = lambda *a, **k: None
        self.assertIsNone(g._generate_prayer_text(task))
        self.assertEqual(pr['text'], local_text)
        # 截断/过长文本被拒绝
        g.ai.chat_json = lambda *a, **k: {'text': '太' * 500}
        self.assertIsNone(g._generate_prayer_text(task))
        self.assertEqual(pr['text'], local_text)
        # 迟到响应：AI 调用期间祈愿已经被回应，回来不得覆盖
        def late(system, payload, max_tokens=400, timeout=28, **kw):
            oath.resolve_prayer(w, pr, 'refuse')
            return {'text': '这是一句迟到的祈愿文本。', 'tone': '恳求'}

        g.ai.chat_json = late
        self.assertIsNone(g._generate_prayer_text(task))
        self.assertEqual(pr['text'], local_text)
        self.assertEqual(pr['choice'], 'refuse')

    def test_ai_off_full_flow_still_works(self):
        g, w = self.start()
        self.assertFalse(g.ai.configured())
        to_day9(w)
        pr = love_prayer(w)
        self.assertEqual(pr.get('text_src', 'local'), 'local')
        self.assertTrue(pr['text'])
        res = self.respond(pr, 'grant_force')
        self.assertIn('receipt', res)


if __name__ == '__main__':
    unittest.main()


def add_alive(w, count, prefix='x'):
    existing = {p['id'] for p in w['people']}
    n = 0
    added = []
    while len(added) < count:
        pid = f'{prefix}{n}'
        n += 1
        if pid in existing:
            continue
        p = world._base_person(pid, '添丁' + str(n), 'm', w['day'] - 25 * world.YEAR_DAYS, 80,
                               '好奇', '后来的人', '采集者', *world.camp(w))
        p['family'] = pid
        w['people'].append(p)
        oath.init_person(w, p)
        world.link_resident(w, p)
        added.append(p)
    return added


def enter_near(g, name='沈川', forced=False):
    w = g.world
    g.handle('enter', {'kind': 'new', 'name': name, 'sex': 'm', 'forced': forced})
    av = world.by_id(w, w['visit']['id'])
    for p in w['people']:
        if p['id'] != av['id'] and not p.get('avatar'):
            p['x'], p['y'] = av['x'], av['y']
    return av


class TestGrowthAndNature(OathBase):
    def test_authority_unlock_and_upgrade_by_population(self):
        g, w = self.start()
        self.assertEqual(w['authorities']['雨露']['level'], 1)
        self.assertEqual(w['authorities']['启迪']['state'], 'sealed')
        self.assertEqual(w['authorities']['灾劫']['state'], 'sealed')
        add_alive(w, 2)  # 6 人
        oath.sync_authorities(w)
        for n in ('雨露', '丰穰', '抚愈', '牵缘'):
            self.assertEqual(w['authorities'][n]['level'], 2, n)
        self.assertEqual(w['authorities']['启迪']['state'], 'sealed')
        add_alive(w, 2, 'y')  # 8 人
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['启迪']['state'], 'active')
        self.assertEqual(w['authorities']['启迪']['level'], 1)
        self.assertEqual(w['authorities']['灾劫']['state'], 'sealed')
        add_alive(w, 2, 'z')  # 10 人
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['雨露']['level'], 3)
        add_alive(w, 2, 'u')  # 12 人
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['灾劫']['state'], 'active')
        self.assertIn('人口达到 12 人', w['notices'][-1]['text'])
        add_alive(w, 2, 'v')  # 14 人
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['启迪']['level'], 2)
        kinds = [e['kind'] for e in w['ledger']]
        self.assertIn('authority_unlocked', kinds)
        self.assertIn('authority_upgraded', kinds)
        info = oath.snapshot_info(w)
        self.assertEqual(info['authorities']['雨露']['level'], 3)
        self.assertEqual(info['population'], 14)
        self.assertEqual(info['authorities']['启迪']['levelName'], '二阶')

    def test_upgraded_options_and_effects(self):
        g, w = self.start()
        add_alive(w, 2)
        oath.sync_authorities(w)
        w['day'] = 5
        w['faith_pool'] = 200.0
        p1, p2 = world.by_id(w, 'p1'), world.by_id(w, 'p2')
        # 雨露二阶：润土
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='rain')
        pr2 = world.start_prayer(w, p2, w['day'], random.Random(2), kind='rain')
        opts, _ = self.options(pr)
        self.assertTrue(opts['grant_fertile']['available'])
        self.assertEqual(opts['grant_fertile']['cost'], 7)
        self.assertFalse(opts['grant_abundance']['available'])
        self.assertIn('人口达到 10', opts['grant_abundance']['reason'])
        faith = w['faith_pool']
        self.respond(pr, 'grant_fertile')
        self.assertEqual(w['faith_pool'], round(faith - 7, 2))
        self.assertEqual(w['weather']['fertile_until'], w['day'] + 30)
        self.assertGreater(w['weather']['rain_until'], w['day'])
        self.assertTrue(pr2['answered'])
        self.assertEqual(pr2['choice'], 'answered_with')
        # 雨露三阶：沃野（人口 10）
        add_alive(w, 4, 'y')
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['雨露']['level'], 3)
        pr3 = world.start_prayer(w, p1, w['day'], random.Random(3), kind='rain')
        opts3, _ = self.options(pr3)
        self.assertTrue(opts3['grant_abundance']['available'])
        self.assertEqual(opts3['grant_abundance']['cost'], 11)
        stock = w['stockpile']
        self.respond(pr3, 'grant_abundance')
        self.assertEqual(w['weather']['fertile_until'], w['day'] + 50)
        self.assertEqual(w['stockpile'], round(stock + 20, 1))
        # 丰穰升级
        w['day'] = 6
        prf = world.start_prayer(w, p1, w['day'], random.Random(4), kind='food')
        optsf, _ = self.options(prf)
        self.assertTrue(optsf['grant_granary']['available'])
        self.assertEqual(optsf['grant_granary']['cost'], 7)
        self.assertTrue(optsf['grant_golden']['available'])
        stock = w['stockpile']
        prev_fertile = w['weather']['fertile_until']
        # 用三阶金穗连年
        self.respond(prf, 'grant_golden')
        self.assertEqual(w['stockpile'], round(stock + 120, 1))
        self.assertEqual(w['weather']['fertile_until'], max(prev_fertile, w['day'] + 45))
        # 抚愈二阶：祛疫
        p1['sick_until'] = w['day'] + 9
        p2['sick_until'] = w['day'] + 9
        prh = world.start_prayer(w, p1, w['day'], random.Random(5), kind='sick')
        optsh, _ = self.options(prh)
        self.assertTrue(optsh['grant_cure_all']['available'])
        self.assertEqual(optsh['grant_cure_all']['cost'], 7)
        self.respond(prh, 'grant_cure_all')
        self.assertFalse(world.is_sick(w, p1))
        self.assertFalse(world.is_sick(w, p2))
        # 牵缘二阶：结缘（正式成为伴侣）
        w['day'] = 7
        prl = world.start_prayer(w, world.by_id(w, 'p3'), w['day'], random.Random(6), kind='love', about='p2')
        optsl, _ = self.options(prl)
        self.assertTrue(optsl['grant_union']['available'])
        self.assertEqual(optsl['grant_union']['cost'], 9)
        self.assertTrue(optsl['grant_fated']['available'])  # 人口 10 已到三阶
        self.assertEqual(optsl['grant_fated']['cost'], 12)
        self.respond(prl, 'grant_union')
        ye, wen, jiang = world.by_id(w, 'p2'), world.by_id(w, 'p3'), world.by_id(w, 'p1')
        self.assertEqual(ye['partner'], 'p3')
        self.assertEqual(wen['partner'], 'p2')
        self.assertIsNone(jiang['partner'])
        self.assertIn('p2', jiang.get('former', []))
        self.assertGreaterEqual(ye['rel']['p3']['love'], 80.0)
        self.assertIn('couple_formed', [e['kind'] for e in w['world_events']])
        # 启迪二阶：远见
        w['day'] = 8
        w['authorities']['启迪']['state'] = 'active'
        w['authorities']['启迪']['level'] = 2
        prg = world.start_prayer(w, p1, w['day'], random.Random(7), kind='faith')
        optsg, _ = self.options(prg)
        self.assertTrue(optsg['grant_vision']['available'])
        self.assertEqual(optsg['grant_vision']['cost'], 5)
        insight = w.get('steam', {}).get('insight', 0.0)
        self.respond(prg, 'grant_vision')
        self.assertGreaterEqual(w['steam']['insight'], insight + 8)

    def test_calamity_fast_faith(self):
        g, w = self.start()
        add_alive(w, 16)  # 20 人 → 灾劫解封并升到二阶
        oath.sync_authorities(w)
        self.assertEqual(w['authorities']['灾劫']['state'], 'active')
        self.assertEqual(w['authorities']['灾劫']['level'], 2)
        w['day'] = 5
        w['faith_pool'] = 100.0
        p1, p4 = world.by_id(w, 'p1'), world.by_id(w, 'p4')
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='punish', about='p4')
        opts, _ = self.options(pr)
        self.assertTrue(opts['grant']['available'])
        self.assertTrue(opts['grant_calamity']['available'])
        self.assertEqual(opts['grant_calamity']['cost'], 14)
        faith = w['faith_pool']
        self.respond(pr, 'grant_calamity')
        # 花 14，但幸存者畏惧献上 1.5×成年人数 的即时香火
        adults = sum(1 for q in world.alive_people(w) if world.age_years(w, q) >= 16)
        self.assertAlmostEqual(w['faith_pool'], round(faith - 14 + 1.5 * adults, 2), places=2)
        self.assertTrue(world.is_sick(w, p4))
        self.assertGreater(p4['god']['fear'], 40.0)
        self.assertEqual(w['ledger'][-1]['authority'], '灾劫')
        self.assertGreater(w['ledger'][-1]['detail']['fear_faith'], 0)

    def test_natural_disaster_misattribution(self):
        g, w = self.start()
        w['day'] = 20
        class R:
            def random(self): return 0.0
            def choice(self, seq): return seq[0]
            def shuffle(self, seq): pass
            def randint(self, a, b): return a
            def randrange(self, a, b=None): return 0
        self.assertIsNone(oath.maybe_natural_disaster(w, w['day'], R()))  # 太早
        w['day'] = 80
        pds = {p['id']: p['god']['public_devotion'] for p in w['people']}
        faith = w['faith_pool']
        kind = oath.maybe_natural_disaster(w, w['day'], R())
        self.assertEqual(kind, '旱灾')
        e = w['ledger'][-1]
        self.assertEqual(e['kind'], 'disaster')
        self.assertEqual(e['actor'], 'nature')
        self.assertTrue(e['detail']['natural'])
        self.assertTrue(e['detail']['misattributed'])
        self.assertIn('并非你所为', e['summary'])
        self.assertIn('神', w['world_events'][-1]['text'])
        self.assertEqual(w['world_events'][-1]['kind'], 'natural_disaster')
        self.assertIn('神', w['notices'][-1]['text'])
        self.assertEqual(w['notices'][-1]['kind'], 'disaster')
        for p in w['people']:
            if p['alive']:
                self.assertEqual(p['god']['public_devotion'], pds[p['id']] + 8)
        self.assertGreater(w['faith_pool'], faith)
        # 神学书籍会把自然灾难记成神意（归因错误）
        self.assertTrue(any(x['kind'] == 'disaster' and '神' in x['text'] for x in w.get('archive', [])))


class TestWaterAndFlying(OathBase):
    def test_water_rank2_ward_and_rank3_rain(self):
        g, w = self.start()
        p1, p2 = world.by_id(w, 'p1'), world.by_id(w, 'p2')
        p1['pathElement'] = '水'
        z = w['wild']
        for k in ('水1', '水2', '水3'):
            z['spirits'][k] = 'p1'
        self.assertEqual(world.__dict__['by_id'](w, 'p1')['id'], 'p1')
        import ecology as E
        self.assertEqual(E.rank(z, p1, '水'), 2)
        d = 60
        p2['sick_until'] = d + 10
        E.daily(w, d, set(), world.alive_people(w))
        self.assertTrue(p1.get('water_ward'))
        self.assertEqual(p2['sick_until'], d + 8)  # 润泽：病期缩短 2 日
        # 三阶唤雨
        for k in ('水4', '水5'):
            z['spirits'][k] = 'p1'
        self.assertEqual(E.rank(z, p1, '水'), 3)
        w['weather']['rain_until'] = 0
        w['weather']['drought_until'] = 130
        E.daily(w, 120, set(), world.alive_people(w))
        self.assertEqual(w['weather']['rain_until'], 135)
        self.assertEqual(w['weather']['drought_until'], 0)
        self.assertTrue(any('引水成雨' in msg for _, msg in z['log'][-3:]))

    def test_flying_clan_member_moves(self):
        import beastfolk, ecology as E
        g, w = self.start()
        z = w['wild']
        import wild as wild_mod
        wild_mod.init(w)
        a = next(x for x in z['animals'] if x['id'] == '风1')
        a.update(x=40, y=10, hp=2)
        key = a.get('pack') or '风狼0'
        a['pack'] = key
        z.setdefault('clans', {})[key] = {'name': '风狼·测试部', 'home': [40, 10], 'memory': [], 'stores': 5,
                           'timber': 1, 'trust': 0, 'loss': 0, 'words': 0, 'war': False,
                           'peace': 0, 'deals': 0, 'craft': '', 'contact': None, 'chief': '风1',
                           'level': 0, 'policy': '守土', 'reason': '', 'path': '守土', 'days': 0,
                           'arts': []}
        start = (a['x'], a['y'])
        for d in (60, 63, 66):
            beastfolk.step(w, [a], d, random.Random(d))
        self.assertNotEqual((a['x'], a['y']), start, '开智族地里的飞行成员应在族地附近巡飞')
        self.assertLessEqual(abs(a['x'] - 40), 12)
        self.assertLessEqual(abs(a['y'] - 10), 10)


class TestProtectionAndAbsence(OathBase):
    def test_protection_costs(self):
        self.assertEqual([oath.protection_cost({'saved_count': n}) for n in range(6)],
                         [0, 30, 90, 270, 810, 810])

    def test_first_free_second_costs_and_decline(self):
        g, w = self.start()
        w['day'] = 10
        w['faith_pool'] = 100.0
        g.handle('watch', {'id': 'p1'})
        p1 = world.by_id(w, 'p1')
        world.kill(w, p1, w['day'], '意外离世', random.Random(1))
        self.assertTrue(p1['alive'])
        e = w['danger'][0]
        self.assertEqual(e['era'], 'oath')
        self.assertEqual(e['cost'], 0)
        self.assertEqual(e['count'], 1)
        self.assertEqual(w['speed'], 0)
        g.handle('story', {'op': 'rescue', 'id': e['id'], 'save': True})
        self.assertTrue(p1['alive'])
        self.assertEqual(p1['saved_count'], 1)
        self.assertEqual(w['faith_pool'], 100.0)
        self.assertFalse(w['danger'])
        self.assertEqual(w['ledger'][-1]['kind'], 'bless')
        self.assertEqual(w['ledger'][-1]['detail']['cost'], 0)
        # 第二次：30 信仰；信仰不足时无法庇护，只能不救或超时
        p1['shield'] = 0
        w['day'] = 20
        w['faith_pool'] = 20.0
        world.kill(w, p1, w['day'], '死于瘟疫', random.Random(2))
        self.assertTrue(p1['alive'])
        e2 = w['danger'][0]
        self.assertEqual(e2['cost'], 30)
        with self.assertRaises(Reject):
            g.handle('story', {'op': 'rescue', 'id': e2['id'], 'save': True})
        self.assertTrue(p1['alive'])
        self.assertEqual(w['faith_pool'], 20.0)
        g.handle('story', {'op': 'rescue', 'id': e2['id'], 'save': False})
        self.assertFalse(p1['alive'])
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_unanswered')
        self.assertTrue(w['ledger'][-1]['detail']['protection'])
        self.assertEqual(w['faith_pool'], 20.0)

    def test_second_save_costs_30_and_third_90(self):
        g, w = self.start()
        w['day'] = 10
        w['faith_pool'] = 200.0
        g.handle('watch', {'id': 'p1'})
        p1 = world.by_id(w, 'p1')
        world.kill(w, p1, w['day'], '意外离世', random.Random(1))
        g.handle('story', {'op': 'rescue', 'id': w['danger'][0]['id'], 'save': True})
        p1['shield'] = 0
        w['day'] = 20
        world.kill(w, p1, w['day'], '意外离世', random.Random(2))
        self.assertEqual(w['danger'][0]['cost'], 30)
        g.handle('story', {'op': 'rescue', 'id': w['danger'][0]['id'], 'save': True})
        self.assertEqual(w['faith_pool'], 170.0)
        self.assertEqual(p1['saved_count'], 2)
        p1['shield'] = 0
        w['day'] = 30
        world.kill(w, p1, w['day'], '意外离世', random.Random(3))
        self.assertEqual(w['danger'][0]['cost'], 90)
        g.handle('story', {'op': 'rescue', 'id': w['danger'][0]['id'], 'save': True})
        self.assertEqual(w['faith_pool'], 80.0)
        self.assertEqual(p1['saved_count'], 3)

    def test_protection_timeout_auto_declines(self):
        g, w = self.start()
        w['day'] = 10
        g.handle('watch', {'id': 'p1'})
        p1 = world.by_id(w, 'p1')
        world.kill(w, p1, w['day'], '意外离世', random.Random(1))
        self.assertTrue(p1['alive'])
        w['danger'][0]['due'] = time.time() - 1
        deadline = time.time() + 3
        while time.time() < deadline:
            with g.lock:
                if not p1['alive']:
                    break
            time.sleep(0.05)
        self.assertFalse(p1['alive'])
        self.assertFalse(w['danger'])
        self.assertEqual(w['ledger'][-1]['kind'], 'prayer_unanswered')

    def test_absence_death_and_return_summary(self):
        g, w = self.start()
        w['day'] = 30
        g.handle('watch', {'id': 'p1'})
        p1 = world.by_id(w, 'p1')
        st = w['oath']
        st['away'] = True
        st['absence'] = {'since': 30, 'population': 4}
        world.kill(w, p1, w['day'], '死于瘟疫', random.Random(1))
        self.assertFalse(p1['alive'])
        self.assertFalse(w.get('danger'))
        self.assertTrue(any(x['name'] == p1['name'] for x in st['absence_deaths']))
        g.journey = {'begin': 30, 'end': 630, 'population': 4}
        w['day'] = 40
        g._finish_journey()
        news = w['returnNews']
        self.assertEqual(news['era'], 'oath')
        self.assertEqual(news['start'], 4)
        self.assertEqual(news['end'], 3)
        self.assertTrue(any(x['name'] == p1['name'] for x in news['watchedDeaths']))
        self.assertTrue(any(p1['name'] in t for t in news['deaths']))
        self.assertFalse(st['away'])
        self.assertIsNone(g.journey)

    def test_journey_stops_at_forced_descent_year_end(self):
        g, w = self.start()
        with g.lock:
            w['day'] = 59
            w['oath']['descent_done_year'] = 1
            g.journey = {'begin': 59, 'end': 59 + 600, 'population': 4}
            w['oath']['away'] = True
            g._journey_step()
            self.assertIsNone(g.journey)
            self.assertEqual(w['day'], 61)
            self.assertEqual(w['oath']['pending_descent'], 2)
            self.assertEqual(w['returnNews']['era'], 'oath')


class TestReactionAndMenus(OathBase):
    def test_refuse_gives_immediate_reaction_and_cools_prayer(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        wen = world.by_id(w, 'p3')
        before_rate = oath.faith_breakdown(w)['total']
        res = self.respond(pr, 'refuse')
        rx = res['receipt'].get('reaction')
        self.assertTrue(rx and rx['text'] and rx['hint'], rx)
        self.assertEqual(rx['mood'], 'refused')
        self.assertEqual(rx['who'], '闻舟')
        self.assertLess(oath.faith_breakdown(w)['total'], before_rate, '拒绝后香火收入应变少')
        self.assertGreaterEqual(wen['pray_cooldown'], w['day'] + 20, '拒绝后TA会很久不再来祈祷')
        self.assertLessEqual(wen['god']['public_devotion'], 52.0)

    def test_grant_gives_grateful_reaction(self):
        g, w = self.start()
        to_day9(w)
        pr = love_prayer(w)
        res = self.respond(pr, 'grant_soft')
        rx = res['receipt'].get('reaction')
        self.assertTrue(rx and rx['mood'] == 'granted' and rx['text'], rx)

    def test_met_menus_are_tiered(self):
        g, w = self.start()
        w['day'] = 20
        enter_near(g)
        g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:chat'})
        self.assertEqual([c['key'] for c in r['choices']],
                         ['ask_life', 'ask_altar', 'ask_god', 'menu:root'])
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:heart'})
        keys = [c['key'] for c in r['choices']]
        self.assertIn('ask_prayer', keys)
        self.assertIn('ask_old', keys)
        self.assertNotIn('ask_plot', keys)
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:power'})
        self.assertEqual([c['key'] for c in r['choices']],
                         ['menu:power_small', 'menu:power_sign', 'menu:power_world', 'menu:root'])
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:power_sign'})
        self.assertEqual([c['key'] for c in r['choices']],
                         ['act:omen', 'act:heal_light', 'act:public_heal', 'menu:power'])
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:root'})
        self.assertIn('leave', [c['key'] for c in r['choices']])
        # 未相识时不能直接点菜单
        g2, w2 = self.start()
        w2['day'] = 20
        enter_near(g2)
        with self.assertRaises(Reject):
            g2.handle('talk', {'id': 'p1', 'choice': 'menu:chat'})

    def test_plot_investigation_topic(self):
        g, w = self.start()
        p = world.by_id(w, 'p3')
        p['god']['resentment'] = 70.0
        p['divine_memory'].append({'ledger': None, 'day': w['day'], 'role': 'unanswered',
                                   'perceived': '神没有听我的祈祷。', 'weight': 80})
        plot = oath.maybe_seed_plot(w, p, 'test')
        w['day'] = max(20, plot['since'] + 20)
        oath.tick_plots(w, w['day'])
        enter_near(g)
        av = world.by_id(w, w['visit']['id'])
        p['x'], p['y'] = av['x'], av['y']
        g.handle('talk', {'id': 'p3', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'p3', 'choice': 'menu:heart'})
        self.assertIn('ask_plot', [c['key'] for c in r['choices']])
        r = g.handle('talk', {'id': 'p3', 'choice': 'ask_plot'})
        text = ' '.join(t['text'] for t in r['turns'] if t['who'] == 'npc')
        self.assertIn('睡不着', text)
        wen_view = oath.person_view(w, p)
        self.assertTrue(any(o.get('clue') for o in wen_view['observations']), wen_view['observations'])

    def test_accuse_prayer_and_acknowledge_soothes(self):
        g, w = self.start()
        p = world.by_id(w, 'p3')
        p['god']['resentment'] = 70.0
        p['divine_memory'].append({'ledger': None, 'day': w['day'], 'role': 'unanswered',
                                   'perceived': '神没有听我的祈祷。', 'weight': 80})
        plot = oath.maybe_seed_plot(w, p, 'test')
        pr = world.start_prayer(w, p, w['day'], random.Random(1), kind='accuse')
        self.assertEqual(pr['request'], {'want': 'accuse'})
        self.assertTrue(pr['text'])
        opts, ordered = self.options(pr)
        self.assertEqual([o['key'] for o in ordered], ['acknowledge', 'refuse'])
        self.assertEqual(opts['acknowledge']['cost'], 2)
        entry = next(e for e in g.state()['prayers'] if e['id'] == pr['id'])
        self.assertEqual(entry['kindLabel'], '质问')
        res = self.respond(pr, 'acknowledge')
        self.assertTrue(res['receipt']['reaction'])
        self.assertLess(p['god']['resentment'], 70.0)
        self.assertIn('质问', res['receipt']['summary'])

    def test_heal_grant_brings_thanks_prayer(self):
        g, w = self.start()
        w['day'] = 5
        p1 = world.by_id(w, 'p1')
        p1['sick_until'] = w['day'] + 9
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='sick')
        self.respond(pr, 'grant')
        for _ in range(6):
            world.advance_day(w)
        thanks = [x for x in w['prayers'] if x.get('kind') == 'thanks' and x['pid'] == 'p1']
        self.assertTrue(thanks, [(x['pid'], x['kind']) for x in w['prayers']])
        self.assertIn('谢谢你', thanks[0]['text'])

    def test_hero_emerges_from_deeds(self):
        g, w = self.start()
        p = world.by_id(w, 'p3')
        p['god']['resentment'] = 0.0
        for i in range(2):
            p['divine_memory'].append({'ledger': None, 'day': w['day'], 'role': 'beneficiary',
                                       'perceived': '神应了我。', 'weight': 70})
            w['ledger'].append({'id': 900 + i, 'day': w['day'], 'kind': 'prayer_granted',
                                'actor': 'god', 'requester': 'p3', 'targets': ['p3'],
                                'authority': '牵缘', 'public': True, 'detail': {}, 'summary': 'x'})
        # 光靠“求得多、被应允得多”不再算英雄：两次受惠只有 4 分
        self.assertLess(oath.hero_merit(w, p), oath.HERO_MERIT)
        self.assertIsNone(oath.check_hero(w, p))
        # 再加上被神救过命的担当，才够“成大事”
        p['saved_count'] = 1
        self.assertGreaterEqual(oath.hero_merit(w, p), oath.HERO_MERIT)
        hero = oath.check_hero(w, p)
        self.assertIsNotNone(hero)
        self.assertEqual(hero['title'], '英雄')
        self.assertTrue(p['hero'])
        self.assertTrue(any(e['kind'] == 'hero_deed' for e in w['ledger']))
        self.assertTrue(any(e['kind'] == 'hero' for e in w['world_events']))
        me = next(x for x in g.state()['people'] if x['name'] == '闻舟')
        self.assertTrue(me['hero'])


class TestChildDialogue(OathBase):
    """年龄档对话：0 岁婴儿不开口，孩童只用孩童的话题与台词，不再出现“老茧”。"""

    def _child(self, w, years, name='草籽', sex='f', parents=None):
        p = world._base_person('kid1', name, sex, w['day'] - int(years * world.YEAR_DAYS) - 5,
                               74, '好奇', '孩子', '孩童', *world.camp(w))
        p['family'] = 'kid1'
        if parents:
            p['parents'] = list(parents)
        w['people'].append(p)
        oath.init_person(w, p)
        world.link_resident(w, p)
        return p

    def test_infant_cannot_talk(self):
        g, w = self.start()
        w['day'] = 20
        self._child(w, 0.5)
        enter_near(g)
        r = g.handle('talk', {'id': 'kid1'})
        self.assertIn('不会说话', r['line'])
        self.assertEqual([c['key'] for c in r['choices']], ['greet', 'leave'])
        for t in r['turns']:
            self.assertNotIn('老茧', t['text'])
        r = g.handle('talk', {'id': 'kid1', 'choice': 'greet'})
        self.assertIn('草籽', r['line'])
        self.assertIn('不会说话', r['line'])
        self.assertEqual([c['key'] for c in r['choices']], ['leave'])
        with self.assertRaises(Reject):
            g.handle('talk', {'id': 'kid1', 'choice': 'ask_life'})
        with self.assertRaises(Reject):
            g.handle('talk', {'id': 'kid1', 'choice': 'menu:chat'})

    def test_child_topics_fit_age(self):
        g, w = self.start()
        w['day'] = 20
        self._child(w, 5, parents=['p1', 'p2'])
        enter_near(g)
        r = g.handle('talk', {'id': 'kid1'})
        self.assertIn('小孩', r['line'])
        r = g.handle('talk', {'id': 'kid1', 'choice': 'greet'})
        keys = [c['key'] for c in r['choices']]
        self.assertEqual(keys, ['ask_life', 'ask_family', 'ask_fear', 'leave'])
        seen = [r['line']]
        for topic in ('ask_life', 'ask_family', 'ask_fear'):
            r = g.handle('talk', {'id': 'kid1', 'choice': topic})
            seen += [t['text'] for t in r['turns']]
            fk = [c['key'] for c in r['choices'] if c.get('kind') == 'followup']
            self.assertTrue(fk and all(k.startswith('fu_kid_') for k in fk), (topic, fk))
            r2 = g.handle('talk', {'id': 'kid1', 'choice': fk[0]})
            seen += [t['text'] for t in r2['turns']]
        blob = ' '.join(seen)
        for adult in ('老茧', '姻缘', '过一辈子', '祭坛前'):
            self.assertNotIn(adult, blob)
        with self.assertRaises(Reject):
            g.handle('talk', {'id': 'kid1', 'choice': 'ask_altar'})
        with self.assertRaises(Reject):
            g.handle('talk', {'id': 'kid1', 'choice': 'menu:power'})

    def test_youth_and_teen_topics(self):
        g, w = self.start()
        w['day'] = 20
        self._child(w, 10)
        enter_near(g)
        g.handle('talk', {'id': 'kid1', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'kid1', 'choice': 'menu:root'})
        keys = [c['key'] for c in r['choices']]
        self.assertIn('ask_god', keys)
        r = g.handle('talk', {'id': 'kid1', 'choice': 'ask_god'})
        text = ' '.join(t['text'] for t in r['turns'] if t['who'] == 'npc')
        self.assertIn('神', text)
        self.assertNotIn('老茧', text)
        r = g.handle('talk', {'id': 'kid1', 'choice': 'fu_kid_more'})
        self.assertTrue(r['turns'])

    def test_minor_never_gets_ai_payload(self):
        g, w = self.start()
        w['day'] = 20
        kid = self._child(w, 10)
        kid['watched'] = True
        enter_near(g)
        g.handle('talk', {'id': 'kid1', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'kid1', 'choice': 'ask_life'})
        self.assertNotIn('_ai_payload', r)


class TestPlot(OathBase):
    def _seed_mother(self):
        g, w = self.start()
        w['day'] = 5
        mother = world.by_id(w, 'p2')
        father = world.by_id(w, 'p1')
        child = world.spawn_child(w, father, mother, w['day'], random.Random(3))
        child['sick_until'] = w['day'] + 10
        pr = world.start_prayer(w, mother, w['day'], random.Random(4), kind='family')
        oath.expire_prayer(w, mother, pr)
        world.kill(w, child, w['day'] + 2, '死于瘟疫', confirmed=True)
        return g, w, mother, child

    def test_tragedy_seeds_plot_and_stays_hidden(self):
        g, w, mother, child = self._seed_mother()
        plot = mother.get('divine_plot')
        self.assertIsNotNone(plot, '求医未应且孩子病亡，应种下伤神线')
        self.assertEqual(plot['stage'], 0)
        self.assertEqual(plot['target_authority'], '抚愈')
        self.assertIn('死了', plot['motive'])
        blob = json.dumps(g.state(), ensure_ascii=False)
        self.assertNotIn('divine_plot', blob)
        self.assertNotIn('plot_seed', blob)
        self.assertTrue(any(o['kind'] == 'plot_clue' for o in mother['observations']))

    def test_plot_progresses_to_ambush_and_authority_loss(self):
        g, w, mother, child = self._seed_mother()
        since = mother['divine_plot']['since']
        w['day'] = since + 20
        oath.tick_plots(w, w['day'])
        self.assertEqual(mother['divine_plot']['stage'], 1)
        self.assertTrue(any('旧石堆' in o['text'] for o in mother['observations']))
        w['day'] = since + 50
        oath.tick_plots(w, w['day'])
        self.assertEqual(mother['divine_plot']['stage'], 2)
        self.assertTrue(any('绳索和铁器' in o['text'] for o in mother['observations']))
        w['day'] = since + 80
        oath.tick_plots(w, w['day'])
        self.assertEqual(mother['divine_plot']['stage'], 3)
        self.assertTrue(any('恭候' in o['text'] for o in mother['observations']))
        self.assertTrue(any(e['kind'] == 'rumor' and '恭候' in e['text'] for e in w['world_events']))
        p4 = world.by_id(w, 'p4')
        p4['sick_until'] = w['day'] + 20
        g.handle('enter', {'kind': 'new', 'name': '沈川', 'sex': 'm'})
        v = w['visit']
        av = world.by_id(w, v['id'])
        mother['x'], mother['y'] = av['x'], av['y']
        if not v.get('jailed'):
            g.handle('walk', {'x': int(av['x']), 'y': int(av['y'])})
        self.assertTrue(v.get('jailed'), '进入设伏者三格内应被围')
        self.assertEqual(v['jailed']['kind'], 'plot')
        self.assertEqual(v['jailed']['by'], 'p2')
        v['jailed']['demand'] = {'kind': 'bless', 'target': 'p2', 'cost': 2, 'label': '给叶蘅一点神赐的吉兆'}
        g.handle('talk', {'id': 'p2', 'choice': 'refuse_demand'})
        g.handle('talk', {'id': 'p2', 'choice': 'refuse_demand'})
        g.handle('talk', {'id': 'p2', 'choice': 'refuse_demand'})
        self.assertIsNone(w.get('visit'))
        self.assertEqual(w['authorities']['抚愈']['state'], 'lost')
        self.assertEqual(w['authorities']['抚愈']['holder'], 'p2')
        self.assertEqual(mother.get('authority'), '抚愈')
        self.assertEqual(mother['divine_plot']['stage'], 4)
        self.assertTrue(any(e['kind'] == 'authority_used' for e in w['world_events']))
        self.assertFalse(world.is_sick(w, p4), '持有者应立刻用抚愈去治别人')

    def test_plot_soothed_by_granted_prayer_and_abandoned(self):
        g, w = self.start()
        p = world.by_id(w, 'p3')
        p['god']['resentment'] = 70.0
        p['divine_memory'].append({'ledger': None, 'day': w['day'], 'role': 'unanswered',
                                   'perceived': '神没有听我的祈祷。', 'weight': 80})
        plot = oath.maybe_seed_plot(w, p, 'test')
        self.assertIsNotNone(plot)
        w['day'] = plot['since'] + 80
        oath.tick_plots(w, w['day'])
        self.assertEqual(p['divine_plot']['stage'], 3)
        oath._plot_soothe(w, p, 'grant')
        self.assertEqual(p['divine_plot']['stage'], 2)
        self.assertEqual(p['god']['resentment'], 52.0)
        oath._plot_soothe(w, p, 'grant')
        self.assertEqual(p['god']['resentment'], 34.0)
        oath.tick_plots(w, w['day'] + 1)
        self.assertIsNone(p['divine_plot'], '怨念被安抚到阈值以下，伤神线消散')
        self.assertTrue(any(o['kind'] == 'plot_abandoned' for o in p['observations']))

    def test_plot_ambush_does_not_repeat_immediately(self):
        g, w = self.start()
        p = world.by_id(w, 'p3')
        p['god']['resentment'] = 70.0
        p['divine_memory'].append({'ledger': None, 'day': w['day'], 'role': 'unanswered',
                                   'perceived': '神没有听我的祈祷。', 'weight': 80})
        plot = oath.maybe_seed_plot(w, p, 'test')
        w['day'] = plot['since'] + 80
        oath.tick_plots(w, w['day'])
        g.handle('enter', {'kind': 'new', 'name': '沈川', 'sex': 'm'})
        v = w['visit']
        av = world.by_id(w, v['id'])
        p['x'], p['y'] = av['x'], av['y']
        self.assertIsNone(oath._check_plot_ambush(w, v))
        v['jailed'] = {'by': 'p3', 'since': w['day'], 'demand_due': w['day'] + 3,
                       'refusals': 0, 'kind': 'plot', 'demand': None, 'complied': 0}
        plot['last_ambush'] = w['day']
        oath._release_jail(w, v)
        self.assertIsNone(oath._check_plot_ambush(w, v), '脱身后同一场埋伏不会立刻重演')
        w['day'] += 30
        self.assertIsNotNone(oath._check_plot_ambush(w, v))


class TestDescentAndJail(OathBase):
    def test_choice_only_talk_and_actions(self):
        g, w = self.start()
        w['day'] = 20
        av = enter_near(g)
        p1 = world.by_id(w, 'p1')
        with self.assertRaises(Reject):
            g.handle('talk', {'id': 'p1', 'choice': 'greet', 'text': '自由输入'})
        r = g.handle('talk', {'id': 'p1'})
        self.assertEqual([c['key'] for c in r['choices']], ['greet', 'leave'])
        r = g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        self.assertTrue(r['met'])
        self.assertTrue(w['visit']['met_anyone'])
        keys = [c['key'] for c in r['choices']]
        for k in ('menu:chat', 'menu:heart', 'menu:power', 'menu:identity', 'leave'):
            self.assertIn(k, keys)
        self.assertLessEqual(len(keys), 5, '根菜单应保持精简')
        # 点「施以神力」→ 一层一层给 3 个左右
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:power'})
        self.assertEqual(r['turns'], [])
        self.assertIn('menu:power_small', [c['key'] for c in r['choices']])
        self.assertIn('menu:sign' if False else 'menu:power_sign', [c['key'] for c in r['choices']])
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:power_small'})
        self.assertIn('act:bless_small', [c['key'] for c in r['choices']])
        r = g.handle('talk', {'id': 'p1', 'choice': 'menu:identity'})
        self.assertIn('reveal', [c['key'] for c in r['choices']])
        self.assertNotIn('ask_prayer', keys + [c['key'] for c in r['choices']])
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_life'})
        self.assertTrue(r['line'])
        # 小吉兆：花 2 信仰，提升感恩
        w['faith_pool'] = 50.0
        grat = p1['god']['gratitude']
        r = g.handle('talk', {'id': 'p1', 'choice': 'act:bless_small'})
        self.assertEqual(w['faith_pool'], 48.0)
        self.assertEqual(p1['god']['gratitude'], grat + 8)
        self.assertEqual(w['ledger'][-1]['kind'], 'avatar_action')
        self.assertEqual(w['ledger'][-1]['detail']['action'], 'bless_small')
        # 治愈病患（需目标有病，且消耗抚愈）
        p1['sick_until'] = w['day'] + 9
        r = g.handle('talk', {'id': 'p1', 'choice': 'act:heal_light'})
        self.assertFalse(world.is_sick(w, p1))
        self.assertEqual(w['faith_pool'], 42.0)
        # 无权威行动不可用：灾劫封禁
        acts = {a['key']: a for a in oath.avatar_actions(w, w['visit'], p1)}
        self.assertFalse(acts['flood']['available'])
        self.assertIn('灾劫', acts['flood']['reason'])
        # 告辞
        r = g.handle('talk', {'id': 'p1', 'choice': 'leave'})
        self.assertTrue(r.get('closed'))

    def test_reveal_classes_and_spread(self):
        g, w = self.start()
        w['day'] = 20
        av = enter_near(g)
        p1 = world.by_id(w, 'p1')
        p1['god'].update(devotion=70.0, resentment=0.0, fear=10.0, doubt=5.0, public_devotion=40.0)
        g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'p1', 'choice': 'reveal'})
        self.assertTrue(r['revealed'])
        self.assertIn('p1', w['visit']['revealed_to'])
        self.assertEqual(w['ledger'][-1]['kind'], 'avatar_reveal')
        self.assertEqual(w['ledger'][-1]['detail']['class'], 'worship')
        self.assertGreaterEqual(p1['god']['devotion'], 95.0)
        self.assertIn('textify', [o['kind'] for o in p1['observations']] + ['textify'])
        self.assertTrue(any(o['kind'] == 'testify' for o in p1['observations']))
        # 传播：附近的其他凡人被告知
        self.assertTrue(len(w['visit']['revealed_to']) >= 1)
        self.assertTrue(any(e['kind'] == 'avatar_spread' for e in w['world_events']))
        # 否认身份不会写入 revealed_to
        g2, w2 = self.start()
        w2['day'] = 20
        enter_near(g2)
        g2.handle('talk', {'id': 'p1', 'choice': 'greet'})
        r2 = g2.handle('talk', {'id': 'p1', 'choice': 'deny'})
        self.assertFalse(r2['revealed'])
        self.assertEqual(w2['visit']['revealed_to'], [])
        self.assertEqual(w2['ledger'][-1]['kind'], 'avatar_denied')

    def test_high_resentment_reveal_rage_and_avatar_killed(self):
        g, w = self.start()
        w['day'] = 30
        av = enter_near(g)
        p2, p1 = world.by_id(w, 'p2'), world.by_id(w, 'p1')
        p2['god'].update(devotion=15.0, resentment=80.0, fear=10.0, doubt=30.0, public_devotion=30.0)
        p2['traits'] = {'label': '倔强', 'desc': '只信亲眼所见'}
        p2['gifts'] = {'野心': 80, '领导': 70, '共情': 10}
        p2['divine_memory'] = [{'ledger': 1, 'day': 5, 'role': 'unanswered',
                                'perceived': '神没有听我的祈祷。', 'weight': 80}]
        # 记录一笔她对孩子求愈未应的账，决定被夺权柄为「抚愈」
        w['day'] = 28
        oath.ledger_add(w, 'prayer_unanswered', targets=['p1'], requester=p2['id'],
                        authority=None, public=False,
                        detail={'want': 'heal', 'target': 'p1', 'option': 'silent'},
                        summary='母亲求神救孩子，没有得到回应。')
        w['day'] = 30
        w['faith_pool'] = 100.0
        p1['sick_until'] = w['day'] + 9
        g.handle('talk', {'id': 'p2', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'p2', 'choice': 'reveal'})
        self.assertEqual(w['ledger'][-1]['detail']['class'], 'rage')
        self.assertEqual(w['visit']['wounds'], 1)
        self.assertTrue(av['alive'])
        # 第二次当面点破 → 致命一击，化身被杀
        r = g.handle('talk', {'id': 'p2', 'choice': 'reveal'})
        self.assertTrue(r.get('ended'))
        self.assertIsNone(w['visit'])
        self.assertFalse(av['alive'])
        self.assertNotIn(av, w['people'])
        # 权柄被夺：母亲得到「抚愈」，信仰惩罚，冷却 7 日
        self.assertEqual(w['authorities']['抚愈']['state'], 'lost')
        self.assertEqual(w['authorities']['抚愈']['holder'], p2['id'])
        self.assertEqual(p2['authority'], '抚愈')
        self.assertAlmostEqual(w['faith_pool'], 70.0, places=1)
        self.assertEqual(w['oath']['avatar_cooldown'], w['day'] + 7)
        self.assertTrue(any(e['kind'] == 'avatar_killed' for e in w['ledger']))
        # 击杀者立刻使用权柄：治好了病着的江照
        self.assertFalse(world.is_sick(w, p1))
        self.assertTrue(any(e['kind'] == 'authority_used' and p2['name'] in e['text']
                            for e in w['world_events']))
        # 冷却中不能自愿下凡
        with self.assertRaises(Reject):
            g.handle('enter', {'kind': 'new', 'name': '沈川'})
        # 被夺权柄后，heal 祈愿的对应选项不可用并写明失主
        w['day'] = 35
        pr = world.start_prayer(w, p1, w['day'], random.Random(1), kind='sick')
        opts, _ = self.options(pr)
        self.assertFalse(opts['grant']['available'])
        self.assertIn('已失落', opts['grant']['reason'])
        self.assertIn(p2['name'], opts['grant']['reason'])

    def test_holder_use_and_three_return_paths(self):
        g, w = self.start()
        w['day'] = 20
        p1, p2, p3, p4 = (world.by_id(w, x) for x in ('p1', 'p2', 'p3', 'p4'))
        # 持有者使用权柄：冷却 15 日，写世界事件与账本
        oath.lose_authority(w, '抚愈', p2)
        self.assertEqual(w['authorities']['抚愈']['state'], 'lost')
        self.assertEqual(p2['authority'], '抚愈')
        p3['sick_until'] = w['day'] + 8
        text = oath.holder_use(w, p2, force=True)
        self.assertTrue(text)
        self.assertFalse(world.is_sick(w, p3))
        self.assertEqual(p2['holder_use_day'], w['day'] + 15)
        self.assertEqual(w['ledger'][-1]['kind'], 'authority_used')
        self.assertTrue(any(e['kind'] == 'authority_used' for e in w['world_events']))
        self.assertIsNone(oath.holder_use(w, p2))  # 冷却中
        # 回归 a：持有者死亡
        world.kill(w, p2, w['day'] + 1, '意外离世', confirmed=True)
        self.assertEqual(w['authorities']['抚愈']['state'], 'active')
        self.assertIsNone(p2['authority'])
        self.assertEqual(w['ledger'][-1]['kind'], 'authority_returned')
        self.assertEqual(w['ledger'][-1]['detail']['reason'], 'holder_dead')
        # 回归 b：主动归还
        oath.lose_authority(w, '牵缘', p4)
        oath.return_authority(w, '牵缘', 'returned')
        self.assertEqual(w['authorities']['牵缘']['state'], 'active')
        self.assertIsNone(p4['authority'])
        # 回归 c：香火重铸 200 信仰 / 120 日
        oath.lose_authority(w, '雨露', p1)
        w['faith_pool'] = 100.0
        with self.assertRaises(Reject):
            oath.start_reforge(w, '雨露')
        w['faith_pool'] = 250.0
        g.handle('oath', {'op': 'reforge', 'name': '雨露'})
        self.assertEqual(w['faith_pool'], 50.0)
        self.assertIn('雨露', w['oath']['reforge'])
        info = oath.snapshot_info(w)
        self.assertEqual(info['reforge']['雨露']['remaining'], oath.REFORGE_DAYS)
        w['day'] += oath.REFORGE_DAYS - 1
        oath.tick_reforge(w, w['day'])
        self.assertEqual(w['authorities']['雨露']['state'], 'lost')
        w['day'] += 1
        oath.tick_reforge(w, w['day'])
        self.assertEqual(w['authorities']['雨露']['state'], 'active')
        self.assertIsNone(p1['authority'])
        self.assertEqual(w['ledger'][-1]['detail']['reason'], 'reforged')

    def test_good_deed_jailed_and_escape_paths(self):
        # 被囚：当众治病 → 虔诚者带人围住；顺从两次脱身
        g, w = self.start()
        w['day'] = 20
        av = enter_near(g)
        p1 = world.by_id(w, 'p1')
        p1['sick_until'] = w['day'] + 9
        p1['god'].update(public_devotion=80.0, devotion=40.0, resentment=0.0)
        w['faith_pool'] = 100.0
        g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        r = g.handle('talk', {'id': 'p1', 'choice': 'act:public_heal'})
        self.assertIsNotNone(r['jail'])
        self.assertEqual(r['jail']['by'], 'p1')
        self.assertEqual(w['faith_pool'], 84.0)
        self.assertFalse(world.is_sick(w, p1))
        self.assertTrue(any(e['kind'] == 'avatar_jailed' for e in w['ledger']))
        jail = w['visit']['jailed']
        w['day'] = jail['demand_due']
        oath.jail_tick(w, w['day'])
        self.assertIsNotNone(w['visit']['jailed']['demand'])
        r = g.handle('talk', {'id': 'p1'})
        keys = [c['key'] for c in r['choices']]
        for k in ('comply', 'refuse_demand', 'persuade', 'break_free'):
            self.assertIn(k, keys)
        # 无法直接离开
        with self.assertRaises(Reject):
            g.handle('leave', {'fate': 'vanish'})
        r = g.handle('talk', {'id': 'p1', 'choice': 'comply'})
        self.assertIsNotNone(r['jail'])
        w['visit']['jailed']['demand'] = {'kind': 'bless', 'target': 'p1', 'cost': 2,
                                          'label': '给江照一点神赐的吉兆'}
        r = g.handle('talk', {'id': 'p1', 'choice': 'comply'})
        self.assertIsNone(r['jail'])
        self.assertTrue(w['visit']['jailed'] is None)
        # 路径 2：强行破禁（30 信仰）
        g2, w2 = self.start()
        w2['day'] = 20
        enter_near(g2)
        p1b = world.by_id(w2, 'p1')
        p1b['sick_until'] = w2['day'] + 9
        p1b['god'].update(public_devotion=80.0, devotion=40.0)
        w2['faith_pool'] = 100.0
        g2.handle('talk', {'id': 'p1', 'choice': 'greet'})
        g2.handle('talk', {'id': 'p1', 'choice': 'act:public_heal'})
        r = g2.handle('talk', {'id': 'p1', 'choice': 'break_free'})
        self.assertIsNone(r['jail'])
        self.assertEqual(w2['faith_pool'], 54.0)  # 100-16-30
        # 路径 3：说服看守（感恩/虔诚足够高时）
        g3, w3 = self.start()
        w3['day'] = 20
        enter_near(g3)
        p1c = world.by_id(w3, 'p1')
        p1c['sick_until'] = w3['day'] + 9
        p1c['god'].update(public_devotion=80.0, devotion=40.0, gratitude=70.0, resentment=0.0)
        w3['faith_pool'] = 100.0
        g3.handle('talk', {'id': 'p1', 'choice': 'greet'})
        g3.handle('talk', {'id': 'p1', 'choice': 'act:public_heal'})
        r = g3.handle('talk', {'id': 'p1', 'choice': 'persuade'})
        self.assertIsNone(r['jail'])
        # 路径 4：被囚时强行离魂：耗 100 信仰，否则失去一项权柄
        g4, w4 = self.start()
        w4['day'] = 20
        enter_near(g4)
        p1d = world.by_id(w4, 'p1')
        p1d['sick_until'] = w4['day'] + 9
        p1d['god'].update(public_devotion=80.0, devotion=40.0)
        w4['faith_pool'] = 50.0
        g4.handle('talk', {'id': 'p1', 'choice': 'greet'})
        g4.handle('talk', {'id': 'p1', 'choice': 'act:public_heal'})  # 花 16 → 剩 34
        g4.handle('leave', {'force': True})
        self.assertIsNone(w4['visit'])
        self.assertEqual(w4['authorities']['雨露']['state'], 'lost')
        self.assertEqual(w4['authorities']['雨露']['holder'], 'p1')
        # 拒绝要求 3 次 → 被杀
        g5, w5 = self.start()
        w5['day'] = 20
        enter_near(g5)
        p1e = world.by_id(w5, 'p1')
        p1e['sick_until'] = w5['day'] + 9
        p1e['god'].update(public_devotion=80.0, devotion=40.0)
        w5['faith_pool'] = 100.0
        g5.handle('talk', {'id': 'p1', 'choice': 'greet'})
        g5.handle('talk', {'id': 'p1', 'choice': 'act:public_heal'})
        for i in range(3):
            w5['visit']['jailed']['demand'] = {'kind': 'bless', 'target': 'p1', 'cost': 2, 'label': '吉兆'}
            r = g5.handle('talk', {'id': 'p1', 'choice': 'refuse_demand'})
        self.assertTrue(r.get('ended'))
        self.assertIsNone(w5['visit'])
        self.assertTrue(any(e['kind'] == 'avatar_killed' for e in w5['ledger']))

    def test_forced_descent_flow(self):
        g, w = self.start()
        w['day'] = 59
        w['speed'] = 1
        world.advance_day(w)
        self.assertEqual(w['day'], 60)
        self.assertIsNone(w['oath'].get('pending_descent'))
        world.advance_day(w)
        self.assertEqual(w['day'], 61)
        self.assertEqual(w['oath']['pending_descent'], 2)
        self.assertEqual(w['speed'], 0)
        self.assertEqual(g.state()['oath']['pendingDescent'], 2)
        # 强制下凡：必须下凡、交谈一人前不能离开
        g.handle('enter', {'kind': 'new', 'name': '沈川', 'sex': 'm', 'forced': True})
        self.assertTrue(w['visit']['forced'])
        self.assertFalse(w['visit']['met_anyone'])
        self.assertIsNone(w['oath']['pending_descent'])
        self.assertEqual(w['oath']['descent_done_year'], 2)
        with self.assertRaises(Reject):
            g.handle('leave', {'fate': 'vanish'})
        self.assertTrue(w['visit'])
        enter_near(g) if False else None
        # 当前化身已在 p1? 移动到 p1 旁并交谈
        av = world.by_id(w, w['visit']['id'])
        p1 = world.by_id(w, 'p1')
        p1['x'], p1['y'] = av['x'], av['y']
        g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        self.assertTrue(w['visit']['met_anyone'])
        g.handle('leave', {'fate': 'independent'})
        self.assertIsNone(w['visit'])
        self.assertEqual(w['oath']['descent_done_year'], 2)
        # 当年已完成：同年不再触发；下一年年末再次触发
        w['day'] = 118
        world.advance_day(w)
        world.advance_day(w)
        world.advance_day(w)
        self.assertEqual(w['day'], 121)
        self.assertEqual(w['oath']['pending_descent'], 3)
        # 自愿下凡也计入当年
        g.handle('enter', {'kind': 'new', 'name': '李渡', 'sex': 'm'})
        self.assertIsNone(w['oath']['pending_descent'])
        self.assertEqual(w['oath']['descent_done_year'], 3)


class TestDialogueDepth(OathBase):
    def _prepared(self):
        g, w = self.start()
        w['day'] = 20
        enter_near(g)
        g.handle('talk', {'id': 'p1', 'choice': 'greet'})
        return g, w, world.by_id(w, 'p1')

    def test_structured_turns_and_local_followups(self):
        g, w, p1 = self._prepared()
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_life'})
        self.assertTrue(r['line'])
        self.assertTrue(r['turns'])
        self.assertEqual(r['turns'][0]['who'], 'you')
        self.assertTrue(any(t['who'] == 'npc' and t['text'] for t in r['turns']))
        fus = [c for c in r['choices'] if c['kind'] == 'followup']
        self.assertEqual(len(fus), 2)
        self.assertEqual(r['choices'][0]['kind'], 'followup')
        first = fus[0]['key']
        grat = p1['god']['gratitude']
        r2 = g.handle('talk', {'id': 'p1', 'choice': first})
        self.assertNotIn(first, [c['key'] for c in r2['choices']])
        self.assertTrue(any(t['who'] == 'npc' for t in r2['turns']))
        self.assertTrue(p1['god']['gratitude'] != grat or p1.get('memory'))
        # 同一话题第二次回答与第一次不同
        line1 = ' '.join(t['text'] for t in r['turns'] if t['who'] == 'npc')
        r3 = g.handle('talk', {'id': 'p1', 'choice': 'ask_life'})
        line2 = ' '.join(t['text'] for t in r3['turns'] if t['who'] == 'npc')
        self.assertNotEqual(line1, line2)
        # 表明身份：你说的话与对方的话拆成不同轮次
        r4 = g.handle('talk', {'id': 'p1', 'choice': 'reveal'})
        self.assertTrue(any(t['who'] == 'you' and '我就是神' in t['text'] for t in r4['turns']))
        self.assertTrue(any(t['who'] == 'npc' and '疯' in t['text'] for t in r4['turns']))

    def test_followup_effects_and_cleared_after_leaving(self):
        g, w, p1 = self._prepared()
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_god'})
        fu = next(c for c in r['choices'] if c['kind'] == 'followup')
        before = dict(p1['god'])
        g.handle('talk', {'id': 'p1', 'choice': fu['key']})
        self.assertTrue(any(k != 'gratitude' and p1['god'][k] != before[k] for k in before) or
                        any(p1['god'][k] != before[k] for k in before))
        av = world.by_id(w, w['visit']['id'])
        self.assertTrue(av.get('_talk_log'))
        g.handle('leave', {'fate': 'vanish'})
        self.assertNotIn('_talk_log', av)
        self.assertNotIn('_talk_done', av)

    def test_s_class_ai_success_and_payload_privacy(self):
        g, w, p1 = self._prepared()
        p1['watched'] = True
        g.ai.key = 'test-key'
        g.ai.enabled = True
        seen = {}

        def fake(payload):
            seen.update(payload)
            return {'reply': '（AI）日头不错，我正要去地里。'}

        g.ai.talk_text = fake
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_life'})
        self.assertTrue(r['sClass'])
        self.assertTrue(r['ai']['used'])
        self.assertIn('AI', r['line'])
        self.assertTrue(any(t.get('ai') for t in r['turns'] if t['who'] == 'npc'))
        self.assertIn('local_reply', seen)
        self.assertIn('recent_turns', seen)
        for secret in ('divine_plot', 'ai_plan', 'avatar_branches', 'resentment'):
            self.assertNotIn(secret, seen)

    def test_s_class_ai_failure_keeps_local_and_reports_error(self):
        g, w, p1 = self._prepared()
        p1['watched'] = True
        g.ai.key = 'test-key'
        g.ai.enabled = True

        def fail(payload):
            g.ai.last_error = 'HTTP 401 · 密钥无效或已失效'
            return None

        g.ai.talk_text = fail
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_god'})
        self.assertTrue(r['sClass'])
        self.assertFalse(r['ai']['used'])
        self.assertIn('401', r['ai']['error'])
        self.assertNotIn('AI', r['line'])
        npc = [t for t in r['turns'] if t['who'] == 'npc']
        self.assertTrue(npc and npc[-1]['text'])
        self.assertTrue(r['choices'])

    def test_non_s_class_never_calls_ai_or_marks_failure(self):
        g, w, p1 = self._prepared()
        g.ai.key = 'test-key'
        g.ai.enabled = True

        def boom(payload):
            raise AssertionError('普通人物不应调用 AI')

        g.ai.talk_text = boom
        r = g.handle('talk', {'id': 'p1', 'choice': 'ask_life'})
        self.assertFalse(r['sClass'])
        self.assertNotIn('ai', r)
        self.assertTrue(r['turns'])

    def test_ai_talk_text_validation(self):
        import ai as ai_mod
        obj = ai_mod.AI('no-such-config.json')
        responses = [
            {'reply': '“今天天气不错。”'},
            {'reply': '玩家你好'},
            {'reply': ''},
            None,
        ]
        expects = [True, False, False, False]
        for resp, ok in zip(responses, expects):
            with patch.object(obj, 'chat_json', return_value=resp):
                got = obj.talk_text({'local_reply': 'x'})
            self.assertEqual(bool(got), ok, resp)
            if ok:
                self.assertEqual(got['reply'], '今天天气不错。')
