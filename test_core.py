"""《神说》像素沙盒 · 本地核心测试（不联网、不调用模型）。"""
import tempfile
import unittest
from pathlib import Path

import game
import intent
import world


def fresh_game(mode='faith'):
    tmp = tempfile.TemporaryDirectory()
    g = game.Game(tmp.name)
    g.ai.key = ''
    g.ai.enabled = False
    g.start({'mode': mode, 'names': ['江照', '叶蘅', '闻舟', '苏砚']})
    g.handle('speed', {'value': 0})
    return g, tmp


def person(state, name):
    return next(p for p in state['people'] if p['name'] == name)


class CoreTest(unittest.TestCase):
    def tearDown(self):
        if getattr(self, 'g', None):
            self.g.ai.key = ''
            self.g.close()
        if getattr(self, 'tmp', None):
            self.tmp.cleanup()
        self.g = None
        self.tmp = None

    def test_start_and_basic_state(self):
        self.g, self.tmp = fresh_game('faith')
        s = self.g.state()
        self.assertTrue(s['started'])
        self.assertEqual(len(s['people']), 4)
        self.assertEqual(s['mode'], 'faith')
        self.assertEqual(s['speed'], 0)
        self.assertEqual(s['faith'], 25.0)
        self.assertTrue(world.tile_at(self.g.world, 21, 12) == world.TILE['camp'])

    def test_twist_flow_questions_preview_confirm(self):
        self.g, self.tmp = fresh_game('faith')
        r = self.g.decree({'text': '让叶蘅爱上闻舟'})
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'layer')
        r2 = self.g.answer({'token': r['token'], 'field': 'layer', 'answer': '情感'})
        self.assertEqual(r2['status'], 'preview')
        pv = r2['preview']
        self.assertEqual(pv['action'], 'twist_love')
        self.assertEqual(pv['cost'], 15)
        self.assertTrue(pv['can_confirm'])
        s = self.g.confirm({'token': r2['token']})
        helen = person(s, '叶蘅')
        wen = person(s, '闻舟')
        self.assertEqual(helen['twists'][0]['targetName'], '闻舟')
        self.assertEqual(helen['twists'][0]['layer'], '情感')
        self.assertTrue(helen['twists'][0]['aware'])
        self.assertEqual(person(s, '江照')['partner'], helen['id'])
        self.assertAlmostEqual(s['faith'], 10.0, places=1)
        self.assertEqual(wen['rel'][0]['pid'], helen['id'])

    def test_twist_target_question_and_cost_block(self):
        self.g, self.tmp = fresh_game('faith')
        r = self.g.decree({'text': '让叶蘅爱上别人'})
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'target')
        r2 = self.g.answer({'token': r['token'], 'field': 'target', 'answer': 'p4'})
        self.assertEqual(r2['status'], 'question')
        self.assertEqual(r2['question']['field'], 'layer')
        r3 = self.g.answer({'token': r2['token'], 'field': 'layer', 'answer': '记忆'})
        self.assertEqual(r3['status'], 'preview')
        self.assertTrue(r3['preview']['can_confirm'])
        self.g.confirm({'token': r3['token']})
        # 只剩 10 点信仰，再来一次 15 点的扭曲应被拦住
        r = self.g.decree({'text': '让苏砚爱上江照 扭曲情感'})
        if r['status'] == 'question':
            r = self.g.answer({'token': r['token'], 'field': r['question']['field'], 'answer': '情感'})
        self.assertEqual(r['status'], 'preview')
        self.assertFalse(r['preview']['can_confirm'])
        self.assertIn('信仰值不足', r['preview']['reason'])
        with self.assertRaises(ValueError):
            self.g.confirm({'token': r['token']})

    def test_resurrect_after_death(self):
        self.g, self.tmp = fresh_game('faith')
        w = self.g.world
        w['faith_pool'] = 100
        wen = world.by_id(w, 'p3')
        world.kill(w, wen, w['day'], '意外离世')
        self.assertFalse(wen['alive'])
        r = self.g.decree({'text': '复活闻舟'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['action'], 'resurrect')
        self.assertEqual(r['preview']['cost'], 30)
        s = self.g.confirm({'token': r['token']})
        wen_view = person(s, '闻舟')
        self.assertTrue(wen_view['alive'])
        self.assertEqual(s['faith'], 70.0)

    def test_resurrect_question_when_name_missing(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.decree({'text': '复活死者'})
        self.assertEqual(r['status'], 'reply')  # 没有人死去
        w = self.g.world
        world.kill(w, world.by_id(w, 'p4'), w['day'], '意外离世')
        r = self.g.decree({'text': '复活死者'})
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'person')
        self.assertEqual(r['question']['options'][0]['label'], '苏砚')

    def test_altar_bless_harvest_rain_and_free_mode(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.decree({'text': '在河边建一座祭坛'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['cost'], 0)
        s = self.g.confirm({'token': r['token']})
        self.assertEqual(len(s['altars']), 1)
        r = self.g.decree({'text': '赐苏砚长寿'})
        self.assertEqual(r['status'], 'preview')
        s = self.g.confirm({'token': r['token']})
        self.assertIn('长寿', person(s, '苏砚')['abilities'])
        before = s['stockpile']
        r = self.g.decree({'text': '让营地丰收'})
        s = self.g.confirm({'token': r['token']})
        self.assertGreater(s['stockpile'], before)
        r = self.g.decree({'text': '降雨'})
        s = self.g.confirm({'token': r['token']})
        self.assertGreater(s['weather']['rain_until'], s['day'])

    def test_unknown_and_dream(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.decree({'text': '让河水倒流'})
        self.assertEqual(r['status'], 'reply')
        self.assertIn('权柄', r['text'])
        r = self.g.decree({'text': '托梦给江照：明日去渡口看一看'})
        self.assertEqual(r['status'],'reply')

    def test_simulation_runs_and_prayers_happen(self):
        self.g, self.tmp = fresh_game('faith')
        w = self.g.world
        # 已过期祈祷会在百日后清理，逐日统计这段时间真正出现过的祈祷。
        seen=set()
        for _ in range(120):
            world.advance_day(w)
            seen.update(pr['id'] for pr in w['prayers'])
        self.assertEqual(w['day'], 121)
        self.assertEqual(w['year'], 3)
        self.assertTrue(all(0 <= p['hunger'] <= 100 for p in w['people'] if p['alive']))
        self.assertGreaterEqual(len(seen), 1)
        # 祈祷问题：赐福会回应祈祷
        w['stockpile'] = 200
        pr = next((x for x in w['prayers'] if not x['answered'] and not x['expired']), None)
        if pr:
            p = world.by_id(w, pr['pid'])
            self.assertTrue(p['alive'])
            s = self.g.watch({'id': p['id']})
            seen = person(s, p['name'])
            self.assertTrue(seen['watched'])

    def test_watch_and_local_monologue(self):
        self.g, self.tmp = fresh_game('faith')
        self.g.watch({'id': 'p2'})
        s = self.g.monologue({'id': 'p2'})
        helen = person(s, '叶蘅')
        self.assertTrue(helen['watched'])
        self.assertTrue(helen['thought'])
        self.assertEqual(helen['thoughtSrc'], 'local')

    def test_persistence_roundtrip(self):
        self.g, self.tmp = fresh_game('faith')
        r = self.g.decree({'text': '在营地旁建祭坛'})
        self.g.confirm({'token': r['token']})
        day = self.g.world['day']
        self.g.close()
        self.g = game.Game(self.tmp.name)
        self.g.ai.key = ''
        self.g.ai.enabled = False
        s = self.g.state()
        self.assertTrue(s['started'])
        self.assertEqual(s['day'], day)
        self.assertEqual(len(s['altars']), 1)

    def test_reset(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.reset()
        self.assertFalse(r['started'])
        self.assertFalse(self.g.world_path.exists())

    def test_ai_interpret_and_monologue_with_fake_transport(self):
        self.g, self.tmp = fresh_game('faith')
        self.g.ai.key = 'sk-test'
        self.g.ai.enabled = True

        def fake(system, payload, max_tokens=400, timeout=28, **kw):
            if '神谕解析器' in system:
                return {'action': 'twist_love', 'person': '苏砚', 'target': '江照', 'layer': '',
                        'ability': '', 'message': '', 'place': '', 'note': ''}
            if '内心独白' in system:
                return {'mood': '心乱', 'thought': '测试用的AI独白。'}
            return None

        self.g.ai.chat_json = fake
        r = self.g.decree({'text': '把苏砚的心扭到江照身上'})
        self.assertEqual(r['source'], 'AI')
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'layer')
        r2 = self.g.answer({'token': r['token'], 'field': 'layer', 'value': '因果'})
        self.assertEqual(r2['status'], 'preview')
        s = self.g.confirm({'token': r2['token']})
        self.assertEqual(person(s, '苏砚')['twists'][0]['layer'], '因果')
        self.g.watch({'id': 'p3'})
        s = self.g.monologue({'id': 'p3'})
        w3 = person(s, '闻舟')
        self.assertEqual(w3['thought'], '测试用的AI独白。')
        self.assertEqual(w3['thoughtSrc'], 'ai')

        # 传输失败时回退本地
        self.g.ai.chat_json = lambda *a, **k: None
        r = self.g.decree({'text': '让叶蘅爱上闻舟'})
        self.assertEqual(r['source'], '本地')
        self.assertEqual(r['status'], 'question')

    def test_ai_config_roundtrip(self):
        import ai as ai_mod
        self.g, self.tmp = fresh_game('faith')
        path = str(Path(self.tmp.name) / 'config.json')
        a = ai_mod.AI(path)
        st = a.configure({'base_url': 'https://example.com/v1', 'model': 'test-model', 'key': 'sk-abc', 'enabled': True})
        self.assertTrue(st['enabled'])
        self.assertTrue(Path(path).is_file())
        b = ai_mod.AI(path)
        self.assertEqual(b.key, 'sk-abc')
        self.assertEqual(b.model, 'test-model')
        self.assertEqual(b._endpoint(), 'https://example.com/v1/chat/completions')
        st = b.configure({'base_url': 'https://api.deepseek.com', 'model': 'deepseek-flash', 'clear_key': True, 'enabled': False})
        self.assertFalse(st['enabled'])
        self.assertFalse(st['hasKey'])

    # ------------------------------------------------------------------ 反馈迭代新增
    def test_prayers_scripted_kinds_sorting_expiry(self):
        self.g, self.tmp = fresh_game('faith')
        w = self.g.world
        for _ in range(10):
            world.advance_day(w)
        s = self.g.state()
        love = [x for x in s['prayers'] if x['kind'] == 'love']
        self.assertTrue(love, [x['kind'] for x in s['prayers']])
        self.assertEqual(love[0]['name'], '闻舟')
        # 加一个低痛苦值的祈祷：未关注时排在求缘之后
        su = world.by_id(w, 'p4')
        world.start_prayer(w, su, w['day'], __import__('random').Random(1), kind='peace')
        entries = world.prayer_entries(w)
        names = [e['name'] for e in entries]
        self.assertLess(names.index('闻舟'), names.index('苏砚'))
        self.assertGreater(entries[names.index('闻舟')]['pain'], entries[names.index('苏砚')]['pain'])
        # 关注苏砚后，她的祈祷排到最前
        su['watched'] = True
        entries = world.prayer_entries(w)
        self.assertEqual(entries[0]['name'], '苏砚')
        self.assertTrue(entries[0]['watched'])
        # 过期：祈祷停留 14 日
        start = love[0]['day']
        while w['day'] - start < world.PRAYER_EXPIRE + 1:
            world.advance_day(w)
        self.assertFalse(any(e['pid'] == 'p3' and e['kind'] == 'love' for e in world.prayer_entries(w)))
        old = next(x for x in w['prayers'] if x['pid'] == 'p3' and x['kind'] == 'love')
        self.assertTrue(old['expired'])

    def test_prayer_answered_by_twist(self):
        self.g, self.tmp = fresh_game('free')
        w = self.g.world
        for _ in range(10):
            world.advance_day(w)
        s = self.g.state()
        self.assertTrue(any(x['kind'] == 'love' and x['name'] == '闻舟' for x in s['prayers']))
        r = self.g.decree({'text': '让叶蘅爱上闻舟'})
        self.assertEqual(r['status'], 'question')
        r = self.g.answer({'token': r['token'], 'field': 'layer', 'value': '认知'})
        s = self.g.confirm({'token': r['token']})
        self.assertFalse(any(x['name'] == '闻舟' for x in s['prayers']))
        pr = next(x for x in self.g.world['prayers'] if x['pid'] == 'p3' and x['kind'] == 'love')
        self.assertTrue(pr['answered'])
        wen = world.by_id(self.g.world, 'p3')
        self.assertGreaterEqual(wen['awe'], 1)

    def test_disasters_and_plague_cure(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.decree({'text': '降下瘟疫'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['action'], 'disaster')
        self.assertEqual(r['preview']['cost'], 0)
        s = self.g.confirm({'token': r['token']})
        self.assertGreater(s['weather']['plague_until'], s['day'])
        sick = [p for p in s['people'] if p['sick']]
        self.assertGreaterEqual(len(sick), 1)
        world.advance_day(self.g.world)
        # 瘟疫首日施术者也可能病逝，选择仍在世的居民。
        healer=world.alive_people(self.g.world)[0]
        r = self.g.decree({'text': '赐'+healer['name']+'医术'})
        self.assertEqual(r['status'], 'preview')
        s = self.g.confirm({'token': r['token']})
        self.assertFalse(any(p['sick'] for p in s['people']))

    def test_disaster_question_and_cost(self):
        self.g, self.tmp = fresh_game('faith')
        self.g.world['faith_pool'] = 40.0
        r = self.g.decree({'text': '降下天灾'})
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'disaster')
        r = self.g.answer({'token': r['token'], 'field': 'disaster', 'value': '洪水'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['cost'], 25)
        s = self.g.confirm({'token': r['token']})
        self.assertGreater(s['weather']['flood_until'], s['day'])
        self.assertAlmostEqual(s['faith'], 15.0, places=1)
        # 旱灾：本地解析 + 信仰不足拦截
        r = self.g.decree({'text': '降下旱灾'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['cost'], 18)
        self.assertFalse(r['preview']['can_confirm'])

    def test_terraform_flow(self):
        self.g, self.tmp = fresh_game('free')
        r = self.g.decree({'text': '拔山'})
        self.assertEqual(r['status'], 'question')
        self.assertEqual(r['question']['field'], 'place')
        r = self.g.answer({'token': r['token'], 'field': 'place', 'value': '营地旁'})
        self.assertEqual(r['status'], 'preview')
        self.assertEqual(r['preview']['action'], 'terraform')
        self.assertEqual(r['preview']['highlight']['area'], 3)
        s = self.g.confirm({'token': r['token']})
        mountains = sum(row.count(world.TILE['mountain']) for row in s['map']['tiles'])
        self.assertGreaterEqual(mountains, 5)
        # 手势指定位置：引水成湖
        # Random terrain can already contain a lake here. Use a dry test patch.
        for y in range(17,20):
            for x in range(29,32):
                self.g.world['map']['tiles'][y][x]=0
        s=self.g.state()
        before_water = sum(row.count(world.TILE['water']) for row in s['map']['tiles'])
        r = self.g.submit_intent({'intent': {'action': 'terraform', 'shape': '引水成湖', 'tile': [30, 18]}})
        self.assertEqual(r['status'], 'preview')
        s = self.g.confirm({'token': r['token']})
        after_water = sum(row.count(world.TILE['water']) for row in s['map']['tiles'])
        self.assertEqual(after_water, before_water + 9)
        self.assertEqual(s['map']['tiles'][18][30], world.TILE['water'])
        # 育林
        self.g.world['map']['tiles'][8][32]=0
        s=self.g.state()
        before_tree = sum(row.count(world.TILE['tree']) for row in s['map']['tiles'])
        r = self.g.submit_intent({'intent': {'action': 'terraform', 'shape': '育林', 'tile': [32, 8]}})
        s = self.g.confirm({'token': r['token']})
        self.assertGreater(sum(row.count(world.TILE['tree']) for row in s['map']['tiles']), before_tree)
        # 营火周围动不得
        r = self.g.submit_intent({'intent': {'action': 'terraform', 'shape': '拔山', 'tile': [21, 12]}})
        self.assertEqual(r['status'], 'reply')
        self.assertIn('营火', r['text'])

    def test_new_bless_abilities(self):
        self.g, self.tmp = fresh_game('free')
        for text, name, ab in (('赐苏砚先知', '苏砚', '先知'), ('赋予闻舟金石手', '闻舟', '金石手'), ('赐江照通感', '江照', '通感')):
            r = self.g.decree({'text': text})
            self.assertEqual(r['status'], 'preview', text)
            self.assertEqual(r['preview']['action'], 'bless')
            s = self.g.confirm({'token': r['token']})
            p = person(s, name)
            self.assertIn(ab, p['abilities'])
            self.assertEqual(p['abilitySrc'][ab], '赐')
        self.assertIn('先知', world.ABILITIES)
        self.assertIn('金石手', world.ABILITIES)

    def test_development_steam_vocations_and_awakening(self):
        w = world.create_world(12345, 'faith', ['江照', '叶蘅', '闻舟', '苏砚'])
        for _ in range(100):
            world.advance_day(w)
        self.assertEqual(w['steam']['inventions'][0]['name'], '蒸汽水车')
        jiang = world.by_id(w, 'p1')
        self.assertEqual(jiang['job'], '工匠')
        self.assertIn('巧手', jiang['abilities'])
        self.assertEqual(jiang['ability_src']['巧手'], '悟')
        su = world.by_id(w, 'p4')
        self.assertEqual(su['job'], '史学家')
        self.assertTrue(any(n['kind'] == 'history' for n in w['notices']))

        class ZeroRnd:
            def random(self):
                return 0.0

        ye = world.by_id(w, 'p2')
        ye['faith'] = 90
        ye['awe'] = 3
        ye['job'] = '草医'
        wen = world.by_id(w, 'p3')
        wen['loss'] = 1
        wen['grief_until'] = w['day'] - 1
        d2 = w['day'] + (30 - w['day'] % 30)
        world.development(w, d2, ZeroRnd())
        self.assertEqual(ye['job'], '神学家')
        self.assertIn('灵视', ye['abilities'])
        self.assertEqual(ye['ability_src']['灵视'], '悟')
        self.assertIn('静心', wen['abilities'])
        self.assertEqual(wen['ability_src']['静心'], '悟')

    def test_survival_without_intervention(self):
        for seed in (31, 62, 93, 124, 155, 186):
            w = world.create_world(seed, 'faith', ['江照', '叶蘅', '闻舟', '苏砚'])
            for _ in range(200):
                world.advance_day(w)
            dead = [(p['name'], p['cause']) for p in w['people'] if not p['alive']]
            self.assertFalse(any(c == '死于饥饿' for _, c in dead), (seed, dead))
            self.assertGreaterEqual(len(world.alive_people(w)), 3, (seed, dead))
            self.assertGreater(w['stockpile'], 0, seed)

    def test_upgrade_old_save_fields(self):
        w = world.create_world(5, 'free', ['甲', '乙', '丙', '丁'])
        for p in w['people']:
            for key in ('job', 'ability_src', 'sick_until', 'awe', 'prayer_count', 'last_write', 'last_preach', 'family'):
                p.pop(key, None)
        w.pop('steam', None)
        w.pop('weather', None)
        world.upgrade(w)
        self.assertIn('steam', w)
        self.assertIn('flood_until', w['weather'])
        self.assertEqual(w['people'][0]['job'], '农人')
        for _ in range(5):
            world.advance_day(w)


if __name__ == '__main__':
    unittest.main(verbosity=2)
