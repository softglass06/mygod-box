"""《神说》像素沙盒 · 本地世界模拟。

一切数值都在本机确定性推演：地图、小人、关系、粮食、信仰、祈祷、生死、
天灾、改天换地、职业、蒸汽造物与非凡能力。
AI 只负责两件事：把玩家的话解析成意图（intent.py 调用），以及给被关注者写心语。
"""
import math
import random
from hashlib import blake2s

W, H = 80, 48
CAMP = (21, 12)
YEAR_DAYS = 60

TILE = {'grass': 0, 'water': 1, 'sand': 2, 'tree': 3, 'camp': 4, 'field': 5,
        'hut': 6, 'altar': 7, 'grave': 8, 'mountain': 9}
BLOCKED = {TILE['water'], TILE['tree'], TILE['hut'], TILE['altar'], TILE['mountain']}

LAYERS = ['憎恨','恐惧','意志','情感', '认知', '记忆', '因果', '概念']
LAYER_DESC = {'憎恨':'保留旧情，增添憎恨。','恐惧':'本能地回避对方。',
    '意志':'强制告别原伴侣并趋向目标，对方仍可拒绝。',
    '情感': '让心先于意志动起来。本人清楚知道，是你改了这份爱。',
    '认知': '本人确信自己从始至终爱的就是对方，会重新解释过往。',
    '记忆': '过去的爱情记忆里，同行的人都换成了对方。',
    '因果': '从今往后，无论怎么绕路，都会与对方重逢。',
    '概念': '对本人而言，“爱”这个字只指向对方，其余牵念都淡去。',
}

# 可被神赐予的才能
GRANTED_ABILITIES = ['长寿', '丰产', '医术', '先知', '通感', '金石手']
# 凡人自己领悟的非凡能力
AWAKENED_ABILITIES = ['灵视', '巧手', '静心']
ABILITIES = GRANTED_ABILITIES
ABILITY_DESC = {
    '长寿': '寿数延长二十余载。',
    '丰产': '每次采集带回的粮食近乎翻倍。',
    '医术': '营地少受意外与病痛侵扰，染病的人也能被治愈。',
    '先知': '能隐约看见命运的纹路：蒸汽灵感积累更快，营地信仰更凝聚。',
    '通感': '能感到旁人的悲喜：营地信仰更凝聚，人心更安稳。',
    '金石手': '敲打金石时如有神助：蒸汽造物的灵感积累更快。',
    '灵视': '在长久的祈祷中睁开眼，看见了常人看不见的东西。（自悟）',
    '巧手': '摸索久了，手里自然有分寸：采集更多，也更懂机械。（自悟）',
    '静心': '失去过、也熬过来的人：营地少受意外与瘟疫侵扰。（自悟）',
}

# 天灾与改天换地的选项
DISASTERS = ['洪水', '旱灾', '瘟疫']
DISASTER_DESC = {
    '洪水': '河水漫过河岸：冲走大半存粮，可能有人被卷走；约 12 日内采集减半。',
    '旱灾': '毒日头晒裂田土：立刻折损 25 份存粮；约 18 日内采集减半。',
    '瘟疫': '寒热在营地蔓延：数人染病卧床，需要医治或祈祷；约 20 日。',
}
SHAPES = ['拔山', '引水成湖', '育林']
SHAPE_DESC = {
    '拔山': '在目标处拔起 3×3 的山峦，永久改变地形；山不可通行。',
    '引水成湖': '让 3×3 的大地陷成湖水；水不可通行。',
    '育林': '让 3×3 的荒地长成树林；林不可通行，但可采集。',
}
PLACES = ['营地旁', '河边', '林边']

PRAYER_KINDS = ['food', 'love', 'family', 'sick', 'grief', 'conflict', 'faith', 'peace', 'rain', 'punish']
PRAYER_LABEL = {'thanks':'感恩',
    'food': '求食', 'love': '求缘', 'family': '为家人', 'sick': '求愈',
    'grief': '思念', 'conflict': '索还本心', 'faith': '问道', 'peace': '平安',
    'rain': '求雨', 'punish': '求罚', 'accuse': '质问',
}
PRAYER_PAIN = {'conflict': 78, 'grief': 72, 'sick': 68, 'food': 55, 'love': 44,
               'family': 38, 'faith': 25, 'peace': 18, 'rain': 36, 'punish': 40}
PRAYER_EXPIRE = 14

# 入世（era='oath'）只向玩家推送与人和神有关的通知，旧系统（兽史/场景等）静默。
OATH_NOTICE_KINDS = ('world', 'prayer', 'hardship', 'miracle', 'disaster', 'death',
                     'birth', 'couple', 'answer', 'heartbreak', 'aftermath', 'faith')

STEAM = [
    {'key': '水车', 'name': '蒸汽水车', 'need': 25, 'desc': '架在河湾边，每日自动带回 2 份粮食。'},
    {'key': '灯', 'name': '蒸汽灯', 'need': 60, 'desc': '长明不熄。每日信仰增速 +0.3，夜里营地也暖。'},
    {'key': '织机', 'name': '蒸汽织机', 'need': 110, 'desc': '织布省力，每次采集额外带回 1 份粮食。'},
]

SUR = '沈林许唐顾严江苏方何杨贺宁叶陆温傅宋程陶周余孟洛陈商易夏颜'
GIVEN = '辞柳灯霁微洲序庭桑归衡晚渚知青栖舟远石星见竹鸣安月深梨棠风云水泽宁明渡野霜时景荷白照眠秋遥然桥岚雪原羽书雨松南竹连河年岸春怀昔初'

INITIAL = [
    dict(name='江照', sex='m', age=26, trait='沉稳', desc='惜字如金，却把身边的人记在心里', lifespan=74, job='木匠'),
    dict(name='叶蘅', sex='f', age=24, trait='温婉', desc='恋家，总把最好的留给身边人', lifespan=78, job='草医'),
    dict(name='闻舟', sex='m', age=28, trait='寡言', desc='重情，认准的事十年不改', lifespan=72, job='猎人'),
    dict(name='苏砚', sex='f', age=22, trait='倔强', desc='只相信自己亲眼看见的', lifespan=77, job='抄书人'),
]
# 初始关系：[从谁][对谁][爱, 信任, 恨]
INITIAL_REL = {
    'p1': {'p2': (84, 86, 0), 'p3': (22, 50, 0), 'p4': (30, 60, 0)},
    'p2': {'p1': (82, 84, 0), 'p3': (18, 55, 0), 'p4': (28, 55, 0)},
    'p3': {'p1': (12, 45, 3), 'p2': (46, 60, 0), 'p4': (16, 45, 0)},
    'p4': {'p1': (26, 62, 0), 'p2': (22, 50, 0), 'p3': (14, 40, 0)},
}
INITIAL_POS = [(20.0, 11.0), (22.0, 11.0), (19.5, 14.0), (22.5, 14.0)]


# ----------------------------------------------------------------------------
# 建图
# ----------------------------------------------------------------------------
import legacy

def _tiles(w):
    return w['map']['tiles']


def make_map(seed):
    rnd = random.Random(seed)
    outer = random.Random(seed+911)
    t = [[TILE['grass']] * W for _ in range(H)]
    for y in range(H):
        rx = 10 + int(round(1.6 * math.sin(y / 3.4) + 0.9 * math.sin(y * 0.8 + 1.3)))
        for dx in (-1, 0, 1):
            x = rx + dx
            if 0 <= x < W:
                t[y][x] = TILE['water']
        for x in (rx - 2, rx + 2):
            if 0 <= x < W:
                t[y][x] = TILE['sand']
    cx, cy = CAMP
    for y in range(H):
        for x in range(W):
            if t[y][x] in (TILE['grass'], TILE['tree']) and (x - cx) ** 2 + (y - cy) ** 2 <= 9:
                t[y][x] = TILE['camp']
    for x, y, v in [(24, 10, 6), (25, 10, 6), (25, 12, 5), (25, 13, 5), (26, 12, 5),
                    (18, 15, 5), (18, 16, 5), (19, 15, 5), (26, 15, 5), (26, 16, 5)]:
        if 0 <= x < W and 0 <= y < H:
            t[y][x] = v
    for y in range(H):
        for x in range(W):
            if t[y][x] != TILE['grass']:
                continue
            if (x - cx) ** 2 + (y - cy) ** 2 <= 44:
                continue
            if x <= 13 and x > 5:
                continue
            p = 0.24 if x > 27 else 0.13
            if (rnd if x<40 and y<24 else outer).random() < p:
                t[y][x] = TILE['tree']
    return {'w': W, 'h': H, 'tiles': t}, compute_forage_spots(t)


def camp(w):
    return tuple(w['map'].get('camp',CAMP))


def compute_forage_spots(t,center=CAMP):
    cx, cy = center
    H,W=len(t),len(t[0])
    spots = []
    for y in range(H):
        for x in range(W):
            if t[y][x] != TILE['grass']:
                continue
            if abs(x - cx) + abs(y - cy) > 15:
                continue
            near = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H and t[ny][nx] in (TILE['tree'], TILE['field']):
                    near = True
            if near:
                spots.append([x, y])
    if not spots:
        spots = [[cx + 3, cy], [cx + 2, cy + 2]]
    return spots


def refresh_forage(w):
    w['forage_spots'] = compute_forage_spots(_tiles(w),camp(w))


# ----------------------------------------------------------------------------
# 基础查询
# ----------------------------------------------------------------------------
def by_id(w, pid):
    for p in w['people']:
        if p['id'] == pid:
            return p
    return None


def alive_people(w):
    return [p for p in w['people'] if p['alive']]


def age_years(w, p):
    return max(0.0, (w['day'] - p['born_day']) / YEAR_DAYS)


def display_age(w, p):
    return int(age_years(w, p))


def tile_at(w, x, y):
    if 0 <= x < w['map']['w'] and 0 <= y < w['map']['h']:
        return _tiles(w)[y][x]
    return TILE['water']


def walkable(w, x, y):
    return 0 <= x < w['map']['w'] and 0 <= y < w['map']['h'] and _tiles(w)[y][x] not in BLOCKED


def is_sick(w, p):
    return bool(p.get('alive') and p.get('sick_until', 0) > w['day'])


def _nid(w):
    w['next_id'] += 1
    return w['next_id']


def add_notice(w, kind, text, pid=None):
    if pid and kind in ('tech','faith','history'):
        import souls
        souls.recommend(w,by_id(w,pid),kind,text)
    w['notices'].append({'id': _nid(w), 'day': w['day'], 'kind': kind, 'text': text, 'pid': pid})
    if kind in ('world','hardship','birth','death','tech','disaster','miracle','history','faith','vocation','awaken'):
        w.setdefault('archive',[]).append(w['notices'][-1])
    w['notices'] = w['notices'][-50:]


def add_memory(p, day, text):
    if 'journal' not in p: p['journal']=list(p['memory'])
    p['journal'].append({'day':day,'text':text})
    p['memory'].append({'day': day, 'text': text})
    p['memory'] = p['memory'][-24:]


def add_fx(w, kind, a=None, b=None, tile=None, life=18):
    w['fx'].append({'id': _nid(w), 'kind': kind, 'a': a, 'b': b, 'tile': tile,
                    'day': w['day'], 'until': w['day'] + life})
    w['fx'] = w['fx'][-28:]


def mark_thought(p, hint=''):
    if p.get('alive') and p.get('watched'):
        p['thought_pending'] = hint or '此刻'


def partner_name(w, p):
    if not p.get('partner'):
        return None
    q = by_id(w, p['partner'])
    return q['name'] if q and q['alive'] else None


def family_of(w, p):
    return [q for q in w['people'] if q.get('family') == p.get('family')]


# ----------------------------------------------------------------------------
# 人物工厂 / 旧档升级
# ----------------------------------------------------------------------------
def _base_person(pid, name, sex, born_day, lifespan, trait, desc, job, x, y):
    return {
        'id': pid, 'name': name, 'sex': sex, 'alive': True,
        'born_day': born_day, 'lifespan': lifespan,
        'x': x, 'y': y, 'tx': None, 'ty': None,
        'traits': {'label': trait, 'desc': desc}, 'job': job,
        'state': 'idle', 'task': None, 'with': None, 'busy_until': 0,
        'hunger': 0.0, 'faith': 30.0, 'mood': '平静',
        'rel': {}, 'partner': None,
        'abilities': [], 'ability_src': {}, 'twists': [], 'memory': [],
        'prayer': None, 'pray_cooldown': 0, 'prayer_count': 0, 'awe': 0,
        'sick_until': 0,
        'watched': False, 'thought': '', 'thought_src': '', 'thought_day': 0,
        'thought_pending': '', 'grave': None, 'died_day': None, 'cause': '',
        'stuck': 0, 'grief_until': 0, 'conflict': False, 'twist_day': 0, 'destined': None,
        'last_write': 0, 'last_preach': 0,
    }


