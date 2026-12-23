"""《神说 · 万物有灵》入世规则引擎（era='oath'）。

只处理入世新世界：结构化祈愿、回应选项与结算、神迹账本、隐藏态度、香火收入、
公开大事与可观察线索。事实与数值由本地规则确定性结算；AI 只负责把规则写好的
事实变成台词（prayer_text），失败时回退本地模板。

没有 era='oath' 的旧世界（包括旧入世存档与超脱创造模式）不会进入这里的任何逻辑。
"""
import random
import re

import world as W
from intent import Reject

# 托梦/生死权柄已按玩家决定删除：权柄为 雨露、丰穰、抚愈、牵缘、启迪、灾劫。
AUTHORITIES = ['雨露', '丰穰', '抚愈', '牵缘', '启迪', '灾劫']
ACTIVE_AT_START = ('雨露', '丰穰', '抚愈', '牵缘')
INITIAL_FAITH = 30.0
FAITH_CAP = 999.0
PRAYER_EXPIRE = 14
PRAYER_URGENT_EXPIRE = 7
OBSERVATION_LIMIT = 30
LEDGER_LIMIT = 2000
WORLD_EVENT_LIMIT = 500
DIVINE_MEMORY_LIMIT = 60
AFTERMATH_LIMIT = 80
PROTECT_COSTS = [0, 30, 90, 270, 810]
REFORGE_FAITH = 200
REFORGE_DAYS = 120
FORCE_DESCENT_EVERY = 60
WATCH_LIMIT = 2          # 入世同时眷顾的人数上限：在乎谁，是一种选择
PRAYER_COOLDOWN = 10     # 同一个人两次祈愿之间至少相隔的日数

# 凡人伤神线（密谋）：怨恨够深、有可归因的伤痛、性格够狠的人，会在约 80 日后设伏。
PLOT_RESENTMENT = 50
PLOT_SOOTHE_BELOW = 38
PLOT_STAGE_DAYS = (20, 50, 80)
_WANT_AUTH = {'heal': '抚愈', 'rain': '雨露', 'food': '丰穰', 'love': '牵缘',
              'release_twist': '牵缘', 'punish': '灾劫', 'guidance': '启迪'}
_PLOT_CLUES = {
    1: ('有人看见{name}夜里独自在村外的旧石堆前跪了很久。', 'plot_clue'),
    2: ('{name}家近来添了绳索和铁器，有人问起，只说是修屋顶用的。', 'plot_clue'),
    3: ('{name}忽然在祭坛前大声祈祷，请神显灵，说愿意在村口恭候。旁人只当TA是伤心糊涂了。', 'plot_bait'),
}

# 权柄随人口解封与升级（人口 = 躯壳，信仰 = 神力）
POP_LEVEL2 = 6          # 四大基础权柄升到二阶
POP_ENLIGHTEN = 8       # 「启迪」解封
POP_LEVEL3 = 10         # 四大基础权柄升到三阶
POP_CALAMITY = 12       # 「灾劫」解封（放在后面）
POP_ENLIGHTEN2 = 14     # 「启迪」升到二阶
POP_CALAMITY2 = 20      # 「灾劫」升到二阶
LEVEL_NAMES = {1: '一阶', 2: '二阶', 3: '三阶'}

# 香火（信仰）收入：每人每日 0.15~0.60 点（公开虔诚 20→0.24/日，100→0.60/日）。
# 比设计文档的 0.2~0.8/日 略低：逼着神取舍，不能什么愿望都满足。
FAITH_BASE_DAY = 0.15
FAITH_DEVOTION_DAY = 0.45
FAITH_CHILD_FACTOR = 0.5
FAITH_ALTAR_DAY = 0.22
FAITH_HERO_DAY = 0.22

# 自然灾难：并非神所为，却会被凡人记在神头上
NATURAL_DISASTER_START = 45
NATURAL_DISASTER_CHANCE = 0.004

GOD_DEFAULTS = {'devotion': 20.0, 'gratitude': 10.0, 'fear': 20.0,
                'resentment': 0.0, 'doubt': 10.0, 'public_devotion': 20.0}
_ATTITUDE_KEYS = tuple(GOD_DEFAULTS)

WANT_PAIN = {'heal': 68, 'release_twist': 60, 'grief': 62, 'food': 55, 'love': 44,
             'punish': 40, 'rain': 36, 'family': 38, 'accuse': 50, 'guidance': 25,
             'peace': 18, 'thanks': 12}
HERO_MERIT = 6          #  “成大事”累计到这个分数，有领袖器量的人会成为英雄

_REFUSE = {'key': 'refuse', 'label': '不回应', 'cost': 0, 'authority': None,
           'hint': '不作回应。这份祈愿会就此了结，也会被记入你的神迹簿。',
           'confirm': '', 'available': True, 'reason': ''}


# ----------------------------------------------------------------------------
# 初始化 / 升级
# ----------------------------------------------------------------------------
def default_authorities():
    return {name: {'state': 'active' if name in ACTIVE_AT_START else 'sealed',
                   'holder': None, 'since': 1, 'level': 1} for name in AUTHORITIES}


def default_oath():
    return {'forced_last_year': 0, 'descent_done_year': 0, 'reforge': {},
            'faith_breakdown': {}, 'avatar_cooldown': 0,
            'delayed': [], 'delayed_plague': [], 'ai_tasks': [],
            'pending_descent': None, 'away': False, 'absence': None,
            'absence_deaths': [], 'holder_uses': [], 'revealed_news': [],
            'aftermath': []}


def init_person(w, p):
    if not isinstance(p, dict):
        return p
    p.setdefault('god', dict(GOD_DEFAULTS))
    god = p['god']
    for k, v in GOD_DEFAULTS.items():
        god.setdefault(k, float(v))
    p.setdefault('divine_memory', [])
    p.setdefault('saved_count', 0)
    p.setdefault('observations', [])
    p.setdefault('hero', None)
    p.setdefault('divine_plot', None)
    p.setdefault('ai_plan', None)
    p.setdefault('avatar_branches', None)
    p.setdefault('authority', None)
    p.setdefault('public_relations', {})
    return p


def init_world(w):
    """新入世世界：写入 era 与第 4 节的全部世界字段。"""
    w['era'] = 'oath'
    w['faith_pool'] = INITIAL_FAITH
    w['faith_rate'] = 0.0
    w['ledger'] = []
    w['authorities'] = default_authorities()
    w['lost_faith_pile'] = 0.0
    w['world_events'] = []
    w['oath'] = default_oath()
    for p in w.get('people', []):
        init_person(w, p)
    return w


def upgrade_world(w):
    """只给 era='oath' 的世界补齐新字段；旧档不会被设成 oath。"""
    if w.get('era') != 'oath':
        return w
    w.setdefault('ledger', [])
    w.setdefault('world_events', [])
    w.setdefault('lost_faith_pile', 0.0)
    w.setdefault('faith_rate', 0.0)
    auth = w.setdefault('authorities', default_authorities())
    for name in AUTHORITIES:
        a = auth.setdefault(name, {'state': 'active' if name in ACTIVE_AT_START else 'sealed',
                                   'holder': None, 'since': 1, 'level': 1})
        a.setdefault('level', 1)
        a.setdefault('state', 'active' if name in ACTIVE_AT_START else 'sealed')
        a.setdefault('holder', None)
        a.setdefault('since', 1)
    # 旧保存里删掉已取消的权柄（生死/托梦）
    for name in list(auth):
        if name not in AUTHORITIES:
            auth.pop(name, None)
    st = w.setdefault('oath', default_oath())
    for k, v in default_oath().items():
        st.setdefault(k, v)
    st['away'] = False  # 读档时不会仍处于“离开中”
    st['absence'] = None
    for p in w.get('people', []):
        init_person(w, p)
    return w


def ensure_world(w):
    if w.get('era') == 'oath':
        init_world(w) if 'ledger' not in w else upgrade_world(w)
        for p in w.get('people', []):
            init_person(w, p)
    return w


# ----------------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------------
def clamp(v):
    return max(0.0, min(100.0, float(v)))


def fmt_num(v):
    s = f'{float(v):.1f}'
    return s[:-2] if s.endswith('.0') else s


def adjust_attitude(w, p, **deltas):
    if not p or not p.get('alive'):
        return
    init_person(w, p)
    g = p['god']
    for k, v in deltas.items():
        if k in _ATTITUDE_KEYS:
            g[k] = clamp(g.get(k, 0.0) + v)


def add_observation(w, p, kind, text):
    if not p:
        return
    obs = p.setdefault('observations', [])
    obs.append({'day': w['day'], 'kind': kind, 'text': text})
    if len(obs) > OBSERVATION_LIMIT:
        del obs[:-OBSERVATION_LIMIT]


def remember_divine(w, p, ledger_id, day, role, perceived, weight=50):
    if not p:
        return
    mem = p.setdefault('divine_memory', [])
    mem.append({'ledger': ledger_id, 'day': day, 'role': role,
                'perceived': perceived, 'weight': int(weight)})
    if len(mem) > DIVINE_MEMORY_LIMIT:
        del mem[:-DIVINE_MEMORY_LIMIT]
    W.add_memory(p, day, perceived)


def add_world_event(w, kind, text, pids=(), ledger=None, public=True):
    if not public or not text:
        return None
    ev = {'id': W._nid(w), 'day': w['day'], 'kind': kind, 'text': text,
          'pids': list(dict.fromkeys(pids)), 'ledger': ledger, 'public': True}
    events = w.setdefault('world_events', [])
    events.append(ev)
    if len(events) > WORLD_EVENT_LIMIT:
        del events[:-WORLD_EVENT_LIMIT]
    return ev['id']


def ledger_add(w, kind, *, targets=(), requester=None, authority=None, public=False,
               detail=None, summary='', actor='god', event_kind=None, event_text=None,
               event_pids=None):
    entry = {'id': W._nid(w), 'day': w['day'], 'kind': kind, 'actor': actor,
             'requester': requester, 'targets': list(dict.fromkeys(t for t in targets if t)),
             'authority': authority, 'public': bool(public), 'detail': detail or {},
             'summary': summary}
    ledger = w.setdefault('ledger', [])
    ledger.append(entry)
    if len(ledger) > LEDGER_LIMIT:
        del ledger[:-LEDGER_LIMIT]
    if public and event_text:
        add_world_event(w, event_kind or kind, event_text,
                        event_pids if event_pids is not None else entry['targets'],
                        ledger=entry['id'])
    return entry['id']


def protection_cost(p):
    n = max(0, int(p.get('saved_count', 0) or 0))
    return PROTECT_COSTS[min(n, len(PROTECT_COSTS) - 1)]


def population(w):
    """在世凡人数（化身不算人口，也不贡献香火）。"""
    return [p for p in W.alive_people(w) if not p.get('avatar')]


# ----------------------------------------------------------------------------
# 香火（信仰）收入
# ----------------------------------------------------------------------------
def faith_breakdown(w):
    believers = altars = heroes = 0.0
    for p in population(w):
        g = p.get('god') or GOD_DEFAULTS
        pd = float(g.get('public_devotion', 20.0))
        share = FAITH_BASE_DAY + FAITH_DEVOTION_DAY * pd / 100.0
        if W.age_years(w, p) < 16:
            share *= FAITH_CHILD_FACTOR
        believers += share
        if p.get('hero') or pd >= 70:
            heroes += FAITH_HERO_DAY
    altars = FAITH_ALTAR_DAY * len(w.get('altars', []))
    total = round(believers + altars + heroes, 4)
    return {'believers': round(believers, 4), 'altars': round(altars, 4),
            'heroes': round(heroes, 4), 'total': total}


def faith_income(w):
    return faith_breakdown(w)['total']


def daily_faith(w):
    bd = faith_breakdown(w)
    st = w.setdefault('oath', default_oath())
    st['faith_breakdown'] = bd
    w['faith_rate'] = bd['total']
    w['faith_pool'] = min(FAITH_CAP, round(w.get('faith_pool', 0.0) + bd['total'], 3))
    return bd


# ----------------------------------------------------------------------------
# 结构化祈愿
# ----------------------------------------------------------------------------
def _want_from_kind(kind):
    return {'sick': 'heal', 'conflict': 'release_twist', 'faith': 'guidance',
            'grief': 'grief', 'love': 'love', 'food': 'food', 'family': 'family',
            'rain': 'rain', 'punish': 'punish', 'accuse': 'accuse',
            'thanks': 'thanks'}.get(kind, 'peace')


def request_want(pr):
    req = pr.get('request') or {}
    return req.get('want') or _want_from_kind(pr.get('kind'))


def make_request(w, p, kind, about=None):
    """由本地规则生成结构化请求，AI 不能修改。返回 (request, about)。"""
    if kind == 'sick':
        return {'want': 'heal', 'target': p['id']}, p['id']
    if kind == 'family':
        sick = [q for q in W.alive_people(w)
                if q.get('family') == p.get('family') and q['id'] != p['id'] and W.is_sick(w, q)]
        if sick:
            sick.sort(key=lambda q: (W.age_years(w, q) >= 16, q['id']))
            return {'want': 'heal', 'target': sick[0]['id']}, sick[0]['id']
        return {'want': 'family'}, None
    if kind == 'love':
        q = W.by_id(w, about) if about else None
        if q and q['alive'] and q['id'] != p['id']:
            return {'want': 'love', 'target': q['id']}, q['id']
        return {'want': 'peace'}, None
    if kind == 'food':
        return {'want': 'food'}, None
    if kind == 'rain':
        return {'want': 'rain'}, None
    if kind == 'punish':
        q = W.by_id(w, about) if about else None
        if q and q['alive'] and q['id'] != p['id']:
            return {'want': 'punish', 'target': q['id']}, q['id']
        return {'want': 'peace'}, None
    if kind == 'grief':
        target = about
        if target and not W.by_id(w, target):
            target = None
        if not target and p.get('partner'):
            mate = W.by_id(w, p['partner'])
            if mate and not mate['alive']:
                target = mate['id']
        if not target and 0 <= w['day'] - p.get('heartbroken', -999) < 30:
            for oid in p.get('former', []):
                if W.by_id(w, oid):
                    target = oid
                    break
        return {'want': 'grief', 'target': target}, target
    if kind == 'conflict':
        return {'want': 'release_twist'}, None
    if kind == 'faith':
        return {'want': 'guidance'}, None
    if kind == 'thanks':
        return {'want': 'thanks'}, None
    if kind == 'accuse':
        return {'want': 'accuse'}, None
    return {'want': 'peace'}, None


def request_wish(w, p, pr):
    req = pr.get('request') or {}
    want = request_want(pr)
    if pr.get('kind') == 'thanks':
        return '平安喜乐，谢过神恩'
    if want == 'love':
        q = W.by_id(w, req.get('target'))
        return f'让{q["name"]}爱上{p["name"]}' if q else '两情相悦'
    if want == 'heal':
        t = W.by_id(w, req.get('target'))
        if not t or t['id'] == p['id']:
            return '病愈'
        return f'让{t["name"]}病愈'
    if want == 'food':
        return '丰收，不再挨饿'
    if want == 'rain':
        return '下一场雨'
    if want == 'family':
        return '家人平安温饱'
    if want == 'release_twist':
        return '找回本心'
    if want == 'punish':
        q = W.by_id(w, req.get('target'))
        return f'惩罚{q["name"]}' if q else '降罚于仇人'
    if want == 'grief':
        q = W.by_id(w, req.get('target'))
        return f'再见{q["name"]}一面' if q else '再见逝去的亲人'
    if want == 'guidance':
        return '得到神的指引'
    if want == 'thanks':
        return '谢过神恩'
    if want == 'accuse':
        return '问神一句：为什么'
    return '平安'


def _relation_word(w, p, q):
    if p.get('partner') == q['id']:
        return '伴侣'
    if p['id'] in q.get('parents', []):
        return '父母'
    if q['id'] in p.get('parents', []):
        return '子女'
    if q.get('family') == p.get('family'):
        return '家人'
    rel = (p.get('rel') or {}).get(q['id']) or {}
    if rel.get('hate', 0) >= 45:
        return '仇人'
    if rel.get('love', 0) >= 30:
        return '心上人'
    return '相识'


def is_urgent(w, pr):
    p = W.by_id(w, pr.get('pid'))
    req = pr.get('request') or {}
    want = request_want(pr)
    if want == 'heal':
        t = W.by_id(w, req.get('target'))
        if t and W.age_years(w, t) < 16:
            return True
        if p and W.age_years(w, p) < 16 and t and t['id'] == p['id']:
            return True
        return False
    if want == 'food':
        return bool(p and p['hunger'] >= 70)
    return False


def prayer_priority(w, p, pr):
    want = request_want(pr)
    pain = WANT_PAIN.get(want, 20)
    if W.is_sick(w, p):
        pain += 10
    if is_urgent(w, pr):
        pain += 25
    pain += min(24, p.get('prayer_count', 1) * 4)
    if p.get('watched'):
        pain += 40
    if p.get('hero'):
        pain += 20
    return round(float(pain), 2)


def local_prayer_text(w, p, d, rnd, kind, request):
    want = request.get('want') or _want_from_kind(kind)
    req = request
    if want == 'love':
        q = W.by_id(w, req.get('target'))
        name = q['name'] if q else 'TA'
        return rnd.choice([
            f'{name}……我总忍不住看向TA。若您真的听见，能不能让TA也回头看我一眼？',
            f'我心里装着一个人，叫{name}。我不求别的，只求TA也能爱上我。',
            f'每次{name}笑的时候，我都觉得日子亮了一点。可TA眼里好像没有我。求您让TA爱上我吧。',
        ])
    if want == 'heal':
        tgt = W.by_id(w, req.get('target'))
        if tgt and tgt['id'] != p['id']:
            name = tgt['name']
            if W.age_years(w, tgt) < 16:
                return rnd.choice([
                    f'{name}烧了好些天，连水都咽不下去。求您救救我的孩子，我愿意拿自己的命去换。',
                    f'我的孩子{name}病得只剩一口气了。若天上真有神，求您让TA好起来吧。',
                ])
            return rnd.choice([
                f'{name}病得下不了床了。若您听得见，求您让TA好起来。',
                f'我不能失去{name}。求您发发慈悲，把TA身上的寒热带走。',
            ])
        return rnd.choice([
            '我忽冷忽热，骨头像散了架。如果您听得见，求您让我好起来。',
            '身上烧得厉害，连起身的力气都没有。求您让我熬过这一场病。',
        ])
    if want == 'food':
        if p['hunger'] >= 45:
            return rnd.choice([
                '地里长不出足够的粮食，肚子一天比一天空。如果您真的在，求您让土地结出穗子。',
                '我已经很久没有吃饱过了。若天上真有人看着，请分给我们一点口粮吧。',
                '大家饿得连话都少了。哪怕只求一季收成，我也愿意一直跪下去。',
            ])
        return rnd.choice([
            '仓里的粮还够吃，可谁不盼着顿顿吃饱呢？只求风调雨顺，让我们不必再数着米下锅。',
            '我没什么大志向，只求一家人能吃饱饭，碗里常有热汤。',
        ])
    if want == 'rain':
        return rnd.choice([
            '地都裂开了，再不下雨，今年的收成就全完了。求您降下一场雨吧。',
            '日头一天比一天毒。若您掌着风雨，请垂怜这片干渴的土地。',
        ])
    if want == 'family':
        return rnd.choice([
            '我不求自己大富大贵，只盼家人能吃饱穿暖，日子松快些。',
            '愿我的家人平平安安，不必再为下一顿饭发愁。',
            '若您有恩典，就落在我家人身上吧——让他们过得比现在好一点。',
        ])
    if want == 'release_twist':
        return '我的心像是被谁握在手里，跳得不像我自己的。如果你听得见，请把原来的我还给我。'
    if want == 'accuse':
        return rnd.choice([
            '我跪在这里，不是来求什么的。我只想问你一句——那天我求你的时候，你在哪里？',
            '你看着我们生，看着我们死。你到底有没有听见？',
            '我曾经那么信你，可你连头都没有回一下。',
        ])
    if want == 'grief':
        q = W.by_id(w, req.get('target'))
        if q and q['alive']:
            return f'{q["name"]}的眼里忽然没有我了。求您让TA回心转意。'
        name = q['name'] if q else 'TA'
        return f'我送走了最亲的人{name}。夜里总觉得TA还会推门进来。能不能……让我再见TA一面？'
    if want == 'punish':
        q = W.by_id(w, req.get('target'))
        name = q['name'] if q else '那个人'
        return rnd.choice([
            f'{name}欺负我，把我们的东西都占了去。求您降罚，替我讨回公道。',
            f'我咽不下这口气。{name}做了恶，却没人管。若您有眼，请罚他。',
        ])
    if kind == 'thanks':
        return '主啊，那天我以为再也看不到日出了。谢谢你把我留下。'
    if want == 'guidance':
        return rnd.choice([
            '我面前有几条路，不知该走哪一条。若您听得见，请给我一点指引。',
            '这些日子心里乱得很。求您让我看清下一步该怎么走。',
        ])
    partner = W.partner_name(w, p)
    if partner:
        return f'愿我与{partner}此生长久，愿营火不灭，愿河水不淹过我们的田。'
    return rnd.choice([
        '愿营火不灭，愿出门的人都能平安回来。',
        '今天风很轻。若有人在天上看着，愿你也觉得这人间值得。',
    ])


def new_prayer(w, p, d, rnd, kind=None, about=None):
    """入世版 world.start_prayer：结构化请求 + 截止日 + AI 文本任务队列。"""
    init_person(w, p)
    if kind is None:
        if W.is_sick(w, p):
            kind = 'sick'
        elif p['hunger'] >= 45:
            kind = 'food'
        elif p.get('conflict'):
            kind = 'conflict'
        elif p.get('grief_until', 0) >= d:
            kind = 'grief'
        else:
            crush = W.find_crush(w, p)
            has_family = bool(p.get('partner')) or any(
                c['alive'] for c in W.family_of(w, p) if c['id'] != p['id'])
            roll = rnd.random()
            if crush and roll < 0.46:
                kind, about = 'love', crush['id']
            elif has_family and roll < 0.78:
                kind = 'family'
            elif roll < 0.9:
                kind = 'food'
            else:
                kind = 'faith' if p['faith'] >= 55 else 'peace'
    request, about2 = make_request(w, p, kind, about)
    if request.get('want') == 'peace' and kind not in ('peace', 'thanks'):
        kind = 'peace'
    about = about2 if about2 is not None else about
    text = local_prayer_text(w, p, d, rnd, kind, request)
    resonance = list(w.get('wild', {}).get('spirits', {}).values()).count(p['id'])
    probe = {'pid': p['id'], 'request': request, 'kind': kind}
    urgent = is_urgent(w, probe)
    days = PRAYER_URGENT_EXPIRE if urgent else PRAYER_EXPIRE + resonance * 2
    pr = {'id': W._nid(w), 'pid': p['id'], 'day': d, 'text': text, 'kind': kind,
          'about': about, 'request': request, 'answered': False, 'twisted': False,
          'expired': False, 'answered_day': None, 'choice': None, 'result_summary': None,
          'priority': 1.0, 'deadline': d + days, 'text_src': 'local', 'refused': False,
          'resonance': resonance}
    pr['priority'] = prayer_priority(w, p, pr)
    # 每条新祈愿都是玩家要面对的“回合”：俯瞰时自动停顿并提示（下凡/离开中不停）。
    pr['spotlight'] = True
    st0 = w.setdefault('oath', default_oath())
    if not w.get('visit') and not st0.get('away'):
        w['speed'] = 0
    w['prayers'].append(pr)
    if kind in ('family', 'grief', 'sick', 'love', 'food') and not w.get('silent'):
        import souls
        if random.Random(w['seed'] + pr['id']).random() < .09 or (
                kind == 'family' and any(W.is_sick(w, c) for c in W.family_of(w, p) if c['alive'])):
            souls.recommend(w, p, '愿' + kind, text)
    p['prayer'] = pr['id']
    p['prayer_count'] = p.get('prayer_count', 0) + 1
    p['state'] = 'pray'
    p['task'] = 'pray'
    p['tx'] = p['ty'] = None
    p['with'] = None
    p['busy_until'] = d + 2
    p['prayer_since'] = d
    p['pray_cooldown'] = d + PRAYER_COOLDOWN
    p['mood'] = '恳切'
    W.add_memory(p, d, '我跪下来，向冥冥中可能存在的神明祈祷。' + W.prayer_summary(w, p, pr))
    W.add_notice(w, 'prayer', f"{p['name']}跪在地上，向你祈祷。", p['id'])
    W.add_fx(w, 'pray', a=p['id'], life=10)
    st = w.setdefault('oath', default_oath())
    tasks = st.setdefault('ai_tasks', [])
    if len(tasks) < 24:
        tasks.append({'kind': 'prayer_text', 'prayer': pr['id'], 'pid': p['id'],
                      'day': d, 'mindRev': p.get('mindRev', 0)})
    return pr


def prayer_entries(w):
    out = []
    for pr, p in W._open_prayer_records(w):
        want = request_want(pr)
        urgent = is_urgent(w, pr)
        priority = prayer_priority(w, p, pr)
        req = pr.get('request') or {}
        related = []
        t = W.by_id(w, req.get('target')) if req.get('target') else None
        if t:
            related.append(t['name'])
            if want == 'love' and t.get('partner'):
                mate = W.by_id(w, t['partner'])
                if mate and mate['alive'] and mate['id'] != p['id']:
                    related.append(mate['name'])
        out.append({
            'id': pr['id'], 'summary': W.prayer_summary(w, p, pr), 'pid': p['id'],
            'name': p['name'], 'text': pr['text'], 'textSrc': pr.get('text_src', 'local'),
            'day': pr['day'], 'kind': pr.get('kind', 'peace'),
            'kindLabel': W.PRAYER_LABEL.get(pr.get('kind', 'peace'), '心愿'),
            'watched': p['watched'], 'pain': round(min(140.0, priority)),
            'priority': priority, 'count': p.get('prayer_count', 1),
            'resonance': pr.get('resonance', 0),
            'expiresIn': max(0, pr.get('deadline', pr['day'] + PRAYER_EXPIRE) - w['day']),
            'urgent': urgent, 'want': want, 'request': req, 'relatedNames': related,
            'spotlight': bool(pr.get('spotlight')),
        })
    out.sort(key=lambda x: (-x['priority'], x['day'], x['id']))
    return out