def migrate_names(w):
    # 旧世界按初民编号迁移，保留自定义名，不覆盖同名居民。
    used={p['name'] for p in w['people']+w.get('sleepers',[])}
    renamed={}
    for i,(tpl,new) in enumerate(zip(INITIAL,'abcd'),1):
        p=by_id(w,'p'+str(i))
        if p and p['name']==tpl['name'] and new not in used:
            renamed[p['name']]=new
            p['name']=new
    def update(obj):
        if isinstance(obj,list):
            for item in obj:update(item)
        elif isinstance(obj,dict):
            for k,v in obj.items():
                if isinstance(v,str) and k in ('text','thought','thought_pending','decision','line','inventor','reply','ask'):
                    for old,new in renamed.items():v=v.replace(old,new)
                    obj[k]=v
                elif k!='undo':update(v)
    if renamed:update(w)
    if w.get('undo'):migrate_names(w['undo'])


def link_resident(w, p):
    """补足陌生人双向关系，保留已有的单向感情。"""
    for q in alive_people(w):
        if q["id"] == p["id"]:
            continue
        for a,b in ((p,q),(q,p)):
            if b["id"] not in a["rel"]:
                a["rel"][b["id"]] = dict(love=0.0, trust=0.0, hate=0.0)


def upgrade(w):
    recorded={e['id'] for e in w.get('archive',[]) if e['kind']=='人物'}
    for e in w.get('letters',[]):
        if e['kind'] in ('荐','大事') and not e.get('topic','').startswith('愿'):
            e['urgent']=e.get('topic') in ('围攻','兽群复仇','兽族宣战')
            if e['id'] not in recorded:
                p=by_id(w,e['pid'])
                w.setdefault('archive',[]).append(dict(e,kind='人物',name=p['name'] if p else '佚名'))
    for resident in alive_people(w):
        link_resident(w, resident)
    import souls
    for child in w['people']:
        if len(child.get('parents',[]))==2:
            a,b=[by_id(w,i) for i in child['parents']]
            if a and b and a['alive'] and b['alive'] and a['partner']!=b['id']:souls.record_split(a,b)
    """兼容旧存档：补齐新增字段。"""
    if w['map']['w'] < W:
        larger,_ = make_map(w['seed'])
        for y,row in enumerate(_tiles(w)):
            larger['tiles'][y][:len(row)] = row
        w['map'] = larger
        refresh_forage(w)
    if w.get('saveVersion') not in (51,60,70,80,90):migrate_names(w)
    w.setdefault('weather', {})
    for k in ('rain_until', 'flood_until', 'drought_until', 'plague_until'):
        w['weather'].setdefault(k, 0)
    w.setdefault('steam', {'insight': 0.0, 'inventions': []})
    w['steam'].setdefault('insight', 0.0)
    w['steam'].setdefault('inventions', [])
    w.setdefault('script', {})
    for k, v in (('hardship', False), ('love_wish', False), ('hardship_pid', None), ('hardship_prayer', False)):
        w['script'].setdefault(k, v)
    if (w.get('visit') or {}).get('kind')=='shared':
        w['visit'].update(kind='host',aware=True)
    for p in w.get('people', []):
        if len(p.get('twists',[]))>1:
            p.setdefault('pastTwists',[]).extend(p['twists'][:-1])
            p['twists']=p['twists'][-1:]
        p.setdefault('job', '农人')
        p.setdefault('ability_src', {a: '赐' for a in p.get('abilities', [])})
        p.setdefault('sick_until', 0)
        p.setdefault('awe', 0)
        p.setdefault('prayer_count', 0)
        p.setdefault('last_write', 0)
        p.setdefault('last_preach', 0)
        p.setdefault('family', p['id'])
    for pr in w.get('prayers', []):
        pr.setdefault('kind', 'peace')
        pr.setdefault('about', None)
    legacy.setup(w)
    if w.get('era') == 'oath':
        import oath
        oath.upgrade_world(w)
    return w


# ----------------------------------------------------------------------------
# 建世
# ----------------------------------------------------------------------------
def create_world(seed, mode='free', names=None, era=None):
    names = list('abcd' if names is None else names) + ['', '', '', '']
    tiles, spots = make_map(seed)
    w = {
        'seed': seed, 'mode': mode, 'year': 1, 'day': 1, 'speed': 1,
        'faith_pool': 25.0 if mode == 'faith' else 0.0,
        'faith_rate': 0.0,
        'stockpile': 60.0,
        'map': tiles,
        'forage_spots': spots,
        'people': [], 'altars': [],
        'weather': {'rain_until': 0, 'flood_until': 0, 'drought_until': 0, 'plague_until': 0},
        'steam': {'insight': 0.0, 'inventions': []},
        'prayers': [], 'notices': [], 'fx': [],
        'next_id': 1000,
        'script': {'hardship': False, 'love_wish': False, 'hardship_pid': None, 'hardship_prayer': False},
        'created_day': 1,
    }
    rnd = random.Random(seed ^ 0x5EED)
    used = set()
    pids = ['p1', 'p2', 'p3', 'p4']
    for i, tpl in enumerate(INITIAL):
        nm = (names[i] or '').strip()[:12]
        if not nm:
            import wild
            nm = wild.name(w,rnd,used)
        base, k = nm, 2
        while nm in used:
            nm = base + '二三四五六七八九'[min(k, 8) - 2] if k <= 9 else base + str(k)
            k += 1
        used.add(nm)
        x, y = INITIAL_POS[i]
        p = _base_person(pids[i], nm, tpl['sex'], 1 - tpl['age'] * YEAR_DAYS, tpl['lifespan'],
                         tpl['trait'], tpl['desc'], tpl['job'], x, y)
        p['rel'] = {oid: {'love': float(v[0]), 'trust': float(v[1]), 'hate': float(v[2])}
                    for oid, v in INITIAL_REL[pids[i]].items()}
        p['partner'] = 'p2' if pids[i] == 'p1' else 'p1' if pids[i] == 'p2' else None
        p['family'] = 'p1' if pids[i] == 'p2' else p['id']
        w['people'].append(p)
    add_memory(by_id(w, 'p1'), 0, '我和叶蘅在河湾边搭起了这座营地。')
    add_memory(by_id(w, 'p2'), 0, '江照把最暖的位置留给了我。')
    add_memory(by_id(w, 'p3'), 0, '叶蘅笑起来的时候，我总忍不住多看两眼。')
    add_memory(by_id(w, 'p4'), 0, '河湾不大，可住着几个还算顺眼的人。')
    add_notice(w, 'world', '河湾边亮起了第一堆火。四个人，一片荒野。')
    for p in w['people']:
        for item in p['journal']+p['memory']:
            for tpl,q in zip(INITIAL,w['people']):
                item['text']=item['text'].replace(tpl['name'],q['name'])
    if mode == 'faith' and era == 'oath':
        import oath
        oath.init_world(w)
    return w


def _fresh_name(rnd, used, surname=None):
    for _ in range(80):
        last = surname or rnd.choice(SUR)
        nm = last + rnd.choice(GIVEN) + rnd.choice(GIVEN)
        if nm not in used:
            return nm
    return (surname or rnd.choice(SUR)) + '小' + str(rnd.randint(10, 99))


# ----------------------------------------------------------------------------
# 每日推演
# ----------------------------------------------------------------------------
def _daily_rng(w):
    mat = f"{w['seed']}|{w['day']}".encode()
    return random.Random(int.from_bytes(blake2s(mat, digest_size=16).digest(), 'big'))


def advance_day(w):
    if w.get('danger'):return
    import souls, town
    w['day'] += 1
    d = w['day']
    rnd = _daily_rng(w)
    alive = alive_people(w)
    weather = w['weather']

    # 0. 脚本化的开场：先是一桩暗恋的心愿，再是一场损坏存粮的雨
    if not w['script'].get('hardship') and d == 24:
        w['script']['hardship'] = True
        w['stockpile'] = max(0.0, round(w['stockpile'] - 20, 1))
        tgt = next((p for p in alive if p['id'] == 'p2'), alive[0] if alive else None)
        if tgt:
            tgt['hunger'] = max(tgt['hunger'], 68.0)
            w['script']['hardship_pid'] = tgt['id']
        add_notice(w, 'hardship', '连日的雨水泡坏了营地里大半存粮。')

    if not w['script'].get('love_wish') and d >= 9:
        w['script']['love_wish'] = True
        boy, girl = by_id(w, 'p3'), by_id(w, 'p2')
        if boy and girl and boy['alive'] and girl['alive'] and not boy['prayer'] and boy['state'] != 'pray' \
                and boy.get('partner') != girl['id']:
            love = boy['rel'].get(girl['id'], {}).get('love', 0)
            back = girl['rel'].get(boy['id'], {}).get('love', 0)
            if love >= 30 and back < 55:
                start_prayer(w, boy, d, rnd, kind='love', about=girl['id'])

    if w['script'].get('hardship') and not w['script'].get('hardship_prayer') and 25 <= d <= 30:
        tgt = by_id(w, w['script'].get('hardship_pid'))
        if tgt and tgt['alive']:
            if not tgt['prayer'] and tgt['state'] != 'pray':
                start_prayer(w, tgt, d, rnd, kind='food')
                w['script']['hardship_prayer'] = True
        else:
            w['script']['hardship_prayer'] = True

    w['fx'] = [f for f in w['fx'] if f['until'] >= d]

    s=w.get('legacy')
    if s:
        legacy.daily(w,d,rnd,alive)
        if w['stockpile']<len(alive)*2 and d%3==0:
            gathered=sum(1 for a in alive if age_years(w,a)>=10 and not is_sick(w,a) and a['state']!='pray')*[3,2,1,0][s['hard']]
            w['stockpile']+=gathered
            s['gather']+=gathered
    # 1. 吃饭
    demand = sum(0.6 if age_years(w, p) < 16 else 1.0 for p in alive)
    if s:s['eaten']=round(s['eaten']+min(demand,w['stockpile']),1)
    if w['stockpile'] >= demand:
        w['stockpile'] = round(w['stockpile'] - demand, 1)
        for p in alive:
            p['hunger'] = max(0.0, p['hunger'] - 9)
    else:
        deficit=5-14*w['stockpile']/demand if s else 5
        w['stockpile'] = 0.0
        for p in alive:
            p['hunger'] = round(max(0,min(100.0, p['hunger'] + deficit)),1)

    # 2. 祈祷：过期、触发
    oath_world = w.get('era') == 'oath'
    for p in alive:
        if p['prayer']:
            if oath_world:
                continue  # 入世由 oath.daily 统一过期结算
            pr = next((x for x in w['prayers'] if x['id'] == p['prayer']), None)
            if pr and not pr['answered'] and d - pr['day'] >= PRAYER_EXPIRE+pr.get('resonance',0)*2:
                pr['expired'] = True
                p['prayer'] = None
                if p['state'] == 'pray':
                    p['state'] = 'idle'
                    p['tx'] = p['ty'] = None
                    p['task'] = None
                if pr.get('kind')=='thanks':continue
                p['faith'] = max(0.0, p['faith'] - 6)
                add_memory(p, d, '我跪了很久，没有人回答。')
        else:
            if oath_world:
                import oath
                oath.daily_prayer_trigger(w, p, d, rnd)
                continue
            grief = p.get('grief_until', 0) >= d
            hungry = p['hunger'] >= 45
            conflicted = p.get('conflict') and d - p.get('twist_day', 0) < 12
            sick = is_sick(w, p)
            if p['pray_cooldown'] <= d:
                if sick or hungry or grief or conflicted:
                    chance = 0.7 if (hungry or sick) else 0.4
                    if rnd.random() < chance:
                        start_prayer(w, p, d, rnd)
                elif age_years(w, p) >= 16 and d >= 12 and rnd.random() < 0.007:
                    # 日子平顺时，也会有人为心上人、家人、一顿饱饭或一点念想跪下
                    start_prayer(w, p, d, rnd)

    import encounters
    import defense
    busy=defense.mobilize(w,d)
    if not busy:busy=encounters.play(w,d,rnd)
    import land
    busy.update(p['id'] for p in alive_people(w) if p.get('madUntil',0)>d)
    if not s or w['stockpile']>len(alive)*3:
        land.step(w,d,busy)
        town.step(w,d,busy)
    import wild
    wild.step(w,d,busy)
    # 3. 行动与移动
    for p in alive_people(w):
        if p['id'] not in busy and p['id'] != (w.get('visit') or {}).get('id'):
            person_step(w, p, d, rnd)

    # 4. 社交：结为伴侣、生育
    import mortal
    mortal.decide(w,d,rnd)
    social_day(w, d, rnd)

    # 5. 疾病、衰老与死亡
    care_med = any(q['alive'] and ('医术' in q['abilities'] or '静心' in q['abilities']) for q in w['people'])
    has_med = any(q['alive'] and '医术' in q['abilities'] for q in w['people'])
    for p in alive_people(w)[:]:
        if is_sick(w, p):
            p['hunger'] = min(100.0, p['hunger'] + 4)
            if d >= p['sick_until']:
                p['sick_until'] = 0
                p['mood'] = '劫后余生'
                add_memory(p, d, '这一场寒热总算退了。')
                add_notice(w, 'heal', f"{p['name']}的寒热退了。", p['id'])
            else:
                risk = 0.015 * (2 if p.get('meatDays',0)>30 else 1) * (0.25 if has_med else 1.0) * (0.5 if w['altars'] else 1.0)
                if d < w.get('weather', {}).get('ward_until', 0): risk *= 0.1
                if p.get('water_ward') or any(q.get('alive') and q.get('water_ward') and q.get('family') == p.get('family') for q in w['people']): risk *= 0.5
                if rnd.random() < risk:
                    kill(w, p, d, '死于瘟疫', rnd)
                continue
        age = age_years(w, p)
        if age >= p['lifespan'] and rnd.random() < min(0.6, 0.04 + (age - p['lifespan']) * 0.015):
            kill(w, p, d, '寿终正寝', rnd)
            continue
        acc = (0.00006 if p['watched'] else 0.0003) * (0.25 if has_med else 1.0) * (0.6 if care_med else 1.0)
        # 日常互动次数不应改变同一人物在同一日的意外抽签。
        if random.Random(f"{w['seed']}:{d}:{p['id']}:accident").random() < acc*([.04,.12,.45,1][s['hard']] if s else 1):
            kill(w, p, d, '意外离世', rnd)
            continue
        if p['hunger'] >= 100:
            kill(w, p, d, '死于饥饿', rnd)
            continue
        if age >= 16 and p.get('job') == '孩童':
            p['job'] = (p.get('trade') or '采集者') if s else rnd.choice(['农人', '渔人', '木匠', '草医', '抄书人', '猎人'])
            add_memory(p, d, f"我长大了，开始学着做一名{p['job']}。")

    # 6. 信仰、神力、蒸汽灵感、职业与非凡
    alive = alive_people(w)
    for p in alive:
        if w['altars']:
            p['faith'] = min(100.0, p['faith'] + 0.4)
        else:
            p['faith'] = min(100.0, p['faith'] + 0.06)
        if p['hunger'] >= 60:
            p['faith'] = max(0.0, p['faith'] - 0.15)
        p['mood'] = mood_of(w, p, d)
    if alive and has_invention(w,'水车'):
        w['stockpile']+=2
    if oath_world:
        import oath
        oath.daily_faith(w)
    else:
        rate = sum((p['faith'] / 100.0) * 0.2 for p in alive) + 0.6 * len(w['altars']) + faith_bonus(w)
        w['faith_rate'] = round(rate, 3)
        if w['mode'] == 'faith':
            w['faith_pool'] = min(999.0, w['faith_pool'] + rate)
    w['year'] = 1 + (d - 1) // YEAR_DAYS

    # 7. 蒸汽造物与职业发展
    if not s or s['progress']>=200*s['pace']:
        w['steam']['insight'] = round(w['steam']['insight'] + steam_rate(w), 2)
        check_inventions(w, d, rnd)
    if not s or s['progress']>=100*s['pace']:development(w, d, rnd)
    souls.daily(w,d)
    if oath_world:
        import oath
        oath.daily(w, d, rnd)

    # 7.5 若求缘的对象已经真心爱上了祈祷者，这份祈祷自然应验
    if not oath_world:
        for pr, owner in list(_open_prayer_records(w)):
            if pr.get('kind') == 'love' and pr.get('about'):
                q = by_id(w, pr['about'])
                if q and q['alive'] and q['rel'].get(owner['id'], {}).get('love', 0) >= 75:
                    answer_prayer(w, owner)

    # 8. 被关注者：定期心语（入世不展示心语）
    if not oath_world:
        for p in alive:
            if p['watched'] and not p['thought_pending'] and d - p['thought_day'] >= 18:
                p['thought_pending'] = '这些日子'

    # 清理过旧的祈祷记录
    w['prayers'] = [x for x in w['prayers'] if (not (x['answered'] or x['expired'])) or d - x['day'] < 100][-80:]


# ----------------------------------------------------------------------------
# 祈祷
# ----------------------------------------------------------------------------
def find_crush(w, p):
    best, score = None, 0.0
    for oid, rv in p['rel'].items():
        q = by_id(w, oid)
        if not q or not q['alive'] or q['id'] == p['id']:
            continue
        if age_years(w, q) < 16:
            continue
        if p.get('partner') == oid or q.get('partner') == p['id']:
            continue
        if q['rel'].get(p['id'], {}).get('love', 0) >= 55:
            continue
        if rv['love'] >= 30 and rv['love'] + rv['trust'] * 0.2 > score:
            best, score = q, rv['love'] + rv['trust'] * 0.2
    return best


def prayer_summary(w,p,pr):
    if w.get('era') == 'oath':
        import oath
        return f'（{p["name"]}祈祷{oath.request_wish(w, p, pr)}）'
    kind=pr.get('kind','peace')
    target=by_id(w,pr.get('about'))
    name=p['name']
    wish={'thanks':'感谢救命之恩','food':'丰收','sick':'病愈','family':'家人衣食无忧','faith':'得到神的指引',
          'peace':'平安','conflict':'找回本心','grief':'再见逝去的亲人','love':'两情相悦',
          'rain':'一场雨','punish':'降罚于仇人'}.get(kind,'平安')
    if kind=='love' and target:
        wish=f"让{target['name']}爱上{name}"
    if kind=='grief' and 0<=pr['day']-p.get('heartbroken',-100)<30:
        wish='伴侣回心转意'
    return f'（{name}祈祷{wish}）'


def _prayer_text(w, p, d, rnd, kind, about):
    partner = partner_name(w, p)
    if kind == 'food' and p['hunger'] >= 45:
        return rnd.choice([
            '地里长不出足够的粮食，肚子一天比一天空。如果您真的在，求您让土地结出穗子。',
            '我已经很久没有吃饱过了。若天上真有人看着，请分给我们一点口粮吧。',
            '大家饿得连话都少了。哪怕只求一场雨、一季收成，我也愿意一直跪下去。',
        ])
    if kind == 'food':
        return rnd.choice([
            '仓里的粮还够吃，可谁不盼着顿顿吃饱呢？只求风调雨顺，让我们不必再数着米下锅。',
            '我没什么大志向，只求一家人能吃饱饭，碗里常有热汤。',
        ])
    if kind == 'sick':
        return rnd.choice([
            '我忽冷忽热，骨头像散了架。如果您听得见，求您让我好起来。',
            '身上烧得厉害，连起身的力气都没有。求您让我熬过这一场病。',
        ])
    if kind == 'conflict':
        return '我的心像是被谁握在手里，跳得不像我自己的。如果你听得见，请把原来的我还给我。'
    if kind == 'grief':
        if d - p.get('heartbroken', -99) < 30:
            return rnd.choice([
                'TA的眼里忽然没有我了。我什么都没做错，可TA就是不回头。求您让TA回心转意。',
                '明明昨天还牵着我的手，今天却像不认识我。若您听得见，求您把TA还给我。',
            ])
        return '我送走了最亲的人。夜里总觉得TA还会推门进来。能不能……让我再见TA一面？'
    if kind == 'love' and about:
        q = by_id(w, about)
        name = q['name'] if q else 'TA'
        return rnd.choice([
            f'{name}……我总忍不住看向TA。若您真的听见，能不能让TA也回头看我一眼？',
            f'我心里装着一个人，叫{name}。我不求别的，只求TA也能爱上我。',
            f'每次{name}笑的时候，我都觉得日子亮了一点。可TA眼里好像没有我。求您让TA爱上我吧。',
        ])
    if kind == 'family':
        return rnd.choice([
            '我不求自己大富大贵，只盼家人能吃饱穿暖，日子松快些。',
            '愿我的家人平平安安，不必再为下一顿饭发愁。',
            '若您有恩典，就落在我家人身上吧——让他们过得比现在好一点。',
        ])
    if kind == 'family' and partner:
        return f'愿{partner}和我此生长久，愿我们的日子一年比一年好。'
    if kind == 'faith' or (p['faith'] >= 60 and kind != 'peace'):
        return rnd.choice([
            '我常常望着河水想，若天上真有一位造物者，你会不会也在看着我？',
            '我没什么大事所求，只盼身边的人平安。若你听得见，就请听一听吧。',
        ])
    if partner:
        return f'愿我与{partner}此生长久，愿营火不灭，愿河水不淹过我们的田。'
    return rnd.choice([
        '愿营火不灭，愿出门的人都能平安回来。',
        '今天风很轻。若有人在天上看着，愿你也觉得这人间值得。',
    ])


def start_prayer(w, p, d, rnd, kind=None, about=None):
    if w.get('era') == 'oath':
        import oath
        return oath.new_prayer(w, p, d, rnd, kind=kind, about=about)
    if kind is None:
        if is_sick(w, p):
            kind = 'sick'
        elif p['hunger'] >= 45:
            kind = 'food'
        elif p.get('conflict'):
            kind = 'conflict'
        elif p.get('grief_until', 0) >= d:
            kind = 'grief'
        else:
            crush = find_crush(w, p)
            has_family = bool(p.get('partner')) or any(
                c['alive'] for c in family_of(w, p) if c['id'] != p['id'])
            roll = rnd.random()
            if crush and roll < 0.46:
                kind, about = 'love', crush['id']
            elif has_family and roll < 0.78:
                kind = 'family'
            elif roll < 0.9:
                kind = 'food'
            else:
                kind = 'faith' if p['faith'] >= 55 else 'peace'
    text = '主啊，那天我以为再也看不到日出了。谢谢你把我留下。' if kind=='thanks' else _prayer_text(w, p, d, rnd, kind, about)
    pr = {'id': _nid(w), 'pid': p['id'], 'day': d, 'text': text, 'kind': kind, 'about': about,
          'answered': False, 'expired': False, 'answered_day': None}
    pr['resonance']=list(w.get('wild',{}).get('spirits',{}).values()).count(p['id'])
    w['prayers'].append(pr)
    if kind in ('family','grief','sick','love','food') and not w.get('silent'):
        import souls
        if random.Random(w['seed']+pr['id']).random()<.09 or (kind=='family' and any(is_sick(w,c) for c in family_of(w,p) if c['alive'])):
            souls.recommend(w,p,'愿'+kind,text)
    p['prayer'] = pr['id']
    p['prayer_count'] = p.get('prayer_count', 0) + 1
    if w.get('silent'):
        p['pray_cooldown']=d+16
        dismiss(w,p,pr)
        return pr
    p['state'] = 'pray'
    p['task'] = 'pray'
    p['tx'] = p['ty'] = None
    p['with'] = None
    p['busy_until'] = d + 2
    p['prayer_since'] = d
    p['pray_cooldown'] = d + 16
    p['mood'] = '恳切'
    add_memory(p,d,'我跪下来，向冥冥中可能存在的神明祈祷。'+prayer_summary(w,p,pr))
    add_notice(w, 'prayer', f"{p['name']}跪在地上，向你祈祷。", p['id'])
    add_fx(w, 'pray', a=p['id'], life=10)
    mark_thought(p, '祈祷')
    return pr


def dismiss(w,p,pr):
    if w.get('era') == 'oath':
        import oath
        return oath.expire_prayer(w, p, pr)
    pr.update(expired=True,dismissed=True)
    p['prayer']=None
    if p['state']=='pray':
        p.update(state='idle',task=None,tx=None,ty=None,busy_until=0)
    if pr.get('kind')=='thanks':return
    p['faith']=max(0,p['faith']-6)
    p['mood']='失落'
    line='祈求「'+pr['text']+'」之后，'+('也许神在等我自己想办法。' if p['faith']>=50 else '我只听见风吹过树梢。')
    add_memory(p,w['day'],line)


def answer_prayer(w, p, d=None):
    if w.get('era') == 'oath':
        return False  # 入世中祈愿只由 oath.resolve_prayer 结算
    if not p or not p.get('prayer'):
        return False
    pr = next((x for x in w['prayers'] if x['id'] == p['prayer']), None)
    p['prayer'] = None
    if p['state'] == 'pray':
        p['state'] = 'idle'
        p['task'] = None
        p['tx'] = p['ty'] = None
    if not pr or pr['answered']:
        return False
    pr['answered'] = True
    pr['answered_day'] = w['day']
    p['faith'] = min(100.0, p['faith'] + 16)
    p['awe'] = p.get('awe', 0) + 1
    p['mood'] = '释然'
    p['pray_cooldown'] = max(p['pray_cooldown'], w['day'] + 10)
    add_memory(p, w['day'], '我的祈祷被听见了。')
    if w['mode'] == 'faith':
        w['faith_pool'] = min(999.0, w['faith_pool'] + 3)
    add_notice(w, 'answer', f"{p['name']}的祈祷得到了回应。", p['id'])
    import encounters
    encounters.answered(w,p,pr)
    return True


def _open_prayer_records(w):
    for pr in list(w['prayers']):
        if pr['answered'] or pr['expired']:
            continue
        p = by_id(w, pr['pid'])
        if p and p['alive'] and p['prayer'] == pr['id']:
            yield pr, p