def prayer_ai_payload(w, p, pr):
    req = pr.get('request') or {}
    target = W.by_id(w, req.get('target')) if req.get('target') else None
    payload = {
        '人物': {'姓名': p['name'], '年龄': W.display_age(w, p),
                 '性别': '男' if p['sex'] == 'm' else '女',
                 '职业': p.get('job', ''), '性情': p['traits']['label'],
                 '描述': p['traits']['desc']},
        '请求': {'类型': request_want(pr), '想要': request_wish(w, p, pr)},
        '近况': {'生病': W.is_sick(w, p), '饥饿': int(p['hunger']),
                 '旱情': w['day'] < w.get('weather', {}).get('drought_until', 0)},
        '今日': {'神历': w.get('year', 1), '季节': '春夏秋冬'[((w['day'] - 1) // 15) % 4]},
        '已知的神迹': [m.get('perceived') for m in p.get('divine_memory', [])[-3:] if m.get('perceived')],
        '公开大事': [e['text'] for e in w.get('world_events', []) if p['id'] in e.get('pids', [])][-3:],
    }
    if target and target['id'] != p['id']:
        payload['相关人物'] = {'姓名': target['name'], '年龄': W.display_age(w, target),
                             '职业': target.get('job', ''),
                             '与祈祷者关系': _relation_word(w, p, target)}
    partner = W.by_id(w, p['partner']) if p.get('partner') else None
    if partner and partner['alive']:
        payload['伴侣'] = partner['name']
    return payload


# ----------------------------------------------------------------------------
# 回应选项
# ----------------------------------------------------------------------------
def level_threshold(name, level):
    if name == '启迪':
        return POP_ENLIGHTEN if level <= 1 else POP_ENLIGHTEN2
    if name == '灾劫':
        return POP_CALAMITY if level <= 1 else POP_CALAMITY2
    if level <= 1:
        return 0
    return POP_LEVEL2 if level == 2 else POP_LEVEL3


def authority_targets(pop):
    base = 1 + (1 if pop >= POP_LEVEL2 else 0) + (1 if pop >= POP_LEVEL3 else 0)
    out = {n: {'active': True, 'level': base} for n in ACTIVE_AT_START}
    out['启迪'] = {'active': pop >= POP_ENLIGHTEN, 'level': 1 + (1 if pop >= POP_ENLIGHTEN2 else 0)}
    out['灾劫'] = {'active': pop >= POP_CALAMITY, 'level': 1 + (1 if pop >= POP_CALAMITY2 else 0)}
    return out


def sync_authorities(w, announce=True):
    """人口增长带来权柄解封与升级；已失落的权柄不会因此回归。"""
    auth = w.setdefault('authorities', default_authorities())
    pop = len(population(w))
    targets = authority_targets(pop)
    changed = []
    for name in AUTHORITIES:
        t = targets[name]
        a = auth.setdefault(name, {'state': 'sealed', 'holder': None,
                                   'since': w['day'], 'level': 1})
        a.setdefault('level', 1)
        if a.get('state') == 'lost':
            continue
        if a.get('state') == 'sealed' and t['active']:
            a['state'] = 'active'
            a['since'] = w['day']
            a['level'] = max(1, int(t['level']))
            changed.append((name, 'unlock', a['level']))
            if announce:
                W.add_notice(w, 'miracle',
                             f'人口达到 {pop} 人，权柄「{name}」解封（{LEVEL_NAMES[a["level"]]}）。')
                ledger_add(w, 'authority_unlocked', authority=name, public=False,
                           detail={'population': pop, 'level': a['level']},
                           summary=f'人口渐盛，权柄「{name}」解封。')
                for q in W.alive_people(w):
                    adjust_attitude(w, q, public_devotion=2, fear=2)
        elif a.get('state') == 'active':
            old_lv = int(a.get('level', 1) or 1)
            if int(t['level']) > old_lv:
                a['level'] = int(t['level'])
                changed.append((name, 'upgrade', a['level']))
                if announce:
                    W.add_notice(w, 'miracle',
                                 f'人口达到 {pop} 人，权柄「{name}」升至{LEVEL_NAMES[a["level"]]}：新的回应更贵，也更有力。')
                    ledger_add(w, 'authority_upgraded', authority=name, public=False,
                               detail={'population': pop, 'level': a['level']},
                               summary=f'人口渐盛，权柄「{name}」升至{LEVEL_NAMES[a["level"]]}。')
    return changed


def _option(w, key, label, cost, authority, hint, confirm, params=None, min_level=1):
    opt = {'key': key, 'label': label, 'cost': cost, 'authority': authority,
           'hint': hint, 'confirm': confirm or (f'需要 {cost} 点信仰。' if cost else ''),
           'available': True, 'reason': '', 'minLevel': min_level}
    if params:
        opt['params'] = params
    if authority:
        a = (w.get('authorities') or {}).get(authority)
        if not a or a.get('state') == 'sealed':
            opt['available'] = False
            need = level_threshold(authority, 1)
            opt['reason'] = f'权柄「{authority}」尚未解封（需要人口达到 {need}）。'
        elif a.get('state') == 'lost':
            holder = W.by_id(w, a.get('holder')) if a.get('holder') else None
            opt['available'] = False
            opt['reason'] = f'权柄「{authority}」已失落' + (f'，在{holder["name"]}手中。' if holder else '。')
        elif int(a.get('level', 1) or 1) < min_level:
            opt['available'] = False
            need = level_threshold(authority, min_level)
            opt['reason'] = f'权柄「{authority}」需升到{LEVEL_NAMES[min_level]}（需要人口达到 {need}）。'
    if opt['available'] and cost > float(w.get('faith_pool', 0.0)) + 1e-9:
        opt['available'] = False
        opt['reason'] = f'信仰不足（还差 {fmt_num(cost - float(w.get("faith_pool", 0.0)))}）'
    return opt


def _refuse_option(w):
    opt = dict(_REFUSE)
    if opt['cost'] > float(w.get('faith_pool', 0.0)):
        opt['available'] = False
        opt['reason'] = '信仰不足'
    return opt


def pick_third(w, target, requester):
    """扭曲（移情）的第三方：排除祈祷者与原伴侣，偏好成年异性，再看亲疏。"""
    cands = [q for q in W.alive_people(w)
             if q['id'] not in (target['id'], requester['id'])
             and q['id'] != target.get('partner') and W.age_years(w, q) >= 16]
    if not cands:
        return None
    rel = target.get('rel') or {}
    cands.sort(key=lambda q: (0 if q['sex'] != target['sex'] else 1,
                              -float((rel.get(q['id']) or {}).get('love', 0.0)), q['id']))
    return cands[0]


def prayer_options(w, pr):
    p = W.by_id(w, pr.get('pid'))
    if not p:
        return [_refuse_option(w)]
    init_person(w, p)
    req = pr.get('request') or {}
    want = request_want(pr)
    name = p['name']

    if want == 'love':
        target = W.by_id(w, req.get('target'))
        if not target or not target['alive']:
            return [_refuse_option(w)]
        init_person(w, target)
        tn = target['name']
        old = W.by_id(w, target['partner']) if target.get('partner') and target['partner'] != p['id'] else None
        if old and not old['alive']:
            old = None
        third = pick_third(w, target, p)
        opts = [
            _option(w, 'grant_soft', '成全（动心）', 5, '牵缘',
                    f'让{tn}对{name}心动，却不拆散现有姻缘。本人会察觉这份心意来得蹊跷。',
                    f'需要 5 点信仰。{tn}会对{name}动心，但不会离开身边的人。'),
            _option(w, 'grant_force', '成全（夺走）', 8, '牵缘',
                    (f'让{tn}离开{old["name"]}，从此追随{name}。' if old else f'让{tn}从此追随{name}。'),
                    (f'需要 8 点信仰。{tn}会离开{old["name"]}，走向{name}。' if old else f'需要 8 点信仰。{tn}会走向{name}。')),
        ]
        if third:
            opts.append(_option(w, 'twist_elsewhere', '扭曲（移情）', 4, '牵缘',
                                f'让{tn}爱上{third["name"]}，{name}得不到所爱。',
                                f'需要 4 点信仰。{tn}会爱上{third["name"]}，而不是{name}。',
                                params={'third': third['id']}))
        else:
            opt = _option(w, 'twist_elsewhere', '扭曲（移情）', 4, '牵缘',
                          '把TA的心引向旁人。', '')
            opt['available'] = False
            opt['reason'] = '此处没有可移情的旁人。'
            opts.append(opt)
        opts.append(_option(w, 'twist_refuse', '扭曲（绝情）', 3, '牵缘',
                            f'让{tn}憎恨{name}，见之便避。',
                            f'需要 3 点信仰。{tn}会对{name}生出憎恨，再不愿靠近。'))
        # 牵缘二阶/三阶：正式结缘、天定良缘（人口增长后解锁，更强也更贵）
        if target.get('partner') == p['id']:
            union_hint = f'让{tn}与{name}的姻缘更牢不可破。'
        elif old:
            union_hint = f'让{tn}离开{old["name"]}，与{name}正式结为伴侣。'
        else:
            union_hint = f'让{tn}与{name}正式结为伴侣。'
        opts.append(_option(w, 'grant_union', '成全（结缘）', 9, '牵缘', union_hint,
                            f'需要 9 点信仰。{tn}会成为{name}名正言顺的伴侣。', min_level=2))
        opts.append(_option(w, 'grant_fated', '成全（天定良缘）', 12, '牵缘',
                            f'让{tn}与{name}结为生死相依的伴侣，两心再无旁骛。',
                            f'需要 12 点信仰。{tn}与{name}会结为伴侣，情意至深。', min_level=3))
        opts.append(_refuse_option(w))
        return opts

    if want == 'heal':
        target = W.by_id(w, req.get('target')) or p
        init_person(w, target)
        dead = not target['alive']
        opts = [
            _option(w, 'grant', '应允（治愈）', 4, '抚愈',
                    f'让{target["name"]}的寒热立刻退去。' if not dead else f'{target["name"]}已经离世。',
                    f'需要 4 点信仰。{target["name"]}的寒热会立刻退去。'),
            _option(w, 'twist_transfer', '扭曲（移病）', 4, '抚愈',
                    f'治好{target["name"]}，病却转到附近另一个活人身上。',
                    f'需要 4 点信仰。{target["name"]}会痊愈，另一个活人会病倒。'),
            _option(w, 'twist_delay', '扭曲（延迟）', 3, '抚愈',
                    f'三日之后才让{target["name"]}痊愈；这三日里病痛照旧。',
                    f'需要 3 点信仰。{target["name"]}要到三日后才会好。'),
            _option(w, 'grant_cure_all', '应允（祛疫）', 7, '抚愈',
                    '治愈营地里所有染病的人。',
                    '需要 7 点信仰。营地里所有病人都会痊愈。', min_level=2),
            _option(w, 'grant_ward', '应允（百病不侵）', 10, '抚愈',
                    '治愈所有病人，并让营地在 20 日内少受病痛侵扰。',
                    '需要 10 点信仰。所有病人痊愈，营地将得 20 日护佑。', min_level=3),
        ]
        if dead:
            for o in opts[:3]:
                o['available'] = False
                o['reason'] = '所救之人已经离世。'
        opts.append(_refuse_option(w))
        return opts

    if want in ('food', 'rain'):
        is_rain = want == 'rain'
        granted_authority = '雨露' if is_rain else '丰穰'
        label = '应允（降雨）' if is_rain else '应允（丰收）'
        hint = '降下甘霖，回应所有求雨祈愿。' if is_rain else '让营地立刻丰收，回应所有求食祈愿。'
        action_word = '降雨' if is_rain else '丰收'
        opts = [
            _option(w, 'grant', label, 4, granted_authority, hint,
                    f'需要 4 点信仰。降下{action_word}，并回应同类的所有祈愿。'),
            _option(w, 'twist_flood', '扭曲（洪水）', 5, '雨露',
                    '雨来了，却漫成洪水：冲走大半存粮，可能有人被卷走。',
                    '需要 5 点信仰。河水会漫过河岸，冲毁营地的存粮。'),
            _option(w, 'twist_greed', '扭曲（独肥）', 4, '丰穰',
                    f'只有{name}一家多得八份粮，邻里却要挨饿。',
                    f'需要 4 点信仰。{name}一家得粮，其他人会挨饿。'),
        ]
        if is_rain:
            opts.append(_option(w, 'grant_fertile', '应允（润土）', 7, '雨露',
                                '降雨并把田土养肥：三十日内采集更丰，田力回升。',
                                '需要 7 点信仰。细雨落下，田土肥沃三十日。', min_level=2))
            opts.append(_option(w, 'grant_abundance', '应允（沃野）', 11, '雨露',
                                '甘霖润透整片河湾：五十日内采集大丰，存粮增加。',
                                '需要 11 点信仰。整片河湾风调雨顺五十日。', min_level=3))
        else:
            opts.append(_option(w, 'grant_granary', '应允（满仓）', 7, '丰穰',
                                '让营地立刻增产，仓廪充盈。',
                                '需要 7 点信仰。仓里会多出七十份粮。', min_level=2))
            opts.append(_option(w, 'grant_golden', '应允（金穗连年）', 11, '丰穰',
                                '仓廪大增，田土肥沃四十五日。',
                                '需要 11 点信仰。仓里多出一百二十份粮，田土肥沃。', min_level=3))
        opts.append(_refuse_option(w))
        return opts

    if want == 'family':
        authority = '抚愈' if req.get('target') else '丰穰'
        target = W.by_id(w, req.get('target')) if req.get('target') else None
        hint = (f'{name}的家人{target["name"]}正病着：治愈TA。' if target else
                '让家人吃饱穿暖；缺粮时仓里多五份粮，否则家人气色好些。')
        grant = _option(w, 'grant', '应允（家人安好）', 3, authority, hint,
                        '需要 3 点信仰。' + (f'{target["name"]}的寒热会退去。' if target else '家人会得到照拂。'))
        if req.get('target') and (not target or not target['alive']):
            grant['available'] = False
            grant['reason'] = '所求的家人已经离世。'
        return [
            grant,
            _option(w, 'twist_one', '扭曲（只佑一人）', 2, authority,
                    f'只给{name}本人一点好处，家人依旧如故。',
                    f'需要 2 点信仰。恩典只落在{name}一人身上，家人没有变化。'),
            _refuse_option(w),
        ]

    if want == 'punish':
        target = W.by_id(w, req.get('target'))
        tn = target['name'] if target else '仇人'
        grant = _option(w, 'grant', '应允（降罚）', 10, '灾劫',
                        f'降下小灾，落在{tn}或其家人身上。',
                        f'需要 10 点信仰。{tn}家会接连遭灾。')
        if not target or not target['alive']:
            grant['available'] = False
            grant['reason'] = '要罚的人已经不在了。'
        return [
            grant,
            _option(w, 'twist_innocent', '扭曲（降错人）', 5, '灾劫',
                    f'灾祸不落在{tn}身上，反而落到{name}自己头上。',
                    f'需要 5 点信仰。灾祸会落到{name}自己身上。'),
            _option(w, 'grant_calamity', '应允（天罚）', 14, '灾劫',
                    f'降下更大的灾祸落在{tn}一家，并震慑众人、收获畏惧的香火。',
                    f'需要 14 点信仰。{tn}家会遭大灾，幸存者因畏惧献上香火。', min_level=2),
            _refuse_option(w),
        ]

    if want == 'grief':
        # 托梦/生死权柄已删除：思念类祈愿只能垂听或不回应。
        return [
            _option(w, 'acknowledge', '垂听（不消耗）', 0, None,
                    '听见TA的思念。不耗信仰，也不会入梦。', '不消耗信仰。'),
            _refuse_option(w),
        ]

    if want == 'release_twist':
        return [
            _option(w, 'grant', '应允（归还本心）', 3, '牵缘',
                    '解除TA身上被扭曲的心意，让TA做回自己。',
                    f'需要 3 点信仰。{name}身上的扭曲会被收回。'),
            _refuse_option(w),
        ]

    if want == 'accuse':
        return [
            _option(w, 'acknowledge', '垂听并致歉', 2, None,
                    '听TA把积压的话说完，低声说一句：“是我来迟了。”TA的怨念会松动。',
                    f'需要 2 点信仰。{name}的怨念会松动，伤神线可能因此延后或消散。'),
            _refuse_option(w),
        ]

    if want == 'guidance':
        return [
            _option(w, 'grant', '应允（指引）', 3, '启迪',
                    '给TA一点灵感，让TA想通一件事。',
                    f'需要 3 点信仰。{name}心里会亮堂一些。'),
            _option(w, 'twist_mislead', '扭曲（误导）', 2, '启迪',
                    '给TA一句错误的指引，让TA走错一步。',
                    f'需要 2 点信仰。{name}会照着错的方向去做。'),
            _option(w, 'grant_vision', '应允（远见）', 5, '启迪',
                    '让TA灵光乍现，看见更远的路。',
                    f'需要 5 点信仰。{name}会获得更多灵感。', min_level=2),
            _refuse_option(w),
        ]

    # peace / thanks / 未知
    return [
        _option(w, 'acknowledge', '垂听（不消耗）', 0, None,
                '记入神迹簿，让TA心里安稳。', '不消耗信仰。'),
    ]


def _detail(pr, option, **extra):
    req = pr.get('request') or {}
    d = {'prayer_id': pr['id'], 'option': option, 'want': request_want(pr),
         'target': req.get('target')}
    d.update(extra)
    return d


def _finish(w, pr, p, opt, summary, lines, lid=None, notice_text=None, pid=None):
    pr['result_summary'] = summary
    if notice_text:
        kind = 'miracle' if pr.get('twisted') else 'answer'
        W.add_notice(w, kind, notice_text, pid or p['id'])
    return {'day': w['day'], 'title': opt.get('label', '回应'), 'prayer_id': pr['id'],
            'pid': p['id'], 'name': p['name'], 'summary': summary, 'lines': list(lines),
            'ledger': lid, 'twisted': bool(pr.get('twisted')), 'choice': pr.get('choice')}


def immediate_reaction(w, pr, key, receipt=None):
    """回应之后，祈祷者当场的那一个反应：给玩家“TA听见了/TA受伤了”的即时反馈。"""
    p = W.by_id(w, pr.get('pid'))
    if not p or not p.get('alive'):
        return None
    name = p['name']
    trait = (p.get('traits') or {}).get('label', '')
    rnd = random.Random(int(w.get('seed', 0)) * 31 + int(pr.get('id', 0)) * 7 + int(w.get('day', 0)))
    if key == 'refuse':
        if is_urgent(w, pr):
            text = rnd.choice([
                f'{name}跪在原地，很久都没有起身，膝下的土都压出了印子。',
                f'{name}抬头看了祭坛一眼，那眼神又冷又硬：“……原来神也是会装聋的。”',
                f'{name}咬着牙，一句话都没说，临走前朝祭坛啐了一口。',
            ])
            hint = f'{name} 不再像从前那样虔诚了：来祈祷的次数会变少，香火也会随之变淡。'
        else:
            text = rnd.choice([
                f'{name}在原地站了很久，像是还在等一个不会来的回答，最后默默走了。',
                f'{name}什么都没说，只是回头看了祭坛一眼——那眼神淡了下去。',
                f'{name}慢慢拍掉膝盖上的土，转身离开，没有再回头。',
            ])
            hint = f'{name} 往后会少来祭坛，香火可能会淡一些。'
        note = rnd.choice(['疲惫地叹了口气', '恻恻地看了神像一眼', '嘴角往下压了压'])
        return {'who': name, 'note': note, 'text': text, 'hint': hint, 'mood': 'refused'}
    if key == 'acknowledge':
        return {'who': name, 'note': '长长地舒了一口气',
                'text': rnd.choice([
                    f'{name}把额头贴在冰凉的祭坛上，很久才起来：“……有人听见，就够了。”',
                    f'{name}对着空无一人的祭坛轻声说了声谢谢，起身时脚步轻了。',
                ]),
                'hint': f'{name} 心里安稳了些。', 'mood': 'heard'}
    if str(key).startswith('twist') or (receipt or {}).get('twisted'):
        return {'who': name, 'note': '怔在原地',
                'text': rnd.choice([
                    f'{name}愣住了，脸上的血色一点点褪下去：“这……这就是神的回答？”',
                    f'{name}张了张嘴，什么都没说出来，转身时肩膀在抖。',
                ]),
                'hint': f'{name} 陷入了困惑与痛苦。', 'mood': 'twisted'}
    lines = [
        f'{name}扑通一声跪下去，额头贴在泥土上，久久没有抬起。',
        f'{name}怔了半晌，忽然捂着脸哭出声来，又哭又笑地连声道谢。',
        f'{name}仰起头望着天，嘴唇动了动，像把什么话咽了回去，只重重磕了个头。',
    ]
    if trait in ('倔强', '寡言'):
        lines.append(f'{name}别过脸去，闷声说了句“谢了”，攥紧的手却慢慢松开了。')
    return {'who': name, 'note': rnd.choice(['跪在祭坛前', '声音发颤', '眼里含着泪光']),
            'text': rnd.choice(lines),
            'hint': f'{name} 的虔诚更深了，此后香火或许会旺一些。', 'mood': 'granted'}


def _global_fear(w, delta, exclude=()):
    for q in W.alive_people(w):
        if q['id'] in exclude:
            continue
        adjust_attitude(w, q, fear=delta)


# ----------------------------------------------------------------------------
# 各类型回应结算
# ----------------------------------------------------------------------------
def harvest_fear_faith(w, per_adult=1.0, reason='calamity'):
    """灾难之后幸存者的畏惧化为即时的香火（灾难可快速收获信仰）。"""
    adults = [q for q in population(w) if W.age_years(w, q) >= 16]
    bonus = round(per_adult * len(adults), 1)
    if bonus:
        w['faith_pool'] = min(FAITH_CAP, round(w.get('faith_pool', 0.0) + bonus, 2))
    return bonus


def do_fertile(w, d, power=1):
    """雨露权柄二阶/三阶：让田土肥沃、采集更丰。"""
    weather = w.setdefault('weather', {})
    if power >= 2:
        weather['rain_until'] = max(weather.get('rain_until', 0), d + 15)
        weather['last_rain'] = d
        weather['fertile_until'] = d + 50
        w['stockpile'] = round(w.get('stockpile', 0.0) + 20, 1)
        gain, days = 1.5, 50
        text = '甘霖润透沃野，整片河湾风调雨顺。五十日内采集更丰。'
    else:
        weather['rain_until'] = max(weather.get('rain_until', 0), d + 10)
        weather['last_rain'] = d
        weather['fertile_until'] = max(weather.get('fertile_until', 0), d + 30)
        w['stockpile'] = round(w.get('stockpile', 0.0) + 10, 1)
        gain, days = 1.5, 30
        text = '细雨落下，田土变得松软肥沃。三十日内采集更丰。'
    for f in w.get('legacy', {}).get('fields', []):
        f['soil'] = min(100, int(f.get('soil', 100)) + (25 if power >= 2 else 15))
    w.setdefault('wild', {}).setdefault('log', []).append([d, text])
    return text, gain, days


def _love(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    req = pr.get('request') or {}
    target = W.by_id(w, req.get('target'))
    if not target or not target['alive']:
        raise Reject('所念之人已经不在了。')
    init_person(w, target)
    tn, pn = target['name'], p['name']
    if key == 'grant_soft':
        W.apply_twist(w, target, p, '情感', d, auto_answer=False)
        adjust_attitude(w, p, gratitude=15, devotion=10, public_devotion=8)
        adjust_attitude(w, target, doubt=10, fear=5)
        lid = ledger_add(w, 'prayer_granted', targets=[target['id'], p['id']], requester=p['id'],
                         authority='牵缘', public=True, detail=_detail(pr, key, other=p['id'],
                         effect=f'{target["id"]} falls for {p["id"]} in feeling only'),
                         summary=f'{pn}求{tn}动心；{tn}对{pn}生出了情意，却仍留在原处。',
                         event_kind='heart_touched', event_text=f'{tn}近来常不自觉地望向{pn}。')
        remember_divine(w, p, lid, d, 'beneficiary', f'我求神让{tn}回头，神真的听见了。', 60)
        remember_divine(w, target, lid, d, 'victim', f'我知道这份心动是被谁放进去的。可我总想着{pn}。', 70)
        add_observation(w, p, 'altar_often', '这阵子常去祭坛前跪拜，眉眼里带着笑。')
        W.add_memory(p, d, f'{tn}看我的眼神变了。神听见了我的祈祷。')
        return _finish(w, pr, p, opt, f'你让{tn}对{pn}动了心。',
                       [f'{tn}望{pn}的目光里多了情意，却没有离开原来的生活。',
                        f'{tn}自己也明白，这份心动是被谁放进来的。'],
                       lid, f'{pn}的求缘得到了回应。')

    if key == 'grant_force':
        old_id = target.get('partner') if target.get('partner') != p['id'] else None
        old = W.by_id(w, old_id) if old_id else None
        if old and not old['alive']:
            old = None
        W.apply_twist(w, target, p, '意志', d, auto_answer=False)
        adjust_attitude(w, p, gratitude=20, devotion=15, public_devotion=10)
        adjust_attitude(w, target, fear=15, doubt=20)
        pids = [target['id'], p['id']] + ([old['id']] if old else [])
        if old:
            init_person(w, old)
            adjust_attitude(w, old, resentment=20, fear=10, doubt=5)
            add_observation(w, old, 'heartbroken', f'{tn}不再与TA同进同出，TA常一个人坐在营火边。')
            event_text = f'{old["name"]}与{tn}分开了。{tn}近来总与{pn}走在一起。'
            summary = f'{pn}求{tn}爱他；{tn}离开{old["name"]}，随{pn}而去。'
            lines = [f'{tn}离开了{old["name"]}。', f'{tn}开始追随{pn}。', f'{old["name"]}怔在原地，许久没有说话。']
        else:
            event_text = f'{tn}近来总与{pn}走在一起。'
            summary = f'{pn}求{tn}爱他；{tn}走向了{pn}。'
            lines = [f'{tn}走向了{pn}。']
        lid = ledger_add(w, 'prayer_granted', targets=pids, requester=p['id'], authority='牵缘',
                         public=True, detail=_detail(pr, key, other=p['id'], old_partner=old_id,
                         effect=f'{target["id"]} leaves {old_id} and follows {p["id"]}'),
                         summary=summary, event_kind='couple_split' if old else 'couple_formed',
                         event_text=event_text, event_pids=pids)
        remember_divine(w, p, lid, d, 'beneficiary', f'我求神让{tn}爱我。如今{tn}真的朝我走来了。', 80)
        remember_divine(w, target, lid, d, 'victim', f'我没法拒绝走向{pn}的命令。', 75)
        if old:
            remember_divine(w, old, lid, d, 'victim', f'{tn}忽然离开了我，走向{pn}。', 80)
        add_observation(w, p, 'altar_often', '这些日子常去祭坛前久久跪着，起身时眉目舒展。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的求缘得到了回应。')

    if key == 'twist_elsewhere':
        third = pick_third(w, target, p)
        if not third:
            raise Reject('此处没有可移情的旁人。')
        init_person(w, third)
        W.apply_twist(w, target, third, '情感', d, auto_answer=False)
        adjust_attitude(w, p, resentment=25, doubt=15, devotion=-15, public_devotion=-8)
        adjust_attitude(w, target, doubt=8, fear=5)
        adjust_attitude(w, third, fear=5, doubt=5)
        lid = ledger_add(w, 'prayer_twisted', targets=[target['id'], third['id'], p['id']],
                         requester=p['id'], authority='牵缘', public=True,
                         detail=_detail(pr, key, other=p['id'], third=third['id'],
                         effect=f'{target["id"]} falls for {third["id"]}, not {p["id"]}'),
                         summary=f'{pn}求{tn}爱上自己；{tn}的心却偏向了{third["name"]}。',
                         event_kind='love_turned', event_text=f'{tn}近来总与{third["name"]}走在一起。')
        remember_divine(w, p, lid, d, 'requester',
                        f'我求神让{tn}爱我，神却把TA的心引向了{third["name"]}。', 85)
        remember_divine(w, target, lid, d, 'victim',
                        f'我知道这份心动是被谁放进去的。可我总想着{third["name"]}。', 70)
        add_observation(w, p, 'withdrawn', '祈祷之后像丢了魂，常一个人望着祭坛出神。')
        W.add_memory(p, d, f'{tn}看我的眼神没有变。TA望向{third["name"]}时，却像换了个人。')
        return _finish(w, pr, p, opt, f'你让{tn}爱上了{third["name"]}，而不是{pn}。',
                       [f'{tn}的心偏向了{third["name"]}。',
                        f'{pn}仍跪在祭坛前，久久没有起身。'],
                       lid, f'{pn}的求缘有了回应。')

    if key == 'twist_refuse':
        W.apply_twist(w, target, p, '憎恨', d, auto_answer=False)
        adjust_attitude(w, p, resentment=25, doubt=15, devotion=-15, public_devotion=-8)
        adjust_attitude(w, target, fear=10, doubt=10)
        lid = ledger_add(w, 'prayer_twisted', targets=[target['id'], p['id']], requester=p['id'],
                         authority='牵缘', public=True,
                         detail=_detail(pr, key, other=p['id'],
                         effect=f'{target["id"]} hates and avoids {p["id"]}'),
                         summary=f'{pn}求{tn}爱他；{tn}却对{pn}生出憎恨，见之便避。',
                         event_kind='hate_turned', event_text=f'{tn}见了{pn}便绕道走。')
        remember_divine(w, p, lid, d, 'requester', f'我求神让{tn}爱我。如今TA见了我，像见了仇人。', 85)
        remember_divine(w, target, lid, d, 'victim', f'神让我恨{pn}，我控制不住地想避开TA。', 75)
        add_observation(w, p, 'isolated', f'近来一见{tn}就远远绕开，一个人待在营地边上。')
        return _finish(w, pr, p, opt, f'你让{tn}憎恨{pn}。',
                       [f'{tn}见了{pn}便绕道走。', f'{pn}伸出的手停在半空，慢慢收了回去。'],
                       lid, f'{pn}的求缘有了回应。')
    if key in ('grant_union', 'grant_fated'):
        old_id = target.get('partner') if target.get('partner') != p['id'] else None
        old = W.by_id(w, old_id) if old_id else None
        if old and not old['alive']:
            old = None
        if target.get('partner') != p['id']:
            W.apply_twist(w, target, p, '意志', d, auto_answer=False)
            old_live = W.by_id(w, old_id) if old_id else None
            if old_live and old_live['alive']:
                old = old_live
            if target.get('partner') is None:
                W.form_couple(w, target, p, d)
        big = key == 'grant_fated'
        boost = 95.0 if big else 80.0
        trust = 90.0 if big else 60.0
        for x, y in ((target, p), (p, target)):
            rv = x['rel'].setdefault(y['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
            rv['love'] = max(rv['love'], boost)
            rv['trust'] = max(rv['trust'], trust)
            rv['hate'] = 0.0
        adjust_attitude(w, p, gratitude=28 if big else 22, devotion=20 if big else 16,
                        public_devotion=12 if big else 10)
        adjust_attitude(w, target, fear=18 if big else 12, doubt=18 if big else 15)
        pids = [target['id'], p['id']] + ([old['id']] if old and old['id'] != p['id'] else [])
        if old and old['id'] != p['id']:
            init_person(w, old)
            adjust_attitude(w, old, resentment=22, fear=10, doubt=5)
            add_observation(w, old, 'heartbroken', f'{tn}被{pn}带走，成了{pn}的伴侣，TA常一个人在营火边坐到深夜。')
        label_word = '天定良缘' if big else '正式结为伴侣'
        summary = f'{pn}求{tn}爱他；{tn}与{pn}{label_word}。'
        lid = ledger_add(w, 'prayer_granted', targets=pids, requester=p['id'], authority='牵缘',
                         public=True, detail=_detail(pr, key, other=p['id'], old_partner=old_id,
                         effect=f'{target["id"]} and {p["id"]} become partners'),
                         summary=summary, event_kind='couple_formed',
                         event_text=f'{tn}与{pn}在营火边正式结为伴侣。', event_pids=pids)
        remember_divine(w, p, lid, d, 'beneficiary', f'神把{tn}许给了我。', 90 if big else 80)
        remember_divine(w, target, lid, d, 'victim', f'我成了{pn}的伴侣。心里那份悸动，再也由不得自己。', 80)
        if old and old['id'] != p['id']:
            remember_divine(w, old, lid, d, 'victim', f'{tn}离开了我，和{pn}结了缘。', 85)
        add_observation(w, p, 'altar_often', '这些日子常去祭坛前久久跪着，起身时眉目舒展。')
        lines = [f'{tn}与{pn}结为伴侣。']
        if old and old['id'] != p['id']:
            lines.append(f'{tn}离开了{old["name"]}。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的求缘得到了回应。')
    raise Reject('没有这种回应。')


def pick_transfer_target(w, target, requester):
    cands = [q for q in W.alive_people(w) if q['id'] != target['id']]
    if not cands:
        return None
    cands.sort(key=lambda q: (0 if q.get('family') == target.get('family') else 1,
                              abs(q['x'] - target['x']) + abs(q['y'] - target['y']),
                              0 if q['id'] != requester['id'] else 1, q['id']))
    return cands[0]


def _heal(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    req = pr.get('request') or {}
    target = W.by_id(w, req.get('target')) or p
    if not target['alive']:
        raise Reject('要救的人已经离世。')
    init_person(w, target)
    tn, pn = target['name'], p['name']
    st = w.setdefault('oath', default_oath())

    if key == 'grant':
        was_sick = W.is_sick(w, target)
        if was_sick:
            W.cure(w, target, d)
        adjust_attitude(w, target, gratitude=15, devotion=10, public_devotion=8)
        if p is not target:
            adjust_attitude(w, p, gratitude=12, devotion=8, public_devotion=5)
        _global_fear(w, 4, exclude=(p['id'], target['id']))
        event_text = f'{tn}的寒热退了。' if was_sick else f'{tn}精神好了许多。'
        lid = ledger_add(w, 'prayer_granted', targets=[target['id'], p['id']], requester=p['id'],
                         authority='抚愈', public=True,
                         detail=_detail(pr, key, other=p['id'], effect=f'{target["id"]} cured'),
                         summary=f'{pn}求{tn}病愈；{tn}的寒热退了。' if was_sick else f'{pn}求{tn}病愈；{tn}本已无恙。',
                         event_kind='heal', event_text=event_text)
        remember_divine(w, target, lid, d, 'beneficiary',
                        '我的寒热退了。神听见了祈祷。' if was_sick else '神听见了祈祷，我身上松快了许多。', 65)
        if p is not target:
            remember_divine(w, p, lid, d, 'beneficiary', f'我求神救{tn}，TA真的好了。', 65)
            add_observation(w, p, 'altar_often', '求神之后家人转危为安，这阵子常去祭坛前跪拜。')
        add_observation(w, target, 'testify',
                        '病好之后，逢人便说是神听了TA的祈祷。' if was_sick else '近来逢人便说神明待TA不薄。')
        return _finish(w, pr, p, opt, f'你治好了{tn}。',
                       [f'{tn}的寒热退了。' if was_sick else f'{tn}本就没有病，只觉精神一松。'],
                       lid, f'{pn}的求愈得到了回应。')

    if key == 'twist_transfer':
        other = pick_transfer_target(w, target, p)
        was_sick = W.is_sick(w, target)
        if was_sick:
            W.cure(w, target, d)
        if other:
            init_person(w, other)
            other['sick_until'] = max(other.get('sick_until', 0), d + 8)
            other['mood'] = '病中'
            W.add_memory(other, d, '我忽然发起寒热，浑身没有力气。')
            adjust_attitude(w, other, fear=12, resentment=10, doubt=5)
        else:
            st.setdefault('delayed_plague', []).append(d + 1)
        adjust_attitude(w, target, gratitude=15, devotion=10, public_devotion=8)
        adjust_attitude(w, p, gratitude=12, devotion=8, public_devotion=5)
        _global_fear(w, 3, exclude=(p['id'], target['id']))
        on = other['name'] if other else None
        lid = ledger_add(w, 'prayer_twisted', targets=[target['id'], p['id']] + ([other['id']] if other else []),
                         requester=p['id'], authority='抚愈', public=True,
                         detail=_detail(pr, key, other=p['id'],
                                        transferred_to=other['id'] if other else 'delayed',
                                        effect=f'{target["id"]} cured; sickness moved to {other["id"] if other else "delayed"}'),
                         summary=f'{pn}求{tn}病愈；{tn}的寒热退了，病却落到了{on}身上。' if other else
                                 f'{pn}求{tn}病愈；{tn}的寒热退了，病气被压了下去。',
                         event_kind='heal', event_text=f'{tn}的寒热退了。')
        remember_divine(w, target, lid, d, 'beneficiary', '我的寒热退了，像是被人从水里捞了上来。', 60)
        if other:
            remember_divine(w, other, lid, d, 'victim', '我的寒热来得蹊跷，像是从哪里转来的。', 55)
        lines = [f'{tn}的寒热退了。']
        lines.append(f'同一天，{on}忽然发起寒热。' if other else '营地里再没有旁人可以承接这场病，病气只是被压了下去。')
        return _finish(w, pr, p, opt, f'你治好了{tn}，把病移给了{on or "别处"}。', lines,
                       lid, f'{pn}的求愈得到了回应。')

    if key == 'twist_delay':
        due = d + 3
        lid = ledger_add(w, 'prayer_twisted', targets=[target['id'], p['id']], requester=p['id'],
                         authority='抚愈', public=False,
                         detail=_detail(pr, key, due=due, effect=f'{target["id"]} cured in 3 days'),
                         summary=f'{pn}求{tn}病愈；你让病痛迟三日再退。')
        st.setdefault('delayed', []).append({'pid': target['id'], 'day': due,
                                             'requester': p['id'], 'ledger': lid})
        adjust_attitude(w, p, gratitude=6, devotion=4)
        remember_divine(w, p, lid, d, 'beneficiary', '神说，要等三天。', 40)
        return _finish(w, pr, p, opt, f'你让{tn}的病痛迟三日才退。',
                       [f'{tn}的病痛还要再熬三日。', '这三日里，TA仍旧病着。'], lid)

    if key in ('grant_cure_all', 'grant_ward'):
        cured = [q['name'] for q in W.alive_people(w) if W.is_sick(w, q)]
        for q in W.alive_people(w):
            if W.is_sick(w, q):
                init_person(w, q)
                W.cure(w, q, d)
                adjust_attitude(w, q, gratitude=15, devotion=10, public_devotion=8)
                remember_divine(w, q, None, d, 'beneficiary', '我的寒热退了。神听见了我们村的祈祷。', 60)
        ward = key == 'grant_ward'
        if ward:
            weather = w.setdefault('weather', {})
            weather['ward_until'] = d + 20
            weather['plague_until'] = 0
        adjust_attitude(w, p, gratitude=18, devotion=12, public_devotion=6)
        _global_fear(w, 5, exclude=(p['id'],))
        summary = (f'{pn}求{tn}病愈；你治愈了营地里的病人' + ('，并降下二十日护佑。' if ward else '。')) if cured else (
            f'{pn}求{tn}病愈；营地本无病人' + ('，只降下二十日护佑。' if ward else '。'))
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority='抚愈', public=True,
                         detail=_detail(pr, key, cured=cured, ward_until=d + 20 if ward else None,
                                        effect='cure all' if not ward else 'cure all + ward'),
                         summary=summary, event_kind='heal',
                         event_text='营地的寒热尽数退去。' + ('此地二十日内少受病痛侵扰。' if ward else ''))
        remember_divine(w, p, lid, d, 'beneficiary', '神听了我的祈祷，村里的病人都好了。', 70)
        add_observation(w, p, 'altar_often', '求神之后村里病人尽愈，这阵子常去祭坛前跪拜。')
        lines = [f'营地里{cured and "、".join(cured) or "原本"}的病人都好了。' if cured else '营地里本就没有病人。']
        if ward:
            lines.append('二十日内，营地少受病痛侵扰。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的求愈得到了回应。')
    raise Reject('没有这种回应。')



def _mark_related_answered(w, o, lid, d, word):
    owner = W.by_id(w, o['pid'])
    if not owner:
        return
    init_person(w, owner)
    o['answered'] = True
    o['choice'] = 'answered_with'
    o['answered_day'] = d
    o['result_summary'] = f'神赐下{word}，回应了这份祈愿。'
    owner['prayer'] = None
    if owner.get('state') == 'pray':
        owner.update(state='idle', task=None, tx=None, ty=None, busy_until=0)
    owner['pray_cooldown'] = max(owner.get('pray_cooldown', 0), d + 10)
    adjust_attitude(w, owner, gratitude=12, devotion=8, public_devotion=6)
    remember_divine(w, owner, lid, d, 'beneficiary', f'我求的{word}来了。', 60)
    W.add_notice(w, 'answer', f"{owner['name']}的祈愿也得到了回应。", owner['id'])


def _bounty(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    want = request_want(pr)
    pn = p['name']
    is_rain = want == 'rain'
    others = []
    if key in ('grant', 'grant_fertile', 'grant_abundance', 'grant_granary', 'grant_golden'):
        # 同类的其他未结祈愿
        others = [pr2 for pr2, _ in W._open_prayer_records(w)
                  if pr2['id'] != pr['id'] and request_want(pr2) == want]

    if key == 'grant':
        if is_rain:
            W.do_rain(w, d)
            authority = '雨露'
            summary = f'{pn}求雨；甘霖落下，干裂的土地重新变软。'
            event_text = '甘霖落下，干裂的土地重新变软。'
            spend_kind = 'rain'
        else:
            W.do_harvest(w, d)
            authority = '丰穰'
            summary = f'{pn}求食；田里一夜之间结满了沉甸甸的穗子。'
            event_text = '田里一夜之间结满了沉甸甸的穗子。'
            spend_kind = 'harvest'
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority=authority, public=True,
                         detail=_detail(pr, key, other_wishes=[o['id'] for o in others],
                                        effect=spend_kind),
                         summary=summary, event_kind=spend_kind, event_text=event_text,
                         event_pids=[p['id']] + [o['pid'] for o in others])
        adjust_attitude(w, p, gratitude=15, devotion=10, public_devotion=8)
        for q in W.alive_people(w):
            if q['id'] != p['id']:
                adjust_attitude(w, q, fear=5, public_devotion=3, gratitude=6, devotion=4)
        remember_divine(w, p, lid, d, 'beneficiary',
                        '我求的粮来了。' if not is_rain else '我求的雨来了。', 65)
        word = '甘霖' if is_rain else '丰收'
        for o in others:
            owner = W.by_id(w, o['pid'])
            if not owner:
                continue
            init_person(w, owner)
            o['answered'] = True
            o['choice'] = 'answered_with'
            o['answered_day'] = d
            o['result_summary'] = f'神赐下{word}，回应了这份祈愿。'
            owner['prayer'] = None
            if owner.get('state') == 'pray':
                owner.update(state='idle', task=None, tx=None, ty=None, busy_until=0)
            owner['pray_cooldown'] = max(owner.get('pray_cooldown', 0), d + 10)
            adjust_attitude(w, owner, gratitude=12, devotion=8, public_devotion=6)
            remember_divine(w, owner, lid, d, 'beneficiary', f'我求的{word}来了。', 60)
            W.add_notice(w, 'answer', f"{owner['name']}的祈愿也得到了回应。", owner['id'])
        lines = [f'{event_text}']
        if others:
            lines.append('同类的祈愿也一并应验：' + '、'.join(
                (W.by_id(w, o['pid']) or {}).get('name', '有人') for o in others) + '。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的祈愿得到了回应。')

    if key in ('grant_fertile', 'grant_abundance'):
        power = 2 if key == 'grant_abundance' else 1
        text, gain, days = do_fertile(w, d, power)
        authority = '雨露'
        cost_word = '沃野' if power >= 2 else '润土'
        summary = f'{pn}求雨；你降下甘霖，让田土肥沃（{cost_word}）。'
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority=authority, public=True,
                         detail=_detail(pr, key, fertile_days=days, gain=gain,
                                        other_wishes=[o['id'] for o in others]),
                         summary=summary, event_kind='rain', event_text=text,
                         event_pids=[p['id']] + [o['pid'] for o in others])
        adjust_attitude(w, p, gratitude=17, devotion=12, public_devotion=9)
        for q in W.alive_people(w):
            if q['id'] != p['id']:
                adjust_attitude(w, q, fear=6, public_devotion=4, gratitude=8, devotion=5)
        remember_divine(w, p, lid, d, 'beneficiary', '我求的雨来了，还带来了肥沃的田土。', 70)
        for o in others:
            _mark_related_answered(w, o, lid, d, '甘霖与沃土')
        lines = [text, f'仓里多了 {20 if power >= 2 else 10} 份粮。']
        if others:
            lines.append('同类的祈愿也一并应验：' + '、'.join(
                (W.by_id(w, o['pid']) or {}).get('name', '有人') for o in others) + '。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的祈愿得到了回应。')

    if key in ('grant_granary', 'grant_golden'):
        big = key == 'grant_golden'
        add_food = 120 if big else 70
        w['stockpile'] = round(w.get('stockpile', 0.0) + add_food, 1)
        text = f'仓廪一夜充盈，多了{add_food}份粮。'
        if big:
            w.setdefault('weather', {})['fertile_until'] = max(w['weather'].get('fertile_until', 0), d + 45)
            for f in w.get('legacy', {}).get('fields', []):
                f['soil'] = min(100, int(f.get('soil', 100)) + 20)
            text += '田土也随之肥沃四十五日。'
        summary = f'{pn}求食；仓廪立刻充盈（{"金穗连年" if big else "满仓"}）。'
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority='丰穰', public=True,
                         detail=_detail(pr, key, added_food=add_food,
                                        other_wishes=[o['id'] for o in others]),
                         summary=summary, event_kind='harvest', event_text=text,
                         event_pids=[p['id']] + [o['pid'] for o in others])
        adjust_attitude(w, p, gratitude=17, devotion=12, public_devotion=9)
        for q in W.alive_people(w):
            if q['id'] != p['id']:
                adjust_attitude(w, q, fear=6, public_devotion=4, gratitude=8, devotion=5)
        remember_divine(w, p, lid, d, 'beneficiary', '我求的粮来了，仓里满满当当。', 70)
        for o in others:
            _mark_related_answered(w, o, lid, d, '满仓的粮食')
        lines = [text]
        if others:
            lines.append('同类的祈愿也一并应验：' + '、'.join(
                (W.by_id(w, o['pid']) or {}).get('name', '有人') for o in others) + '。')
        return _finish(w, pr, p, opt, summary, lines, lid, f'{pn}的祈愿得到了回应。')

    if key == 'twist_flood':
        before = [q for q in W.alive_people(w)]
        W.do_disaster(w, '洪水', d)
        dead = [q for q in before if not q['alive']]
        for q in W.alive_people(w):
            adjust_attitude(w, q, fear=8, doubt=4)
            adjust_attitude(w, q, public_devotion=-2)
            if any(dd['id'] != q['id'] and (dd.get('family') == q.get('family') or q.get('partner') == dd['id'])
                   for dd in dead):
                adjust_attitude(w, q, resentment=15)
        adjust_attitude(w, p, resentment=25, doubt=10, devotion=-10, fear=10, public_devotion=-5)
        for q in W.alive_people(w):
            adjust_attitude(w, q, public_devotion=8)
        bonus = harvest_fear_faith(w, 1.0, 'flood')
        dead_ids = [q['id'] for q in dead]
        dead_text = ('、'.join(q['name'] for q in dead) + '被卷进了浊流，再没有回来。') if dead else ''
        event_text = '洪水漫过河岸，冲走了大半存粮。' + dead_text
        lid = ledger_add(w, 'prayer_twisted', targets=[p['id']] + dead_ids, requester=p['id'],
                         authority='雨露', public=True,
                         detail=_detail(pr, key, dead=dead_ids, effect='flood'),
                         summary=f'{pn}求雨；你降下洪水，冲走了大半存粮。' + dead_text,
                         event_kind='flood', event_text=event_text)
        remember_divine(w, p, lid, d, 'requester', '我求一场雨。雨来了，却冲毁了我们的家。', 90)
        for q in dead:
            for r in W.alive_people(w):
                if r.get('partner') == q['id'] or r.get('family') == q.get('family'):
                    remember_divine(w, r, lid, d, 'victim', f'那场大水把{q["name"]}带走了。', 85)
        add_observation(w, p, 'flood_aftermath', '大水过后，常对着河岸发呆。')
        lines = [f'你应了{pn}的求雨。雨来了，却漫成洪水。', '大水冲走了大半存粮。' + dead_text]
        if bonus:
            lines.append(f'幸存者的畏惧化作 +{fmt_num(bonus)} 信仰。')
        return _finish(w, pr, p, opt, f'你让{pn}求的雨成了洪水。', lines, lid,
                       f'{pn}的祈愿有了回应。')

    if key == 'twist_greed':
        w['stockpile'] = round(w.get('stockpile', 0.0) + 8, 1)
        fam = p.get('family', p['id'])
        for q in W.alive_people(w):
            if q.get('family') == fam:
                q['hunger'] = max(0.0, q['hunger'] - 15)
                if q['id'] == p['id']:
                    adjust_attitude(w, q, gratitude=15, devotion=10, public_devotion=5)
                else:
                    adjust_attitude(w, q, gratitude=10, devotion=6, public_devotion=3)
            else:
                q['hunger'] = min(100.0, q['hunger'] + 15)
                adjust_attitude(w, q, resentment=12, fear=8)
        lid = ledger_add(w, 'prayer_twisted', targets=[p['id']], requester=p['id'],
                         authority='丰穰', public=True,
                         detail=_detail(pr, key, effect='only requester family fed'),
                         summary=f'{pn}求{"雨" if is_rain else "食"}；只有{pn}一家得了粮，邻里却断了炊。',
                         event_kind='greed', event_text=f'{pn}一家的粮仓满了起来，别家却添了饥色。')
        remember_divine(w, p, lid, d, 'beneficiary', '我求神，神只让我们一家吃饱了。', 70)
        for q in W.alive_people(w):
            if q.get('family') != fam:
                remember_divine(w, q, lid, d, 'victim', f'{pn}家忽然粮满仓，我们家却断了炊。', 50)
                break
        add_observation(w, p, 'hoarding', '这些日子只有TA家灶火不断，邻里却常来借粮。')
        return _finish(w, pr, p, opt, f'你只让{pn}一家得了好处。',
                       [f'{pn}一家的粮仓满了，仓里多了八份粮。', '其他人家却添了饥色。'], lid,
                       f'{pn}的祈愿有了回应。')
    raise Reject('没有这种回应。')


def _family(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    req = pr.get('request') or {}
    pn = p['name']
    fam = p.get('family', p['id'])
    members = [q for q in W.alive_people(w) if q.get('family') == fam]

    if key == 'grant':
        if req.get('want') == 'heal' and req.get('target'):
            t = W.by_id(w, req.get('target'))
            if not t or not t['alive']:
                raise Reject('TA的家人已经离世。')
            init_person(w, t)
            was_sick = W.is_sick(w, t)
            if was_sick:
                W.cure(w, t, d)
            adjust_attitude(w, t, gratitude=15, devotion=10, public_devotion=8)
            adjust_attitude(w, p, gratitude=12, devotion=8, public_devotion=5)
            for q in members:
                if q['id'] not in (t['id'], p['id']):
                    adjust_attitude(w, q, gratitude=8, devotion=5, public_devotion=3)
            _global_fear(w, 4, exclude=(p['id'], t['id']))
            lid = ledger_add(w, 'prayer_granted', targets=[p['id'], t['id']], requester=p['id'],
                             authority='抚愈', public=True,
                             detail=_detail(pr, key, effect='family healed',
                                            healed=t['id'] if was_sick else None),
                             summary=f'{pn}为家人{tn_name(t)}求神；{tn_name(t)}的寒热退了。' if was_sick
                                     else f'{pn}为家人{tn_name(t)}求神；TA本已无恙。',
                             event_kind='heal', event_text=f'{tn_name(t)}的寒热退了。' if was_sick else f'{tn_name(t)}精神好了许多。')
            remember_divine(w, p, lid, d, 'beneficiary', f'我替{t["name"]}求神，TA真的好了。', 65)
            remember_divine(w, t, lid, d, 'beneficiary', '我的寒热退了。神听见了我们家的祈祷。', 65)
            add_observation(w, p, 'altar_often', '为家人求神之后，这阵子常去祭坛前跪拜。')
            lines = [f'{t["name"]}的寒热退了。' if was_sick else f'{t["name"]}本就没有病，只觉精神一松。']
            return _finish(w, pr, p, opt, f'你应了{pn}为家人的祈求。', lines, lid,
                           f'{pn}的祈愿得到了回应。')
        if w.get('stockpile', 0.0) < len(W.alive_people(w)) * 3:
            w['stockpile'] = round(w.get('stockpile', 0.0) + 5, 1)
            gain = '仓里多了五份粮。'
            event_text = f'{pn}一家的日子松快了些。'
        else:
            for q in members:
                q['hunger'] = max(0.0, q['hunger'] - 12)
            gain = '一家人气色好了许多。'
            event_text = f'{pn}一家人的气色好了许多。'
        adjust_attitude(w, p, gratitude=12, devotion=8, public_devotion=5)
        for q in members:
            if q['id'] != p['id']:
                adjust_attitude(w, q, gratitude=8, devotion=5, public_devotion=3)
        lid = ledger_add(w, 'prayer_granted', targets=[q['id'] for q in members] or [p['id']],
                         requester=p['id'], authority='丰穰', public=True,
                         detail=_detail(pr, key, effect='family blessed'),
                         summary=f'{pn}为家人求神；{gain}', event_kind='family_blessed',
                         event_text=event_text)
        remember_divine(w, p, lid, d, 'beneficiary', '我替家人求神，日子松快了些。', 55)
        for q in members:
            if q['id'] != p['id']:
                remember_divine(w, q, lid, d, 'beneficiary', '家里的日子忽然松快了些。', 45)
        add_observation(w, p, 'altar_often', '这阵子常去祭坛前跪拜，说要替家人谢恩。')
        return _finish(w, pr, p, opt, f'你照拂了{pn}的家人。', [gain], lid,
                       f'{pn}的祈愿得到了回应。')

    if key == 'twist_one':
        p['hunger'] = max(0.0, p['hunger'] - 15)
        adjust_attitude(w, p, gratitude=12, devotion=8, public_devotion=4)
        for q in members:
            if q['id'] != p['id']:
                adjust_attitude(w, q, doubt=5, resentment=5)
        authority = '抚愈' if req.get('target') else '丰穰'
        lid = ledger_add(w, 'prayer_twisted', targets=[q['id'] for q in members] or [p['id']],
                         requester=p['id'], authority=authority, public=False,
                         detail=_detail(pr, key, effect='only requester benefited'),
                         summary=f'{pn}为家人求神；恩典只落在{pn}一人身上。')
        remember_divine(w, p, lid, d, 'beneficiary', '我替全家求神。神只看了我一眼。', 50)
        for q in members:
            if q['id'] != p['id']:
                remember_divine(w, q, lid, d, 'victim', f'{pn}求来了恩典，可家里只有TA一人得了好处。', 40)
        add_observation(w, p, 'family_cold', '家人依旧愁苦，只有TA近来气色好了许多。')
        return _finish(w, pr, p, opt, f'你只让{pn}一人得了好处。',
                       [f'只有{pn}一人得了好处，家人依旧如故。'], lid,
                       f'{pn}的祈愿有了回应。')
    raise Reject('没有这种回应。')


def tn_name(q):
    return q['name'] if q else '家人'


def _release(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    had = list(p.get('twists', []))
    W.release_twist(w, p)
    adjust_attitude(w, p, gratitude=20, devotion=12, public_devotion=5)
    lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                     authority='牵缘', public=False,
                     detail=_detail(pr, key, effect='twist released', had=len(had)),
                     summary=f'{p["name"]}求神归还本心；那股牵着TA走的力量消失了。')
    remember_divine(w, p, lid, d, 'beneficiary', '那股牵着我走的力量消失了。我又是自己了。', 75)
    add_observation(w, p, 'released', '近来眼神清亮了许多，不再频频出神。')
    return _finish(w, pr, p, opt, f'你收回了放在{p["name"]}心里的那份牵念。',
                   ['那股牵着TA走的力量消失了。' if had else 'TA心里本就没有被强加的心意，只觉一松。'],
                   lid, f'{p["name"]}的祈愿得到了回应。')


def _punish(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    req = pr.get('request') or {}
    target = W.by_id(w, req.get('target'))
    pn = p['name']
    if key == 'grant':
        if not target or not target['alive']:
            raise Reject('要罚的人已经不在了。')
        init_person(w, target)
        tn = target['name']
        fam = target.get('family', target['id'])
        victims = [q for q in W.alive_people(w) if q.get('family') == fam]
        for q in victims:
            q['hunger'] = min(100.0, q['hunger'] + 15)
        target['sick_until'] = max(target.get('sick_until', 0), d + 10)
        target['mood'] = '惊惧'
        adjust_attitude(w, target, fear=20, resentment=20, doubt=10)
        for q in victims:
            if q['id'] != target['id']:
                adjust_attitude(w, q, fear=15, resentment=12)
        adjust_attitude(w, p, gratitude=15, devotion=10, public_devotion=5, fear=5)
        for q in W.alive_people(w):
            adjust_attitude(w, q, public_devotion=8, fear=10)
        bonus = harvest_fear_faith(w, 1.0, 'punish')
        lid = ledger_add(w, 'prayer_granted', targets=[q['id'] for q in victims], requester=p['id'],
                         authority='灾劫', public=True,
                         detail=_detail(pr, key, effect=f'calamity on family {fam}', fear_faith=bonus),
                         summary=f'{pn}求神惩罚{tn}；{tn}家接连遭了灾，旁人因畏惧献上香火。',
                         event_kind='punish', event_text=f'{tn}忽然病倒，家中也断了炊。')
        remember_divine(w, p, lid, d, 'beneficiary', f'我求神罚{tn}，神真的降了灾。', 70)
        remember_divine(w, target, lid, d, 'victim', '我忽然病倒，家里也遭了灾。', 80)
        add_observation(w, target, 'calamity', '一场急病之后，TA家中的粮也见了底。')
        lines = [f'{tn}忽然病倒。', f'{tn}家也跟着断了炊。']
        if bonus:
            lines.append(f'旁人的畏惧化作 +{fmt_num(bonus)} 信仰。')
        return _finish(w, pr, p, opt, f'你降下小灾，落在{tn}一家身上。', lines, lid,
                       f'{pn}的祈愿有了回应。')

    if key == 'grant_calamity':
        if not target or not target['alive']:
            raise Reject('要罚的人已经不在了。')
        init_person(w, target)
        tn = target['name']
        fam = target.get('family', target['id'])
        victims = [q for q in W.alive_people(w) if q.get('family') == fam]
        for q in victims:
            q['hunger'] = min(100.0, q['hunger'] + 25)
        target['sick_until'] = max(target.get('sick_until', 0), d + 15)
        target['mood'] = '惊惧'
        adjust_attitude(w, target, fear=25, resentment=22, doubt=10)
        for q in victims:
            if q['id'] != target['id']:
                adjust_attitude(w, q, fear=20, resentment=14)
        for q in W.alive_people(w):
            adjust_attitude(w, q, public_devotion=12, fear=15)
        adjust_attitude(w, p, gratitude=20, devotion=15, public_devotion=5, fear=5)
        bonus = harvest_fear_faith(w, 1.5, 'calamity')
        lid = ledger_add(w, 'prayer_granted', targets=[q['id'] for q in victims], requester=p['id'],
                         authority='灾劫', public=True,
                         detail=_detail(pr, key, effect=f'great calamity on family {fam}', fear_faith=bonus),
                         summary=f'{pn}求神惩罚{tn}；天罚降临{tn}一家，众人跪伏，畏惧化作香火。',
                         event_kind='punish', event_text=f'天雷滚过{tn}家屋顶，{tn}一家接连病倒断炊，村里人吓得跪了一地。')
        remember_divine(w, p, lid, d, 'beneficiary', f'我求神降下天罚，{tn}一家遭了大灾。', 75)
        remember_divine(w, target, lid, d, 'victim', '天罚落在我家头上，我连恨都不敢恨出声。', 85)
        add_observation(w, target, 'calamity', '一场大灾之后，TA家断了炊，人也病得厉害。')
        lines = [f'天罚落在{tn}一家身上。', f'{tn}病倒了，家中的粮也见了底。']
        if bonus:
            lines.append(f'众人的畏惧化作 +{fmt_num(bonus)} 信仰。')
        return _finish(w, pr, p, opt, f'你降下天罚，落在{tn}一家身上。', lines, lid,
                       f'{pn}的祈愿有了回应。')

    if key == 'twist_innocent':
        innocent = p
        innocent['hunger'] = min(100.0, innocent['hunger'] + 15)
        innocent['sick_until'] = max(innocent.get('sick_until', 0), d + 10)
        innocent['mood'] = '惊惧'
        adjust_attitude(w, innocent, fear=15, resentment=15, doubt=10)
        tn = target['name'] if target else '仇人'
        lid = ledger_add(w, 'prayer_twisted', targets=[p['id']], requester=p['id'],
                         authority='灾劫', public=True,
                         detail=_detail(pr, key, effect='calamity on requester'),
                         summary=f'{pn}求神惩罚{tn}；灾却落到{pn}自己头上。',
                         event_kind='punish_wrong', event_text=f'{pn}忽然病倒，像是遭了天罚。')
        remember_divine(w, p, lid, d, 'requester', f'我求神降罚给{tn}。病倒的却是我自己。', 85)
        add_observation(w, p, 'calamity', '一场急病之后，TA家中的粮也见了底。')
        return _finish(w, pr, p, opt, f'灾没有落到{tn}身上，反而落到了{pn}自己头上。',
                       [f'{pn}忽然病倒。', f'{tn}却安然无恙。'], lid,
                       f'{pn}的祈愿有了回应。')
    raise Reject('没有这种回应。')


def _grief(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    req = pr.get('request') or {}
    target = W.by_id(w, req.get('target')) if req.get('target') else None
    tn = target['name'] if target else '想见的人'
    pn = p['name']
    if key == 'grant':
        p['grief_until'] = 0
        p['mood'] = '宽慰'
        adjust_attitude(w, p, gratitude=15, devotion=10, public_devotion=5)
        W.add_memory(p, d, f'梦里，我又见到了{tn}。')
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority='生死', public=False,
                         detail=_detail(pr, key, effect=f'{tn} appeared in a dream'),
                         summary=f'{pn}求再见{tn}；你在梦里让TA回了一次头。')
        remember_divine(w, p, lid, d, 'beneficiary', f'梦里，{tn}回头看了我一眼。', 75)
        add_observation(w, p, 'consoled', '从梦里醒来后，TA的神色松快了许多。')
        return _finish(w, pr, p, opt, f'你让{tn}在梦里回了{pn}一次头。',
                       [f'夜里，{pn}梦见了{tn}。醒来时眼角是湿的，神色却松了。'], lid)
    if key == 'twist_cost':
        p['grief_until'] = 0
        p['mood'] = '恍惚'
        p['lifespan'] = max(W.display_age(w, p) + 2, p.get('lifespan', 75) - 10)
        adjust_attitude(w, p, gratitude=8, devotion=5, fear=10, doubt=5)
        W.add_memory(p, d, '我梦见了TA。醒来后，身上像被抽走了十年的力气。')
        lid = ledger_add(w, 'prayer_twisted', targets=[p['id']], requester=p['id'],
                         authority='生死', public=False,
                         detail=_detail(pr, key, effect='-10 years lifespan'),
                         summary=f'{pn}求再见{tn}；逝者有了回应，生者却折去十年寿数。')
        remember_divine(w, p, lid, d, 'beneficiary', f'我梦见了{tn}。可醒来后，我像老了许多。', 70)
        add_observation(w, p, 'aged', '从那一夜起，TA的鬓角白了一片，动作也慢了下来。')
        return _finish(w, pr, p, opt, f'你让{tn}回了头，代价是{pn}的十年寿数。',
                       ['逝者在梦里回了头。', f'{pn}醒来后，鬓角白了，寿数短了十年。'], lid)
    raise Reject('没有这种回应。')


def _guidance(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    pn = p['name']
    if key == 'grant':
        steam = w.setdefault('steam', {'insight': 0.0, 'inventions': []})
        steam['insight'] = round(steam.get('insight', 0.0) + 3, 2)
        adjust_attitude(w, p, gratitude=10, devotion=8, public_devotion=4)
        W.add_memory(p, d, '我忽然想通了一件事。')
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority='启迪', public=False,
                         detail=_detail(pr, key, effect='+3 insight'),
                         summary=f'{pn}求神指引；TA心里忽然亮堂了。')
        remember_divine(w, p, lid, d, 'beneficiary', '我求神指路，心里忽然亮堂了。', 50)
        add_observation(w, p, 'inspired', '这阵子总在琢磨手里的活计，眼里有光。')
        return _finish(w, pr, p, opt, f'你给了{pn}一点灵感。',
                       ['TA心里忽然亮堂了，想通了一件事。'], lid)
    if key == 'grant_vision':
        steam = w.setdefault('steam', {'insight': 0.0, 'inventions': []})
        steam['insight'] = round(steam.get('insight', 0.0) + 8, 2)
        p['awe'] = p.get('awe', 0) + 1
        adjust_attitude(w, p, gratitude=12, devotion=9, public_devotion=5)
        W.add_memory(p, d, '我心里忽然亮堂起来，看见了一条更远的路。')
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority='启迪', public=False,
                         detail=_detail(pr, key, effect='+8 insight'),
                         summary=f'{pn}求神指引；你让TA灵光乍现。')
        remember_divine(w, p, lid, d, 'beneficiary', '我求神指路，眼前忽然开阔了。', 55)
        add_observation(w, p, 'inspired', '这阵子总在琢磨新东西，眼里有光。')
        return _finish(w, pr, p, opt, f'你给了{pn}一份远见。',
                       ['TA心里忽然亮堂起来，看见了一条更远的路。'], lid)
    if key == 'twist_mislead':
        adjust_attitude(w, p, doubt=8, resentment=10, devotion=-3)
        W.add_memory(p, d, '我照着心里那个声音做了，结果全错了。')
        lid = ledger_add(w, 'prayer_twisted', targets=[p['id']], requester=p['id'],
                         authority='启迪', public=False,
                         detail=_detail(pr, key, effect='misled'),
                         summary=f'{pn}求神指引；你给了TA一句错话。')
        remember_divine(w, p, lid, d, 'requester', '我照着心里那个声音做了，结果全错了。', 55)
        add_observation(w, p, 'mislead', '近来做事屡屡碰壁，常对着做坏的东西发呆。')
        return _finish(w, pr, p, opt, f'你误导了{pn}。',
                       ['TA照着心里的声音去做，全做坏了。', 'TA对着做坏的东西发了很久的呆。'], lid)
    raise Reject('没有这种回应。')


def _acknowledge(w, c, key):
    d, p, pr, opt = c['d'], c['p'], c['pr'], c['opt']
    if request_want(pr) == 'accuse':
        adjust_attitude(w, p, gratitude=10, devotion=4, doubt=-10)
        lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                         authority=None, public=False,
                         detail=_detail(pr, 'acknowledge', effect='heard accusation'),
                         summary=f'你听完了{p["name"]}的质问。')
        remember_divine(w, p, lid, d, 'beneficiary', '我把最想问的话问出口了。神没有辩解。', 50)
        return _finish(w, pr, p, opt, f'你听完了{p["name"]}的质问。',
                       [f'{p["name"]}把积压已久的话说完了。', 'TA看着祭坛，眼眶慢慢红了。'], lid)
    adjust_attitude(w, p, gratitude=3, devotion=2, public_devotion=1)
    lid = ledger_add(w, 'prayer_granted', targets=[p['id']], requester=p['id'],
                     authority=None, public=False,
                     detail=_detail(pr, 'acknowledge', effect='heard'),
                     summary=f'{p["name"]}的祈祷被垂听。')
    remember_divine(w, p, lid, d, 'beneficiary', '我把心里话说了出来。风还在吹。', 20)
    return _finish(w, pr, p, opt, f'你垂听了{p["name"]}的祈祷。',
                   ['你垂听了TA的祈祷。'], lid)


_HANDLERS = {'love': _love, 'heal': _heal, 'food': _bounty, 'rain': _bounty,
             'family': _family, 'release_twist': _release, 'punish': _punish,
             'guidance': _guidance}


# ----------------------------------------------------------------------------
# 拒绝 / 过期 / 结算入口
# ----------------------------------------------------------------------------
def _refuse(w, pr, p, immediate=True):
    d = w['day']
    init_person(w, p)
    urgent = is_urgent(w, pr)
    before_pub = float(p['god'].get('public_devotion', 0.0))
    pr['answered'] = True
    pr['refused'] = True
    pr['expired'] = False
    pr['choice'] = 'refuse'
    pr['answered_day'] = d
    p['prayer'] = None
    if p.get('state') == 'pray':
        p.update(state='idle', task=None, tx=None, ty=None, busy_until=0)
    p['pray_cooldown'] = max(p.get('pray_cooldown', 0), d + (30 if urgent else 22))
    p['mood'] = '失落'
    if urgent:
        adjust_attitude(w, p, devotion=-20, resentment=21, doubt=13, public_devotion=-14)
    else:
        adjust_attitude(w, p, devotion=-8, resentment=6, doubt=5, public_devotion=-8)
    for q in W.alive_people(w):
        if q['id'] != p['id'] and q.get('family') == p.get('family'):
            init_person(w, q)
            adjust_attitude(w, q, public_devotion=-2)
    req = pr.get('request') or {}
    targets = [p['id']] + ([req['target']] if req.get('target') else [])
    lid = ledger_add(w, 'prayer_refused', targets=targets, requester=p['id'], authority=None,
                     public=False, detail=_detail(pr, 'refuse', urgent=urgent),
                     summary=f'{p["name"]}求{request_wish(w, p, pr)}；你没有回应。')
    perceived = '神拒绝了我。' if not urgent else '我求了那么久，神却拒绝了我。'
    remember_divine(w, p, lid, d, 'unanswered', perceived, 85 if urgent else 60)
    W.add_memory(p, d, '我求了很久。神听见了，却没有应我。')
    if before_pub >= 40:
        add_observation(w, p, 'prayer_changed', '近来祈祷时总盯着祭坛出神，不像从前那样虔诚。')
    summary = f'你没有回应{p["name"]}的祈愿。'
    pr['result_summary'] = summary
    W.add_notice(w, 'answer', f"{p['name']}的祈愿没有得到回应。", p['id'])
    return {'day': d, 'title': '不回应', 'prayer_id': pr['id'], 'pid': p['id'],
            'name': p['name'], 'summary': summary,
            'lines': ['你收回了目光。', f'{p["name"]}跪了很久，才慢慢起身。'],
            'ledger': lid, 'twisted': False, 'choice': 'refuse'}


def expire_prayer(w, p, pr=None):
    if pr is None:
        pr = next((x for x in w.get('prayers', []) if x['id'] == p.get('prayer')), None)
    if not pr or pr.get('answered') or pr.get('expired') or pr.get('twisted'):
        return None
    d = w['day']
    init_person(w, p)
    urgent = is_urgent(w, pr)
    before_pub = float(p['god'].get('public_devotion', 0.0))
    pr.update(expired=True, choice='silent', answered_day=None, expired_day=d)
    p['prayer'] = None
    if p.get('state') == 'pray':
        p.update(state='idle', task=None, tx=None, ty=None, busy_until=0)
    if p.get('alive'):
        p['mood'] = '失落'
        if urgent:
            adjust_attitude(w, p, devotion=-20, resentment=21, doubt=13, public_devotion=-6)
        else:
            adjust_attitude(w, p, devotion=-8, resentment=6, doubt=5, public_devotion=-3)
        req = pr.get('request') or {}
        targets = [p['id']] + ([req['target']] if req.get('target') else [])
        lid = ledger_add(w, 'prayer_unanswered', targets=targets, requester=p['id'], authority=None,
                         public=False, detail=_detail(pr, 'silent', urgent=urgent),
                         summary=f'{p["name"]}求{request_wish(w, p, pr)}；祈祷过期，你没有回应。')
        perceived = '神没有听我的祈祷。' if not urgent else '我求了那么久，神没有听我的祈祷。'
        remember_divine(w, p, lid, d, 'unanswered', perceived, 85 if urgent else 55)
        W.add_memory(p, d, '我跪了很久，没有人回答。')
        if before_pub >= 40:
            add_observation(w, p, 'prayer_changed', '近来祈祷时总盯着祭坛出神，不像从前那样虔诚。')
        _af_obs(w, 3, p['id'], 'unanswered_stare',
                f'{p["name"]}今日又去了祭坛，只是没有再跪下。', doubt=3)
        _af_obs(w, 10, p['id'], 'altar_less',
                f'{p["name"]}近来绕开了祭坛，脸上的神色淡了。', doubt=3)
        maybe_seed_plot(w, p, 'unanswered')
        W.add_notice(w, 'prayer', f"{p['name']}的祈祷一直没有回音，渐渐不再跪了。", p['id'])
        pr['result_summary'] = f'{p["name"]}的祈愿过期了，你没有回应。'
    return pr


# ----------------------------------------------------------------------------
# 余波：回应之后数日到半月里，人间慢慢显出的后续
# （可观察行为 / 公开大事 / 由刚发生的事引出的新祈愿）
# ----------------------------------------------------------------------------
def _add_aftermath(w, delay, kind, **kw):
    st = w.setdefault('oath', default_oath())
    arr = st.setdefault('aftermath', [])
    if len(arr) >= AFTERMATH_LIMIT:
        return None
    item = {'due': int(w['day']) + max(1, int(delay)), 'kind': kind}
    item.update(kw)
    arr.append(item)
    return item


def _af_obs(w, delay, pid, okind, text, **att):
    if not pid:
        return None
    return _add_aftermath(w, delay, 'observe', pid=pid, okind=okind, text=text,
                          attitude={k: v for k, v in att.items() if v})


def _af_event(w, delay, ev_kind, text, pids=()):
    return _add_aftermath(w, delay, 'event', ev_kind=ev_kind, text=text,
                          pids=[x for x in pids if x])


def _af_prayer(w, delay, pid, pkind, about, text):
    return _add_aftermath(w, delay, 'prayer', pid=pid, pkind=pkind, about=about, text=text)


def _receipt_detail(w, receipt):
    lid = (receipt or {}).get('ledger')
    if lid is None:
        return {}
    for e in reversed(w.get('ledger', [])):
        if e.get('id') == lid:
            return e.get('detail') or {}
    return {}


def schedule_aftermath(w, pr, key, receipt):
    """一次回应至少留下两拍余波：数日后的人物举动，以及更晚的大事或新祈愿。"""
    p = W.by_id(w, pr.get('pid'))
    if not p or not p.get('alive'):
        return
    want = request_want(pr)
    req = pr.get('request') or {}
    pid, pn = p['id'], p['name']
    target = W.by_id(w, req.get('target')) if req.get('target') else None
    tid, tn = (target['id'], target['name']) if target else (None, '')
    det = _receipt_detail(w, receipt)
    old = W.by_id(w, det.get('old_partner')) if det.get('old_partner') else None
    oldn = old['name'] if old else ''

    if key == 'refuse':
        _af_obs(w, 3, pid, 'refused_knee', f'{pn}在祭坛前跪了很久才起身，拍土时没再看祭坛一眼。', doubt=4)
        _af_obs(w, 9, pid, 'altar_less', f'{pn}这些天绕开了祭坛，宁可多走一段路。', doubt=3)
        return
    if key == 'acknowledge':
        _af_obs(w, 4, pid, 'consoled', f'{pn}离开祭坛时脚步比来时轻了些，回头望了一眼。', gratitude=4)
        return

    if want == 'love':
        if key == 'grant_force':
            _af_obs(w, 3, tid, 'bound', f'{tn}总跟在{pn}身后，旁人喊TA，也像没听见。', fear=4)
            if old and old.get('alive'):
                _af_obs(w, 7, old['id'], 'night_watch', f'夜里有人看见{oldn}独自坐在河边，很久没有回去。',
                        resentment=8, doubt=5)
                _af_obs(w, 12, old['id'], 'blaspheme', f'{oldn}对着祭坛低声说了句什么，说完便冷笑着走开了。',
                        resentment=6, devotion=-4)
            _af_event(w, 9, 'aftermath', f'{pn}与{tn}近来形影不离，营地里的人都看在眼里。', [pid, tid])
            _af_prayer(w, 14, pid, 'love', tid,
                       f'{tn}的人就在我身边了，可TA的眼睛空空的。求您——让TA真心爱我。')
        elif key == 'grant_soft':
            _af_obs(w, 3, tid, 'touched', f'{tn}近来常不自觉地走神，目光总追着{pn}。', doubt=4)
            _af_obs(w, 9, pid, 'altar_often', f'{pn}每天收工后都去祭坛前站一会儿，嘴角带着笑。', gratitude=6)
            _af_event(w, 6, 'aftermath', f'{tn}望{pn}的眼神，近来有些不一样了。', [pid, tid])
        elif key == 'twist_elsewhere':
            third = W.by_id(w, det.get('third'))
            if third and third.get('alive'):
                _af_event(w, 3, 'aftermath', f'{tn}近来总与{third["name"]}走在一起，有说有笑。', [tid, third['id']])
            _af_obs(w, 6, pid, 'smoldering', f'{pn}这些天一句话也不说，收工时把锄头重重砸进土里。',
                    resentment=8, doubt=4)
            _af_obs(w, 12, pid, 'altar_less', f'{pn}不再去祭坛了。', doubt=3)
        elif key == 'twist_refuse':
            _af_event(w, 3, 'aftermath', f'{tn}一见{pn}就绕道走，连话都不肯说。', [tid, pid])
            _af_obs(w, 8, pid, 'isolated', f'{pn}近来独来独往，再不提{tn}的名字。', resentment=5)
        elif key in ('grant_union', 'grant_fated'):
            _af_event(w, 4, 'aftermath', f'{tn}与{pn}搬进了同一间屋子，门前的灯亮到很晚。', [pid, tid])
            if old and old.get('alive'):
                _af_obs(w, 8, old['id'], 'grief_altar', f'{oldn}夜里独自在坟前方向站了很久，不知在想谁。',
                        resentment=6)
            _af_obs(w, 10, tid, 'touched', f'{tn}近来总是笑着，连干活都比从前利索。', gratitude=4)
        return

    if want == 'heal':
        tgt = target or p
        gtid, gtn = tgt['id'], tgt['name']
        if key == 'grant':
            _af_obs(w, 3, gtid, 'recovered', f'{gtn}气色一天天回来了，见人就说神听见了祈祷。', gratitude=6)
            _af_obs(w, 8, pid, 'altar_often', f'{pn}近来常去祭坛前跪拜，谢了又谢。', gratitude=5)
            if gtid != pid:
                _af_event(w, 5, 'aftermath', f'{pn}守在{gtn}床边，直到TA能下地走路。', [pid, gtid])
            _af_prayer(w, 6, gtid, 'thanks', None, '我的寒热退了。……谢谢你，不管你是谁。')
        elif key == 'twist_transfer':
            to = det.get('transferred_to')
            _af_obs(w, 2, gtid, 'recovered', f'{gtn}的寒热退了，只是精神还有些发虚。', gratitude=4)
            q = W.by_id(w, to) if to and to != 'delayed' else None
            if q:
                _af_obs(w, 3, q['id'], 'night_sick',
                        f'{q["name"]}病得突然，村里人私下嘀咕这病来得蹊跷。', resentment=6, doubt=4)
            _af_obs(w, 9, pid, 'guilty_relief', f'{pn}见{gtn}好了，松了一口气，却不敢看旁人的脸色。', fear=4)
        elif key == 'twist_delay':
            _af_obs(w, 6, gtid, 'recovered', f'{gtn}熬过那几日，终于能坐起来了，只是从此落下了怕风的身子。', doubt=4)
            _af_obs(w, 10, pid, 'unanswered_stare', f'{pn}等了三天，等得白了头，再去祭坛时话少了很多。', resentment=5)
        else:
            _af_obs(w, 4, gtid, 'recovered', f'{gtn}的病好了，营地里的人都说是奇迹。', gratitude=5)
        return

    if want in ('food', 'rain'):
        word = '雨' if want == 'rain' else '丰收'
        if key == 'grant':
            adults = [q for q in population(w) if W.age_years(w, q) >= 16]
            _af_event(w, 3, 'aftermath', f'{word}之后，仓里满了，人们跪在祭坛前念了很久的谢词。',
                      [q['id'] for q in adults])
            if adults:
                _af_obs(w, 10, adults[0]['id'], 'devout_visible',
                        f'{adults[0]["name"]}逢人便说，这场{word}是神赐的。', public_devotion=8, gratitude=6)
        elif key == 'twist_flood':
            _af_obs(w, 3, pid, 'lost_after_flood', f'{pn}站在被水冲过的田边，半天没有动。', resentment=10, doubt=8)
            _af_event(w, 8, 'aftermath', '河湾的人都在私下嘀咕：这场洪水，来得太巧了。', [pid])
        elif key == 'twist_greed':
            _af_obs(w, 3, pid, 'hoarding', f'{pn}家囤着粮，邻家的灶却冷着，路上碰见也互不招呼。', doubt=3)
            _af_event(w, 8, 'aftermath', f'有人看见邻居在{pn}家门口站了很久，最后什么都没说就走了。', [pid])
        else:
            _af_event(w, 4, 'aftermath', '河湾这几日风调雨顺，人人都念着神的好。', [])
        return

    if want == 'family':
        if key == 'grant':
            _af_obs(w, 4, tid or pid, 'family_well', f'{(tn or pn)}一家近来气色好了许多，灶上的火也旺了。', gratitude=5)
            _af_event(w, 9, 'aftermath', f'{pn}一家人收拾得齐齐整整，逢人便说是神保佑。', [pid, tid])
        else:
            _af_obs(w, 4, pid, 'alone_blessed', f'{pn}得了好处，回头看了看还在发愁的家人，没说话。', doubt=4)
            _af_obs(w, 10, pid, 'guilty_relief', f'{pn}夜里翻来覆去睡不着，第二日一早就去了祭坛。', doubt=2)
        return

    if want == 'punish':
        if key in ('grant', 'grant_calamity'):
            _af_obs(w, 3, tid, 'fearful', f'{tn}家接连遭殃，夜里早早吹了灯，门闩得死死的。', fear=12, resentment=8)
            _af_obs(w, 9, pid, 'vengeful', f'{pn}跪在祭坛前说了一句“报应”，起身时神色快意。', gratitude=6, fear=8)
        else:
            _af_obs(w, 4, pid, 'bewildered', f'{pn}不明白灾祸为何落到自己头上，整日唉声叹气。', doubt=8, resentment=6)
        return

    if want == 'release_twist':
        _af_obs(w, 3, pid, 'released', f'{pn}像是从一场大梦里醒过来，怔怔地问旁人这两天发生了什么。', gratitude=8)
        _af_obs(w, 10, pid, 'altar_often', f'{pn}又去祭坛了，这回跪得比从前安稳。', devotion=4)
        return

    # guidance 及其他
    _af_obs(w, 4, pid, 'inspired', f'{pn}做事比从前有章法了，像是一下子想通了什么。', gratitude=4)
    _af_event(w, 10, 'aftermath', f'{pn}近来常在本子上记些什么，旁人问起，只笑不说。', [pid])


def _apply_aftermath(w, it, d, rnd):
    kind = it.get('kind')
    if kind == 'observe':
        p = W.by_id(w, it.get('pid'))
        if not p or not p.get('alive'):
            return
        init_person(w, p)
        att = it.get('attitude') or {}
        if att:
            adjust_attitude(w, p, **att)
        okind, text = it.get('okind', 'aftermath'), it.get('text', '')
        recent = p.get('observations', [])[-6:]
        if not any(o.get('kind') == okind and o.get('text') == text for o in recent):
            add_observation(w, p, okind, text)
        W.add_memory(p, d, text)
    elif kind == 'event':
        pids = [x for x in it.get('pids', []) if W.by_id(w, x) and W.by_id(w, x).get('alive')]
        add_world_event(w, it.get('ev_kind', 'aftermath'), it.get('text', ''), pids=pids)
        W.add_notice(w, 'aftermath', it.get('text', ''), pids[0] if len(pids) == 1 else None)
    elif kind == 'prayer':
        p = W.by_id(w, it.get('pid'))
        if not p or not p.get('alive') or p.get('prayer') or p.get('state') == 'pray':
            return
        pr = W.start_prayer(w, p, d, rnd, kind=it.get('pkind'), about=it.get('about'))
        if pr and it.get('text'):
            pr['text'] = it['text']
            pr['text_src'] = 'local'
            pr['aftermath'] = True


def tick_aftermath(w, d, rnd):
    st = w.setdefault('oath', default_oath())
    arr = st.setdefault('aftermath', [])
    if not arr:
        return
    due = sorted([x for x in arr if x.get('due', 0) <= d],
                 key=lambda x: (x.get('due', 0), x.get('kind', '')))
    if not due:
        return
    st['aftermath'] = [x for x in arr if x.get('due', 0) > d]
    for it in due:
        try:
            _apply_aftermath(w, it, d, rnd)
        except Exception:
            continue


def resolve_prayer(w, pr, key, params=None):
    """原子结算：校验 → 扣信仰 → 执行本地效果 → 账本/事件/态度 → 回执。"""
    d = w['day']
    if not pr or pr.get('answered') or pr.get('expired') or pr.get('twisted'):
        raise Reject('这份祈愿已经结束。')
    p = W.by_id(w, pr.get('pid'))
    if not p or not p['alive']:
        raise Reject('祈祷的人已经离世，这份祈愿散了。')
    if p.get('prayer') != pr['id']:
        raise Reject('这份祈愿已经结束。')
    init_person(w, p)
    options = {o['key']: o for o in prayer_options(w, pr)}
    opt = options.get(key)
    if not opt:
        raise Reject('没有这种回应。')
    if not opt.get('available'):
        raise Reject(opt.get('reason') or '此刻无法这样回应。')
    cost = float(opt.get('cost', 0))
    if cost > float(w.get('faith_pool', 0.0)) + 1e-9:
        raise Reject('信仰不足（还差 %s）' % fmt_num(cost - float(w.get('faith_pool', 0.0))))
    if cost:
        w['faith_pool'] = max(0.0, round(w['faith_pool'] - cost, 2))
    pr['answered'] = True
    pr['twisted'] = key.startswith('twist')
    pr['choice'] = key
    pr['answered_day'] = d
    p['prayer'] = None
    if p.get('state') == 'pray':
        p.update(state='idle', task=None, tx=None, ty=None, busy_until=0)
    p['pray_cooldown'] = max(p.get('pray_cooldown', 0), d + 10)
    if key == 'refuse':
        rec = _refuse(w, pr, p)
        rec['reaction'] = immediate_reaction(w, pr, key, rec)
        _plot_soothe_check(w, p, key)
        schedule_aftermath(w, pr, key, rec)
        return rec
    if key == 'acknowledge':
        rec = _acknowledge(w, {'d': d, 'p': p, 'pr': pr, 'opt': opt, 'params': params or {}}, key)
        rec['reaction'] = immediate_reaction(w, pr, key, rec)
        _plot_soothe(w, p, key)
        schedule_aftermath(w, pr, key, rec)
        return rec
    handler = _HANDLERS.get(request_want(pr))
    if not handler:
        raise Reject('这种祈愿暂时无法这样回应。')
    rec = handler(w, {'d': d, 'p': p, 'pr': pr, 'opt': opt, 'params': params or {}}, key)
    rec['reaction'] = immediate_reaction(w, pr, key, rec)
    _plot_soothe(w, p, key)
    schedule_aftermath(w, pr, key, rec)
    return rec


# ----------------------------------------------------------------------------
# 每日推送（由 world.advance_day 调用）
# ----------------------------------------------------------------------------
def daily_prayer_trigger(w, p, d, rnd):
    if p.get('pray_cooldown', 0) > d:
        return None
    grief = p.get('grief_until', 0) >= d
    hungry = p['hunger'] >= 45
    conflicted = p.get('conflict') and d - p.get('twist_day', 0) < 12
    sick = W.is_sick(w, p)
    if sick or hungry or grief or conflicted:
        chance = 0.7 if (hungry or sick) else 0.4
        if rnd.random() < chance:
            return W.start_prayer(w, p, d, rnd)
        return None
    if W.age_years(w, p) < 16 or d < 12:
        return None
    # 心里生了怨的人，有时不再求什么，只是跪下来质问一句。
    if p.get('divine_plot') and int((p.get('divine_plot') or {}).get('stage', 0)) in (1, 2, 3) \
            and rnd.random() < 0.12:
        return W.start_prayer(w, p, d, rnd, kind='accuse')
    weather = w.get('weather', {})
    dry = (d < weather.get('drought_until', 0)
           or (d >= 20 and d - max(weather.get('rain_until', 0), weather.get('last_rain', 0)) >= 28))
    punish_target = None
    cands = []
    for oid, rv in (p.get('rel') or {}).items():
        q = W.by_id(w, oid)
        if q and q['alive'] and q['id'] != p['id'] and W.age_years(w, q) >= 16 \
                and q.get('family') != p.get('family'):
            cands.append((float(rv.get('hate', 0.0)), oid))
    if cands:
        h, oid = max(cands)
        if h >= 45:
            punish_target = oid
    # 已经有人为同一件事跪着时，不再刷屏重复的求雨/求罚；转为普通的日常祈愿。
    open_wants = {request_want(x) for x in w.get('prayers', [])
                  if not x.get('answered') and not x.get('expired') and not x.get('twisted')}
    if dry and 'rain' in open_wants:
        dry = False
    if punish_target and 'punish' in open_wants:
        punish_target = None
    if rnd.random() >= (0.022 if (dry or punish_target) else 0.016):
        return None
    if dry and rnd.random() < 0.5:
        return W.start_prayer(w, p, d, rnd, kind='rain')
    if punish_target and rnd.random() < 0.5:
        return W.start_prayer(w, p, d, rnd, kind='punish', about=punish_target)
    return W.start_prayer(w, p, d, rnd)


def daily(w, d, rnd):
    # 1. 祈愿过期
    for pr, p in list(W._open_prayer_records(w)):
        deadline = pr.get('deadline', pr['day'] + PRAYER_EXPIRE)
        if d >= deadline:
            expire_prayer(w, p, pr)
    st = w.setdefault('oath', default_oath())
    # 2. 延迟的治愈（扭曲：延迟）
    delayed = st.setdefault('delayed', [])
    for item in list(delayed):
        if d < item.get('day', 0):
            continue
        delayed.remove(item)
        tgt = W.by_id(w, item.get('pid'))
        if tgt and tgt['alive']:
            if W.is_sick(w, tgt):
                W.cure(w, tgt, d)
                init_person(w, tgt)
                adjust_attitude(w, tgt, gratitude=10, devotion=7, public_devotion=4)
                remember_divine(w, tgt, item.get('ledger'), d, 'beneficiary',
                                '拖了三日，寒热终于退了。', 45)
                add_world_event(w, 'heal', f'{tgt["name"]}的寒热退了。', pids=[tgt['id']],
                                ledger=item.get('ledger'))
            else:
                W.add_memory(tgt, d, '拖了三日，身上忽然轻快了许多。')
        else:
            req = W.by_id(w, item.get('requester'))
            if req and req['alive']:
                init_person(w, req)
                adjust_attitude(w, req, resentment=15, doubt=10)
                remember_divine(w, req, item.get('ledger'), d, 'unanswered',
                                '神说要等三天。TA没有等到。', 80)
                add_observation(w, req, 'withdrawn', '那件事之后，TA常在祭坛前站到天黑，却不再跪下。')
            W.add_notice(w, 'world', '你答应过的痊愈没有赶上。')
    # 3. 无对象可承接的移病，次日落到别人身上
    plague = st.setdefault('delayed_plague', [])
    for due in list(plague):
        if d < due:
            continue
        plague.remove(due)
        cands = [q for q in W.alive_people(w) if not W.is_sick(w, q)]
        if cands:
            q = sorted(cands, key=lambda x: x['id'])[0]
            q['sick_until'] = max(q.get('sick_until', 0), d + 8)
            q['mood'] = '病中'
            W.add_memory(q, d, '我忽然发起寒热，浑身没有力气。')
    # 3.5 余波：之前回应的后果在数日到半月后慢慢显出来
    tick_aftermath(w, d, rnd)
    # 3.6 凡人伤神线：怨念→寻法→准备→设伏（只推进已生出的密谋）
    tick_plots(w, d)
    # 3.7 英雄：靠成大事自然涌现
    tick_heroes(w, d)
    # 4. 权柄随人口解封/升级
    sync_authorities(w)
    # 5. 香火重铸与凡人持有者的权柄使用
    tick_reforge(w, d)
    tick_holder_uses(w, d)
    # 6. 强制下凡检查（每 60 日 / 每年一次）
    maybe_force_descent(w, d)
    # 7. 可观察线索（公开行为，不含隐藏数值）
    observe_daily(w, d, rnd)
    # 7.5 被囚时的要求
    jail_tick(w, d)
    # 8. 自然灾难：并非神所为，却常被人记在神头上
    maybe_natural_disaster(w, d, rnd)
    # 9. AI 任务队列限量
    tasks = st.setdefault('ai_tasks', [])
    if len(tasks) > 24:
        del tasks[:-24]


def maybe_natural_disaster(w, d, rnd):
    """自然灾难：独立于神的作为，但凡人（包括神学书籍）会归因于神。"""
    if d < NATURAL_DISASTER_START:
        return None
    weather = w.get('weather', {})
    if d < max(weather.get('flood_until', 0), weather.get('drought_until', 0),
               weather.get('plague_until', 0)):
        return None
    if rnd.random() >= NATURAL_DISASTER_CHANCE:
        return None
    kind = rnd.choice(['旱灾', '洪水', '瘟疫'])
    before = [q['id'] for q in W.alive_people(w)]
    W.do_disaster(w, kind, d, rnd)
    dead = [q['id'] for q in w['people'] if q['id'] in before and not q['alive']]
    survivors = W.alive_people(w)
    for q in survivors:
        init_person(w, q)
        adjust_attitude(w, q, public_devotion=8, fear=10, doubt=2)
    bonus = round(0.5 * sum(1 for q in survivors if W.age_years(w, q) >= 16 and not q.get('avatar')), 1)
    if bonus:
        w['faith_pool'] = min(FAITH_CAP, round(w.get('faith_pool', 0.0) + bonus, 2))
    text = f'一场{kind}掠过河湾。人们跪在祭坛前，说这是神降下的警示。'
    W.add_notice(w, 'disaster', text)
    add_world_event(w, 'natural_disaster', text,
                    pids=[q['id'] for q in survivors] + dead)
    ledger_add(w, 'disaster', actor='nature', targets=dead, public=True,
               detail={'natural': True, 'type': kind, 'dead': dead, 'misattributed': True,
                       'faith_from_fear': bonus},
               summary=f'并非你所为：一场自然{kind}降临河湾，人们却把账记在了你头上（+{fmt_num(bonus)} 信仰来自畏惧）。')
    return kind


def observe_daily(w, d, rnd):
    if d % 15:
        return
    for p in W.alive_people(w):
        init_person(w, p)
        g = p['god']
        recent = {o.get('kind') for o in p.get('observations', [])[-4:]}
        if g.get('public_devotion', 20.0) >= 55 and 'devout_visible' not in recent:
            add_observation(w, p, 'devout_visible', f"{p['name']}照常去祭坛前跪拜，念词一字不差。")
        if g.get('resentment', 0.0) >= 55 and g.get('public_devotion', 20.0) >= 50 \
                and 'public_split' not in recent:
            add_observation(w, p, 'public_split',
                            f"{p['name']}照常在祭坛前祈祷，只是起身时目光有些冷。")


def maybe_force_descent(w, d):
    st = w.setdefault('oath', default_oath())
    year = 1 + (d - 1) // W.YEAR_DAYS
    if d > 1 and (d - 1) % W.YEAR_DAYS == 0 and year > 1 and not w.get('visit'):
        if st.get('descent_done_year', 0) < year and not st.get('pending_descent'):
            st['pending_descent'] = year
            w['speed'] = 0
            W.add_notice(w, 'world', '神临之约：天上一载，人间一年。你该下去看看了。')
            return True
    return False


# ----------------------------------------------------------------------------
# 权柄：失落、持有者、归还与香火重铸
# ----------------------------------------------------------------------------
def start_reforge(w, name):
    auth = w.get('authorities') or {}
    a = auth.get(name)
    if not a:
        raise Reject('没有这项权柄。')
    if a.get('state') != 'lost':
        raise Reject('只有失落的权柄才需要重铸。')
    st = w.setdefault('oath', default_oath())
    rf = st.setdefault('reforge', {})
    if name in rf:
        raise Reject('这项权柄已经在重铸中。')
    faith = float(w.get('faith_pool', 0.0))
    if faith < REFORGE_FAITH:
        raise Reject(f'重铸需要 {REFORGE_FAITH} 点信仰（还差 {fmt_num(REFORGE_FAITH - faith)}）。')
    w['faith_pool'] = round(faith - REFORGE_FAITH, 2)
    d = w['day']
    rf[name] = {'day_start': d, 'faith_paid': REFORGE_FAITH, 'days': REFORGE_DAYS,
                'due': d + REFORGE_DAYS}
    W.add_notice(w, 'faith', f'你开始以香火重铸权柄「{name}」，需连续供奉 {REFORGE_DAYS} 日。')
    ledger_add(w, 'authority_reforging', authority=name, public=False,
               detail={'due': d + REFORGE_DAYS, 'cost': REFORGE_FAITH},
               summary=f'你花费 {REFORGE_FAITH} 点信仰，开始重铸权柄「{name}」。')
    return rf[name]


def tick_reforge(w, d):
    st = w.setdefault('oath', default_oath())
    rf = st.setdefault('reforge', {})
    for name in list(rf):
        a = (w.get('authorities') or {}).get(name)
        if a and a.get('state') != 'lost':
            rf.pop(name, None)
            continue
        if d >= rf[name].get('due', d + REFORGE_DAYS):
            rf.pop(name, None)
            return_authority(w, name, 'reforged')


def return_authority(w, name, reason='returned'):
    a = (w.get('authorities') or {}).get(name)
    if not a:
        raise Reject('没有这项权柄。')
    holder = W.by_id(w, a.get('holder')) if a.get('holder') else None
    holder_name = holder['name'] if holder else ''
    holder_id = holder['id'] if holder else None
    if holder and holder.get('authority') == name:
        holder['authority'] = None
    a.update(state='active', holder=None, since=w['day'])
    (w.get('oath') or {}).get('reforge', {}).pop(name, None)
    if reason == 'holder_dead':
        text = f'{holder_name}陨落，权柄「{name}」回到你手中。'
    elif reason == 'reforged':
        text = f'香火重铸完成，权柄「{name}」回到你手中。'
    else:
        text = f'{holder_name or "凡人"}归还了权柄「{name}」。'
    W.add_notice(w, 'miracle', text)
    ledger_add(w, 'authority_returned', targets=[holder_id] if holder_id else [],
               authority=name, public=True,
               detail={'reason': reason, 'holder': holder_id},
               summary=text, event_kind='authority_returned', event_text=text,
               event_pids=[holder_id] if holder_id else [])
    return True


def lose_authority(w, name, holder, reason='avatar_killed'):
    a = w.setdefault('authorities', default_authorities()).get(name)
    a.update(state='lost', holder=holder['id'], since=w['day'])
    holder['authority'] = name
    W.add_notice(w, 'miracle', f'权柄「{name}」被{holder["name"]}夺走了。')
    return a


def holder_use(w, holder, force=False):
    """凡人持有被夺权柄：按自己的执念使用，冷却 15 日，写世界事件与账本。"""
    if not holder or not holder.get('alive') or not holder.get('authority'):
        return None
    d = w['day']
    if d < holder.get('holder_use_day', 0) and not force:
        return None
    name = holder['authority']
    init_person(w, holder)
    target = None
    if name == '抚愈':
        cands = [q for q in W.alive_people(w) if q['id'] != holder['id'] and W.is_sick(w, q)]
        cands.sort(key=lambda q: (0 if q.get('family') == holder.get('family') else 1,
                                  W.age_years(w, q), q['id']))
        if cands:
            target = cands[0]
            W.cure(w, target, d)
            target['mood'] = '劫后余生'
            W.add_fx(w, 'bless', a=target['id'], life=8)
    elif name == '雨露':
        weather = w.setdefault('weather', {})
        if (weather.get('drought_until', 0) > d
                or w.get('stockpile', 0) < len(W.alive_people(w)) * 3):
            weather['rain_until'] = max(weather.get('rain_until', 0), d + 12)
            weather['last_rain'] = d
            weather['drought_until'] = 0
            target = holder
    elif name == '丰穰':
        if w.get('stockpile', 0) < len(W.alive_people(w)) * 4:
            w['stockpile'] = round(w.get('stockpile', 0.0) + 15, 1)
            target = holder
    elif name == '启迪':
        w.setdefault('steam', {'insight': 0.0, 'inventions': []})['insight'] = round(
            w['steam'].get('insight', 0.0) + 3, 2)
        target = holder
    elif name == '牵缘':
        target = holder
    if not target:
        if force:
            due = w.setdefault('oath', default_oath()).setdefault('holder_uses', [])
            if not any(u.get('pid') == holder['id'] for u in due):
                due.append({'pid': holder['id'], 'due': d + 1, 'tries': 0})
        return None
    holder['holder_use_day'] = d + 15
    if target is not holder:
        W.add_memory(target, d, f"{holder['name']}用一双凡人的手救了我。" if name == '抚愈'
                     else f"{holder['name']}做了件叫人安心的事。")
    W.add_memory(holder, d, f"我竟真的用出了「{name}」的力量。")
    adjust_attitude(w, holder, gratitude=6, devotion=4)
    verb = {
        '抚愈': f"{holder['name']}把手按在{target['name']}额上，寒热竟退了。",
        '雨露': f"{holder['name']}抬头望天，久旱的河湾落下了雨。",
        '丰穰': f"{holder['name']}走过田埂，仓里凭空多了粮。",
        '启迪': f"{holder['name']}在梦里看见了许多奇怪的东西。",
        '牵缘': f"{holder['name']}替人说了一门亲事，竟成了。",
    }.get(name, f"{holder['name']}动用了不属于凡人的力量。")
    text = f"{verb} 人们说，{holder['name']}像是被神附了身。"
    W.add_notice(w, 'miracle', text, holder['id'])
    add_world_event(w, 'authority_used', text,
                    pids=[holder['id']] + ([target['id']] if target['id'] != holder['id'] else []))
    ledger_add(w, 'authority_used', actor=holder['id'], targets=[target['id']],
               authority=name, public=True,
               detail={'holder': holder['id'], 'target': target['id']}, summary=text)
    for q in W.alive_people(w):
        if q['id'] != holder['id'] and q.get('family') != holder.get('family'):
            init_person(w, q)
            adjust_attitude(w, q, fear=4, public_devotion=2)
    return text


def tick_holder_uses(w, d):
    due = (w.get('oath') or {}).get('holder_uses') or []
    for item in list(due):
        if d < item.get('due', 0):
            continue
        holder = W.by_id(w, item.get('pid'))
        if not holder or not holder.get('alive') or not holder.get('authority'):
            due.remove(item)
            continue
        text = holder_use(w, holder, force=True)
        if text:
            due.remove(item)
        else:
            item['tries'] = item.get('tries', 0) + 1
            if item['tries'] >= 4:
                due.remove(item)
            else:
                item['due'] = d + 3


# ----------------------------------------------------------------------------
# 庇护（入世：关注者按人计价）
# ----------------------------------------------------------------------------
def protect_accept(w, p, cause):
    d = w['day']
    init_person(w, p)
    cost = protection_cost(p)
    faith = float(w.get('faith_pool', 0.0))
    if cost > faith + 1e-9:
        raise Reject(f'信仰不足（还差 {fmt_num(cost - faith)}），无法庇护。')
    if cost:
        w['faith_pool'] = round(faith - cost, 2)
    p.pop('slayer', None)
    p.pop('beastKiller', None)
    p['saved_count'] = int(p.get('saved_count', 0)) + 1
    p['shield'] = max(d + 5, *[w['weather'][k] for k in ('flood_until', 'plague_until', 'drought_until')])
    p['hunger'] = 0.0
    if cause == '寿终正寝':
        p['lifespan'] = max(p.get('lifespan', 75), W.display_age(w, p) + 3)
    if W.is_sick(w, p):
        W.cure(w, p, d)
    W.add_memory(p, d, '金光在我身边合拢，我活了下来。')
    W.add_fx(w, 'bless', a=p['id'], life=5)
    adjust_attitude(w, p, gratitude=15, devotion=10, public_devotion=5, fear=5)
    count = p['saved_count']
    lid = ledger_add(w, 'bless', targets=[p['id']], authority=None, public=True,
                     detail={'protection': True, 'cost': cost, 'cause': cause, 'count': count},
                     summary=f'你庇护了{p["name"]}（第{count}次，花费 {fmt_num(cost)} 信仰），TA在{cause}中活了下来。',
                     event_kind='protected', event_text=f'金光在{p["name"]}身边合拢，TA活了下来。')
    remember_divine(w, p, lid, d, 'beneficiary', '金光在我身边合拢，我活了下来。', 70)
    add_observation(w, p, 'saved', '劫后余生，TA常去祭坛前跪拜。')
    W.add_notice(w, 'miracle', f"{p['name']}被金光护下（花费 {fmt_num(cost)} 信仰）。时间仍然暂停。", p['id'])
    return lid


def protect_decline(w, p, cause):
    d = w['day']
    W.kill(w, p, d, cause, confirmed=True)
    pids = [q['id'] for q in W.alive_people(w)
            if q.get('partner') == p['id'] or q.get('family') == p.get('family')]
    lid = ledger_add(w, 'prayer_unanswered', targets=[p['id']], requester=p['id'], authority=None,
                     public=False, detail={'protection': True, 'saved': False, 'cause': cause},
                     summary=f'神看见了{p["name"]}，却没有伸手；TA{cause}。')
    for q in W.alive_people(w):
        if q['id'] in pids:
            init_person(w, q)
            adjust_attitude(w, q, resentment=15, fear=8, doubt=8)
            remember_divine(w, q, lid, d, 'unanswered', f'神看见了{p["name"]}，却没有伸手。', 80)
    W.add_notice(w, 'world', f'你没有向{p["name"]}伸手。TA{cause}。')
    return lid


# ----------------------------------------------------------------------------
# 死亡与悲剧后续
# ----------------------------------------------------------------------------
def on_death(w, p, d, cause):
    st = w.setdefault('oath', default_oath())
    age = W.display_age(w, p)
    pids = [p['id']]
    if p.get('partner'):
        pids.append(p['partner'])
    for q in W.alive_people(w):
        if q.get('family') == p.get('family'):
            pids.append(q['id'])
    add_world_event(w, 'death', f"{p['name']}{cause}，享年 {age} 岁。", pids=pids)
    if p.get('watched') and st.get('away'):
        st.setdefault('absence_deaths', []).append(
            {'day': d, 'pid': p['id'], 'name': p['name'], 'cause': cause, 'watched': True})
    if p.get('authority'):
        name = p['authority']
        p['authority'] = None
        return_authority(w, name, 'holder_dead')
    check_tragedy_followup(w, p, d)


def check_tragedy_followup(w, dead, d):
    if not dead or dead.get('alive'):
        return
    for p in W.alive_people(w):
        if p['id'] == dead['id']:
            continue
        related = None
        for e in reversed(w.get('ledger', [])):
            if d - e.get('day', 0) > 14:
                break
            if e.get('requester') != p['id']:
                continue
            det = e.get('detail') or {}
            if det.get('want') != 'heal' or det.get('target') != dead['id']:
                continue
            if e.get('kind') in ('prayer_unanswered', 'prayer_refused') or (
                    e.get('kind') == 'prayer_twisted' and det.get('option') == 'twist_delay'):
                related = e
                break
        if not related:
            continue
        if any(m.get('ledger') == related['id'] and '死了' in (m.get('perceived') or '')
               for m in p.get('divine_memory', [])):
            continue
        init_person(w, p)
        adjust_attitude(w, p, resentment=30, doubt=10)
        remember_divine(w, p, related['id'], d, 'unanswered',
                        f'我求过神救{dead["name"]}，神没有回应，{dead["name"]}死了。', 95)
        add_observation(w, p, 'plot_clue', '有人看见TA夜里独自在坟前说话。')
        maybe_seed_plot(w, p, 'tragedy')


def _plot_authority(w, p):
    auth = w.get('authorities') or {}
    led = {e.get('id'): e for e in w.get('ledger', []) if e.get('requester') == p['id']}
    for m in reversed(p.get('divine_memory', [])):
        if m.get('weight', 0) < 55:
            continue
        e = led.get(m.get('ledger'))
        want = (e or {}).get('detail', {}).get('want')
        name = _WANT_AUTH.get(want)
        if name and (auth.get(name) or {}).get('state') == 'active':
            return name
    for name in ('抚愈', '牵缘', '雨露', '丰穰', '启迪', '灾劫'):
        if (auth.get(name) or {}).get('state') == 'active':
            return name
    return '抚愈'


def maybe_seed_plot(w, p, cause='daily'):
    """怨恨够深 + 有可归因的伤痛 + 性格够狠：在心里种下一条伤神线（隐藏，只通过线索露出）。"""
    if not p or not p.get('alive') or p.get('avatar') or p.get('divine_plot'):
        return None
    init_person(w, p)
    g = p['god']
    gifts = p.get('gifts') or {}
    if g.get('resentment', 0.0) < PLOT_RESENTMENT:
        return None
    strong = [m for m in p.get('divine_memory', [])
              if m.get('weight', 0) >= 55 and m.get('role') in ('unanswered', 'victim', 'requester')]
    if not strong:
        return None
    feats = sum(1 for k in ('毅力', '野心', '智慧', '领导') if float(gifts.get(k, 0) or 0) >= 55)
    if feats < 2 and g.get('doubt', 0) < 55:
        return None
    m = strong[-1]
    plot = {'stage': 0, 'since': w['day'], 'progress': 0, 'cause': cause,
            'motive': m.get('perceived', '神没有听我的祈祷。'),
            'target_authority': _plot_authority(w, p),
            'clues': [], 'accomplice': None}
    p['divine_plot'] = plot
    add_observation(w, p, 'plot_seed',
                    f'{p["name"]}近来祈祷时总盯着祭坛出神，起身时手攥得很紧。')
    return plot


def _plot_stage_enter(w, p, plot, stage):
    tmpl, kind = _PLOT_CLUES.get(stage, ('', 'plot_clue'))
    if not tmpl:
        return
    text = tmpl.format(name=p['name'])
    plot.setdefault('clues', []).append({'day': w['day'], 'stage': stage, 'text': text})
    add_observation(w, p, kind, text)
    add_world_event(w, 'rumor', text, pids=[p['id']])
    W.add_notice(w, 'aftermath', text, p['id'])


def tick_plots(w, d):
    """推进已生出的伤神线：怨念→寻法→准备→设伏。回应TA的祈愿可让它慢下来甚至消散。"""
    for p in W.alive_people(w):
        if p.get('avatar'):
            continue
        init_person(w, p)
        plot = p.get('divine_plot')
        if not plot or int(plot.get('stage', 0)) >= 4:
            continue
        if p['god'].get('resentment', 0) < PLOT_SOOTHE_BELOW:
            p['divine_plot'] = None
            add_observation(w, p, 'plot_abandoned',
                            f'{p["name"]}近来像是放下了什么，不再独自往村外去了。')
            continue
        elapsed = d - int(plot.get('since', d))
        new_stage = (0 if elapsed < PLOT_STAGE_DAYS[0] else
                     1 if elapsed < PLOT_STAGE_DAYS[1] else
                     2 if elapsed < PLOT_STAGE_DAYS[2] else 3)
        if new_stage > int(plot.get('stage', 0)):
            for st in range(int(plot.get('stage', 0)) + 1, new_stage + 1):
                _plot_stage_enter(w, p, plot, st)
            plot['stage'] = new_stage


def _plot_soothe(w, p, key=''):
    """神应允了这个人的祈愿：怨念松动，密谋延后（若已备好埋伏则退回准备阶段）。"""
    plot = p.get('divine_plot')
    if not plot or int(plot.get('stage', 0)) >= 4:
        return
    adjust_attitude(w, p, resentment=-18, gratitude=6)
    if int(plot.get('stage', 0)) >= 3:
        plot['stage'] = 2
        plot['since'] = w['day'] - PLOT_STAGE_DAYS[1]
    else:
        plot['since'] = min(w['day'], int(plot.get('since', w['day'])) + 15)
    add_observation(w, p, 'plot_soothed',
                    f'{p["name"]}离开祭坛时神色松动了些，像卸下了一点什么。')


def _plot_soothe_check(w, p, key):
    """拒绝或沉默是火上浇油：达到条件时就地种下/推进伤神线。"""
    if p.get('alive'):
        maybe_seed_plot(w, p, 'refused')


def _check_plot_ambush(w, v):
    if not v or v.get('jailed'):
        return None
    p = W.by_id(w, v['id'])
    if not p or not p.get('alive'):
        return None
    d = w['day']
    for q in W.alive_people(w):
        if q['id'] == p['id'] or q.get('avatar'):
            continue
        plot = q.get('divine_plot') or {}
        if int(plot.get('stage', 0)) != 3:
            continue
        if d - int(plot.get('last_ambush', -999)) < 30:
            continue  # 同一场埋伏不会在脱身后立刻重演
        if max(abs(q['x'] - p['x']), abs(q['y'] - p['y'])) <= 3:
            plot['last_ambush'] = d
            return _jail_by(w, v, q, cause='plot', kind='plot')
    return None


# ----------------------------------------------------------------------------
# 英雄：靠“成大事”自然涌现；有器量的人，在被神应允/庇护/众人感念到一定程度后成为英雄
# ----------------------------------------------------------------------------
def hero_merit(w, p):
    score = 0
    blessed = sum(1 for m in p.get('divine_memory', [])
                  if m.get('role') == 'beneficiary' and m.get('weight', 0) >= 55)
    score += min(4, blessed * 2)
    # 旧版把“作为请求人的祈愿被应允”也算功劳，结果求爱求得多就成了英雄；现在只认真实受惠与担当。
    if p.get('saved_count', 0):
        score += 2
    if float((p.get('god') or {}).get('public_devotion', 0)) >= 70:
        score += 3
    return score


def check_hero(w, p):
    if not p or not p.get('alive') or p.get('avatar') or p.get('hero'):
        return None
    if W.age_years(w, p) < 16:
        return None
    gifts = p.get('gifts') or {}
    drive = (float(gifts.get('野心', 0) or 0) >= 55
             or (float(gifts.get('领导', 0) or 0) >= 60 and float(gifts.get('魅力', 0) or 0) >= 50))
    if not drive:
        return None
    score = hero_merit(w, p)
    if score < HERO_MERIT:
        return None
    init_person(w, p)
    followers = []
    for q in W.alive_people(w):
        if q['id'] == p['id'] or q.get('avatar'):
            continue
        rv = (q.get('rel') or {}).get(p['id']) or {}
        init_person(w, q)
        if float(rv.get('love', 0)) + float(rv.get('trust', 0)) >= 140 and len(followers) < 6:
            followers.append(q['id'])
            adjust_attitude(w, q, public_devotion=5)
        adjust_attitude(w, q, public_devotion=2)
    p['hero'] = {'since': w['day'], 'title': '英雄', 'agenda': '护住河湾的人', 'followers': followers}
    adjust_attitude(w, p, public_devotion=8, devotion=4)
    txt = f'河湾出了个英雄——{p["name"]}。人们说，TA做的事，神都看在眼里。'
    W.add_notice(w, 'miracle', txt, p['id'])
    ledger_add(w, 'hero_deed', actor=p['id'], targets=[p['id']], requester=p['id'], authority=None,
               public=True, detail={'merit': score, 'followers': list(followers)},
               summary=txt, event_kind='hero',
               event_text=f'{p["name"]}成了河湾人人称道的英雄。', event_pids=[p['id']])
    for q in w['people']:
        if p['id'] in (q.get('rel') or {}) and q['id'] != p['id']:
            W.add_memory(q, w['day'], f'{p["name"]}成了大家口中的英雄。')
    return p['hero']


def tick_heroes(w, d):
    for p in W.alive_people(w):
        if p.get('avatar'):
            continue
        init_person(w, p)
        if p.get('hero'):
            if float(p['god'].get('resentment', 0)) >= 55 \
                    and not any(o.get('kind') == 'hero_doubt' for o in p.get('observations', [])[-6:]):
                add_observation(w, p, 'hero_doubt',
                                f'{p["name"]}在人前依然恭敬，提起神时却总留着半分余地。')
            continue
        check_hero(w, p)


def return_summary(w, trip):
    """跨年归来的摘要：离开期间的人事、关注者生死、账本与大事。"""
    st = w.setdefault('oath', default_oath())
    since = trip.get('begin', w['day'])
    watched = []
    for p in w['people']:
        if p.get('watched') and not p.get('avatar'):
            watched.append({'id': p['id'], 'name': p['name'], 'alive': bool(p['alive']),
                            'day': p.get('died_day'), 'cause': p.get('cause', '')})
    events = [{'day': e['day'], 'kind': e.get('kind'), 'text': e['text']}
              for e in w.get('world_events', []) if e['day'] > since][-40:]
    deaths = [e['text'] for e in events if e.get('kind') == 'death']
    ledger = [{'day': e['day'], 'kind': e.get('kind'), 'authority': e.get('authority'),
               'summary': e.get('summary', '')}
              for e in w.get('ledger', []) if e['day'] > since][-30:]
    watched_deaths = [x for x in st.get('absence_deaths', []) if x.get('day', 0) >= since]
    for x in watched_deaths:
        line = f"{x.get('name', '有人')}{x.get('cause', '离世')}了（第 {x.get('day')} 日）。"
        if not any(x.get('name', '') in t for t in deaths):
            deaths.append(line)
    return {'era': 'oath', 'days': w['day'] - since, 'start': trip.get('population', 0),
            'end': len(population(w)), 'watched': watched, 'deaths': deaths,
            'watchedDeaths': watched_deaths, 'events': events, 'ledger': ledger,
            'faith': round(w.get('faith_pool', 0.0), 1),
            'faithRate': round(w.get('faith_rate', 0.0), 3)}


# ----------------------------------------------------------------------------
# 下凡（化身）2.0：进入/离开/行走、选择式对话、信仰行动、身份、被囚与被杀
# ----------------------------------------------------------------------------
AVATAR_ACTIONS = [
    {'key': 'bless_small', 'label': '小吉兆', 'cost': 2, 'authority': None, 'kind': 'small',
     'public': False, 'hint': '让TA感到一阵暖意与安心。'},
    {'key': 'prank', 'label': '小恶作剧', 'cost': 2, 'authority': None, 'kind': 'small',
     'public': False, 'hint': '绊TA一下或丢个小东西，看TA反应。'},
    {'key': 'omen', 'label': '制造神迹（圣光）', 'cost': 5, 'authority': None, 'kind': 'medium',
     'public': True, 'hint': '让圣光停在TA头顶。围观的人都会看见。'},
    {'key': 'heal_light', 'label': '治愈TA的病', 'cost': 6, 'authority': '抚愈', 'kind': 'medium',
     'public': False, 'hint': '治愈TA的寒热（需要TA正病着）。'},
    {'key': 'affection', 'label': '牵动好感', 'cost': 4, 'authority': '牵缘', 'kind': 'medium',
     'public': False, 'hint': '让TA对身边亲近的人更依恋几分。'},
    {'key': 'public_heal', 'label': '当众治病', 'cost': 16, 'authority': '抚愈', 'kind': 'large',
     'public': True, 'hint': '当众治愈TA的病。必被目击，可能引来敬畏或觊觎。'},
    {'key': 'rain_big', 'label': '整村甘霖', 'cost': 12, 'authority': '雨露', 'kind': 'large',
     'public': True, 'hint': '降下甘霖并润泽田土，全村皆见。'},
    {'key': 'harvest_big', 'label': '整村丰收', 'cost': 15, 'authority': '丰穰', 'kind': 'large',
     'public': True, 'hint': '仓廪大增，全村皆见。'},
    {'key': 'flood', 'label': '降下小灾', 'cost': 20, 'authority': '灾劫', 'kind': 'large',
     'public': True, 'hint': '降下局部洪水：必被目击，众人畏惧，也会收获畏惧的香火。'},
]


def _visible(w, p, x, y):
    import presence as P
    return P.visible(w, p, x, y)


def avatar_enter(w, b):
    if w.get('visit'):
        raise Reject('你已经在凡间了。')
    st = w.setdefault('oath', default_oath())
    kind = b.get('kind')
    if kind not in ('new', 'host', 'wake'):
        raise Reject('请选择化身方式。')
    d = w['day']
    forced = bool(b.get('forced'))
    if d < st.get('avatar_cooldown', 0) and not forced:
        raise Reject(f'化身刚陨落不久，需要休养到第 {st["avatar_cooldown"]} 日。')
    if kind == 'new':
        name = str(b.get('name') or '').strip()[:12] or '沈川'
        if any(q['name'] == name for q in w['people'] + w.get('sleepers', [])):
            raise Reject('已有人使用此名。')
        p = W._base_person('v' + str(W._nid(w)), name, 'f' if b.get('sex') == 'f' else 'm',
                           d - 25 * W.YEAR_DAYS, 82, '好奇', '远方来的旅人', '旅人', *W.camp(w))
        p['family'] = p['id']
        p['avatar'] = True
        w['people'].append(p)
        W.link_resident(w, p)
        init_person(w, p)
    elif kind == 'wake':
        p = next((x for x in w.get('sleepers', []) if x['id'] == b.get('id')), None)
        if not p:
            raise Reject('没有这具沉睡的化身。')
        spot = W.nearest_walkable(w, round(p['x']), round(p['y'])) or W.camp(w)
        w['sleepers'].remove(p)
        p['born_day'] += d - p.pop('slept', d)
        p['x'], p['y'] = spot
        p['alive'] = True
        w['people'].append(p)
        init_person(w, p)
    else:
        p = W.by_id(w, b.get('id'))
        if not p or not p['alive']:
            raise Reject('这里已经没有这个人。')
        if p.get('avatar'):
            raise Reject('不能附身于化身。')
    p.update(state='idle', task=None, tx=None, ty=None)
    p['busy_until'] = 0
    _clear_talk_state(p)
    aware = kind == 'host' and bool(b.get('aware'))
    if aware:
        W.add_memory(p, d, '有人在我心中睁开了眼睛。我听得见那位神明。')
    year = 1 + (d - 1) // W.YEAR_DAYS
    w['visit'] = {'id': p['id'], 'kind': kind, 'aware': aware, 'speed': 1,
                  'forced': forced, 'met_anyone': False, 'revealed_to': [],
                  'jailed': None, 'wounds': 0, 'since': d}
    st['descent_done_year'] = max(st.get('descent_done_year', 0), year)
    st['pending_descent'] = None
    w['speed'] = 1
    w.pop('undo', None)
    if forced:
        W.add_notice(w, 'world', '神临之约已践：你下到凡间了。至少与一人交谈后才能离开。')
    _check_plot_ambush(w, w['visit'])
    return w['visit']


def avatar_leave(w, b):
    v = w.get('visit')
    if not v:
        raise Reject('你不在凡间。')
    p = W.by_id(w, v['id'])
    if not p:
        raise Reject('化身不在了。')
    force = bool(b.get('force'))
    if v.get('jailed') and not force:
        raise Reject('你被囚禁着，不能直接离开凡间。')
    if v.get('forced') and not v.get('met_anyone') and not force:
        raise Reject('神临之约：至少与一名凡人交谈过后，才能离开凡间。')
    st = w.setdefault('oath', default_oath())
    extra = ''
    if force and (v.get('jailed') or (v.get('forced') and not v.get('met_anyone'))):
        if float(w.get('faith_pool', 0.0)) >= 100:
            w['faith_pool'] = round(w['faith_pool'] - 100, 2)
            extra = '你耗尽 100 点信仰，强行挣脱了囚禁与凡身。'
        else:
            candidates = [n for n in AUTHORITIES
                          if (w.get('authorities') or {}).get(n, {}).get('state') == 'active']
            if candidates:
                name = candidates[0]
                holder = W.by_id(w, (v.get('jailed') or {}).get('by')) if v.get('jailed') else None
                if holder and holder['alive']:
                    lose_authority(w, name, holder, 'force_leave')
                else:
                    a = w['authorities'][name]
                    a['state'] = 'lost'
                    a['holder'] = None
                extra = f'你拿不出 100 点信仰，权柄「{name}」在挣脱中失落了。'
            else:
                extra = '你耗尽了能够失去的一切，才挣脱出来。'
        W.add_notice(w, 'world', extra)
        ledger_add(w, 'avatar_denied', actor='god', public=False,
                   detail={'reason': 'force_leave'}, summary=extra)
        b = dict(b)
        b['fate'] = b.get('fate') or ('sleep' if v['kind'] == 'new' else 'vanish')
        v = dict(v, jailed=None, forced=False)
    fate = b.get('fate')
    if v['kind'] in ('new', 'wake'):
        fate = fate or 'vanish'
        if fate not in ('independent', 'sleep', 'vanish'):
            raise Reject('请选择化身的去向。')
        if fate in ('sleep', 'vanish'):
            for a in w.get('wild', {}).get('animals', []):
                if a.get('species') and max(abs(a['x'] - p['x']), abs(a['y'] - p['y'])) <= 5:
                    seen = a.setdefault('strangers', {}).setdefault(p['id'], dict(day=w['day'], words=''))
                    seen['vanished'] = w['day']
            w['letters'] = [e for e in w.get('letters', []) if e['pid'] != p['id']]
            if p in w['people']:
                w['people'].remove(p)
            if fate == 'sleep':
                p['slept'] = w['day']
                w.setdefault('sleepers', []).append(p)
        else:
            if not W.walkable(w, p['x'], p['y']):
                p['x'], p['y'] = W.nearest_walkable(w, p['x'], p['y']) or W.camp(w)
            p['avatar'] = False
            p['traits'] = {'label': '倔强', 'desc': '决意走自己的路'}
            W.add_memory(p, w['day'], '从今天起，我要自己决定往哪儿去。')
    elif v.get('aware'):
        W.add_memory(p, w['day'], '心中的那个声音离开了。')
    year = 1 + (w['day'] - 1) // W.YEAR_DAYS
    st['descent_done_year'] = max(st.get('descent_done_year', 0), year)
    st['pending_descent'] = None
    _clear_talk_state(p)
    w['speed'] = 0
    w['visit'] = None
    if extra:
        W.add_notice(w, 'world', '你离开了凡间。' + extra)
    return True


def _clear_talk_state(p):
    if not isinstance(p, dict):
        return
    for k in ('_talk_log', '_talk_done', '_talk_count'):
        p.pop(k, None)


def avatar_walk(w, x, y):
    v = w.get('visit')
    if not v:
        raise Reject('你不在凡间。')
    p = W.by_id(w, v['id'])
    if not p or not p['alive']:
        raise Reject('化身不在了。')
    if v.get('jailed'):
        raise Reject('你被囚禁着，走不出去。')
    if type(x) is not int or type(y) is not int:
        raise Reject('那里超出了视野。')
    if not _visible(w, p, x, y):
        raise Reject('那里超出了视野。')
    if v['kind'] == 'host':
        if not W.walkable(w, x, y):
            raise Reject('那里无法落脚。')
        from collections import deque
        start = (round(p['x']), round(p['y']))
        todo = deque([start])
        prev = {start: None}
        while todo:
            a, b = todo.popleft()
            if (a, b) == (x, y):
                break
            for t in ((a + 1, b), (a - 1, b), (a, b - 1), (a, b + 1)):
                if t not in prev and W.walkable(w, *t) and _visible(w, p, *t):
                    prev[t] = (a, b)
                    todo.append(t)
        else:
            raise Reject('山水阻隔，没有通路。')
        t = (x, y)
        while prev.get(t) and prev[t] != start:
            t = prev[t]
        p['x'], p['y'] = t
        _check_plot_ambush(w, v)
        return
    dx, dy = x - p['x'], y - p['y']
    if abs(dx) >= abs(dy):
        if dx:
            p['x'] += 1 if dx > 0 else -1
    elif dy:
        p['y'] += 1 if dy > 0 else -1
    p['x'] = max(0, min(w['map']['w'] - 1, p['x']))
    p['y'] = max(0, min(w['map']['h'] - 1, p['y']))
    _check_plot_ambush(w, v)


def _witnesses(w, p, radius=5):
    out = []
    for q in W.alive_people(w):
        if q['id'] == p['id'] or q.get('avatar'):
            continue
        if max(abs(q['x'] - p['x']), abs(q['y'] - p['y'])) <= radius                 and _visible(w, p, round(q['x']), round(q['y'])):
            out.append(q)
    return out


def avatar_actions(w, v, target=None):
    out = []
    p = W.by_id(w, (v or {}).get('id')) if v else None
    d = w['day']
    for spec in AVATAR_ACTIONS:
        act = dict(spec)
        gate = _option(w, spec['key'], spec['label'], spec['cost'], spec['authority'], '', '')
        act['available'] = gate['available']
        act['reason'] = gate['reason']
        if act['available'] and spec['key'] in ('heal_light', 'public_heal'):
            if not target or not W.is_sick(w, target):
                act['available'] = False
                act['reason'] = 'TA现在没有病。'
        if act['available'] and not p:
            act['available'] = False
            act['reason'] = '你不在凡间。'
        _ = d
        out.append(act)
    return out


def _spend_faith(w, cost):
    faith = float(w.get('faith_pool', 0.0))
    if cost > faith + 1e-9:
        raise Reject(f'信仰不足（还差 {fmt_num(cost - faith)}）。')
    if cost:
        w['faith_pool'] = round(faith - cost, 2)


def _maybe_jail(w, v, witnesses, cause):
    if v.get('jailed'):
        return None
    d = w['day']
    cands = []
    for q in witnesses:
        if not q or not q.get('alive') or q.get('avatar'):
            continue
        init_person(w, q)
        g = q['god']
        gifts = q.get('gifts', {})
        greedy = (g.get('public_devotion', 0) >= 60 or gifts.get('野心', 0) >= 60
                  or gifts.get('领导', 0) >= 60)
        if greedy and g.get('resentment', 0) < 55:
            cands.append(q)
    if not cands:
        return None
    captor = max(cands, key=lambda q: (q['god'].get('public_devotion', 0),
                                       q.get('gifts', {}).get('野心', 0), q['id']))
    _jail_by(w, v, captor, cause)
    return captor


def _jail_by(w, v, captor, cause='wish_machine', kind=None):
    d = w['day']
    jk = kind or ('plot' if cause == 'plot' else 'wish_machine')
    v['jailed'] = {'by': captor['id'], 'since': d, 'demand_due': d + 3,
                   'refusals': 0, 'kind': jk, 'demand': None, 'complied': 0}
    if jk == 'plot':
        text = f'{captor["name"]}等在村口：“你果然来了。”TA眼里没有半分敬畏，“你欠我的，今天该还了。”你被围住了。'
        public = f'{captor["name"]}带人围住了那个外乡人，不知为了什么。'
        mem = '我等到了那个自称神的人。这一次，我要把欠我的讨回来。'
    else:
        text = f'{captor["name"]}带人围住了你：“既然你有神力，就留下来帮我们吧。”你被囚禁了。'
        public = f'{captor["name"]}把外乡人留在了村里，说是要请他替大家祈福。'
        mem = '我把那个外乡人留了下来。他一定有办法帮我们。'
    W.add_notice(w, 'world', text, captor['id'])
    ledger_add(w, 'avatar_jailed', targets=[v['id']], requester=captor['id'], authority=None,
               public=False, detail={'by': captor['id'], 'kind': jk, 'cause': cause},
               summary=text)
    add_world_event(w, 'avatar_jailed', public, pids=[v['id'], captor['id']])
    W.add_memory(captor, d, mem)
    init_person(w, captor)
    if jk == 'plot':
        adjust_attitude(w, captor, fear=-5, doubt=-10, resentment=5)
    else:
        adjust_attitude(w, captor, fear=5, devotion=5)
    return v['jailed']


def _release_jail(w, v, reason=''):
    if not v.get('jailed'):
        return
    v['jailed'] = None
    W.add_notice(w, 'world', '你恢复了自由。')

def jail_view(w, v):
    jail = (v or {}).get('jailed')
    if not jail:
        return None
    by = W.by_id(w, jail.get('by'))
    dem = jail.get('demand')
    return {'by': jail.get('by'), 'byName': by['name'] if by else '看守',
            'kind': jail.get('kind'), 'since': jail.get('since'),
            'refusals': jail.get('refusals', 0), 'complied': jail.get('complied', 0),
            'demand': dict(dem) if dem else None,
            'demandDue': jail.get('demand_due')}


def jail_tick(w, d):
    v = w.get('visit')
    if not v or not v.get('jailed'):
        return
    jail = v['jailed']
    captor = W.by_id(w, jail.get('by'))
    if not captor or not captor.get('alive'):
        _release_jail(w, v, 'captor_dead')
        W.add_notice(w, 'world', '看守你的人死了，囚禁自行瓦解。')
        return
    if not jail.get('demand') and d >= jail.get('demand_due', d + 1):
        init_person(w, captor)
        fam = [q for q in W.alive_people(w)
               if q.get('family') == captor.get('family') and W.is_sick(w, q)]
        if fam:
            t = sorted(fam, key=lambda q: (W.age_years(w, q), q['id']))[0]
            jail['demand'] = {'kind': 'heal', 'target': t['id'], 'cost': 4,
                              'label': f'治好{t["name"]}的病'}
        elif w.get('stockpile', 0) < len(W.alive_people(w)) * 3:
            jail['demand'] = {'kind': 'food', 'cost': 4, 'label': '让仓里多出粮食'}
        elif d < w.get('weather', {}).get('drought_until', 0):
            jail['demand'] = {'kind': 'rain', 'cost': 4, 'label': '降一场雨'}
        else:
            jail['demand'] = {'kind': 'bless', 'target': captor['id'], 'cost': 2,
                              'label': f'给{captor["name"]}一点神赐的吉兆'}
        W.add_notice(w, 'world', f'{captor["name"]}隔着门求你：{jail["demand"]["label"]}。', captor['id'])


def _talk_context(w, p, q):
    init_person(w, q)
    known = q['id'] in p.setdefault('met', [])
    prv = None
    if q.get('prayer'):
        found = next((x for x in w['prayers'] if x['id'] == q['prayer']
                      and not x.get('answered') and not x.get('expired')), None)
        if found:
            prv = {'id': found['id'], 'text': found['text'],
                   'summary': W.prayer_summary(w, q, found),
                   'kindLabel': W.PRAYER_LABEL.get(found.get('kind', 'peace'), '心愿')}
    return {'id': q['id'], 'name': q['name'] if known else ('孩童' if W.age_years(w, q) < 16 else '陌生人'),
            'realName': q['name'], 'job': q.get('job', '') if known else '尚未相识',
            'age': W.display_age(w, q), 'known': known,
            'observations': [o['text'] for o in q.get('observations', [])[-3:]] if known else [],
            'prayer': prv if known else None, 'authority': q.get('authority')}


def _plot_clues_of(q):
    return [o for o in (q.get('observations') or []) if str(o.get('kind', '')).startswith('plot_')]


_MENU_TITLES = {'chat': '聊聊近况', 'heart': '问问心事', 'power': '施以神力',
                'power_small': '一点小动作', 'power_sign': '显一手神迹',
                'power_world': '风雨与丰歉', 'identity': '表明身份'}


def _talk_choices(w, v, p, q, revealed, followups=None, menu=None):
    """分层选项：根菜单 3~4 项，点进去再给 3 个左右，像 galgame 的分支那样一层层选。"""
    d = w['day']
    met = q['id'] in p.setdefault('met', [])
    if v.get('jailed'):
        jail = v['jailed']
        choices = []
        dem = jail.get('demand')
        if dem:
            choices.append({'key': 'comply', 'label': f'顺从：{dem["label"]}（花 {dem["cost"]} 信仰）',
                            'kind': 'jail', 'cost': dem['cost'],
                            'disabled': float(w.get('faith_pool', 0.0)) < dem['cost'],
                            'reason': '' if float(w.get('faith_pool', 0.0)) >= dem['cost'] else '信仰不足'})
            choices.append({'key': 'refuse_demand', 'label': '拒绝这个要求', 'kind': 'jail'})
        else:
            choices.append({'key': 'await_demand', 'label': f'等待看守提出要求（第 {jail.get("demand_due", d)} 日）',
                            'kind': 'jail', 'disabled': True, 'reason': '时间走过几日后会有人来提要求。'})
        choices.append({'key': 'persuade', 'label': '试着说服看守放你走', 'kind': 'jail'})
        choices.append({'key': 'break_free', 'label': '耗 30 信仰强行破禁', 'kind': 'jail', 'cost': 30,
                        'disabled': float(w.get('faith_pool', 0.0)) < 30,
                        'reason': '' if float(w.get('faith_pool', 0.0)) >= 30 else '信仰不足'})
        return choices
    band = age_band(w, q)
    if band == 'infant':
        if not met:
            return [
                {'key': 'greet', 'label': '凑近看看这个孩子', 'kind': 'topic'},
                {'key': 'leave', 'label': '不打扰孩子，轻轻走开', 'kind': 'leave'},
            ]
        return [{'key': 'leave', 'label': '轻轻退开，告辞', 'kind': 'leave'}]
    if not met:
        return [
            {'key': 'greet', 'label': '打个招呼，问问TA的名字', 'kind': 'topic'},
            {'key': 'leave', 'label': '不多打扰，告辞', 'kind': 'leave'},
        ]
    back = lambda key='menu:root', label='↩ 换个话题': {'key': key, 'label': label, 'kind': 'menu'}
    if followups:
        out = [dict(f) for f in followups]
        out.append(back())
        out.append({'key': 'leave', 'label': '告辞', 'kind': 'leave'})
        return out
    if not menu or menu == 'root':
        if band in ('child', 'youth', 'teen'):
            rows = [
                {'key': 'ask_life', 'kind': 'topic',
                 'label': {'child': '逗逗 TA，问问在玩什么',
                           'youth': '问问 TA 平日做些什么',
                           'teen': '问问 TA 近来在忙什么'}[band]},
                {'key': 'ask_family', 'kind': 'topic',
                 'label': {'child': '问问 TA 的爹娘',
                           'youth': '问问 TA 的爹娘',
                           'teen': '问问 TA 和家里人处得怎样'}[band]},
                {'key': 'ask_fear', 'kind': 'topic',
                 'label': {'child': '问问 TA 怕什么',
                           'youth': '问问 TA 怕什么',
                           'teen': '问问 TA 往后想做点什么'}[band]},
            ]
            if band in ('youth', 'teen'):
                rows.append({'key': 'ask_god', 'kind': 'topic',
                             'label': '问问 TA 听没听过神的故事' if band == 'youth' else '问问 TA 听没听过神的事'})
            rows.append({'key': 'leave', 'label': '告辞', 'kind': 'leave'})
            return rows
        rows = [
            {'key': 'menu:chat', 'label': '聊聊近况', 'kind': 'menu',
             'hint': '近况、祭坛、TA 对神的看法'},
            {'key': 'menu:heart', 'label': '问问心事', 'kind': 'menu',
             'hint': '祈愿、旧事、说不出口的话'},
            {'key': 'menu:power', 'label': '施以神力', 'kind': 'menu',
             'hint': '小动作、神迹、风雨与丰歉'},
        ]
        if not revealed or q.get('authority'):
            rows.append({'key': 'menu:identity',
                         'label': '提到权柄' if revealed else '表明身份',
                         'kind': 'menu',
                         'hint': '劝TA归还权柄' if revealed else '「我就是神。」……'})
        rows.append({'key': 'leave', 'label': '告辞', 'kind': 'leave'})
        return rows
    if menu == 'chat':
        return [
            {'key': 'ask_life', 'label': '问问近况', 'kind': 'topic'},
            {'key': 'ask_altar', 'label': '问问TA近来还去不去祭坛', 'kind': 'topic'},
            {'key': 'ask_god', 'label': '问问TA对神的看法', 'kind': 'topic'},
            back(),
        ]
    if menu == 'heart':
        rows = [
            {'key': 'ask_prayer', 'label': '问问TA向神求了什么', 'kind': 'topic'},
            {'key': 'ask_old', 'label': '问问TA记得的旧事', 'kind': 'topic'},
        ]
        if _plot_clues_of(q):
            rows.append({'key': 'ask_plot', 'label': '问TA夜里在村外做什么', 'kind': 'topic'})
        rows.append(back())
        return rows
    if menu == 'power':
        return [
            {'key': 'menu:power_small', 'label': '一点小动作', 'kind': 'menu',
             'hint': '吉兆、恶作剧、牵动好感'},
            {'key': 'menu:power_sign', 'label': '显一手神迹', 'kind': 'menu',
             'hint': '圣光、治愈、当众治病'},
            {'key': 'menu:power_world', 'label': '风雨与丰歉', 'kind': 'menu',
             'hint': '整村甘霖、丰收、降下小灾'},
            back(),
        ]
    if menu in ('power_small', 'power_sign', 'power_world'):
        acts = {a['key']: a for a in avatar_actions(w, v, q)}
        keymap = {'power_small': ['bless_small', 'prank', 'affection'],
                  'power_sign': ['omen', 'heal_light', 'public_heal'],
                  'power_world': ['rain_big', 'harvest_big', 'flood']}[menu]
        rows = []
        for k in keymap:
            act = acts.get(k)
            if not act:
                continue
            rows.append({'key': 'act:' + act['key'],
                         'label': f"{act['label']}（{act['cost']} 信仰）",
                         'kind': 'action', 'cost': act['cost'], 'authority': act['authority'],
                         'hint': act['hint'], 'disabled': not act['available'],
                         'reason': act['reason']})
        rows.append(back('menu:power', '↩ 返回'))
        return rows
    if menu == 'identity':
        rows = []
        if revealed:
            if q.get('authority'):
                rows.append({'key': 'ask_return', 'label': f'劝TA归还权柄「{q["authority"]}」',
                             'kind': 'identity'})
        else:
            rows.append({'key': 'reveal', 'label': '「我就是神。」', 'kind': 'identity'})
            if q.get('divine_memory') or any(e.get('requester') == q['id'] for e in w.get('ledger', [])):
                rows.append({'key': 'admit_deed', 'label': '只承认那件旧事：「那件事，是我做的。」',
                             'kind': 'identity'})
            if q.get('twists') or (q.get('divine_memory') and any(
                    m.get('role') in ('requester', 'victim') and m.get('weight', 0) >= 60
                    for m in q.get('divine_memory', []))):
                rows.append({'key': 'reveal_mock', 'label': '「我故意的。」', 'kind': 'identity'})
            rows.append({'key': 'deny', 'label': '装作凡人：「你认错人了。」', 'kind': 'identity'})
        rows.append(back())
        return rows
    return []


_QUOTE_RE = re.compile(r'“([^”]*)”')


def _clean_note(s):
    s = (s or '').strip()
    s = re.sub(r'[：:，,]\s*$', '', s).strip()
    return s


def _turns_from_text(p, q, text, known=True):
    """把旧式混合台词拆成结构化对话轮次：你说的话 / 对方说的话 / 旁白。"""
    text = (text or '').strip()
    if not text:
        return []
    turns = []
    pos = 0
    npc_name = q['name'] if known else '陌生人'
    for m in _QUOTE_RE.finditer(text):
        before = text[pos:m.start()].strip()
        quote = m.group(1).strip()
        note = ''
        if before:
            segs = [s.strip() for s in re.split(r'(?<=[。！？])', before) if s.strip()]
            last = segs[-1] if segs else ''
            if last.startswith('你') and not last.endswith('？'):
                note = _clean_note(last[1:])
                rest = ''.join(segs[:-1]).strip()
                if rest:
                    turns.append({'who': 'narr', 'text': rest})
                turns.append({'who': 'you', 'name': p.get('name', '你'), 'text': quote,
                              **({'note': note} if note else {})})
                pos = m.end()
                continue
            turns.append({'who': 'npc', 'name': npc_name, 'text': quote,
                          **({'note': _clean_note(before)} if _clean_note(before) else {})})
        else:
            turns.append({'who': 'npc', 'name': npc_name, 'text': quote})
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        turns.append({'who': 'narr', 'text': tail})
    if not turns:
        turns.append({'who': 'narr', 'text': text})
    return turns


def _join_turns(turns):
    parts = []
    for t in turns or []:
        who = t.get('who')
        if who == 'you':
            parts.append('你：' + str(t.get('text', '')))
        elif who == 'npc':
            parts.append(str(t.get('name', '')) + '：' + str(t.get('text', '')))
        else:
            parts.append(str(t.get('text', '')))
    return ' '.join(parts)


def _talk_response(w, v, p, q, line='', event=None, ended=False, turns=None, followups=None,
                   you=None, kind=None, speech=None, menu=None, no_ai=False):
    revealed = q['id'] in v.get('revealed_to', [])
    met = q['id'] in p.get('met', [])
    if turns is None:
        turns = _turns_from_text(p, q, line, known=met)
    else:
        turns = [dict(t) for t in turns]
    if you and not any(t.get('who') == 'you' for t in turns):
        turns.insert(0, {'who': 'you', 'name': p.get('name', '你'), 'text': you})
    if speech is None:
        speech = ' '.join(str(t.get('text', '')) for t in turns if t.get('who') == 'npc').strip()
    if not line:
        line = _join_turns(turns)
    # 只在本次下凡里保留最近几轮对话，用于 S 级人物 AI 台词参考
    log = p.setdefault('_talk_log', [])
    log.append({'day': w['day'], 'id': q['id'], 'turns': [dict(t) for t in turns]})
    del log[:-8]
    npc_idx = max((i for i, t in enumerate(turns) if t.get('who') == 'npc'), default=None)
    resp = {'speaker': q['name'] if met else '陌生人',
            'line': line, 'turns': turns,
            'choices': [] if ended else _talk_choices(w, v, p, q, revealed, followups, menu=menu),
            'context': _talk_context(w, p, q), 'jail': jail_view(w, v),
            'revealed': revealed, 'met': met,
            'faith': round(w.get('faith_pool', 0.0), 2), 'ended': bool(ended), 'event': event}
    if no_ai:
        return resp
    if not ended and npc_idx is not None and not speech:
        resp['_ai'] = {'kind': kind or 'talk', 'you': you or '', 'speech': '',
                       'index': npc_idx}
    elif not ended and npc_idx is not None:
        resp['_ai'] = {'kind': kind or 'talk', 'you': you or '', 'speech': speech, 'index': npc_idx}
    return resp


def _menu_response(w, v, p, q, menu):
    """点菜单（聊聊/心事/神力/表明身份……）时不开新对话轮，只换出这一层的 2~4 个选项。"""
    revealed = q['id'] in v.get('revealed_to', [])
    if q['id'] not in p.get('met', []):
        raise Reject('先打个招呼，报上名来。')
    title = _MENU_TITLES.get(menu or '', '')
    if menu == 'identity' and revealed:
        title = '提到权柄'
    return {'speaker': q['name'], 'line': '', 'turns': [],
            'choices': _talk_choices(w, v, p, q, revealed, menu=menu),
            'context': _talk_context(w, p, q), 'jail': jail_view(w, v),
            'revealed': revealed, 'met': True,
            'faith': round(w.get('faith_pool', 0.0), 2), 'ended': False, 'event': None,
            'menu': menu or 'root', 'menuTitle': title}


def _greet_line(w, p, q, v):
    init_person(w, q)
    if v.get('revealed_to') and q['id'] in v['revealed_to']:
        return f'{q["name"]}见是你，神色有些复杂：“……你来了。”'
    if q.get('authority'):
        return f'{q["name"]}低头摆弄着手里的东西：“是你啊。有事吗？”'
    if W.is_sick(w, q):
        return f'{q["name"]}裹着旧衣，声音发虚：“身上不利索，不能多陪你了。”'
    if q['traits']['label'] in ('温婉', '安静'):
        return f'{q["name"]}放下手里的活，轻声问：“远道来的？喝口水吧。”'
    if q['traits']['label'] in ('倔强', '寡言'):
        return f'{q["name"]}打量了你一会儿：“有事就说。”'
    return f'{q["name"]}朝你点点头：“路过的话，歇歇脚再走。”'


def age_band(w, q):
    """对话的年龄档：婴儿/幼童/孩童/少年/成年。台词与话题按年龄分开，不再让 0 岁孩子说老茧。"""
    age = W.age_years(w, q)
    if age < 3:
        return 'infant'
    if age < 7:
        return 'child'
    if age < 13:
        return 'youth'
    if age < 16:
        return 'teen'
    return 'adult'


def _minor_open_line(w, p, q, v, known=False):
    """孩子/婴儿的开场白：按年龄档写，不套成年人的问候。"""
    name = q['name']
    band = age_band(w, q)
    revealed = q['id'] in v.get('revealed_to', [])
    if band == 'infant':
        if not known:
            return '一个还不会说话的小婴儿躺在襁褓里，见你凑近，睁圆了眼睛看你。'
        if revealed:
            return f'{name}还不会说话，看见你便手舞足蹈，咿咿呀呀地应了一声。'
        return f'{name}还不会说话，看见你便手舞足蹈，咿咿呀呀地应了一声。'
    if band == 'child':
        if not known:
            return '一个小孩蹲在门口玩泥巴，仰起头看你：“你是谁呀？”'
        if revealed:
            return f'{name}往大人身后缩了缩，又忍不住探出半个脑袋偷看你。'
        return f'{name}看见你，丢下手里的泥巴想跑过来，又有点怕生：“你是那个外乡人。”'
    if band == 'youth':
        if not known:
            return '一个十来岁的孩子停下手里的事，抬头看你：“你是外乡来的？”'
        if revealed:
            return f'{name}见是你，一下子站直了，低头小声叫了一句。'
        return f'{name}放下手里的东西，朝你点点头：“你来啦。”'
    if not known:
        return '半大的孩子抱着一捆柴站在路边，打量你：“有事吗？”'
    if revealed:
        return f'{name}见是你，把柴往怀里紧了紧，神色有些拘谨。'
    return f'{name}擦了擦手：“是你啊。有事吗？”'


# ---------------------------------------------------------------- 本地多轮对话（A）
# 每个话题回答后给 2 个可追问的后续；追问有实际效果（态度、记忆、线索），同一轮下凡里不重复。

_FU_LABELS = {
    'fu_life_care': '“有没有人照看你？”',
    'fu_life_rest': '“那你要好好歇着。”',
    'fu_life_revisit': '“我过些日子再来看你。”',
    'fu_life_food': '“村里没人帮衬吗？”',
    'fu_life_food2': '“收成会好起来的。”',
    'fu_life_work': '“平日里都做些什么活计？”',
    'fu_life_proud': '“这活计做得久了，也是本事。”',
    'fu_life_fun': '“闲下来的时候呢？”',
    'fu_life_old': '“老人常讲些什么？”',
    'fu_life_mate': '“和TA是怎么相识的？”',
    'fu_life_mate2': '“你们感情好吗？”',
    'fu_altar_what': '“都跟神说了些什么？”',
    'fu_altar_feel': '“跪在那里的时候，心里好受些吗？”',
    'fu_altar_why': '“后来为什么去得少了？”',
    'fu_altar_why2': '“你是怨神没听见？”',
    'fu_altar_again': '“那以后还去吗？”',
    'fu_altar_why_devout': '“为什么这么信？”',
    'fu_altar_ritual': '“祭坛上都说些什么？”',
    'fu_altar_why_not': '“就不怕神怪罪？”',
    'fu_god_why': '“为什么这么说？”',
    'fu_god_still': '“那你还信吗？”',
    'fu_god_answer': '“如果神有苦衷呢？”',
    'fu_god_hope': '“你向神求过什么？”',
    'fu_god_ask': '“平安就够了吗？”',
    'fu_god_fear': '“你在怕什么？”',
    'fu_god_proof': '“要是神真显灵呢？”',
    'fu_prayer_why': '“为什么求这个？”',
    'fu_prayer_hope': '“要是应验了，你打算怎样？”',
    'fu_prayer_pledge': '“神会听见的。”',
    'fu_prayer_old': '“那件事后来怎么样了？”',
    'fu_prayer_how': '“平时都求些什么？”',
    'fu_kid_play': '“平时和谁一块儿玩？”',
    'fu_kid_food': '“今天吃了什么？”',
    'fu_kid_help': '“平时帮家里做些什么？”',
    'fu_kid_praise': '“真懂事。”',
    'fu_kid_mom': '“你娘对你好吗？”',
    'fu_kid_dad': '“你爹呢？”',
    'fu_kid_scared': '“怕不怕村外的野兽？”',
    'fu_kid_comfort': '“别怕，村里有大人守着。”',
    'fu_kid_more': '“后来呢？”',
    'fu_old_detail': '“那件事，能细说吗？”',
    'fu_old_feel': '“现在还介意吗？”',
    'fu_old_village': '“河湾从前出过什么大事吗？”',
    'fu_old_elder': '“村里谁记性最好？”',
}


def _current_prayer(w, q):
    if not q.get('prayer'):
        return None
    return next((x for x in w.get('prayers', []) if x['id'] == q['prayer']
                 and not x.get('answered') and not x.get('expired')), None)


def _bump_talk(p, key):
    c = p.setdefault('_talk_count', {})
    c[key] = int(c.get(key, 0)) + 1
    return c[key]


def _fu_choices(w, p, q, keys):
    done = set(p.get('_talk_done') or [])
    return [{'key': k, 'label': _FU_LABELS[k], 'kind': 'followup'} for k in keys if k not in done]


def _family_kin(w, q):
    for other in w.get('people', []):
        if other.get('id') == q.get('id') or not other.get('alive'):
            continue
        if other.get('family') == q.get('family'):
            return other
    return None


def _local_followup(w, p, q, v, key):
    """处理一层追问：写态度/记忆，返回回应与更深一层追问。"""
    init_person(w, q)
    y = q['name']
    d = w['day']
    done = p.setdefault('_talk_done', [])
    if key not in done:
        done.append(key)
    trait = (q.get('traits') or {}).get('label', '')
    g = q['god']
    turns = []
    fkeys = []
    att = {}
    mem = ''

    def npc(text, note=None):
        turns.append({'who': 'npc', 'name': y, 'text': text, **({'note': note} if note else {})})

    if key == 'fu_life_care':
        kin = _family_kin(w, q)
        if kin:
            npc(f'有{kin["name"]}在，端水递药的，倒还撑得住。', '勉强笑了笑')
        else:
            npc('村里人各忙各的，偶尔有人端碗热汤来。', '低了低头')
        att = {'gratitude': 3}
        mem = '有个外乡人问我有没有人照看。'
        fkeys = ['fu_life_revisit'] if not q.get('partner') else []
    elif key == 'fu_life_rest':
        npc('嗯……谢谢你，外乡人。' if trait not in ('倔强', '寡言') else '知道了。死不了。', '声音轻了些')
        att = {'gratitude': 3}
        mem = '有人劝我好好歇着。'
        fkeys = ['fu_life_revisit']
    elif key == 'fu_life_revisit':
        npc('……你这么说，我倒盼着你好好的。', '愣了一下，别过脸去' if trait in ('倔强', '寡言') else '目光软了些')
        att = {'gratitude': 6}
        mem = '那个外乡人说过些日子再来看我。'
    elif key == 'fu_life_food':
        if float(w.get('stockpile', 0)) / max(1, len(W.alive_people(w))) >= 5:
            npc('仓里还有粮，村里也互相匀着。熬得过去。')
        else:
            npc('都说神会管，可仓底一天比一天浅。', '望着别处')
        att = {'gratitude': 2}
        fkeys = ['fu_life_food2']
    elif key == 'fu_life_food2':
        if g.get('resentment', 0) >= 45:
            npc('但愿吧。这话我听得多了。', '苦笑了一下')
            att = {'gratitude': 2}
        else:
            npc('借你吉言。要是真能好起来，我记你的好。')
            att = {'gratitude': 4}
        mem = '那个外乡人说收成会好起来的。'
    elif key == 'fu_life_work':
        job = q.get('job') or '干活'
        npc(f'还能做什么，{job}呗。手上的老茧就是日子。', '摊开手掌看了看')
        att = {'gratitude': 2}
        fkeys = ['fu_life_proud']
    elif key == 'fu_life_proud':
        npc('本事谈不上，做久了，闭着眼也不会出错。' if trait not in ('倔强', '寡言') else '混口饭吃罢了。', '嘴上谦虚，眼里却有点得意')
        att = {'gratitude': 3}
        mem = '外乡人夸我手上的活计。'
    elif key == 'fu_life_fun':
        npc('闲下来？去河边坐坐，或者听老人讲古。', '语气松快了些')
        att = {'gratitude': 2}
        fkeys = ['fu_life_old']
    elif key == 'fu_life_old':
        evs = [e for e in w.get('world_events', []) if e.get('text')]
        if evs:
            npc(f'讲些老话，也讲眼前的事。像是{evs[-1]["text"]}，说来说去没个完。')
        else:
            npc('讲些神神鬼鬼的旧话。小孩爱听，大人也未必全信。', '笑了笑')
        att = {'gratitude': 2}
    elif key == 'fu_life_mate':
        mate = W.by_id(w, q['partner']) if q.get('partner') else None
        if mate:
            rv = (q.get('rel') or {}).get(mate['id'], {})
            if rv.get('love', 0) >= 50:
                npc(f'当初是看对眼了呗。{mate["name"]}笑起来，比什么都强。', '嘴角带了笑')
            else:
                npc(f'父母之命，搭伙过日子罢了。{mate["name"]}人不坏。', '语气淡淡的')
        else:
            npc('还没那个福分呢。')
        att = {'gratitude': 2}
        fkeys = ['fu_life_mate2'] if q.get('partner') else []
    elif key == 'fu_life_mate2':
        mate = W.by_id(w, q['partner']) if q.get('partner') else None
        if mate:
            rv = (q.get('rel') or {}).get(mate['id'], {})
            if rv.get('hate', 0) >= 30:
                npc(f'过日子嘛，磕磕绊绊。可离了{mate["name"]}，这屋子就空了。', '叹了口气')
            else:
                npc('日子磨人，可离了谁都不行。', '低头搓了搓手')
        att = {'gratitude': 3}
        mem = '外乡人问起我和家里人的事。'
    elif key == 'fu_altar_what':
        pr = _current_prayer(w, q)
        if pr:
            npc(f'……{pr["text"]}', '声音压得很低，眼睛望着祭坛的方向')
            att = {'gratitude': 3}
            mem = '我把在祭坛前求的事，说给了一个外乡人听。'
            fkeys = ['fu_prayer_hope']
        else:
            npc('都是些家长里短，说出来怕人笑话。', '摆了摆手')
    elif key == 'fu_altar_feel':
        if g.get('devotion', 0) >= 55:
            npc('跪着的时候，心里是静的。好像真有人在听。', '眼神很轻')
            att = {'devotion': 1, 'gratitude': 1}
        else:
            npc('说不上来。有时候静，有时候越跪心里越空。', '搓了搓手指')
            att = {'gratitude': 2}
        mem = '外乡人问我跪在祭坛前是什么感觉。'
    elif key == 'fu_altar_why':
        mems = q.get('divine_memory') or []
        if mems:
            npc(f'我求过……{mems[-1].get("perceived", "后来就没再见着回音。")}从那以后，我跪不下去。', '避开你的目光')
        else:
            npc('有些事，说了你也不懂。', '抿紧了嘴')
        att = {'gratitude': 3, 'resentment': -1}
        mem = '我把为什么少去祭坛的原因，说给了一个外乡人听。'
        fkeys = ['fu_altar_why2']
    elif key == 'fu_altar_why2':
        if g.get('resentment', 0) >= 55:
            npc('……怨过。后来也说不清是怨神，还是怨自己。', '声音哑了下去')
            att = {'resentment': -3, 'gratitude': 2}
        else:
            npc('不敢怨。只是心里凉了一块，拿什么也焐不热。', '把衣角攥在手里')
            att = {'gratitude': 2}
        mem = '外乡人问我是不是怨神。'
    elif key == 'fu_altar_again':
        if g.get('resentment', 0) >= 55:
            npc('也许吧。等心里那口气顺了，再说。', '望向祭坛的方向')
        else:
            npc('去还是会去的。腿不听话，心里总还惦记着。')
        att = {'gratitude': 2}
    elif key == 'fu_altar_why_devout':
        mems = q.get('divine_memory') or []
        if any(m.get('role') in ('blessed', 'saved') for m in mems):
            npc('神应过我的求，我不能忘。做人得知恩。', '说得很认真')
        else:
            npc('从小就这么学的。跪着，心里踏实。', '笑了笑')
        att = {'devotion': 1, 'gratitude': 1}
        mem = '外乡人问我为什么这样信神。'
    elif key == 'fu_altar_ritual':
        npc('无非是求雨、谢恩，念几句祖上传下来的词。心诚就行。', '掰着手指头数')
        att = {'gratitude': 2}
    elif key == 'fu_altar_why_not':
        if g.get('fear', 0) >= 45:
            npc('怕……怎么不怕。可总不能天天跪着，地里的活谁干？', '缩了缩脖子')
            att = {'fear': 1, 'gratitude': 1}
        else:
            npc('神要是真怪罪，地里的庄稼早该不长了。', '耸了耸肩')
            att = {'gratitude': 1}
        mem = '有人问我怎么不多去祭坛。'
    elif key == 'fu_god_why':
        mems = q.get('divine_memory') or []
        if mems:
            npc(f'我求过神……{mems[-1].get("perceived", "后来就没有下文了。")}这些事搁在心里，怎么信？', '声音低了下去')
            att = {'gratitude': 2}
            mem = '我把心里的疙瘩说给了一个外乡人听。'
        elif g.get('devotion', 0) >= 55:
            npc('人活着总得信点什么。信神，夜里才睡得着。', '认真地说')
            att = {'gratitude': 2}
        else:
            npc('没为什么，就是觉得天上空空的，叫人不踏实。', '抬头望了眼天')
            att = {'gratitude': 2}
        fkeys = ['fu_god_answer']
    elif key == 'fu_god_answer':
        if g.get('resentment', 0) >= 65:
            npc('苦衷？这三个字我听够了。', '别过脸去')
            att = {'resentment': 2}
        else:
            npc('……要有的话，我倒想听听。', '沉默了一会儿')
            att = {'resentment': -2, 'gratitude': 2}
        mem = '外乡人说神也许有苦衷。'
    elif key == 'fu_god_still':
        if g.get('resentment', 0) >= 55 and g.get('public_devotion', 0) < 45:
            npc('信不信的，日子还得过。祭坛我是不大去了。', '语气平淡')
        elif g.get('public_devotion', 0) >= 55:
            npc('人前我照旧拜。心里怎么想，是另一回事。', '压低了声音')
        else:
            npc('信一半，疑一半吧。谁也不是傻子。', '咧嘴笑了笑')
        att = {'gratitude': 2}
        mem = '外乡人问我到底还信不信神。'
    elif key == 'fu_god_hope':
        if q.get('prayer'):
            npc('求的东西，说出来就不灵了。反正是心里最放不下的那件。', '神秘地笑了笑')
        else:
            npc('求个平安吧。还能求什么？', '摊了摊手')
        att = {'gratitude': 1}
        fkeys = ['fu_god_ask']
    elif key == 'fu_god_ask':
        npc('够不够的，人得知足。平安就是最大的福气。', '很认真地说')
        att = {'gratitude': 2}
    elif key == 'fu_god_fear':
        npc('夜里打雷，总觉得是天在发怒。村里谁家出事，我心里都发紧。', '声音发颤')
        att = {'gratitude': 2}
        mem = '外乡人看出了我心里的怕。'
    elif key == 'fu_god_proof':
        if g.get('resentment', 0) >= 55:
            npc('真显灵？那我先把这些年受的苦问个明白。', '眼里有点火')
        else:
            npc('真显灵啊……那我跪下就磕头，磕得比谁都响。', '半开玩笑地说')
        att = {'gratitude': 2}
    elif key == 'fu_prayer_why':
        pr = _current_prayer(w, q)
        kind = pr.get('kind') if pr else 'peace'
        reasons = {
            'love': '心里放不下，就想求个成全。',
            'heal': '不想看着亲近的人受苦。',
            'bounty': '想让仓里有点余粮，别让娃饿着。',
            'family': '想有个家，踏踏实实的。',
            'release': '……想从心里那件事里走出来。',
            'punish': '想让亏待我们的人遭报应。',
            'guidance': '拿不定主意，想求个方向。',
        }
        npc(reasons.get(kind, '就是心里有个结，解不开。'), '和盘托出后，反倒有点不好意思')
        att = {'gratitude': 3}
        mem = '我把为什么求这件事，告诉了一个外乡人。'
        fkeys = ['fu_prayer_hope']
    elif key == 'fu_prayer_hope':
        if g.get('devotion', 0) >= 55:
            npc('要是应验了……我大概会跪在祭坛前磕三个响头。', '神情郑重')
            att = {'devotion': 2, 'gratitude': 2}
        else:
            npc('应验？不敢想。真应验了，我这条命都是神的。', '苦笑了一下')
            att = {'gratitude': 2}
        mem = '外乡人问我愿望应验后会怎样。'
        fkeys = ['fu_prayer_pledge']
    elif key == 'fu_prayer_pledge':
        if g.get('resentment', 0) >= 55:
            npc('……但愿吧。我听着呢。', '语气淡淡的')
        else:
            npc('但愿如此。谢谢你肯听我说这些。', '认真地看了你一眼')
            att = {'gratitude': 3}
        mem = '有人说神会听见我的祈求。'
    elif key == 'fu_prayer_old':
        mems = q.get('divine_memory') or []
        perce = mems[-1].get('perceived', '后来就没有下文了。') if mems else '后来就没有下文了。'
        npc(f'{perce}日子还得过，慢慢地也就不提了。', '语气很轻')
        att = {'gratitude': 2}
        mem = '外乡人问起我从前求神的事。'
    elif key == 'fu_prayer_how':
        npc('求个一家平安，求个风调雨顺。偶尔也贪心，想多求点别的。', '被自己逗笑了')
        att = {'gratitude': 2}
    elif key == 'fu_old_detail':
        mems = q.get('divine_memory') or []
        if mems:
            npc('那天的情形，我一辈子忘不了。闭上眼就还在眼前。', '望着远处')
            att = {'gratitude': 3}
            mem = '我把那件旧事的细节说给了一个外乡人。'
        else:
            evs = [e for e in w.get('world_events', []) if q['id'] in e.get('pids', [])]
            if evs:
                npc(f'当时村里都传遍了。有人说，「{evs[-1]["text"]}」……不过没人敢细说。', '压低声音')
            else:
                npc('都是些陈芝麻烂谷子，不说也罢。')
            att = {'gratitude': 2}
        fkeys = ['fu_old_feel']
    elif key == 'fu_old_feel':
        if g.get('resentment', 0) >= 45:
            npc('……有些事，不是说放下就能放下的。', '声音沉了下去')
            att = {'gratitude': 3}
        else:
            npc('都过去了。人总得往前看。', '笑了笑')
            att = {'gratitude': 3}
        mem = '外乡人问我还在不在介意那件旧事。'
    elif key == 'fu_old_village':
        evs = [e for e in w.get('world_events', []) if e.get('text')]
        if evs:
            npc(f'要说大事，还得数「{evs[-1]["text"]}」。老人们到现在还念叨。')
        else:
            npc('祖上说是从河边搬来的，别的就不知道了。', '摇了摇头')
        att = {'gratitude': 2}
        fkeys = ['fu_old_elder']
    elif key == 'fu_old_elder':
        npc('要说记性，祭坛边上的老人最清楚。村里的事，就没有TA不知道的。', '朝祭坛那边努了努嘴')
        att = {'gratitude': 2}
    else:
        return None
    if att:
        adjust_attitude(w, q, **att)
    if mem:
        W.add_memory(q, d, mem)
    return _talk_response(w, v, p, q, turns=turns, you=_FU_LABELS.get(key),
                          followups=_fu_choices(w, p, q, fkeys), kind='followup')


def _minor_topic(w, p, q, v, choice):
    """孩子的本地话题：只看年龄档、家人与眼前的小事，不碰姻缘、老茧、祭坛心事。"""
    init_person(w, q)
    d = w['day']
    band = age_band(w, q)
    y = q['name']
    turns = []
    fkeys = []
    you = ''

    def npc(text, note=None):
        turns.append({'who': 'npc', 'name': y, 'text': text, **({'note': note} if note else {})})

    parents = [W.by_id(w, pid) for pid in (q.get('parents') or [])]
    parents = [x for x in parents if x and x['alive'] and not x.get('avatar')]
    mother = next((x['name'] for x in parents if x.get('sex') == 'f'), None)
    father = next((x['name'] for x in parents if x.get('sex') == 'm'), None)
    if choice == 'ask_life':
        if W.is_sick(w, q):
            you = '“是不是不舒服？”'
            if band == 'child':
                npc('咳咳……娘说喝了药就好了。', '小脸有些发红，缩在角落里')
            else:
                npc('有点发烧，已经躺过一阵了。', '声音有点哑')
            fkeys = ['fu_kid_mom'] if mother else ['fu_kid_play']
        else:
            you = {'child': '“在玩什么呢？”', 'youth': '“今天都做了些什么？”',
                   'teen': '“近来在忙什么？”'}[band]
            if band == 'child':
                npc('在数地上的蚂蚁。它们排着队回家呢！', '蹲下去，用手指戳了戳地面')
                fkeys = ['fu_kid_play', 'fu_kid_food']
            elif band == 'youth':
                npc('早上帮着喂鸡、拾柴，这会儿才歇下。', '把汗湿的额发拨到一边')
                fkeys = ['fu_kid_help', 'fu_kid_play']
            else:
                npc('跟着大人学手艺。做不好，要挨说的。', '低头搓了搓手上的木茬')
                fkeys = ['fu_kid_help', 'fu_kid_praise']
    elif choice == 'ask_family':
        you = '“家里还有什么人？”'
        if band == 'child':
            if mother and father:
                npc(f'娘是{mother}，爹是{father}！娘做的糊糊最好吃。', '掰着指头数')
            elif mother:
                npc('我和娘过。娘去哪儿都带着我。', '往家的方向看了一眼')
            elif parents:
                npc('爹话少，可是出门总牵着我的手。')
            else:
                npc('我是村里大家一起带大的！', '挺了挺胸脯')
        elif band == 'youth':
            if parents:
                who = '、'.join(x['name'] for x in parents)
                npc(f'家里有{who}。大人总叫我把碗里的饭吃干净。', '学着大人的语气')
            else:
                npc('家里就我一个。村里谁家做了好吃的，都会喊我一声。')
        else:
            if parents:
                npc('家里人都在。只是……大了，总想说点自己的事，可他们只当我是小孩。', '踢了踢脚边的小石子')
            else:
                npc('我是吃百家饭长大的。将来想自己闯出个样子来。', '望着村口的方向')
        fkeys = (['fu_kid_mom'] if mother else []) + (['fu_kid_dad'] if father else [])
        if not fkeys:
            fkeys = ['fu_kid_more']
    elif choice == 'ask_fear':
        you = {'child': '“你怕什么呀？”', 'youth': '“有没有什么害怕的事？”',
               'teen': '“往后想做点什么？”'}[band]
        if band == 'child':
            npc('天黑以后，林子里有奇怪的声音。娘说天黑前一定要回家。', '压低声音，左右看了看')
            fkeys = ['fu_kid_scared', 'fu_kid_comfort']
        elif band == 'youth':
            npc('河那边有时候能听见狼叫。不过大人说，火堆不灭，它们就不敢过来。', '说着往火堆的方向看了一眼')
            fkeys = ['fu_kid_scared', 'fu_kid_comfort']
        else:
            npc('不想一辈子就守着这几亩地。想出去看看，河那边到底有什么。', '眼睛亮了一下，又很快垂下去')
            fkeys = ['fu_kid_more']
    else:  # ask_god（仅 youth/teen 会走到）
        you = '“你听过神的故事吗？”'
        if band == 'youth':
            npc('祭坛那边大人不许我们靠太近。可他们说，神会听见人说话……神真的听得见吗？', '好奇地看着你')
        else:
            npc('去是去过，娘让我跪我就跪。可神长什么样，谁也没见过。', '语气有点不服气')
        fkeys = ['fu_kid_more']
    adjust_attitude(w, q, gratitude=2)
    W.add_memory(q, d, '那个外乡人蹲下来，陪我说了会儿话。')
    return _talk_response(w, v, p, q, turns=turns, you=you,
                          followups=_fu_choices(w, p, q, fkeys), kind=choice, no_ai=True)


def _minor_followup(w, p, q, v, key):
    """孩子的追问：短句、身边的事，按年龄档分开。"""
    init_person(w, q)
    d = w['day']
    band = age_band(w, q)
    y = q['name']
    done = p.setdefault('_talk_done', [])
    if key not in done:
        done.append(key)
    turns = []
    fkeys = []
    att = {}
    mem = ''

    def npc(text, note=None):
        turns.append({'who': 'npc', 'name': y, 'text': text, **({'note': note} if note else {})})

    parents = [W.by_id(w, pid) for pid in (q.get('parents') or [])]
    parents = [x for x in parents if x and x['alive'] and not x.get('avatar')]
    if key == 'fu_kid_play':
        if band == 'child':
            npc('石头他们！我们追蜻蜓，能追到河滩上去。', '兴奋地比划了一下')
        elif band == 'youth':
            npc('石头他们去林边了，娘不让我去太远。', '有点不服气地撇了撇嘴')
        else:
            npc('哪有空玩。忙完家里的活，就想躺着。', '伸了个懒腰')
        att = {'gratitude': 2}
        fkeys = ['fu_kid_food']
    elif key == 'fu_kid_food':
        if band == 'child':
            npc('娘煮的糊糊！我喝了两碗。', '拍了拍小肚子')
        elif band == 'youth':
            npc('早上喝了粥。中午偷偷多吃了半块饼。', '说完有点心虚地笑了笑')
        else:
            npc('就那样，能填饱肚子就行。', '耸了耸肩')
        att = {'gratitude': 2}
    elif key == 'fu_kid_help':
        if band == 'child':
            npc('我帮娘看着更小的弟弟！', '挺起胸脯')
        elif band == 'youth':
            npc('拾柴、打水、看鸡。娘说我手脚还算麻利。', '嘴角翘了翘')
        else:
            npc('跟着大人学手艺，累是累，可是有意思。', '眼睛里有点光')
        att = {'gratitude': 2}
        fkeys = ['fu_kid_praise']
    elif key == 'fu_kid_praise':
        if band == 'child':
            npc('真的吗？那我以后还能帮你做事吗？', '眼睛亮了一下')
        elif band == 'youth':
            npc('才没有……', '别过脸去，嘴角却翘了一下')
        else:
            npc('少来。', '挠了挠头，有点不好意思')
        att = {'gratitude': 3}
        mem = '外乡人夸了我懂事。'
    elif key == 'fu_kid_mom':
        if any(x.get('sex') == 'f' for x in parents):
            npc('娘最好了。有好吃的都先紧着我。' if band != 'teen' else '娘总把我当小孩。可她做的饭，还是最好吃的。', '声音软了下来')
        else:
            npc('我是村里大家一起带大的。谁家做了好吃的，都会喊我一声。')
        att = {'gratitude': 2}
    elif key == 'fu_kid_dad':
        if any(x.get('sex') == 'm' for x in parents):
            npc('爹话少。可我走不动的时候，他会把我扛在肩上。' if band != 'teen' else '爹很少跟我说话。我知道他累。', '低头看着脚尖')
        else:
            npc('我没见过爹。娘说，他去了很远的地方。')
        att = {'gratitude': 2}
    elif key == 'fu_kid_scared':
        npc('怕。可娘说，火堆不灭，它们就不敢来。' if band == 'child' else '怕也没用。大人说，等我们长大就好了。', '攥了攥衣角')
        att = {'gratitude': 2}
        fkeys = ['fu_kid_comfort']
    elif key == 'fu_kid_comfort':
        npc('嗯……那你怕不怕？' if band == 'child' else '嗯。谢谢你。', '小声说')
        att = {'gratitude': 3}
        mem = '外乡人让我别怕。'
    elif key == 'fu_kid_more':
        if band == 'teen':
            npc('……说了你也不懂。反正我不想一辈子困在这儿。', '把柴往肩上颠了颠')
        else:
            npc('大人不许我多问。说小孩子别管这些。', '撅了撅嘴')
        att = {'gratitude': 2}
    else:
        return None
    if att:
        adjust_attitude(w, q, **att)
    if mem:
        W.add_memory(q, d, mem)
    return _talk_response(w, v, p, q, turns=turns, you=_FU_LABELS.get(key),
                          followups=_fu_choices(w, p, q, fkeys), kind='followup', no_ai=True)


def _local_topic(w, p, q, v, choice):
    """本地话题库：按世界状态动态回话，回答后给出可继续追问的后续。"""
    init_person(w, q)
    d = w['day']
    g = q['god']
    trait = (q.get('traits') or {}).get('label', '')
    terse = trait in ('倔强', '寡言')
    y = q['name']
    turns = []
    fkeys = []
    att = {}
    mem = ''
    you = ''

    def npc(text, note=None):
        turns.append({'who': 'npc', 'name': y, 'text': text, **({'note': note} if note else {})})

    if choice == 'ask_life':
        n = _bump_talk(p, 'ask_life')
        you = '“近来过得怎么样？”'
        if W.is_sick(w, q):
            if n == 1:
                npc('咳……身上不利索，夜里总出虚汗。', '裹着旧衣，声音发虚')
            else:
                npc('还是老样子，咳得胸口疼。劳你挂心。', '勉强抬了抬眼')
            fkeys = ['fu_life_care', 'fu_life_rest']
        elif q.get('hunger', 0) >= 45:
            if n == 1:
                npc('粮缸快见底了，这几天尽喝稀的。', '摸了摸肚子')
            else:
                npc('还是紧巴巴的。能塞饱肚子就不错了。', '叹了口气')
            fkeys = ['fu_life_food', 'fu_life_work']
        elif q.get('partner'):
            mate = W.by_id(w, q['partner'])
            mn = mate['name'] if mate else '家里人'
            if n == 1:
                npc(f'和{mn}一起过日子，吵吵闹闹的，也算太平。', '嘴角带了点笑')
            else:
                npc(f'还是和{mn}过日子呗。', '笑了笑')
            fkeys = ['fu_life_mate', 'fu_life_work']
        else:
            if n == 1:
                npc('也就那样。天一亮就干活，天黑了就睡。', '拍了拍手上的灰')
            else:
                npc('还能怎么样，老样子。', '耸了耸肩')
            fkeys = ['fu_life_work', 'fu_life_fun']
    elif choice == 'ask_altar':
        n = _bump_talk(p, 'ask_altar')
        you = '“你近来还去祭坛吗？”'
        recent = {o.get('kind') for o in q.get('observations', [])[-4:]}
        pr = _current_prayer(w, q)
        if pr:
            if n == 1:
                npc('我近来天天跪在祭坛前。有些话，只能对神说。', '说着，下意识往祭坛那边看了一眼')
            else:
                npc('去。心里有事，不去祭坛说，跟谁说？', '语气闷闷的')
            fkeys = ['fu_altar_what', 'fu_altar_feel']
        elif 'prayer_changed' in recent or g.get('resentment', 0) >= 45:
            if n == 1:
                npc('以前常去。后来……去得少了。', '顿了顿，避开你的目光')
            else:
                npc('不是说了吗，去得少了。', '语气有点硬')
            fkeys = ['fu_altar_why', 'fu_altar_again']
        elif g.get('public_devotion', 20) >= 50:
            if n == 1:
                npc('我照常去祭坛。神看着我们呢。', '神情认真')
            else:
                npc('照常去。一日不去，心里就空落落的。')
            fkeys = ['fu_altar_why_devout', 'fu_altar_ritual']
        elif 'devout_visible' in recent:
            if n == 1:
                npc('照常去。念词我都背熟了。', '背书似的念叨了两句')
            else:
                npc('去啊。该跪的时候跪，该念的时候念。')
            fkeys = ['fu_altar_ritual', 'fu_altar_feel']
        else:
            if n == 1:
                npc('去得不多。地里的活要紧。', '耸了耸肩')
            else:
                npc('还是那样，有空才去。', '挠了挠头')
            fkeys = ['fu_altar_why_not', 'fu_altar_ritual']
    elif choice == 'ask_god':
        n = _bump_talk(p, 'ask_god')
        you = '“你怎么看神？”'
        if g['resentment'] >= 55 and g['public_devotion'] >= 45:
            if n == 1:
                npc('神？我照常拜。只是有些事，我心里过不去。', '望着祭坛的方向')
            else:
                npc('该拜还拜。心里那道坎，你也别问了。', '摆了摆手')
            fkeys = ['fu_god_why', 'fu_god_still']
        elif g['resentment'] >= 55:
            if n == 1:
                npc('我不大信这些了。求了也没用。', '冷笑一声')
            else:
                npc('不信就是不信。求了那么多年，求来什么了？', '语气发凉')
            fkeys = ['fu_god_why', 'fu_god_still']
        elif g['devotion'] >= 60:
            if n == 1:
                npc('神听得见我们。我信。', '压低了声音')
            else:
                npc('信。这有什么好问的。', '语气笃定')
            fkeys = ['fu_god_hope', 'fu_god_why']
        elif g['fear'] >= 55:
            if n == 1:
                npc('敬畏着吧。不敢不敬。', '缩了缩肩')
            else:
                npc('敬着，也怕着。就这样。', '搓了搓胳膊')
            fkeys = ['fu_god_fear', 'fu_god_still']
        elif g['doubt'] >= 50:
            if n == 1:
                npc('谁知道天上有没有人呢。', '撇了撇嘴')
            else:
                npc('要有早显灵了，还用等到今天？', '哼了一声')
            fkeys = ['fu_god_proof', 'fu_god_still']
        else:
            if n == 1:
                npc('说不清。宁可信其有吧。', '想了想')
            else:
                npc('还那样。信一半，留一半。', '笑了笑')
            fkeys = ['fu_god_why', 'fu_god_proof']
    elif choice == 'ask_prayer':
        n = _bump_talk(p, 'ask_prayer')
        you = '“你向神求了什么？”'
        pr = _current_prayer(w, q)
        if pr:
            if n == 1:
                npc(f'我跪在祭坛前求过：‘{pr["text"]}’', '压低声音')
            else:
                npc('……还是那件事。你别笑我。', '不自在地搓了搓手')
            fkeys = ['fu_prayer_why', 'fu_prayer_hope']
        elif q.get('divine_memory'):
            perce = q['divine_memory'][-1].get('perceived', '后来就没再求了。')
            if n == 1:
                npc(f'从前我求过神……{perce}', '沉默了一会儿')
            else:
                npc('从前的事，不提了。', '摇了摇头')
            fkeys = ['fu_prayer_old']
        else:
            if n == 1:
                npc('眼下还没什么要求的。', '摇摇头')
            else:
                npc('真没有。日子过得去，就不麻烦神了。', '笑了笑')
            fkeys = ['fu_prayer_how']
    elif choice == 'ask_old':
        n = _bump_talk(p, 'ask_old')
        you = '“你还记得从前的事吗？”'
        mems = q.get('divine_memory') or []
        evs = [e for e in w.get('world_events', []) if q['id'] in e.get('pids', [])]
        if mems:
            perce = mems[-1].get('perceived', '都是些旧事了。')
            if n == 1:
                npc(f'……{perce}', '望着远处，慢慢地说')
            else:
                npc('你还想听啊。……也没什么好说的了。', '苦笑了一下')
            fkeys = ['fu_old_detail', 'fu_old_feel']
        elif evs:
            if n == 1:
                npc(f'……{evs[-1]["text"]}那时候的事，现在想起来还跟昨天似的。', '想了想')
            else:
                npc('还是那件事呗。村里谁不知道。', '挑了挑眉')
            fkeys = ['fu_old_detail', 'fu_old_feel']
        else:
            if n == 1:
                npc('河湾的日子都差不多，哪有什么旧事。', '笑笑')
            else:
                npc('真没有。你要想听故事，去找祭坛边的老人。', '摆了摆手')
            fkeys = ['fu_old_village', 'fu_old_elder']
    elif choice == 'ask_plot':
        n = _bump_talk(p, 'ask_plot')
        you = '“夜里村外的旧石堆，你去那里做什么？”'
        plot = q.get('divine_plot') or {}
        stage = int(plot.get('stage', 0)) if plot else 0
        if stage >= 3:
            npc('……你果然什么都知道。', '抬起头，眼里没有一点温度')
            npc('那就来村口吧。我等你。', '把手里磨了一半的绳子慢慢绕好')
            att = {'doubt': 4}
        elif stage == 2:
            npc('……你听谁说的？', '手不自觉地按住了门后的绳索')
            npc('修屋顶用的。外乡人管得太宽了。', '别过脸去')
            att = {'doubt': 5}
        elif stage == 1:
            npc('睡不着，去那儿坐坐。', '避开你的目光')
            npc('……怎么，连夜里去哪也要向神报备？', '声音冷了下来')
            att = {'resentment': 3}
        elif plot or any(o.get('kind') in ('plot_clue', 'plot_bait') for o in q.get('observations', [])):
            npc('旧石堆？我……没去过。', '脸色僵了一瞬')
        else:
            npc('旧石堆？我去那儿做什么。', '莫名其妙地看了你一眼')
        mem = '一个外乡人问起我夜里去村外的事。'
    else:
        return None
    if att:
        adjust_attitude(w, q, **att)
    if mem:
        W.add_memory(q, d, mem)
    return _talk_response(w, v, p, q, turns=turns, you=you,
                          followups=_fu_choices(w, p, q, fkeys), kind=choice)


def _reveal_spread(w, v, p, q):
    others = [x for x in _witnesses(w, p, 5) if x['id'] != q['id'] and x['id'] not in v.get('revealed_to', [])]
    if not others:
        return None
    other = sorted(others, key=lambda x: (abs(x['x'] - q['x']) + abs(x['y'] - q['y']), x['id']))[0]
    v.setdefault('revealed_to', []).append(other['id'])
    text = f'{q["name"]}把“那人就是神”的消息告诉了{other["name"]}。'
    add_world_event(w, 'avatar_spread', text, pids=[q['id'], other['id'], p['id']])
    if other.get('alive'):
        init_person(w, other)
        adjust_attitude(w, other, fear=8, doubt=4)
    return text


def handle_reveal(w, v, p, q, mode='reveal'):
    d = w['day']
    init_person(w, q)
    g = q['god']
    gifts = q.get('gifts', {})
    courage = gifts.get('野心', 0) + gifts.get('领导', 0)
    memories = q.get('divine_memory', [])
    betrayed = any(m.get('role') in ('unanswered', 'requester', 'victim') and m.get('weight', 0) >= 55
                   for m in memories)
    # 由隐藏态度 + 性格 + 处境决定的反应类别（本地规则）
    if mode == 'reveal_mock':
        if g['resentment'] >= 50 or (betrayed and g['resentment'] >= 35):
            cls = 'rage' if (g['resentment'] >= 60 or q['traits']['label'] in ('倔强', '寡言')) else (
                'scheme' if gifts.get('野心', 0) >= 55 or g['public_devotion'] >= 55 else 'fake_loyal')
        elif g['devotion'] >= 55:
            cls = 'worship'
        elif g['fear'] >= 50:
            cls = 'terror'
        else:
            cls = 'disbelief'
    else:
        if g['resentment'] >= 55 and betrayed:
            cls = 'rage' if (courage >= 50 or g['resentment'] >= 70 or q['traits']['label'] == '倔强') else 'scheme'
        elif g['resentment'] >= 45 and g['public_devotion'] >= 55:
            cls = 'fake_loyal'
        elif 35 <= g['resentment'] < 55 and betrayed and g['devotion'] >= 35:
            cls = 'grief'
        elif g['devotion'] >= 55 and g['resentment'] < 40:
            cls = 'worship'
        elif g['fear'] >= 55:
            cls = 'terror'
        elif g['doubt'] >= 55 or g['devotion'] < 25:
            cls = 'disbelief'
        elif gifts.get('野心', 0) >= 55 or g['public_devotion'] >= 60:
            cls = 'scheme'
        else:
            cls = 'worship' if g['public_devotion'] >= 50 else 'disbelief'
    ended = False
    jail_made = False
    event = None
    if mode == 'deny':
        adjust_attitude(w, q, doubt=5)
        W.add_memory(p, d, '我否认了自己的身份。')
        line = f'你摇摇头：“你认错人了，我只是个过路的。”{q["name"]}盯着你看了片刻，没再多问。'
        lid = ledger_add(w, 'avatar_denied', targets=[q['id'], p['id']], public=False,
                         detail={'by': q['id'], 'mode': mode}, summary=f'你向{q["name"]}否认了自己是神。')
        _ = lid
        return line, False
    if mode == 'admit_deed':
        line = f'你只说：“那件事，是我做的。”{q["name"]}的脸色变了。'
    elif mode == 'reveal_mock':
        line = f'你笑了笑：“我是故意的。”'
    else:
        line = f'你平静地说：“我就是神。”'
    if cls == 'disbelief':
        adjust_attitude(w, q, doubt=15, resentment=3)
        line += f'{q["name"]}上下打量你：“……你疯了吧？”说完转身不再理你。'
        add_observation(w, q, 'disbelief', '近来逢人就说村里来了个疯子，自称是神。')
        ledger_add(w, 'avatar_denied', targets=[q['id'], p['id']], public=False,
                   detail={'by': q['id'], 'mode': mode, 'class': cls},
                   summary=f'你向{q["name"]}表明身份，TA不信，只当你是疯子。')
        return line, False
    if q['id'] not in v.setdefault('revealed_to', []):
        v['revealed_to'].append(q['id'])
    W.add_memory(q, d, f'{p["name"]}对我表明：他就是神。')
    W.add_memory(p, d, f'我向{q["name"]}表明了身份。')
    if cls == 'worship':
        adjust_attitude(w, q, devotion=25, public_devotion=20, gratitude=15, fear=5)
        line += f'{q["name"]}扑通跪下，额头贴在泥土上：“你……你真的是神！”'
        add_observation(w, q, 'testify', '逢人便说见到了神，跪在村口不肯起来。')
        event = _reveal_spread(w, v, p, q)
    elif cls == 'fake_loyal':
        adjust_attitude(w, q, public_devotion=20, resentment=15, fear=5)
        line += f'{q["name"]}立刻跪了下去，口称神明，可袖子里的手一直攥着。'
        add_observation(w, q, 'public_split', '对神恭敬得过分，旁人都夸TA虔诚。')
    elif cls == 'terror':
        adjust_attitude(w, q, fear=25, doubt=5, public_devotion=3)
        line += f'{q["name"]}脸色煞白，一步步往后退，转身就逃。'
        add_observation(w, q, 'fearful', '夜里总说梦见神站在门口，不敢吹灯。')
    elif cls == 'grief':
        adjust_attitude(w, q, devotion=-10, resentment=18, doubt=10, fear=5)
        line += f'{q["name"]}眼泪一下涌出来：“为什么……那时候你为什么不救TA？”'
        add_observation(w, q, 'grief_altar', '有人看见TA夜里独自在坟前说话。')
        event = _reveal_spread(w, v, p, q)
    elif cls == 'scheme':
        adjust_attitude(w, q, public_devotion=10, resentment=10, devotion=5, fear=5)
        line += f'{q["name"]}愣了一瞬，随即堆起笑：“原来是神明降临！快请进屋歇歇。”'
        add_observation(w, q, 'scheme', '对那外乡人殷勤得反常，四处张罗着要留他长住。')
        _jail_by(w, v, q, cause='reveal_scheme')
        jail_made = True
        line += '等你回过神，门已经从外面栓上了。'
    elif cls == 'rage':
        adjust_attitude(w, q, resentment=15, fear=5, devotion=-10)
        add_observation(w, q, 'hostile', '近来逢人便说那外乡人是灾星，眼里冒着火。')
        v['wounds'] = int(v.get('wounds', 0)) + 1
        line += f'{q["name"]}红着眼扑上来：“是你！是你毁了我的一切！”你被狠狠撞倒在地。'
        event = _reveal_spread(w, v, p, q)
        if v['wounds'] >= 2:
            on_avatar_killed(w, p, q, '被识破身份后遭' + q['name'] + '袭击')
            ended = True
    lid = ledger_add(w, 'avatar_reveal', targets=[q['id'], p['id']], requester=p['id'],
                     public=cls in ('worship', 'scheme', 'rage', 'grief'),
                     detail={'by': q['id'], 'mode': mode, 'class': cls, 'jailed': jail_made},
                     summary=f'你向{q["name"]}表明了身份（{mode}）；TA的反应：{cls}。')
    _ = lid
    return line, ended


def avatar_action_apply(w, v, key, target_id=None):
    d = w['day']
    p = W.by_id(w, v['id'])
    q = W.by_id(w, target_id) if target_id else None
    spec = next((a for a in AVATAR_ACTIONS if a['key'] == key), None)
    if not spec:
        raise Reject('没有这种神力行动。')
    if q and (not q['alive'] or q.get('avatar')):
        raise Reject('这里没有这个人。')
    if q and max(abs(q['x'] - p['x']), abs(q['y'] - p['y'])) > 3:
        raise Reject('请走到对方三格以内。')
    acts = {a['key']: a for a in avatar_actions(w, v, q)}
    act = acts[key]
    if not act['available']:
        raise Reject(act['reason'] or '此刻无法这样做。')
    gate = _option(w, key, spec['label'], spec['cost'], spec['authority'], '', '')
    if not gate['available']:
        raise Reject(gate['reason'])
    _spend_faith(w, spec['cost'])
    witnesses = _witnesses(w, p, 5)
    public = spec['public'] or (key in ('heal_light', 'affection', 'prank') and witnesses)
    target_ids = [q['id']] if q else []
    text = ''
    if key == 'bless_small':
        init_person(w, q)
        adjust_attitude(w, q, gratitude=8, devotion=5, fear=3)
        q['mood'] = '安宁'
        W.add_memory(q, w['day'], '一阵暖意落在我身上，心里忽然安定了。')
        add_observation(w, q, 'calmed', '近来眉目舒展，做事顺当了许多。')
        text = f'你让一阵暖意落在{q["name"]}身上。TA愣了一下，神色柔和下来。'
    elif key == 'prank':
        init_person(w, q)
        if q['traits']['label'] in ('好奇', '爱笑', '豁达', '温婉'):
            adjust_attitude(w, q, gratitude=6, fear=2, public_devotion=2)
            q['mood'] = '好笑'
            text = f'你悄悄绊了{q["name"]}一下。TA踉跄两步，愣了片刻，忽然笑出声来：“谁在逗我？”'
            add_observation(w, q, 'amused', '近来常一个人莫名其妙地笑，说是有神明在开玩笑。')
        else:
            adjust_attitude(w, q, fear=8, resentment=6, doubt=3)
            q['mood'] = '惊疑'
            W.add_memory(q, w['day'], '今天总觉得身边有股看不见的力量在作弄我。')
            text = f'你悄悄绊了{q["name"]}一下。TA摔了个趔趄，脸色发白，四下张望。'
            add_observation(w, q, 'spooked', '近来走路总疑神疑鬼，说身边有古怪的动静。')
    elif key == 'omen':
        init_person(w, q)
        adjust_attitude(w, q, gratitude=8, devotion=6, fear=6, public_devotion=5)
        for x in witnesses:
            if x['id'] == q['id']:
                continue
            init_person(w, x)
            adjust_attitude(w, x, fear=10, public_devotion=8, devotion=5)
            W.add_memory(x, w['day'], f'我亲眼看见圣光停在{q["name"]}头顶。')
        text = (f'圣光在{q["name"]}头顶停了一瞬。围观的人跪了一地，有人喊：“神迹！”'
                if witnesses else f'一点微光在{q["name"]}头顶亮起，可惜四下无人看见。')
        add_observation(w, q, 'omen', '圣光停在TA头顶的事传开了，近来总有人去TA家门口看。')
    elif key == 'heal_light':
        if not W.is_sick(w, q):
            raise Reject('TA现在没有病。')
        init_person(w, q)
        W.cure(w, q, d)
        adjust_attitude(w, q, gratitude=15, devotion=10, public_devotion=5, fear=5)
        for x in witnesses:
            if x['id'] == q['id']:
                continue
            init_person(w, x)
            adjust_attitude(w, x, fear=8, public_devotion=6, devotion=6)
        text = f'{q["name"]}的寒热当场退去。' + ('旁人都看呆了。' if witnesses else '')
        add_observation(w, q, 'testify', '病忽然好了，逢人便说那位旅人不是凡人。')
    elif key == 'affection':
        init_person(w, q)
        other = W.by_id(w, q['partner']) if q.get('partner') else None
        if not other or not other['alive']:
            cands = [x for x in W.alive_people(w) if x['id'] != q['id'] and W.age_years(w, x) >= 16]
            other = min(cands, key=lambda x: abs(x['x'] - q['x']) + abs(x['y'] - q['y']), default=None)
        if not other:
            raise Reject('TA身边没有可以牵动感情的人。')
        rv = q['rel'].setdefault(other['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
        rv['love'] = min(100.0, rv['love'] + 20.0)
        rv['trust'] = min(100.0, rv['trust'] + 10.0)
        adjust_attitude(w, q, gratitude=5, fear=3)
        W.add_memory(q, w['day'], f'今天看{other["name"]}，心里忽然软了一块。')
        add_observation(w, q, 'affection', f'近来对{other["name"]}格外上心，总找话说。')
        text = f'{q["name"]}望向{other["name"]}的眼神柔软了几分。'
    elif key == 'public_heal':
        if not W.is_sick(w, q):
            raise Reject('TA现在没有病。')
        init_person(w, q)
        W.cure(w, q, d)
        adjust_attitude(w, q, gratitude=20, devotion=15, public_devotion=10, fear=5)
        for x in witnesses:
            if x['id'] == q['id']:
                continue
            init_person(w, x)
            adjust_attitude(w, x, fear=12, public_devotion=12, devotion=8, gratitude=10)
            W.add_memory(x, w['day'], f'我亲眼看见那个外乡人治好了{q["name"]}。')
        add_world_event(w, 'avatar_heal', f'外乡人在众人面前治好了{q["name"]}的病！',
                        pids=[p['id'], q['id']] + [x['id'] for x in witnesses])
        add_observation(w, q, 'testify', '重病当场痊愈，逢人便说那位旅人是神派来的。')
        text = f'你在众人面前治好了{q["name"]}的重病。人群先是死寂，随即有人跪了下去。'
    elif key == 'rain_big':
        W.do_rain(w, d)
        w.setdefault('weather', {})['fertile_until'] = max(w['weather'].get('fertile_until', 0), d + 30)
        for x in W.alive_people(w):
            init_person(w, x)
            adjust_attitude(w, x, gratitude=10, devotion=6, public_devotion=8, fear=5)
        add_world_event(w, 'avatar_rain', '天降甘霖，干裂的土地重新变软。', pids=[p['id']])
        text = '你抬手，甘霖落下，整片河湾都在雨里跪了下去。'
    elif key == 'harvest_big':
        w['stockpile'] = round(w.get('stockpile', 0.0) + 60, 1)
        for x in W.alive_people(w):
            init_person(w, x)
            adjust_attitude(w, x, gratitude=10, devotion=6, public_devotion=8, fear=5)
        W.add_notice(w, 'miracle', '仓廪一夜之间满了。')
        add_world_event(w, 'avatar_harvest', '仓廪一夜之间满了，人们说这是神迹。', pids=[p['id']])
        text = '你走过田埂，仓廪一夜之间满了起来。'
    elif key == 'flood':
        w.setdefault('weather', {})['flood_until'] = d + 8
        w['stockpile'] = round(w.get('stockpile', 0.0) * 0.75, 1)
        near = [x for x in W.alive_people(w) if max(abs(x['x'] - p['x']), abs(x['y'] - p['y'])) <= 8]
        for x in near:
            init_person(w, x)
            x['hunger'] = min(100.0, x['hunger'] + 10)
            adjust_attitude(w, x, fear=20, public_devotion=15, resentment=10, doubt=5)
        bonus = harvest_fear_faith(w, 1.0, 'avatar_flood')
        W.add_notice(w, 'disaster', '你降下小灾：河水漫上岸，冲坏了近处的存粮。')
        add_world_event(w, 'avatar_flood', f'{p["name"]}抬手，河水忽然漫上岸来。',
                        pids=[p['id']] + [x['id'] for x in near])
        text = f'你抬手，河水漫上岸来，冲坏了部分存粮。人们吓得跪倒：+{fmt_num(bonus)} 信仰。'
    jail = None
    if public and witnesses and key not in ('prank',):
        jail = _maybe_jail(w, v, witnesses, cause='action_' + key)
    else:
        jail = None
    if not jail and key in ('public_heal',):
        jail = _maybe_jail(w, v, witnesses, cause='action_' + key)
    lid = ledger_add(w, 'avatar_action', targets=target_ids + [x['id'] for x in witnesses],
                     authority=spec['authority'], public=public,
                     detail={'action': key, 'target': target_id, 'witnesses': [x['id'] for x in witnesses],
                             'cost': spec['cost'], 'jailed': bool(jail)},
                     summary=f'下凡行动「{spec["label"]}」' + (f'，对象：{q["name"]}' if q else '') +
                             (f'，{len(witnesses)} 人目击' if witnesses else '') + '。')
    _ = lid
    if jail:
        text += f' {jail["name"]} 带人围住了你：“既然你有神力，就留下来帮我们吧。”'
    return text


def _avatar_talk_local(w, body):
    v = w.get('visit')
    if not v:
        raise Reject('你不在凡间。')
    p = W.by_id(w, v['id'])
    if not p or not p['alive']:
        raise Reject('化身不在了。')
    body = body or {}
    if body.get('text'):
        raise Reject('入世中交谈只能选择选项，不能自由输入。')
    q = W.by_id(w, body.get('id'))
    if not q or not q['alive'] or q.get('avatar'):
        raise Reject('这里没有这个人。')
    if max(abs(p['x'] - q['x']), abs(p['y'] - q['y'])) > 3:
        raise Reject('请走到对方三格以内。')
    d = w['day']
    choice = body.get('choice')
    met = p.setdefault('met', [])
    if not choice:
        known = q['id'] in met
        if age_band(w, q) != 'adult':
            line = _minor_open_line(w, p, q, v, known)
        else:
            line = _greet_line(w, p, q, v) if known else f'一个{q.get("job", "人")}抬头看你：“你是外乡来的吧？有什么事？”'
        return _talk_response(w, v, p, q, line, kind='open')
    # 自定义分支（英雄/密谋者预计算分支可放在 q['avatar_branches']，当前本地模板优先）
    branches = q.get('avatar_branches') or {}
    if choice == 'greet':
        band = age_band(w, q)
        first = q['id'] not in met
        if first:
            met.append(q['id'])
            if band == 'infant':
                W.add_memory(p, d, f'我看过襁褓里的{q["name"]}。')
                W.add_memory(q, d, f'一个外乡人凑近看我，{p["name"]}。')
            else:
                W.add_memory(p, d, f'我向{q["name"]}打了招呼，问了名字。')
                W.add_memory(q, d, f'一个外乡人向我问好，自称{p["name"]}。')
            init_person(w, q)
            adjust_attitude(w, q, gratitude=2, fear=-1)
            v['met_anyone'] = True
        if band == 'infant':
            return _talk_response(w, v, p, q,
                                  f'你凑近看了看襁褓里的孩子。旁边的大人说，这孩子叫{q["name"]}，还不会说话呢。',
                                  you='凑近看看这个孩子', kind='greet')
        if band != 'adult':
            line = (f'{q["name"]}朝你点点头：“我叫{q["name"]}。”' if first
                    else _minor_open_line(w, p, q, v, known=True))
            return _talk_response(w, v, p, q, line, you='打个招呼，问起名字', kind='greet')
        return _talk_response(w, v, p, q, _greet_line(w, p, q, v) +
                              (f'“我叫{q["name"]}。”' if q['id'] in met else ''),
                              you='打个招呼，问起名字', kind='greet')
    if choice == 'leave':
        return {'speaker': q['name'], 'line': f'你朝{q["name"]}点点头，转身离开。', 'choices': [],
                'context': _talk_context(w, p, q), 'jail': jail_view(w, v), 'revealed': q['id'] in v.get('revealed_to', []),
                'met': q['id'] in met, 'faith': round(w.get('faith_pool', 0.0), 2),
                'ended': False, 'closed': True}
    if choice.startswith('act:'):
        key = choice.split(':', 1)[1]
        line = avatar_action_apply(w, v, key, q['id'])
        label = next((a['label'] for a in AVATAR_ACTIONS if a['key'] == key), key)
        if not p['alive'] or not w.get('visit'):
            return {'speaker': q['name'], 'line': line, 'choices': [], 'ended': True,
                    'turns': _turns_from_text(p, q, line, known=True)}
        return _talk_response(w, v, p, q, line, you=f'使用神力「{label}」', kind='action')
    if isinstance(choice, str) and choice.startswith('menu:'):
        if q['id'] not in met:
            raise Reject('先打个招呼，报上名来。')
        menu_name = choice.split(':', 1)[1]
        if age_band(w, q) != 'adult':
            if menu_name == 'root':
                return _menu_response(w, v, p, q, 'root')
            raise Reject('TA还是个孩子，没有这些话题。')
        return _menu_response(w, v, p, q, menu_name)
    revealed = q['id'] in v.get('revealed_to', [])
    if choice in ('reveal', 'admit_deed', 'reveal_mock', 'deny'):
        you_map = {'reveal': '表明身份：“我就是神。”',
                   'admit_deed': '只承认那件旧事：“那件事，是我做的。”',
                   'reveal_mock': '笑着说：“我故意的。”',
                   'deny': '装作凡人：“你认错人了。”'}
        line, ended = handle_reveal(w, v, p, q, choice)
        turns = _turns_from_text(p, q, line, known=True)
        if not any(t.get('who') == 'you' for t in turns):
            turns.insert(0, {'who': 'you', 'name': p['name'], 'text': you_map[choice]})
        if ended or not p['alive'] or not w.get('visit'):
            return {'speaker': q['name'], 'line': line, 'turns': turns, 'choices': [],
                    'context': _talk_context(w, p, q),
                    'jail': None, 'revealed': True, 'met': True,
                    'faith': round(w.get('faith_pool', 0.0), 2), 'ended': True, 'event': None}
        return _talk_response(w, v, p, q, line, turns=turns, you=you_map[choice], kind=choice)
    if v.get('jailed'):
        jail = v['jailed']
        captor = W.by_id(w, jail.get('by'))
        if choice == 'comply':
            dem = jail.get('demand')
            if not dem:
                raise Reject('眼下没有人提要求。')
            cost = dem.get('cost', 0)
            _spend_faith(w, cost)
            if dem.get('kind') == 'heal':
                t = W.by_id(w, dem.get('target'))
                if t and t['alive'] and W.is_sick(w, t):
                    W.cure(w, t, d)
                    init_person(w, t)
                    adjust_attitude(w, t, gratitude=12, devotion=8)
            elif dem.get('kind') == 'food':
                w['stockpile'] = round(w.get('stockpile', 0.0) + 10, 1)
            elif dem.get('kind') == 'rain':
                W.do_rain(w, d)
            else:
                t = W.by_id(w, dem.get('target')) or captor
                if t and t.get('alive'):
                    init_person(w, t)
                    adjust_attitude(w, t, gratitude=10, devotion=6)
            if captor and captor.get('alive'):
                init_person(w, captor)
                adjust_attitude(w, captor, gratitude=10, resentment=-8)
            jail['complied'] = jail.get('complied', 0) + 1
            jail['demand'] = None
            jail['demand_due'] = d + 3
            ledger_add(w, 'avatar_action', targets=[q['id']], authority=None, public=False,
                       detail={'action': 'comply', 'demand': dem.get('kind'), 'cost': cost},
                       summary=f'你在囚禁中顺从了要求：{dem.get("label")}。')
            if jail['complied'] >= 2:
                _release_jail(w, v, 'complied')
                return _talk_response(w, v, p, q, '看守收起绳索，叹了口气：“你倒还算守信。走吧。”', you='顺从了要求', kind='jail')
            return _talk_response(w, v, p, q, '束缚松了一些。看守说：“很好。过几日还有一件事。”', you='顺从了要求', kind='jail')
        if choice == 'refuse_demand':
            if not jail.get('demand'):
                raise Reject('眼下没有人提要求。')
            jail['refusals'] = jail.get('refusals', 0) + 1
            if captor and captor.get('alive'):
                init_person(w, captor)
                adjust_attitude(w, captor, resentment=10, doubt=5, gratitude=-5)
            ledger_add(w, 'avatar_action', targets=[q['id']], authority=None, public=False,
                       detail={'action': 'refuse_demand', 'refusals': jail['refusals']},
                       summary=f'你拒绝了囚禁者的要求（第{jail["refusals"]}次）。')
            if jail['refusals'] >= 3:
                line = f'{captor["name"] if captor else "看守"}的眼神彻底冷了下去：“既然你不肯帮忙，那就别怪我们。”'
                on_avatar_killed(w, p, captor, '拒绝囚禁者的要求后被' + (captor['name'] if captor else '看守') + '杀害')
                return {'speaker': q['name'], 'line': line, 'choices': [], 'jail': None,
                        'context': _talk_context(w, p, q), 'revealed': revealed, 'met': True,
                        'faith': round(w.get('faith_pool', 0.0), 2), 'ended': True, 'event': None}
            return _talk_response(w, v, p, q, f'你摇了摇头。看守沉下脸：“你最好想清楚。”', you='拒绝这个要求', kind='jail')
        if choice == 'persuade':
            init_person(w, captor) if captor else None
            g = (captor or {}).get('god') or GOD_DEFAULTS
            score = g.get('gratitude', 0) + g.get('devotion', 0) * 0.5 + g.get('fear', 0) * 0.2 - g.get('resentment', 0) * 0.8
            if captor and score >= 30:
                adjust_attitude(w, captor, resentment=-10, gratitude=5, devotion=5)
                _release_jail(w, v, 'persuaded')
                return _talk_response(w, v, p, q, f'{captor["name"]}沉默了很久，终于松开了手：“……我信你。”', you='试着说服看守放你走', kind='jail')
            if captor:
                adjust_attitude(w, captor, resentment=6)
            return _talk_response(w, v, p, q, f'{q["name"]}别过脸去：“少说这些。你走不了。”', you='试着说服看守放你走', kind='jail')
        if choice == 'break_free':
            _spend_faith(w, 30)
            if captor and captor.get('alive'):
                init_person(w, captor)
                adjust_attitude(w, captor, fear=15, resentment=10)
            _release_jail(w, v, 'break_free')
            ledger_add(w, 'avatar_action', targets=[q['id']], authority=None, public=False,
                       detail={'action': 'break_free', 'cost': 30},
                       summary='你耗尽 30 点信仰，强行震开了束缚。')
            W.add_notice(w, 'world', '你震开束缚，从囚禁中走了出来。')
            return _talk_response(w, v, p, q, '你周身金光一闪，绳索与门闩齐齐崩断。你走了出去。', you='耗 30 信仰强行破禁', kind='jail')
        raise Reject('此刻只能设法脱身。')
    band = age_band(w, q)
    if band != 'adult':
        if band == 'infant':
            raise Reject('TA还不会说话，没法交谈。')
        if choice == 'ask_god' and band == 'child':
            raise Reject('TA太小了，还听不懂这些。')
        if choice in ('ask_life', 'ask_family', 'ask_fear', 'ask_god'):
            return _minor_topic(w, p, q, v, choice)
        if isinstance(choice, str) and choice.startswith('fu_kid_'):
            r = _minor_followup(w, p, q, v, choice)
            if r is not None:
                return r
        raise Reject('TA还是个孩子，聊不了这些。')
    if choice in ('ask_life', 'ask_altar', 'ask_god', 'ask_prayer', 'ask_old', 'ask_plot'):
        return _local_topic(w, p, q, v, choice)
    if choice.startswith('fu_'):
        r = _local_followup(w, p, q, v, choice)
        if r is not None:
            return r
    if choice == 'ask_return':
        if not q.get('authority'):
            raise Reject('TA手里没有你的权柄。')
        name = q['authority']
        init_person(w, q)
        g = q['god']
        if g.get('gratitude', 0) + g.get('devotion', 0) * 0.5 >= g.get('resentment', 0) + 25:
            adjust_attitude(w, q, gratitude=5)
            return_authority(w, name, 'returned')
            line = f'{q["name"]}沉默良久，把那股力量还了回来：“……这东西压得我喘不过气。你拿回去吧。”'
        else:
            line = f'{q["name"]}攥紧了手：“我凭什么还给你？你欠我的，还没还清。”'
        return _talk_response(w, v, p, q, line, you=f'劝TA归还权柄「{name}」', kind='ask_return')
    if choice == 'await_demand':
        return _talk_response(w, v, p, q, f'{q["name"]}守在门外，没有多说什么。')
    # 预计算分支文本（仅渲染，不改变事实）
    if choice in branches and isinstance(branches[choice], dict):
        return _talk_response(w, v, p, q, str(branches[choice].get('text') or '……'))
    raise Reject('对方没有听懂这个话题。')



# ---------------------------------------------------------------- AI 对话（B）：只给 S 级人物

def is_s_class(w, q):
    """S 级人物：被注视者、英雄、权柄持有者、密谋者、领袖/祭司、有重伤神记忆的人。"""
    if not isinstance(q, dict):
        return False
    init_person(w, q)
    if q.get('watched') or q.get('hero') or q.get('authority') or q.get('divine_plot'):
        return True
    g = q.get('god') or {}
    gifts = q.get('gifts') or {}
    if any(isinstance(m, dict) and float(m.get('weight', 0) or 0) >= 60
           for m in (q.get('divine_memory') or [])):
        return True
    if g.get('resentment', 0) >= 55 and (g.get('public_devotion', 0) >= 45 or gifts.get('野心', 0) >= 55):
        return True
    if gifts.get('领导', 0) >= 65 and g.get('public_devotion', 0) >= 60:
        return True
    return False


def _attitude_words(g):
    words = []
    if g.get('devotion', 0) >= 55:
        words.append('笃信神')
    if g.get('resentment', 0) >= 55:
        words.append('对神有怨气')
    elif g.get('resentment', 0) >= 35:
        words.append('心里对神有疙瘩')
    if g.get('fear', 0) >= 55:
        words.append('敬畏甚至害怕神')
    if g.get('doubt', 0) >= 50:
        words.append('怀疑神是否真的存在')
    if g.get('gratitude', 0) >= 55:
        words.append('感念神的恩情')
    if g.get('public_devotion', 0) >= 60:
        words.append('在人前显得虔诚')
    return words or ['对神平平常常，说不上信与不信']


def _talk_ai_payload(w, p, q, meta):
    """只给该人物自己的处境、情绪与公开信息；不发送其他人物隐私或世界真相。"""
    init_person(w, q)
    v = w.get('visit') or {}
    met = q['id'] in p.get('met', [])
    partner = W.by_id(w, q['partner']) if q.get('partner') else None
    recent = []
    for e in (p.get('_talk_log') or [])[:-1][-5:]:
        if e.get('id') != q['id']:
            continue
        for t in e.get('turns', []):
            recent.append({'who': t.get('who'), 'name': t.get('name', ''), 'text': t.get('text', '')})
    pr = _current_prayer(w, q)
    return {
        'your_name': q['name'] if met else '陌生人',
        'job': (q.get('job', '') if met else ''),
        'age': W.display_age(w, q),
        'gender': '女' if q.get('sex') == 'f' else '男',
        'personality': (q.get('traits') or {}).get('label', ''),
        'health': '正病着' if W.is_sick(w, q) else ('饿着肚子' if q.get('hunger', 0) >= 45 else '还好'),
        'partner': partner['name'] if partner and partner.get('alive') else '',
        'feelings_about_god': _attitude_words(q['god']),
        'knows_avatar_is_god': q['id'] in v.get('revealed_to', []),
        'avatar_name': p['name'],
        'has_met_avatar_before': met,
        'prayer_now': W.prayer_summary(w, q, pr) if pr else '',
        'player_just_did': meta.get('you') or '走到面前搭话',
        'local_reply': meta.get('speech', ''),
        'recent_turns': recent[-6:],
    }


def avatar_talk(w, body):
    resp = _avatar_talk_local(w, body)
    if not isinstance(resp, dict):
        return resp
    meta = resp.pop('_ai', None)
    v = w.get('visit') or {}
    p = W.by_id(w, v.get('id'))
    q = W.by_id(w, (body or {}).get('id'))
    s = bool(q and p and is_s_class(w, q))
    resp['sClass'] = s
    if s and meta and q and p and age_band(w, q) == 'adult':
        payload = _talk_ai_payload(w, p, q, meta)
        payload['_npc_turn'] = meta.get('index')
        resp['_ai_payload'] = payload
    return resp


def on_avatar_killed(w, p, killer, reason='被杀'):
    d = w['day']
    st = w.setdefault('oath', default_oath())
    v = w.get('visit') or {}
    killer_name = killer['name'] if killer else '凡人'
    init_person(w, killer) if killer else None
    # 1. 账本
    lid = ledger_add(w, 'avatar_killed', targets=[p['id']], requester=killer['id'] if killer else None,
                     authority=None, public=False,
                     detail={'killer': killer['id'] if killer else None, 'reason': reason, 'day': d},
                     summary=f'第{d}日，你的化身{p["name"]}被{killer_name}杀死（{reason}）。')
    # 2. 选择被夺的权柄：按凶手执念 / 最近一次未被回应的祈祷
    name = _authority_for_killer(w, killer)
    # 3. 化身死亡（不伤及其他凡人；附身宿主则宿主死亡）
    kind = v.get('kind')
    W.kill(w, p, d, reason, confirmed=True)
    if kind in ('new', 'wake') and p in w.get('people', []):
        w['people'].remove(p)
    # 4. 权柄转移
    if name and killer and killer.get('alive'):
        lose_authority(w, name, killer, 'avatar_killed')
        ledger_add(w, 'authority_lost', targets=[killer['id']], requester=killer['id'],
                   authority=name, public=False,
                   detail={'killer': killer['id'], 'reason': reason},
                   summary=f'权柄「{name}」被{killer["name"]}夺走。')
    # 5. 信仰惩罚
    faith = float(w.get('faith_pool', 0.0))
    lost = min(faith, max(15.0, round(faith * 0.3, 1)))
    w['faith_pool'] = round(faith - lost, 2)
    w['lost_faith_pile'] = round(w.get('lost_faith_pile', 0.0) + lost, 2)
    # 6. 玩家状态
    st['avatar_cooldown'] = d + 7
    w['visit'] = None
    w['speed'] = 0
    msg = (f'你死了。你的「{name}」被{killer_name}夺走了。' if name
           else f'你死了。信仰散去 {fmt_num(lost)} 点。')
    W.add_notice(w, 'miracle', msg)
    ledger_add(w, 'avatar_killed', targets=[p['id']], authority=name, public=False,
               detail={'faith_lost': lost, 'cooldown_until': d + 7},
               summary=msg + f'（失去 {fmt_num(lost)} 信仰，冷却至第 {d + 7} 日）')
    add_world_event(w, 'avatar_death',
                    f'第{d}日，村中一个外乡人死了。有人说是{killer_name}下的手，众人议论纷纷。',
                    pids=[p['id']] + ([killer['id']] if killer else []))
    if killer and killer.get('alive'):
        W.add_memory(killer, d, '我杀了那个自称神明的人。')
        adjust_attitude(w, killer, fear=10)
        plot = killer.get('divine_plot')
        if plot:
            plot['stage'] = 4
            plot['done_day'] = d
        # 7. 击杀者立刻获得权柄并可使用
        if name:
            holder_use(w, killer, force=True)
    return msg


def _authority_for_killer(w, killer):
    if not killer:
        return None
    map_want = {'heal': '抚愈', 'rain': '雨露', 'food': '丰穰', 'love': '牵缘',
                'release_twist': '牵缘', 'punish': '灾劫', 'guidance': '启迪'}
    auth = w.get('authorities') or {}
    prefs = []
    plot = killer.get('divine_plot') or {}
    if plot.get('target_authority'):
        prefs.append(plot['target_authority'])
    for e in reversed(w.get('ledger', [])):
        if e.get('requester') != killer['id']:
            continue
        det = e.get('detail') or {}
        want = det.get('want')
        if want in map_want:
            prefs.append(map_want[want])
        if len(prefs) >= 4:
            break
    for name in prefs + ['抚愈', '牵缘', '雨露', '丰穰', '启迪', '灾劫']:
        a = auth.get(name)
        if a and a.get('state') == 'active' and not a.get('holder'):
            return name
    return None


def avatar_view(w, base_snap):
    import presence as P
    data = P.view(w, base_snap)
    info = snapshot_info(w)
    v = w['visit']
    jail = jail_view(w, v)
    data.update(era='oath', mode='faith',
                faith=round(w.get('faith_pool', 0.0), 1),
                faithRate=round(w.get('faith_rate', 0.0), 3),
                oath={'faith': round(w.get('faith_pool', 0.0), 1), 'income': info['income'],
                      'authorities': info['authorities'], 'ledger': info['ledger'][-60:],
                      'worldEvents': info['worldEvents'][-60:], 'reforge': info['reforge'],
                      'population': info['population'], 'rates': info['rates'],
                      'pendingDescent': None, 'forcedEvery': FORCE_DESCENT_EVERY},
                visit=dict(v, jailInfo=jail))
    return data


# ----------------------------------------------------------------------------
# 对外视图（入世脱敏）
# ----------------------------------------------------------------------------
def person_view(w, p):
    alive = p['alive']
    partner = W.by_id(w, p['partner']) if p.get('partner') else None

    def ref(q):
        return {'id': q['id'], 'name': q['name'], 'alive': q['alive']}

    rel = {}
    if partner:
        rel['partner'] = ref(partner)
    parents = [W.by_id(w, i) for i in p.get('parents', []) if W.by_id(w, i)]
    children = [q for q in w['people'] if p['id'] in q.get('parents', [])]
    siblings = []
    for i in p.get('siblings', []):
        q = W.by_id(w, i)
        if q and q not in siblings:
            siblings.append(q)
    if parents:
        for par in parents:
            for q in w['people']:
                if q['id'] != p['id'] and par['id'] in q.get('parents', []) and q not in siblings:
                    siblings.append(q)
        rel['parents'] = [ref(q) for q in parents]
    if children:
        rel['children'] = [ref(q) for q in children]
    if siblings:
        rel['siblings'] = [ref(q) for q in siblings]
    pr_view = None
    if p.get('prayer'):
        found = next((x for x in w['prayers'] if x['id'] == p['prayer']
                      and not x.get('answered') and not x.get('expired')), None)
        if found:
            pr_view = {'id': found['id'], 'summary': W.prayer_summary(w, p, found),
                       'text': found['text'], 'day': found['day'],
                       'kind': found.get('kind', 'peace'),
                       'kindLabel': W.PRAYER_LABEL.get(found.get('kind', 'peace'), '心愿'),
                       'expiresIn': max(0, found.get('deadline', found['day'] + PRAYER_EXPIRE) - w['day']),
                       'textSrc': found.get('text_src', 'local')}
    sick_until = p.get('sick_until', 0)
    events = [{'day': e['day'], 'kind': e.get('kind'), 'text': e['text']}
              for e in w.get('world_events', []) if p['id'] in e.get('pids', [])][-12:]
    return {
        'id': p['id'], 'name': p['name'], 'sex': p['sex'], 'alive': alive,
        'x': p['x'], 'y': p['y'], 'age': W.display_age(w, p),
        'isChild': W.age_years(w, p) < 16,
        'traits': p['traits'], 'job': p.get('job', ''), 'state': p['state'],
        'activity': W.activity_text(w, p),
        'partner': partner['id'] if partner and partner['alive'] else None,
        'partnerName': partner['name'] if partner and partner['alive'] else None,
        'watched': p['watched'],
        # 只下发可读的线索文本，内部 kind（如 plot_seed / plot_bait）不发给前端
        'observations': [{'day': o.get('day'), 'text': o.get('text', ''),
                          'clue': str(o.get('kind', '')).startswith('plot_')}
                         for o in p.get('observations', [])[-15:]],
        'hero': bool(p.get('hero')),
        'publicRelations': rel,
        'publicEvents': events,
        'prayer': pr_view, 'prayerCount': p.get('prayer_count', 0),
        'sick': bool(alive and sick_until > w['day']),
        'sickDays': max(0, sick_until - w['day']) if alive and sick_until > w['day'] else 0,
        'diedDay': p.get('died_day'), 'cause': p.get('cause', ''),
        'grave': p.get('grave'),
        'epitaph': None if alive else f"{p['name']}，{p.get('job', '')}，终年{W.display_age(w, p)}岁。",
        'savedCount': p.get('saved_count', 0),
        'protectionCost': protection_cost(p),
        'authority': p.get('authority'),
    }


def snapshot_info(w):
    sync_authorities(w, announce=False)
    bd = faith_breakdown(w)
    st = w.setdefault('oath', default_oath())
    st['faith_breakdown'] = bd
    auth = {}
    for name in AUTHORITIES:
        a = (w.get('authorities') or {}).get(name, {'state': 'sealed', 'holder': None})
        holder = W.by_id(w, a.get('holder')) if a.get('holder') else None
        lv = int(a.get('level', 1) or 1)
        auth[name] = {'state': a.get('state', 'sealed'), 'holder': a.get('holder'),
                      'holderName': holder['name'] if holder else None,
                      'since': a.get('since', 1), 'level': lv,
                      'levelName': LEVEL_NAMES.get(lv, '一阶'),
                      'unlockPop': level_threshold(name, 1) if a.get('state') == 'sealed' else None,
                      'nextLevelPop': (level_threshold(name, lv + 1)
                                       if a.get('state') == 'active' and lv < 3 else None)}
    reforge = {}
    for name, r in (st.get('reforge') or {}).items():
        reforge[name] = {'due': r.get('due'), 'remaining': max(0, (r.get('due') or w['day']) - w['day']),
                         'days': r.get('days', REFORGE_DAYS), 'paid': r.get('faith_paid', REFORGE_FAITH)}
    return {'faith': round(w.get('faith_pool', 0.0), 2),
            'income': bd['total'], 'breakdown': bd,
            'initialFaith': INITIAL_FAITH,
            'population': len(population(w)),
            'authorities': auth,
            'reforge': reforge,
            'pendingDescent': st.get('pending_descent'),
            'forcedEvery': FORCE_DESCENT_EVERY,
            'avatarCooldown': st.get('avatar_cooldown', 0),
            'ledger': w.get('ledger', [])[-120:],
            'worldEvents': w.get('world_events', [])[-120:],
            'protectionCosts': list(PROTECT_COSTS),
            'watchLimit': WATCH_LIMIT,
            'watchedCount': len([q for q in population(w) if q.get('watched')]),
            'rates': {'person_day_base': FAITH_BASE_DAY, 'person_day_devotion': FAITH_DEVOTION_DAY,
                      'child_factor': FAITH_CHILD_FACTOR, 'altar_day': FAITH_ALTAR_DAY,
                      'hero_day': FAITH_HERO_DAY}}