def answer_kinds(w, kinds, about=None, family=None):
    for pr, p in list(_open_prayer_records(w)):
        if pr.get('kind') not in kinds:
            continue
        if about is not None and pr.get('about') != about:
            continue
        if family is not None and p.get('family') != family:
            continue
        answer_prayer(w, p)


def answer_hunger_prayers(w):
    """丰收、甘霖这类恩泽：回应求食与为家人的祈祷。"""
    answer_kinds(w, ('food', 'family'))


def cure(w, p, d):
    """神迹治愈：寒热立刻退去，并回应求愈的祈祷。"""
    if not p or not is_sick(w, p):
        return False
    p['sick_until'] = 0
    p['mood'] = '劫后余生'
    add_memory(p, d, '我的寒热退了，像是被人从水里捞了上来。')
    add_notice(w, 'heal', f"{p['name']}的寒热退了。", p['id'])
    mark_thought(p, '病愈')
    return True


# ----------------------------------------------------------------------------
# 小人行动
# ----------------------------------------------------------------------------
def set_go(p, task, x, y, with_id=None):
    p['state'] = task
    p['task'] = task
    p['tx'] = int(x)
    p['ty'] = int(y)
    p['with'] = with_id
    p['stuck'] = 0


def person_step(w, p, d, rnd):
    st = p['state']
    if st == 'pray':
        if p.get('busy_until', 0) > d:
            return
        p['state'] = 'idle'
        p['task'] = None
        st = 'idle'
    if is_sick(w, p):
        # 病中的人走不动，只蜷在原地
        p['state'] = 'idle'
        p['task'] = None
        p['tx'] = p['ty'] = None
        p['with'] = None
        return
    if st == 'acting':
        if p.get('busy_until', 0) > d:
            return
        resolve_acting(w, p, d, rnd)
        p['state'] = 'idle'
        p['task'] = None
        p['busy_until'] = 0
        p['tx'] = p['ty'] = None
        return
    if st in ('forage', 'chat', 'altar', 'wander', 'partner'):
        if p['tx'] is None:
            p['state'] = 'idle'
            return
        if abs(p['x'] - p['tx']) <= 0.4 and abs(p['y'] - p['ty']) <= 0.4:
            arrive(w, p, d, rnd)
            return
        move_toward(w, p, rnd)
        return
    choose_action(w, p, d, rnd)
    blocked=p.get('_blocked')
    if blocked and d<blocked[2] and [p['tx'],p['ty']]==blocked[:2]:
        around=[(x,y) for x,y in ((round(p['x'])+i,round(p['y'])+j)
                for i,j in ((1,0),(-1,0),(0,1),(0,-1))) if walkable(w,x,y)]
        if around:set_go(p,'wander',*rnd.choice(around))


def move_toward(w, p, rnd):
    tx, ty = p['tx'], p['ty']
    import ecology as E
    z=w.get('wild',{})
    wind=E.rank(z,p,'风')
    storm=E.rank(z,p,'雷')
    step = .8+.45*wind
    if storm and w['day']%max(1,4-storm)==0 and walkable(w,round(tx),round(ty)) and abs(tx-p['x'])+abs(ty-p['y'])<=storm*6:
        p.update(x=tx,y=ty,speech=dict(kind='雷',text='闪现',until=w['day']+1))
        return
    start = round(p['x']), round(p['y'])
    goal = tx, ty
    if wind == 3:
        for key, dest in [('x', tx), ('y', ty)]:
            p[key] += max(-step, min(step, dest-p[key]))
        return
    if not walkable(w,*start):
        spot = nearest_walkable(w,*start)
        if spot:
            p['x'],p['y'] = spot
            return
    if not walkable(w,*goal):
        spot = nearest_walkable(w,*goal)
        if spot:
            p['tx'],p['ty'] = goal = tuple(spot)
    blocked=p.get('_blocked')
    if blocked and tuple(blocked[:2])==goal and w['day']<blocked[2]:
        p.update(state='idle',task=None,tx=None,ty=None)
        p['with']=None
        return
    path = p.get('_route', [])
    if (not path or tuple(path[-1]) != goal or
        abs(path[0][0]-start[0])+abs(path[0][1]-start[1]) > 1 or
        not walkable(w,*path[0])):
        path = p['_route'] = walking_path(w,start,goal)
    if not path:
        p.update(state='idle',task=None,tx=None,ty=None,stuck=0)
        p['with']=None
        p['_blocked']=[*goal,w['day']+12]
        return
    # Carry unused distance around corners without cutting across water.
    while path and step > 0 and walkable(w,*path[0]):
        x,y=path[0]
        dx,dy=x-p['x'],y-p['y']
        distance=abs(dx)+abs(dy)
        if distance>step:
            p.update(x=round(p['x']+step*dx/distance,3),y=round(p['y']+step*dy/distance,3))
            break
        p.update(x=x,y=y)
        step-=distance
        path.pop(0)


def walking_path(w,start,goal):
    """A* over passable tiles, including bridges. Cache only on the traveller."""
    from heapq import heappop, heappush
    if start==goal:return [list(goal)]
    if not walkable(w,*goal):return []
    todo=[(0,0,start)]
    parent={start:None}
    costs={start:0}
    # Bound unsuccessful searches on disconnected islands, even on 640-wide maps.
    budget=max(768,8*(abs(start[0]-goal[0])+abs(start[1]-goal[1])))
    while todo and budget:
        budget-=1
        _,neg,cell=heappop(todo)
        if -neg!=costs[cell]:continue
        if cell==goal:
            path=[]
            while cell!=start:
                path.append(list(cell))
                cell=parent[cell]
            return path[::-1]
        x,y=cell
        for t in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            cost=1-neg
            if cost>=costs.get(t,float('inf')) or not walkable(w,*t):continue
            costs[t]=cost
            parent[t]=cell
            h=abs(t[0]-goal[0])+abs(t[1]-goal[1])
            heappush(todo,(cost+h,-cost,t))
    return []


def arrive(w, p, d, rnd):
    st = p['state']
    if st == 'forage':
        p['state'] = 'acting'
        p['busy_until'] = d + 1
    elif st in ('chat', 'partner'):
        q = by_id(w, p.get('with'))
        if not q or not q['alive']:
            p['state'] = 'idle'
            p['task'] = None
            p['tx'] = p['ty'] = None
            p['with'] = None
            return
        if abs(q['x'] - p['x']) > 3.2 or abs(q['y'] - p['y']) > 3.2:
            p['state'] = 'idle'
            p['task'] = None
            p['tx'] = p['ty'] = None
            p['with'] = None
            return
        p['state'] = 'acting'
        p['busy_until'] = d + 1
    elif st == 'altar':
        p['state'] = 'acting'
        p['busy_until'] = d + 2
    else:
        p['state'] = 'idle'
        p['task'] = None
        p['tx'] = p['ty'] = None


def forage_gain(w, p, d):
    gain = 8
    if 'legacy' in w:
        gain=[12,10,8,7][w['legacy']['hard']]+[0,1,2,-3][legacy.season(d)]
    gain += sum(k in p.get('beastLore',[]) for k in ('辨泉','培土'))
    if has_invention(w, '织机'):
        gain += 1
    ab = p.get('abilities', [])
    if '巧手' in ab:
        gain += 1
    if '丰产' in ab:
        gain = int(round(gain * 1.75))
    if d < w['weather'].get('drought_until', 0) or d < w['weather'].get('flood_until', 0):
        gain = max(2, gain // 2)
    if d < w['weather'].get('fertile_until', 0):
        gain = int(round(gain * 1.5))
    return max(1,gain-1) if p.get("meatDays",0)>30 else gain


def resolve_acting(w, p, d, rnd):
    task = p.get('task')
    if task == 'forage':
        gain = forage_gain(w, p, d)
        w['stockpile'] = round(w['stockpile'] + gain, 1)
        if 'legacy' in w:w['legacy']['gather']+=gain
        p['hunger'] = max(0.0, p['hunger'] - 4)
    elif task in ('chat', 'partner'):
        q = by_id(w, p.get('with'))
        if q and q['alive'] and abs(q['x'] - p['x']) <= 3.2 and abs(q['y'] - p['y']) <= 3.2:
            base = 0.8 if task == 'partner' else 0.5
            for a, b in ((p, q), (q, p)):
                rv = a['rel'].setdefault(b['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
                rv['love'] = min(100.0, rv['love'] + base)
                rv['trust'] = min(100.0, rv['trust'] + 0.3)
            if legacy.allowed(w,p,q) and not p['partner'] and not q['partner'] and not any(x.get('avatar') or x.get('choice') or x.get('avoid')==y['id'] for x,y in ((p,q),(q,p))):
                if age_years(w, p) >= 18 and age_years(w, q) >= 18:
                    if p['rel'][q['id']]['love'] >= 70 and q['rel'][p['id']]['love'] >= 70 \
                            and p['rel'][q['id']]['trust'] >= 40 and q['rel'][p['id']]['trust'] >= 40:
                        form_couple(w, p, q, d)
    elif task == 'altar':
        p['faith'] = min(100.0, p['faith'] + 2.5)


def choose_action(w, p, d, rnd):
    p['tx'] = p['ty'] = None
    p['with'] = None
    p['task'] = None
    if is_sick(w, p):
        p['state'] = 'idle'
        return
    camp_x, camp_y = camp(w)
    age = age_years(w, p)
    if age < 16:
        master=by_id(w,p.get('master') or p.get('guardian'))
        if master and master['alive'] and rnd.random()<.4:
            set_go(p,'wander',*_approach_tile(w,p,master))
            return
        for _ in range(10):
            x = int(round(p['x'])) + rnd.randint(-3, 3)
            y = int(round(p['y'])) + rnd.randint(-2, 2)
            if abs(x - camp_x) <= 6 and abs(y - camp_y) <= 4 and walkable(w, x, y):
                set_go(p, 'wander', x, y)
                return
        p['state'] = 'idle'
        return

    if p.get('suitor') and not p['partner'] and rnd.random()<.2:
        q=by_id(w,p['suitor'])
        if q and q['alive'] and not q['partner']:
            set_go(p,'chat',*_approach_tile(w,p,q),q['id'])
            return
    if 'legacy' in w and w['stockpile']<len(alive_people(w))*3 and w['forage_spots']:
        spot=min(w['forage_spots'],key=lambda t:abs(t[0]-p['x'])+abs(t[1]-p['y']))
        set_go(p,'forage',*spot)
        return
    if p.get('destined') and rnd.random()<0.35:
        q=by_id(w,p['destined'])
        if q and q['alive']:
            set_go(p,'chat',*_approach_tile(w,p,q),q['id'])
            return
    if w['stockpile']<3*len(alive_people(w)) or p['hunger']>=55:
        spots=sorted(w['forage_spots'],key=lambda t:abs(t[0]-p['x'])+abs(t[1]-p['y']))
        for x,y in spots[:8]:
            if walkable(w,x,y) and not (p.get('_blocked',[])[:2]==[x,y] and d<p['_blocked'][2]):
                set_go(p,'forage',x,y)
                return
    # 被扭曲的爱：总想靠近那个人
    if p.get('twists'):
        tw = p['twists'][-1]
        q = by_id(w, tw['target'])
        if q and q['alive'] and q['id']!=p.get('avoid') and not p.get('choice') and rnd.random() < 0.45:
            ax, ay = _approach_tile(w, p, q)
            set_go(p, 'chat', ax, ay, q['id'])
            return

    if w['altars'] and rnd.random() < 0.22:
        a = rnd.choice(w['altars'])
        spot = adjacent_walkable(w, a['x'], a['y'])
        if spot:
            set_go(p, 'altar', spot[0], spot[1])
            return

    alive = alive_people(w)
    hungry_for_food = w['stockpile'] < 5 * len(alive) or p['hunger'] >= 40
    if w['forage_spots'] and (rnd.random() < (0.85 if hungry_for_food else 0.5)):
        spots = sorted(w['forage_spots'], key=lambda s: (s[0] - p['x']) ** 2 + (s[1] - p['y']) ** 2)
        pool = spots[:6] if len(spots) > 6 else spots
        s = rnd.choice(pool)
        set_go(p, 'forage', s[0], s[1])
        return

    adults = [q for q in alive if q['id'] not in (p['id'],p.get('avoid')) and age_years(w, q) >= 16]
    if p.get('partner'):
        q = by_id(w, p['partner'])
        if q and q['alive'] and rnd.random() < 0.35:
            ax, ay = _approach_tile(w, p, q)
            set_go(p, 'partner', ax, ay, q['id'])
            return
    if adults and rnd.random() < 0.45:
        q = rnd.choice(adults)
        ax, ay = _approach_tile(w, p, q)
        set_go(p, 'chat', ax, ay, q['id'])
        return

    for _ in range(14):
        x = int(round(p['x'])) + rnd.randint(-4, 4)
        y = int(round(p['y'])) + rnd.randint(-3, 3)
        if walkable(w, x, y):
            set_go(p, 'wander', x, y)
            return
    p['state'] = 'idle'


def _approach_tile(w, p, q):
    qx, qy = int(round(q['x'])), int(round(q['y']))
    cands = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        x, y = qx + dx, qy + dy
        if walkable(w, x, y):
            cands.append(((x - p['x']) ** 2 + (y - p['y']) ** 2, (x, y)))
    if cands:
        cands.sort()
        return cands[0][1]
    return qx, qy


def adjacent_walkable(w, x, y):
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        nx, ny = x + dx, y + dy
        if walkable(w, nx, ny):
            return [nx, ny]
    return None


def nearest_walkable(w, x, y, max_r=14):
    for r in range(0, max_r + 1):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if max(abs(dx), abs(dy)) != r:
                    continue
                nx, ny = x + dx, y + dy
                if walkable(w, nx, ny):
                    return [nx, ny]
    return None


# ----------------------------------------------------------------------------
# 社交 / 出生 / 死亡
# ----------------------------------------------------------------------------
def form_couple(w, a, b, d):
    a['partner'] = b['id']
    b['partner'] = a['id']
    fam = a.get('family', a['id'])
    old = b.get('family', b['id'])
    if old != fam:
        for q in w['people']:
            if q.get('family') == old:
                q['family'] = fam
    add_memory(a, d, f'我和{b["name"]}在营火边牵起了手。')
    add_memory(b, d, f'我和{a["name"]}在营火边牵起了手。')
    add_notice(w, 'couple', f'{a["name"]}与{b["name"]}在营火边牵起了手。', a['id'])
    if w.get('era') == 'oath':
        import oath
        oath.add_world_event(w, 'couple', f'{a["name"]}与{b["name"]}在营火边牵起了手。',
                             pids=[a['id'], b['id']])
    add_fx(w, 'hearts', a=a['id'], b=b['id'], life=14)
    mark_thought(a, '牵起了手')
    mark_thought(b, '牵起了手')


def social_day(w, d, rnd):
    alive = alive_people(w)
    for p in alive:
        if age_years(w, p) < 16:
            continue
        q = by_id(w, p.get('partner'))
        if not q or not q['alive'] or p['id'] > q['id']:
            continue
        if age_years(w, p) < 18 or age_years(w, q) < 18:
            continue
        if age_years(w, p) > 45 or age_years(w, q) > 45:
            continue
        legacy_on = 'legacy' in w
        oath_era = w.get('era') == 'oath'
        if legacy_on and oath_era:
            # 入世：每季一查、间隔更短，让 4 人小村能在几年内走到人口 6/8/10/12 的权柄门槛。
            minors = sum(age_years(w, a) < 16 for a in alive)
            if d % 30 or minors >= max(8, int(len(alive) * .55)) or len(alive) >= 40:
                continue
        elif legacy_on and (d%60 or sum(age_years(w,a)<16 for a in alive)>=max(6,len(alive)*.35) or len(alive)>=36+min(36,len(w['legacy']['fields']))):
            continue
        if not legacy_on and len(alive) >= max(16, int(w['stockpile']//10))+sum(8 if a['wonder'] else 4 for a in w.get('town',{}).get('sites',[]) if a['kind']=='民居' and a['hp']):
            continue
        gap = 90 if oath_era else 120
        if legacy_on and (not legacy.allowed(w,p,q) or p['sex']==q['sex'] or d-p.get('lastBirth',-999)<gap or d-q.get('lastBirth',-999)<gap or max(p['hunger'],q['hunger'])>45):continue
        step = 30 if oath_era else YEAR_DAYS
        birth_chance = ((.5 if oath_era else (.32 if len(alive)<24 else .19)) if legacy_on else .42)
        if d % step == 0 and rnd.random() < birth_chance:
            p['lastBirth']=q['lastBirth']=d
            child = spawn_child(w, p, q, d, rnd)
            if child:
                alive.append(child)
                add_notice(w, 'birth', f'{p["name"]}与{q["name"]}的孩子{child["name"]}出生了。', child['id'])
                add_fx(w, 'hearts', a=p['id'], b=child['id'], life=10)
                mark_thought(p, '孩子出生')
                mark_thought(q, '孩子出生')


def spawn_child(w, father, mother, d, rnd):
    used = {p['name'] for p in w['people']}
    parent = father if father['sex'] == 'm' else mother
    surname = parent['name'][0]
    import wild
    nm = wild.name(w,rnd,used,surname)
    pid = 'p' + str(_nid(w))
    sex = rnd.choice(['m', 'f'])
    if 'legacy' in w:
        balance=sum(1 if a['sex']=='m' else -1 for a in alive_people(w) if age_years(w,a)<20)
        if abs(balance)>=3 and rnd.random()<.8:sex='f' if balance>0 else 'm'
    traits = rnd.choice([
        ('安静', '不爱说话，喜欢坐在门槛上看河'),
        ('爱笑', '一点小事就能笑出声'),
        ('好奇', '什么都要凑过去看一看'),
        ('怕生', '见了生人就躲在大人身后'),
    ])
    p = _base_person(pid, nm, sex, d, rnd.randint(68, 86), traits[0], traits[1], '孩童',
                     round((father['x'] + mother['x']) / 2, 2), round((father['y'] + mother['y']) / 2, 2))
    p['parents']=[father['id'],mother['id']]
    p['faith'] = 15.0
    p['mood'] = '懵懂'
    p['family'] = father.get('family', father['id'])
    for q in w['people']:
        p['rel'][q['id']] = {'love': 0.0, 'trust': 0.0, 'hate': 0.0}
        q['rel'].setdefault(pid, {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
    p['rel'][father['id']] = {'love': 62.0, 'trust': 55.0, 'hate': 0.0}
    p['rel'][mother['id']] = {'love': 62.0, 'trust': 55.0, 'hate': 0.0}
    if 'legacy' in w:
        legacy.traits(w,p)
        if w['legacy']['kin']=='risk' and legacy.close(father,mother) and rnd.random()<.35:p['lifespan']//=2
    w['people'].append(p)
    if w.get('era') == 'oath':
        import oath
        oath.init_person(w, p)
    add_memory(father, d, f'我们的孩子{boy_girl(sex)}取名{nm}。')
    add_memory(mother, d, f'我们的孩子{boy_girl(sex)}取名{nm}。')
    return p


def boy_girl(sex):
    return '儿子' if sex == 'm' else '女儿'


def kill(w, p, d, cause, rnd=None,confirmed=False):
    import souls
    if not confirmed and max(p.get('shield',0),p.get('stoneUntil',0))>d:return
    if not p['alive'] or (not confirmed and souls.danger(w,p,cause)):return
    w['letters']=[e for e in w.get('letters',[]) if e['pid']!=p['id']]
    if (w.get('visit') or {}).get('id')==p['id']:
        w['visit']=None
        w['speed']=0
    p['epitaph']=f"{p['name']}，{p['job']}，终年{display_age(w,p)}岁。"+(p.get('decision') or p.get('plan') or (p['memory'][-1]['text'] if p['memory'] else '曾在河湾生活。'))
    import wild
    if p.get('beastKiller') or '反杀' in cause:add_fx(w,'击杀',tile=[p['x'],p['y']],life=10)
    wild.death(w,p)
    p.pop('slayer',None)
    p.pop('beastKiller',None)
    p['alive'] = False
    legacy.inherit(w,p)
    p['died_day'] = d
    p['cause'] = cause
    p['state'] = 'idle'
    p['task'] = None
    p['tx'] = p['ty'] = None
    p['with'] = None
    if p.get('prayer'):
        pr = next((x for x in w['prayers'] if x['id'] == p['prayer']), None)
        if pr and not pr['answered']:
            pr['expired'] = True
        p['prayer'] = None
    gx, gy = int(round(p['x'])), int(round(p['y']))
    grave = None
    for r in range(0, 6):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                x, y = gx + dx, gy + dy
                if 0 <= x < w['map']['w'] and 0 <= y < w['map']['h'] and _tiles(w)[y][x] in (0,2,11,12,13):
                    if not any(q.get('grave') == [x, y] for q in w['people']):
                        p['graveGround']=_tiles(w)[y][x]
                        _tiles(w)[y][x] = TILE['grave']
                        grave = [x, y]
                        break
            if grave:
                break
        if grave:
            break
    p['grave'] = grave
    age = display_age(w, p)
    add_memory(p, d, f'{cause}。')
    add_notice(w, 'death', f"{p['name']}{cause}，享年 {age} 岁。", p['id'])
    add_fx(w, 'death', a=p['id'], tile=grave, life=12)
    partner = by_id(w, p.get('partner'))
    if partner and partner['alive']:
        add_memory(partner, d, f'我送走了{p["name"]}。')
        partner['grief_until'] = d + 16
        partner['loss'] = partner.get('loss', 0) + 1
        partner['mood'] = '哀伤'
        partner['pray_cooldown'] = min(partner['pray_cooldown'], d + 1)
        mark_thought(partner, '失去了伴侣')
    for q in alive_people(w):
        rv = q['rel'].get(p['id'])
        if rv and rv['love'] >= 65 and q is not partner:
            add_memory(q, d, f'{p["name"]}不在了。心里空了一块。')
            q['grief_until'] = max(q['grief_until'], d + 8)
    if w.get('era') == 'oath':
        import oath
        oath.on_death(w, p, d, cause)


# ----------------------------------------------------------------------------
# 神迹（经游戏层确认后调用）
# ----------------------------------------------------------------------------
def release_twist(w,a):
    if not a.get('twists'):return
    previous=a['twists'].pop()
    a.setdefault('pastTwists',[]).append(previous)
    for pid,delta in previous.get('changes',{}).items():
        r=a['rel'].get(pid)
        if r:
            for key,amount in delta.items():
                r[key]=min(100,max(0,r[key]-amount))
    for k in ('choice','decision','avoid','echo','speech','impression'):
        a.pop(k,None)
    a.update(conflict=False,destined=None,thought='',thought_pending='',mood='平静',twist_day=0)
    a['mindRev']=a.get('mindRev',0)+1
    if a.get('with')==previous['target']:
        a.update(state='idle',task=None,tx=None,ty=None)
        a['with']=None
    w['fx']=[f for f in w['fx'] if not(f['kind']=='twist' and f['a']==a['id'])]
    w['encounters']=[e for e in w.get('encounters',[]) if e['a']!=a['id']]
    for pr,p in list(_open_prayer_records(w)):
        if p is a and pr['kind']=='conflict':answer_prayer(w,a)
    add_memory(a,w['day'],'那股牵着我走的力量消失了。曾经做过的事，我都记得。')
    mark_thought(a,'重获本心')


def apply_twist(w, a, b, layer, d, auto_answer=True):
    release_twist(w,a)
    a['mindRev']=a.get('mindRev',0)+1
    rv = a['rel'].setdefault(b['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
    a['conflict']=False
    a.pop('avoid',None)
    a.pop('decision',None)
    a.pop('impression',None)
    a['destined']=None
    old_partner = a.get('partner')
    before={pid:dict(r) for pid,r in a['rel'].items()}
    old_love=rv['love']
    rv['love'] = max(rv['love'], 95.0)
    if layer in ('憎恨','恐惧'):
        rv['love']=old_love
        if layer=='憎恨':rv['hate']=max(95,rv['hate'])
        a['avoid']=b['id']
        a['twists'].append(dict(target=b['id'],layer=layer,day=d,aware=True,
            changes={b['id']:{'hate':rv['hate']-before[b['id']]['hate']}}))
        line='我知道神改变了我的心。如今我对'+b['name']+'感到'+layer+'。'
        add_memory(a,d,line)
        mark_thought(a,line)
        add_fx(w,'twist',a=a['id'],b=b['id'],life=28)
        return
    if layer!='情感':rv['hate']=0.0
    if old_partner and old_partner != b['id'] and layer == '意志':
        old = by_id(w, old_partner)
        a['partner'] = None
        if old and old['partner'] == a['id']:
            import souls
            souls.record_split(a,old)
            old['partner'] = None
            ro = old['rel'].setdefault(a['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
            ro['love'] = max(12.0, ro['love'] - 50.0)
            ro['hate'] = min(100.0, ro['hate'] + 22.0)
            old['grief_until'] = d + 14
            old['loss'] = old.get('loss', 0) + 1
            old['heartbroken'] = d
            old['mood'] = '愕然'
            old['pray_cooldown'] = min(old['pray_cooldown'], d + 1)
            add_memory(old, d, f'{a["name"]}看我的眼神忽然变了。')
            add_notice(w, 'heartbreak', f'{old["name"]}怔在原地：{a["name"]}的眼里忽然没有TA了。', old['id'])
            mark_thought(old, '伴侣移情')
    if layer != '意志':
        a['choice']={'target':b['id'],'due':d+4,'layer':layer}
    else:
        a.pop('choice',None)
    a['twists'].append({'target': b['id'], 'layer': layer, 'day': d, 'aware': layer == '情感'})
    if layer == '情感':
        a['conflict'] = True
        a['twist_day'] = d
        a['faith'] = max(0.0, a['faith'] - 15)
        add_memory(a, d, f'我知道这份心动是被谁放进去的。可我管不住它——我总想着{b["name"]}。')
    elif layer == '意志':
        add_memory(a,d,f"我没法拒绝走向{b['name']}的命令。")
        a['destined']=b['id']
    elif layer == '认知':
        a['faith'] = min(100.0, a['faith'] + 5)
        add_memory(a, d, f'我忽然确信：从始至终，我爱的人都是{b["name"]}。')
    elif layer == '记忆':
        for oid, r in a['rel'].items():
            if oid != b['id']:
                r['love'] = min(r['love'], 18.0)
        add_memory(a, d, f'翻起旧日的记忆，每一页里站着的人都成了{b["name"]}。')
    elif layer == '因果':
        a['destined'] = b['id']
        add_memory(a, d, f'冥冥中有什么被系上了。无论我往哪走，都会遇见{b["name"]}。')
    else:
        for oid, r in a['rel'].items():
            if oid != b['id']:
                r['love'] = max(0.0, r['love'] * 0.25)
        add_memory(a, d, f'从今往后，“爱”这个字在我心里只指向{b["name"]}。')
    a['twists'][-1]['changes']={pid:{k:r[k]-before[pid][k] for k in ('love','hate')}
                                for pid,r in a['rel'].items() if r!=before[pid]}
    rb = b['rel'].setdefault(a['id'], {'love': 0.0, 'trust': 0.0, 'hate': 0.0})
    rb['love'] = min(100.0, rb['love'] + 8.0)
    rb['trust'] = max(0.0, rb['trust'] - 6.0)
    add_memory(b, d, f'{a["name"]}最近的目光，总落在我身上。')
    a['state'] = 'idle'
    a['task'] = None
    a['tx'] = a['ty'] = None
    a['with'] = None
    a['pray_cooldown'] = min(a['pray_cooldown'], d + 2)
    a['awe'] = a.get('awe', 0) + 1
    add_fx(w, 'twist', a=a['id'], b=b['id'], life=28)
    add_notice(w, 'miracle', f'你把{a["name"]}对{b["name"]}的爱，扭向了「{layer}」。', a['id'])
    mark_thought(a, f'被扭曲了{layer}')
    mark_thought(b, f'{a["name"]}的注视')
    # 若有人的求缘祈祷是“让 a 爱上自己”，此刻得到回应（入世由 oath 统一结算，不自动应验）
    import encounters
    wished=False
    if auto_answer and w.get('era') != 'oath':
        wished=any(owner==b and pr['kind']=='love' and pr.get('about')==a['id'] for pr,owner in _open_prayer_records(w))
        if wished:answer_prayer(w,b)
    encounters.twisted(w,a,b,layer,old_love,wished)


def do_resurrect(w, p, d):
    if 'inner' in w:
        for t in w['inner']['traces']:
            if t['host']==p['id']:t['state']='latent'
        import incarnation
        incarnation.resolve(w,p)
    p['alive'] = True
    link_resident(w,p)
    p['died_day'] = None
    p['cause'] = ''
    p['hunger'] = 15.0
    p['sick_until'] = 0
    p['faith'] = min(100.0, p['faith'] + 12)
    p['mood'] = '恍如隔世'
    p['state'] = 'idle'
    p['task'] = None
    p['tx'] = p['ty'] = None
    if p.get('prayer'):
        pr = next((x for x in w['prayers'] if x['id'] == p['prayer']), None)
        if pr and not pr['answered']:
            pr['expired'] = True
        p['prayer'] = None
    if p.get('grave'):
        gx, gy = p['grave']
        if tile_at(w, gx, gy) == TILE['grave']:
            _tiles(w)[gy][gx] = p.pop('graveGround',TILE['grass'])
        p['x'], p['y'] = float(gx), float(gy)
        p['grave'] = None
    add_memory(p, d, '我死了。然后我又回来了。')
    add_notice(w, 'miracle', f'坟土分开，{p["name"]}重新站了起来。', p['id'])
    add_fx(w, 'resurrect', a=p['id'], life=18)
    partner = by_id(w, p.get('partner'))
    if partner and partner['alive']:
        add_memory(partner, d, f'坟土动了……{p["name"]}回来了。')
        partner['mood'] = '又惊又怕'
        partner['grief_until'] = 0
        mark_thought(partner, '亡者归来')
        answer_kinds(w, ('grief',), family=p.get('family'))
    p['awe'] = p.get('awe', 0) + 1
    mark_thought(p, '复生')


def do_bless(w, p, ability, d):
    if ability == '长寿':
        p['lifespan'] = p.get('lifespan', 75) + 26
    if ability not in p['abilities']:
        p['abilities'].append(ability)
    p['ability_src'][ability] = '赐'
    p['faith'] = min(100.0, p['faith'] + 8)
    p['awe'] = p.get('awe', 0) + 1
    add_memory(p, d, f'我得到了一份不属于凡人的「{ability}」。')
    add_notice(w, 'miracle', f'你赐予{p["name"]}「{ability}」。', p['id'])
    add_fx(w, 'bless', a=p['id'], life=14)
    if ability == '医术':
        for q in alive_people(w):
            if is_sick(w, q):
                cure(w, q, d)
                answer_prayer(w, q)
    else:
        cure(w, p, d)
    answer_prayer(w, p)
    # 为家人的祈祷：同族中有人受赐，也算得到回应
    answer_kinds(w, ('family',), family=p.get('family'))
    mark_thought(p, f'得到赐福「{ability}」')


def do_harvest(w, d):
    w['stockpile'] = round(w['stockpile'] + 38, 1)
    for p in alive_people(w):
        p['faith'] = min(100.0, p['faith'] + 3)
    add_notice(w, 'miracle', '田里一夜之间结满了沉甸甸的穗子。')
    add_fx(w, 'harvest', tile=[camp(w)[0]+4,camp(w)[1]+0], life=16)
    add_fx(w, 'harvest', tile=[camp(w)[0]-3,camp(w)[1]+3], life=16)
    answer_hunger_prayers(w)


def do_rain(w, d):
    w['weather']['rain_until'] = d + 20
    w['weather']['last_rain'] = d
    w['stockpile'] = round(w['stockpile'] + 14, 1)
    for p in alive_people(w):
        p['faith'] = min(100.0, p['faith'] + 2)
        p['mood'] = '安宁'
        if is_sick(w, p):
            p['sick_until'] = max(d + 1, p['sick_until'] - 5)
    add_notice(w, 'miracle', '甘霖落下，干裂的土地重新变软。')
    add_fx(w, 'rain', life=2)
    answer_hunger_prayers(w)


def do_altar(w, tile, d):
    x, y = tile
    _tiles(w)[y][x] = TILE['altar']
    w['altars'].append({'x': x, 'y': y, 'day': d})
    for p in alive_people(w):
        p['faith'] = min(100.0, p['faith'] + 5)
        add_memory(p, d, '营地里忽然多了一座石祭坛。')
    add_notice(w, 'miracle', '一座石祭坛立了起来。人们开始学着向它低头。')
    add_fx(w, 'altar', tile=[x, y], life=18)


def do_disaster(w, kind, d, rnd=None):
    rnd = rnd or _daily_rng(w)
    alive = alive_people(w)
    if kind == '洪水':
        import town
        town.damage(w)
        w['weather']['flood_until'] = d + 12
        w['stockpile'] = round(w['stockpile'] * 0.45, 1)
        care = any('医术' in q['abilities'] or '静心' in q['abilities'] for q in alive)
        lost = []
        for q in alive[:]:
            if rnd.random() < (0.04 if not care else 0.015):
                kill(w, q, d, '被洪水卷走', rnd)
                if not q['alive']:lost.append(q['name'])
        for q in alive_people(w):
            q['mood'] = '惊惶'
            add_memory(q, d, '大水漫过了河岸，浪头几乎舔到营地。')
            q['pray_cooldown'] = min(q['pray_cooldown'], d + 1)
        text = '洪水漫过河岸，冲走了大半存粮。' + (f"{'、'.join(lost)}被卷进了浊流，再没有回来。" if lost else '')
        add_notice(w, 'disaster', text)
        add_fx(w, 'disaster', tile=[camp(w)[0]-8,camp(w)[1]+0], life=20)
    elif kind == '旱灾':
        w['weather']['drought_until'] = d + 18
        w['stockpile'] = max(0.0, round(w['stockpile'] - 25, 1))
        for q in alive_people(w):
            q['mood'] = '忧愁'
            add_memory(q, d, '日头毒得把田土晒裂了。')
            q['pray_cooldown'] = min(q['pray_cooldown'], d + 1)
        add_notice(w, 'disaster', '毒日头晒裂了田土，地里的收成折了大半。')
        add_fx(w, 'disaster', tile=[camp(w)[0]+4,camp(w)[1]+0], life=20)
    elif kind == '瘟疫':
        w['weather']['plague_until'] = d + 20
        pool = [] if d < w['weather'].get('ward_until', 0) else [q for q in alive if age_years(w, q) >= 8]
        rnd.shuffle(pool)
        sick = pool[:min(3, len(pool))]
        for q in sick:
            q['sick_until'] = d + 12
            q['mood'] = '病中'
            add_memory(q, d, '我忽然发起寒热，浑身没有力气。')
            q['pray_cooldown'] = min(q['pray_cooldown'], d + 1)
            mark_thought(q, '染上了瘟疫')
        names = '、'.join(q['name'] for q in sick)
        add_notice(w, 'disaster', f'营地里起了瘟疫，{names}染上了寒热。' if sick else '一场瘟疫擦着营地过去了。')
        add_fx(w, 'disaster', tile=[camp(w)[0], camp(w)[1]], life=25)


def do_terraform(w, shape, tile, d):
    cx, cy = tile
    t = _tiles(w)
    for y in range(max(0, cy - 1), min(w['map']['h'], cy + 2)):
        for x in range(max(0, cx - 1), min(w['map']['w'], cx + 2)):
            if shape == '拔山':
                t[y][x] = TILE['mountain']
            elif shape == '引水成湖':
                t[y][x] = TILE['water']
            else:
                if t[y][x] != TILE['water']:
                    t[y][x] = TILE['tree']
    w['altars'] = [a for a in w['altars'] if not (abs(a['x'] - cx) <= 1 and abs(a['y'] - cy) <= 1)]
    for q in w['people']:
        if q.get('grave') and abs(q['grave'][0] - cx) <= 1 and abs(q['grave'][1] - cy) <= 1:
            q['grave'] = None
    moved = []
    for q in alive_people(w):
        tx, ty = int(round(q['x'])), int(round(q['y']))
        if not walkable(w, tx, ty):
            spot = nearest_walkable(w, tx, ty)
            if spot:
                q['x'], q['y'] = float(spot[0]), float(spot[1])
                q['tx'] = q['ty'] = None
                q['state'] = 'idle'
                q['task'] = None
                q['with'] = None
                add_memory(q, d, '脚下的大地忽然变了模样。')
                moved.append(q['name'])
    refresh_forage(w)
    text = {'拔山': '你拔起一座山，重重按在大地上。',
            '引水成湖': '大地陷落，一汪湖水漫了上来。',
            '育林': '新树拔地而起，转眼长成了一片林子。'}[shape]
    if moved:
        text += f"{'、'.join(moved)}被逼退到了别处。"
    add_notice(w, 'miracle', text)
    add_fx(w, 'terra', tile=[cx, cy], life=22)


def apply_action(w, intent):
    d = w['day']
    action = intent['action']
    if action == 'twist_love':
        a, b = by_id(w, intent['person']), by_id(w, intent['target'])
        apply_twist(w, a, b, intent['layer'], d)
    elif action == 'resurrect':
        do_resurrect(w, by_id(w, intent['person']), d)
    elif action == 'bless':
        do_bless(w, by_id(w, intent['person']), intent['ability'], d)
    elif action == 'harvest':
        do_harvest(w, d)
    elif action == 'rain':
        do_rain(w, d)
    elif action == 'build_altar':
        do_altar(w, intent['tile'], d)
    elif action == 'disaster':
        import land
        land.record(w,intent)
    elif action == 'terraform':
        import land
        land.record(w,intent)
    else:
        raise ValueError('未知的权柄。')
    return True


# ----------------------------------------------------------------------------
# 选址
# ----------------------------------------------------------------------------
def altar_spot(w, place):
    cx, cy = camp(w)
    t = _tiles(w)
    occupied = {(a['x'], a['y']) for a in w['altars']}
    for p in w['people']:
        if p.get('grave'):
            occupied.add(tuple(p['grave']))

    def free(x, y):
        return 0 <= x < w['map']['w'] and 0 <= y < w['map']['h'] and t[y][x] == TILE['grass'] and (x, y) not in occupied

    cands = []
    for y in range(w["map"]["h"]):
        for x in range(w["map"]["w"]):
            if not free(x, y):
                continue
            dist = (x - cx) ** 2 + (y - cy) ** 2
            if place == '河边':
                near_water = any(0 <= x + dx < w['map']['w'] and 0 <= y + dy < w['map']['h'] and t[y + dy][x + dx] in (TILE['water'], TILE['sand'])
                                 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if near_water and abs(y - cy) <= 7 and x > 12:
                    cands.append((abs(y - cy) + abs(x - 14), (x, y)))
            elif place == '林边':
                near_tree = any(0 <= x + dx < w['map']['w'] and 0 <= y + dy < w['map']['h'] and t[y + dy][x + dx] == TILE['tree']
                                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if near_tree and dist <= 160:
                    cands.append((dist, (x, y)))
            else:
                if 12 <= dist <= 40:
                    cands.append((dist, (x, y)))
    if not cands:
        for y in range(w["map"]["h"]):
            for x in range(w["map"]["w"]):
                if free(x, y):
                    cands.append(((x - cx) ** 2 + (y - cy) ** 2, (x, y)))
    if not cands:
        return None
    cands.sort()
    return list(cands[0][1])


def tile_buildable(w, x, y):
    import town
    if town.taken(w,x,y):return False
    if not (0 <= x < w['map']['w'] and 0 <= y < w['map']['h']):
        return False
    t = tile_at(w, x, y)
    if t not in (0,2,4,5,11,12,13):
        return False
    if any(a['x'] == x and a['y'] == y for a in w['altars']):
        return False
    if any(p.get('grave') == [x, y] for p in w['people']):
        return False
    return True


def terraform_tile_ok(w, tile):
    if not (isinstance(tile, (list, tuple)) and len(tile) == 2 and all(type(v) is int for v in tile)):
        return False
    x, y = tile
    import town
    if town.taken(w,x,y,1):return False
    if not (1 <= x < w['map']['w'] - 1 and 1 <= y < w['map']['h'] - 1):
        return False
    if abs(x - camp(w)[0]) <= 1 and abs(y - camp(w)[1]) <= 1:
        return False
    return True


def shape_spot(w, place):
    """改天换地的默认落点（3×3 的中心），尽量避开营火。"""
    cx, cy = camp(w)
    t = _tiles(w)
    cands = []
    for y in range(1,w["map"]["h"]-1):
        for x in range(1,w["map"]["w"]-1):
            if abs(x - cx) <= 1 and abs(y - cy) <= 1:
                continue
            if abs(x - cx) > 10 or abs(y - cy) > 8:
                continue
            dist = (x - cx) ** 2 + (y - cy) ** 2
            if place == '河边':
                near_water = any(0 <= x + dx < w['map']['w'] and 0 <= y + dy < w['map']['h'] and t[y + dy][x + dx] in (TILE['water'], TILE['sand'])
                                 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if near_water and x > 12:
                    cands.append((abs(y - cy) + abs(x - 14), (x, y)))
            elif place == '林边':
                near_tree = any(0 <= x + dx < w['map']['w'] and 0 <= y + dy < w['map']['h'] and t[y + dy][x + dx] == TILE['tree']
                                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if near_tree and dist <= 140:
                    cands.append((dist, (x, y)))
            else:
                if 9 <= dist <= 28:
                    cands.append((dist, (x, y)))
    if not cands:
        for y in range(3, w['map']['h'] - 3):
            for x in range(3, w['map']['w'] - 3):
                if abs(x - cx) > 2 or abs(y - cy) > 2:
                    cands.append(((x - cx) ** 2 + (y - cy) ** 2, (x, y)))
    if not cands:
        return None
    cands.sort()
    return list(cands[0][1])


# ----------------------------------------------------------------------------
# 蒸汽造物与职业发展
# ----------------------------------------------------------------------------
def has_invention(w, key):
    return any(x['key'] == key for x in w.get('steam', {}).get('inventions', []))


def steam_rate(w):
    rate = 0.0
    for p in alive_people(w):
        if age_years(w, p) < 16:
            continue
        job = p.get('job', '')
        ab = p.get('abilities', [])
        if '金石手' in ab or '巧手' in ab:
            rate += 0.25
        elif job == '工匠':
            rate += 0.25
        elif job == '木匠':
            rate += 0.18
        elif job == '抄书人':
            rate += 0.14
        elif job == '史学家':
            rate += 0.12
        elif job == '神学家':
            rate += 0.06
        if '先知' in ab:
            rate += 0.10
    return round(rate, 3)


def faith_bonus(w):
    bonus = 0.0
    if has_invention(w, '灯'):
        bonus += 0.3
    for p in alive_people(w):
        job = p.get('job', '')
        ab = p.get('abilities', [])
        if job == '神学家':
            bonus += 0.1
        if '通感' in ab:
            bonus += 0.08
        if '灵视' in ab:
            bonus += 0.08
        if '先知' in ab:
            bonus += 0.05
        if '静心' in ab:
            bonus += 0.05
    return round(bonus, 3)


def river_bank_tile(w):
    t = _tiles(w)
    cy = camp(w)[1]
    for x in range(max(1,camp(w)[0]-10),camp(w)[0]):
        for y in (cy, cy + 1, cy - 1):
            if 0 <= y < w['map']['h'] and t[y][x] in (TILE['grass'], TILE['sand']) and tile_at(w, x - 1, y) in (TILE['water'], TILE['sand']):
                return [x, y]
    return [camp(w)[0]-5, camp(w)[1]]


def check_inventions(w, d, rnd):
    steam = w['steam']
    while len(steam['inventions']) < len(STEAM):
        spec = STEAM[len(steam['inventions'])]
        if steam['insight'] < spec['need']:
            break
        pool = [p for p in alive_people(w) if age_years(w, p) >= 16]
        inventor = next((p for p in pool if '金石手' in p['abilities']), None)
        if not inventor:
            inventor = next((p for p in pool if '巧手' in p['abilities']), None)
        if not inventor:
            inventor = next((p for p in pool if p.get('job') in ('工匠', '木匠')), None)
        if not inventor and pool:
            inventor = max(pool, key=lambda p: p['faith'])
        tile = {'水车': river_bank_tile(w), '灯': [camp(w)[0]+1, camp(w)[1]-2], '织机': [camp(w)[0]+2,camp(w)[1]+1]}[spec['key']]
        rec = {'key': spec['key'], 'name': spec['name'], 'day': d,
               'inventor': inventor['name'] if inventor else '无名的匠人', 'tile': tile,
               'desc': spec['desc']}
        steam['inventions'].append(rec)
        if inventor:
            add_memory(inventor, d, f'我和几个人琢磨出了「{spec["name"]}」。')
            inventor['awe'] = inventor.get('awe', 0) + 1
            if inventor.get('job') in ('木匠',):
                inventor['job'] = '工匠'
            if inventor.get('job') == '孩童':
                inventor['job'] = '工匠'
            if '巧手' not in inventor['abilities'] and '金石手' not in inventor['abilities']:
                inventor['abilities'].append('巧手')
                inventor['ability_src']['巧手'] = '悟'
                add_memory(inventor, d, '敲打摸索了这么久，我的手忽然像自己知道该往哪里落。')
                add_notice(w, 'awaken', f"{inventor['name']}在敲打中自己悟出了「巧手」。", inventor['id'])
                mark_thought(inventor, '自悟了巧手')
        add_notice(w, 'tech', f"{rec['inventor']}造出了「{spec['name']}」。{spec['desc']}", inventor['id'] if inventor else None)


def development(w, d, rnd):
    alive = alive_people(w)
    # 职业与自悟：每 30 天考察一次
    if d % 30 == 0:
        for p in alive:
            if age_years(w, p) < 16:
                continue
            ab = p['abilities']
            job = p.get('job', '')
            # 抄书人 → 史学家
            if job == '抄书人' and d >= 55 and rnd.random() < 0.8:
                p['job'] = '史学家'
                add_memory(p, d, '我把这些年亲历的事一件件记在竹简上，成了营地里的史学家。')
                add_notice(w, 'vocation', f"{p['name']}开始为营地记史，成了第一位史学家。", p['id'])
                mark_thought(p, '成了史学家')
                continue
            # 信徒 → 神学家 + 自悟灵视
            if job not in ('神学家','史学家','矿工','伐木工') and sum(q['job']=='神学家' for q in alive)<max(1,len(alive)//6) and d >= 40 and (
                    (p['faith'] >= 55 and p.get('awe', 0) >= 2) or (p['faith'] >= 70 and p.get('awe', 0) >= 1) or p['faith'] >= 85):
                if '灵视' not in ab and rnd.random() < 0.65:
                    p['abilities'].append('灵视')
                    p['ability_src']['灵视'] = '悟'
                    p['job'] = '神学家'
                    add_memory(p, d, '我在长久的祈祷里睁开眼，看见了常人看不见的东西。')
                    add_notice(w, 'awaken', f"{p['name']}在长久的祈祷中自己悟出了「灵视」，成了营地里的神学家。", p['id'])
                    mark_thought(p, '自悟了灵视')
            # 经历过离别的人 → 静心
            if ('静心' not in ab and '通感' not in ab and p.get('loss', 0) >= 1
                    and p.get('grief_until', 0) < d and d >= 30 and rnd.random() < 0.35):
                p['abilities'].append('静心')
                p['ability_src']['静心'] = '悟'
                add_memory(p, d, '失去过、也熬过来之后，我心里忽然安静了。')
                add_notice(w, 'awaken', f"{p['name']}在失去之后安静下来，自己悟出了「静心」。", p['id'])
                mark_thought(p, '自悟了静心')
    # 史学家的记录
    for p in alive:
        if p.get('job') == '史学家' and d - p.get('last_write', 0) >= 70 and d - p.get('last_write', 0) != 0:
            notable = next((n for n in reversed(w['notices'])
                            if p.get('last_write', 0) < n['day'] <= d and n['kind'] in (
                                'hardship',
                                'miracle', 'death', 'birth', 'disaster', 'tech', 'vocation', 'awaken', 'answer', 'faith', 'history')
                            and n['kind'] not in ('history',) and '史学家' not in n['text']), None)
            if notable:
                add_notice(w, 'history', f"史学家{p['name']}记下：「{notable['text']}」", p['id'])
                add_memory(p, d, f'我把「{notable["text"]}」记进了竹简。')
                p['faith'] = min(100.0, p['faith'] + 2)
            p['last_write'] = d
        if p.get('job') == '神学家' and d - p.get('last_preach', 0) >= 65 and p.get('last_preach', 0) != 0 or (
                p.get('job') == '神学家' and p.get('last_preach', 0) == 0 and d >= 50):
            if p.get('last_preach', 0) == 0:
                p['last_preach'] = d
            if w['script'].get('hardship') and not p.get('told_rain'):
                line='那年雨水浸透粮仓，是主教我们懂得分粮。主从未抛弃河湾。'
                p['told_rain']=True
            elif any(q.get('twists') for q in alive):
                line = '爱与执念，都是人心里最深的试炼。'
            elif d < w['weather'].get('drought_until', 0) or d < w['weather'].get('flood_until', 0) or d < w['weather'].get('plague_until', 0):
                line = '天灾降下时，人该问的不是为何是我，而是如何活下去。'
            elif w['steam']['inventions']:
                line = '人造的机器也会吐息，造物者看我们，是否也像我们看机器？'
            else:
                line = '我们看见的每一次日出，都不是理所应当。'
            add_notice(w, 'faith', f"神学家{p['name']}说：「{line}」营地里的人听了，心里安稳了些。", p['id'])
            add_memory(p, d, f'我把这句话讲给乡人听：「{line}」')
            for q in alive:
                q['faith'] = min(100.0, q['faith'] + 2)
            p['last_preach'] = d
            mark_thought(p, '讲了一段道理')


# ----------------------------------------------------------------------------
# 本地心语
# ----------------------------------------------------------------------------
def mood_of(w, p, d):
    if p['state'] == 'pray' or p.get('prayer'):
        return '恳切'
    if is_sick(w, p):
        return '病中'
    if p.get('echo') and d-p['echo']['day']<8:return p['echo']['mood']
    if p.get('conflict') and d - p.get('twist_day', 0) < 15:
        return '爱与恨纠缠'
    if p['hunger'] >= 60:
        return '饥饿难耐'
    if p.get('grief_until', 0) >= d:
        return '哀伤'
    if p.get('twists'):
        layer = p['twists'][-1]['layer']
        return {'憎恨':'愤懑','恐惧':'不安','意志':'身不由己','情感': '心神不宁', '认知': '笃定', '记忆': '恍惚', '因果': '频频出神', '概念': '只念一人'}[layer]
    if p['partner']:
        return '安稳'
    if age_years(w, p) < 16:
        return '懵懂'
    return '平静'


def local_thought(w, p):
    if p.get('impression') and w['day']-p.get('impressionDay',-99)<10:
        return {'mood':'犹豫','thought':p['impression']}
    if p.get('echo') and w['day']-p['echo']['day']<8:
        return {'mood':p['echo']['mood'],'thought':p['echo']['line']}
    d = w['day']
    tw = p['twists'][-1] if p.get('twists') else None
    target = by_id(w, tw['target']) if tw else None
    if tw and target:
        layer = tw['layer']
        if layer in ('恐惧','憎恨'):
            line = f'为什么一见到{target["name"]}就感到{layer}？我还记得从前。'
        elif layer == '情感':
            line = f'心跳不听我的话。我一闭上眼就看见{target["name"]}。可我知道，这份心动不是我自己长出来的。'
        elif layer == '认知':
            line = f'我以前怎么会以为那是别人呢？从很早很早以前，我心里的人就只有{target["name"]}。'
        elif layer == '记忆':
            line = f'我翻来覆去地想从前，可每一段旧事里，站在我身边的人，不知什么时候都变成了{target["name"]}。'
        elif layer == '因果':
            line = f'今天又遇见{target["name"]}了。我明明走了另一条路——可我还是遇见了TA。'
        else:
            line = f'如今听人说起“爱”这个字，我心里只浮得起一张脸：{target["name"]}。'
        return {'mood': mood_of(w, p, d), 'thought': line}
    if p['prayer']:
        return {'mood': '恳切', 'thought': '我跪在这里，心里翻来覆去只有一句话——要是真的有人听得见，就好了。'}
    if is_sick(w, p):
        return {'mood': '病中', 'thought': '身上忽冷忽热，连抬手的力气都没有。要是能好起来，我愿意去祠前磕三个头。'}
    if p['hunger'] >= 60:
        return {'mood': '饥饿难耐', 'thought': '胃里空得发慌。明天去林子里，得多摘一些果子回来。'}
    if p.get('grief_until', 0) >= d:
        return {'mood': '哀伤', 'thought': '我总以为下一刻还能听见TA的声音。'}
    job = p.get('job', '')
    if job == '工匠' and w['steam']['inventions']:
        inv = w['steam']['inventions'][-1]['name']
        return {'mood': '专注', 'thought': f'{inv}的齿轮还差半圈咬合。听它转起来的声音，比什么道理都让人踏实。'}
    if job == '神学家':
        return {'mood': '平静', 'thought': '天上的那位或许并不急着回答。可祂留下了问题，让我们一代代想下去。'}
    if job == '史学家':
        return {'mood': '专注', 'thought': '今天的事也要记下来。免得许多年后，再没有人记得我们怎样活过。'}
    partner = by_id(w, p.get('partner')) if p.get('partner') else None
    if partner and partner['alive']:
        return {'mood': '安稳', 'thought': f'{partner["name"]}今天也在旁边。只要一抬头能看见TA，日子就还过得下去。'}
    if age_years(w, p) < 16:
        return {'mood': '懵懂', 'thought': '大人们总在忙。等再长高一点，我也要学着做点什么。'}
    if p['faith'] >= 60:
        return {'mood': '平静', 'thought': '火堆的光摇摇晃晃。我忽然想，要是天上真有谁看着我们，会怎么看呢？'}
    return {'mood': '平静', 'thought': '河湾的日子不长不短，今天和昨天差不多，也没什么不好。'}


# ----------------------------------------------------------------------------
# 对外快照
# ----------------------------------------------------------------------------
def activity_text(w, p):
    if p.get('duty') and p['alive']:return p['duty']
    if (w.get('logging') or {}).get('pid')==p['id']:
        return '正在砍树' if 'swing' in w['logging'] else '去林边伐木'
    st = p['state']
    task = p.get('task')
    if st == 'pray':
        return '正跪在地上祈祷'
    if is_sick(w, p):
        return '正发着寒热，蜷在火边休息'
    if st == 'acting' and task == 'forage':
        return '正在林边采摘、拾柴'
    if st == 'acting' and task in ('chat', 'partner'):
        q = by_id(w, p.get('with'))
        return f"正和{q['name']}说话" if q else '正与人说话'
    if st == 'acting' and task == 'altar':
        return '在祭坛前低头默念'
    if st == 'forage':
        return '正走向林边采摘'
    if st in ('chat', 'partner'):
        q = by_id(w, p.get('with'))
        return f"正朝{q['name']}走去" if q else '正在散步'
    if st == 'altar':
        return '正朝祭坛走去'
    if st == 'wander':
        return '在营地附近散步'
    return '站在营地边出神'


def person_view(w, p, index=None):
    if w.get('era') == 'oath':
        import oath
        return oath.person_view(w, p)
    import souls
    alive = p['alive']
    partner = by_id(w, p['partner']) if p.get('partner') else None
    rels = []
    for oid, rv in p['rel'].items():
        q = index.get(oid) if index else by_id(w, oid)
        if index and len(index)>100 and not any(rv.values()) and oid!=p['partner']:continue
        if not q:
            continue
        rels.append({'pid': oid, 'name': q['name'], 'love': round(rv['love'], 0), 'trust': round(rv['trust'], 0),
                     'hate': round(rv['hate'], 0), 'partner': p.get('partner') == oid, 'alive': q['alive']})
    rels.sort(key=lambda r: (-r['love'], r['pid']))
    twists = []
    for tw in p.get('twists', []):
        q = by_id(w, tw['target'])
        if q:
            twists.append({'target': tw['target'], 'targetName': q['name'], 'layer': tw['layer'],
                           'aware': tw['aware'], 'day': tw['day']})
    pr = None
    if p.get('prayer'):
        found = next((x for x in w['prayers'] if x['id'] == p['prayer'] and not x['answered'] and not x['expired']), None)
        if found:
            pr = {'id': found['id'], 'summary':prayer_summary(w,p,found), 'text': found['text'], 'day': found['day'],
                  'kind': found.get('kind', 'peace'), 'kindLabel': PRAYER_LABEL.get(found.get('kind', 'peace'), '心愿')}
    sick_until = p.get('sick_until', 0)
    return {
        'id': p['id'], 'name': p['name'], 'sex': p['sex'], 'alive': alive,
        'x': p['x'], 'y': p['y'], 'age': display_age(w, p),
        'heritage':legacy.profile(w,p),'mandate':p.get('mandate',''),
        'isChild': age_years(w, p) < 16,
        'traits': p['traits'], 'job': p.get('job', ''), 'mood': p['mood'],
        'hunger': round(p['hunger'], 0), 'faith': round(p['faith'], 0),
        'state': p['state'], 'activity': activity_text(w, p),'militia':p.get('militia'),'duty':p.get('duty'),'defeats':p.get('defeats',0),
        'partner': p['partner'] if partner and partner['alive'] else None,
        'partnerName': partner['name'] if partner and partner['alive'] else None,
        'watched': p['watched'],
        'abilities': p.get('abilities', []),
        'abilitySrc': p.get('ability_src', {}),
        'beastLore':p.get('beastLore',[]),'meatDays':p.get('meatDays',0),'madUntil':p.get('madUntil',0),'pathElement':p.get('pathElement'),'familyText':souls.family(w,p),'ideas':p.get('ideas',[]),'shield':p.get('shield',0),'plan':p.get('plan'),'awareWatch':p.get('awareWatch'),'epitaph':p.get('epitaph'),'mined':p.get('mined',0),
        'cuts':p.get('cuts',0),'speech':p.get('speech'), 'echo':p.get('echo'),
        'twists': twists, 'rel': rels,
        'memory': p['memory'][-8:],
        'thought': p['thought'], 'thoughtSrc': p['thought_src'], 'thoughtDay': p['thought_day'],
        'prayer': pr, 'prayerCount': p.get('prayer_count', 0),
        'sick': bool(alive and sick_until > w['day']),
        'sickDays': max(0, sick_until - w['day']) if alive and sick_until > w['day'] else 0,
        'diedDay': p['died_day'], 'cause': p.get('cause', ''),
        'grave': p.get('grave'),
    }


def prayer_entries(w):
    if w.get('era') == 'oath':
        import oath
        return oath.prayer_entries(w)
    out = []
    for pr, p in _open_prayer_records(w):
        kind = pr.get('kind', 'peace')
        pain = PRAYER_PAIN.get(kind, 20)
        if kind == 'food':
            pain += min(30.0, p['hunger'] * 0.35)
        if kind == 'family' and w['stockpile'] < len(alive_people(w)) * 4:
            pain += 12
        if is_sick(w, p):
            pain += 10
        pain += min(24, p.get('prayer_count', 1) * 4)
        out.append({'id': pr['id'], 'summary':prayer_summary(w,p,pr), 'pid': p['id'], 'name': p['name'], 'text': pr['text'], 'day': pr['day'],
                    'kind': kind, 'kindLabel': PRAYER_LABEL.get(kind, '心愿'),
                    'watched': p['watched'], 'pain': round(min(120.0, pain)),
                    'count': p.get('prayer_count', 1),
                    'resonance':pr.get('resonance',0),'expiresIn': max(0, PRAYER_EXPIRE+pr.get('resonance',0)*2 - (w['day'] - pr['day']))})
    # 被注视者的祈祷排在最前；其余按痛苦程度与许愿频率
    out.sort(key=lambda x: (0 if x['watched'] else 1, -x['resonance'], -x['pain'], x['day']))
    return out


def snapshot(w):
    index={p['id']:p for p in w['people']}
    import town
    weather = w.get('weather', {})
    steam = w.get('steam', {'insight': 0, 'inventions': []})
    inv_names = {x['key'] for x in steam.get('inventions', [])}
    next_spec = next((s for s in STEAM if s['key'] not in inv_names), None)
    snap = {
        'legacy':legacy.summary(w),
        'returnNews':w.get('returnNews'),'wild':__import__('wild').init(w),'town':town.view(w),'danger':w.get('danger',[]),'letters':[e for e in w.get('letters',[]) if e['kind'] not in ('荐','大事')],
        'highlights':[e for e in w.get('letters',[]) if e['kind'] in ('荐','大事') and not e.get('topic','').startswith('愿')],
        'visit':w.get('visit'), 'origin':w.get('origin','create'), 'sleepers':[{'id':p['id'],'name':p['name']} for p in w.get('sleepers',[])],
        'day': w['day'], 'year': 1 + (w['day'] - 1) // YEAR_DAYS,
        'dayOfYear': 1 + (w['day'] - 1) % YEAR_DAYS,
        'speed': w['speed'], 'mode': w['mode'],
        'faith': round(w['faith_pool'], 1), 'faithRate': round(w.get('faith_rate', 0), 2),
        'stockpile': round(w['stockpile'], 1),
        'map': w['map'],
        'altars': w['altars'],
        'weather': {'rain_until': weather.get('rain_until', 0),
                    'flood_until': weather.get('flood_until', 0),
                    'drought_until': weather.get('drought_until', 0),
                    'plague_until': weather.get('plague_until', 0)},
        'steam': {'insight': round(steam.get('insight', 0.0), 1),
                  'rate': steam_rate(w) if not w.get('legacy') or w['legacy']['progress']>=200*w['legacy']['pace'] else 0,
                  'inventions': steam.get('inventions', []),
                  'next': ({'name': next_spec['name'], 'need': next_spec['need'], 'desc': next_spec['desc']}
                           if next_spec else None)},
        'people': [person_view(w, p,index) for p in w['people']],
        'silent':w.get('silent',False),'prayers': prayer_entries(w),
        'notices': w['notices'][-12:],
        'fx': [f for f in w['fx'] if f['until'] >= w['day']],
    }
    if w.get('era') == 'oath':
        import oath
        snap['era'] = 'oath'
        snap['oldFaith'] = False
        snap['letters'] = []
        snap['highlights'] = []
        snap['prayers'] = oath.prayer_entries(w)
        # 入世只播与人和神有关的事；兽史/开智/场景等旧系统通知不再刷屏。
        snap['notices'] = [n for n in w['notices']
                           if n.get('kind') in OATH_NOTICE_KINDS][-12:]
        snap['oath'] = oath.snapshot_info(w)
    else:
        snap['era'] = None
        snap['oldFaith'] = w.get('mode') == 'faith'
    return snap


def context_for_ai(w):
    people = []
    for p in w['people']:
        people.append({
            'name': p['name'], 'alive': p['alive'], 'age': display_age(w, p),
            'job': p.get('job', ''), 'partner': partner_name(w, p), 'trait': p['traits']['label'],
            'abilities': p.get('abilities', []), 'hunger': int(p['hunger']), 'faith': int(p['faith']),
            'mood': p['mood'], 'watched': p['watched'], 'sick': is_sick(w, p),
            'twists': [{'target': (by_id(w, t['target']) or {}).get('name', '?'), 'layer': t['layer'], 'aware': t['aware']}
                       for t in p.get('twists', [])],
            'relationships': [{'name': by_id(w, oid)['name'], 'love': int(rv['love']), 'trust': int(rv['trust']),
                               'hate': int(rv['hate'])}
                              for oid, rv in p['rel'].items() if by_id(w, oid)],
            'memory': [m['text'] for m in p['memory'][-4:]],
        })
    return {
        'day': w['day'], 'stockpile': w['stockpile'],
        'altars': [{'x': a['x'], 'y': a['y']} for a in w['altars']],
        'inventions': [x['name'] for x in w.get('steam', {}).get('inventions', [])],
        'people': people,
    }
