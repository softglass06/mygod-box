"""神谕的意图：权柄表、本地解析兜底、追问、预览与落言。"""
import re
import world

ACTIONS = {
    'twist_love': {'label': '扭曲情感', 'cost': 15, 'channel': '私心'},
    'resurrect': {'label': '召回亡者', 'cost': 30, 'channel': '神迹'},
    'build_altar': {'label': '筑立祭坛', 'cost': 10, 'channel': '神迹'},
    'bless': {'label': '赐福', 'cost': 8, 'channel': '神迹'},
    'dream': {'label': '托梦', 'cost': 3, 'channel': '神谕'},
    'harvest': {'label': '丰收', 'cost': 12, 'channel': '神迹'},
    'rain': {'label': '甘霖', 'cost': 10, 'channel': '神迹'},
    'disaster': {'label': '天灾', 'costs': {'洪水': 25, '旱灾': 18, '瘟疫': 28}, 'channel': '天灾'},
    'terraform': {'label': '改天换地', 'costs': {'拔山': 20, '引水成湖': 15, '育林': 8}, 'channel': '改天换地'},
}
FIELDS = {
    'twist_love': ['person', 'target', 'layer'],
    'resurrect': ['person'],
    'build_altar': ['place'],
    'bless': ['person', 'ability'],
    'dream': ['person', 'message'],
    'harvest': [],
    'rain': [],
    'disaster': ['disaster'],
    'terraform': ['shape', 'place'],
}
HINTS = ('当前可用：扭曲情感、召回亡者、筑立祭坛、赐福（长寿/丰产/医术/先知/通感/金石手）、托梦、丰收、甘霖、'
         '天灾（洪水/旱灾/瘟疫）、改天换地（拔山/引水成湖/育林）。')


def action_cost(intent):
    spec = ACTIONS[intent['action']]
    if 'costs' in spec:
        key = intent.get('disaster') if intent['action'] == 'disaster' else intent.get('shape')
        return spec['costs'].get(key, min(spec['costs'].values()))
    return spec.get('cost', 0)


class Reject(ValueError):
    pass


def clean_text(text):
    if not isinstance(text, str) or not text.strip():
        raise Reject('写下你想让世界发生的事。')
    text = text.strip()
    if len(text) > 200:
        raise Reject('一句话最多 200 字。')
    return text


def unknown(note=''):
    return {'action': 'unknown', 'note': note.strip() or ('这句话还没有对应的权柄。' + HINTS)}


def resolve_person(w, val):
    if val is None:
        return None
    if isinstance(val, int):
        val = str(val)
    if not isinstance(val, str):
        return None
    val = val.strip()
    if not val:
        return None
    for p in w['people']:
        if p['id'] == val or p['name'] == val:
            return p['id']
    return None


def normalize(w, raw):
    """把 AI 或前端给的原始字段收拢成内部意图。未知动作返回 unknown。"""
    if not isinstance(raw, dict):
        return unknown()
    action = str(raw.get('action') or '').strip()
    if action == 'unknown' or action not in ACTIONS:
        return unknown(str(raw.get('note') or ''))
    out = {'action': action}
    if action in ('twist_love', 'resurrect', 'bless', 'dream'):
        out['person'] = resolve_person(w, raw.get('person'))
    if action == 'twist_love':
        out['target'] = resolve_person(w, raw.get('target'))
        layer = str(raw.get('layer') or '').strip().replace('层', '').strip()
        out['layer'] = layer if layer in world.LAYERS else None
    if action == 'bless':
        ab = str(raw.get('ability') or '').strip()
        out['ability'] = None
        for k in world.ABILITIES:
            if ab and (k in ab or ab in k):
                out['ability'] = k
    if action == 'dream':
        msg = raw.get('message')
        out['message'] = str(msg).strip()[:80] if isinstance(msg, str) and msg.strip() else None
    if action in ('build_altar', 'terraform'):
        place = str(raw.get('place') or '').strip()
        if '河' in place:
            out['place'] = '河边'
        elif '林' in place or '树' in place:
            out['place'] = '林边'
        elif '营' in place or '火' in place or '旁' in place:
            out['place'] = '营地旁'
        else:
            out['place'] = None
        tile = raw.get('tile')
        if isinstance(tile, (list, tuple)) and len(tile) == 2 and all(type(v) is int for v in tile):
            out['tile'] = [tile[0], tile[1]]
    if action == 'disaster':
        dis = str(raw.get('disaster') or '').strip()
        out['disaster'] = None
        for k in world.DISASTERS:
            if dis and (k in dis or dis in k):
                out['disaster'] = k
        if out['disaster'] is None:
            if '水' in dis:
                out['disaster'] = '洪水'
            elif '旱' in dis or '干' in dis:
                out['disaster'] = '旱灾'
            elif '疫' in dis or '病' in dis:
                out['disaster'] = '瘟疫'
    if action == 'terraform':
        sh = str(raw.get('shape') or '').strip()
        out['shape'] = None
        if sh:
            if '山' in sh:
                out['shape'] = '拔山'
            elif '水' in sh or '湖' in sh or '河' in sh:
                out['shape'] = '引水成湖'
            elif '林' in sh or '树' in sh:
                out['shape'] = '育林'
    return out


# ----------------------------------------------------------------------------
# 本地解析（AI 未配置或调用失败时使用）
# ----------------------------------------------------------------------------
PREFIX = re.compile(r'^(?:神说|我说|我命|我要)[，,：:\s]*')


def local_parse(w, text):
    t = PREFIX.sub('', text.strip()).strip().strip('。！!')
    t = re.sub(r'\s+', '', t)
    names = [p['name'] for p in w['people']]
    layer = next((l for l in world.LAYERS if l in t), None)

    def found_in(s):
        hits = [n for n in names if n and n in s]
        hits.sort(key=len, reverse=True)
        return hits

    # 扭曲情感
    m = re.search(r'(?:让|使|令)([^，。,\s]{1,8}?)(?:立刻|马上|突然|从此|疯狂地|不可救药地|深深地)?(?:爱上|喜欢上|迷上|恋上)([^，。,\s]{0,8})', t)
    m2 = re.search(r'扭曲(.{1,6}?)(?:对(.{1,6}?)的)?(?:爱|感情|情感|想法|心)', t)
    m3 = re.search(r'(?:让|使|令)([^，。,\s]{1,8}?)(?:移情别恋|变心)', t)
    if m or m2 or m3:
        person = target = None
        if m:
            a, b = m.group(1), m.group(2)
            ha = found_in(a)
            if ha:
                person = ha[0]
            hb = found_in(b)
            if hb:
                cand = next((n for n in hb if n != person), None)
                if cand:
                    target = cand
        elif m2:
            a, b = m2.group(1), m2.group(2) or ''
            ha, hb = found_in(a), found_in(b)
            if ha:
                person = ha[0]
            if hb:
                cand = next((n for n in hb if n != person), None)
                if cand:
                    target = cand
        else:
            ha = found_in(m3.group(1))
            if ha:
                person = ha[0]
        if person or target or m or m3:
            return {'action': 'twist_love', 'person': person, 'target': target, 'layer': layer}

    # 召回亡者
    if any(k in t for k in ('复活', '复生', '召回', '回到人间', '还阳', '唤回')):
        hits = found_in(t)
        return {'action': 'resurrect', 'person': hits[0] if hits else None}

    # 筑立祭坛
    if ('祭坛' in t or '神坛' in t or '圣坛' in t) and any(k in t for k in ('建', '造', '立', '修', '筑', '放')):
        place = None
        if '河' in t:
            place = '河边'
        elif '林' in t or '树' in t:
            place = '林边'
        elif '营' in t or '火' in t or '旁' in t or '附近' in t:
            place = '营地旁'
        return {'action': 'build_altar', 'place': place}

    # 托梦
    if '托梦' in t:
        msg = None
        mm = re.search(r'[：:，,](.+)$', t)
        if mm:
            msg = mm.group(1).strip('「」“”"\'')
        else:
            mm = re.search(r'(?:说|告诉[他她]?)(.+)$', t)
            if mm:
                msg = mm.group(1).strip('「」“”"\'')
        hits = found_in(t)
        person = None
        mm2 = re.search(r'(?:托梦给|给|向|为|对)?([^，。：:\s]{0,6}?)托梦', t)
        if mm2:
            h2 = found_in(mm2.group(1))
            if h2:
                person = h2[0]
        if person is None and len(hits) == 1:
            person = hits[0]
        return {'action': 'dream', 'person': person, 'message': msg}

    # 赐福
    ab = None
    for k, words in (('长寿', ('长寿', '长生', '长命', '延寿', '寿数')),
                     ('丰产', ('丰产', '富足', '谷神')),
                     ('医术', ('医术', '治愈', '治病', '医者')),
                     ('先知', ('先知', '预知', '预见')),
                     ('通感', ('通感', '共情', '感同身受')),
                     ('金石手', ('金石手', '点石成金', '神匠之手'))):
        if any(x in t for x in words):
            ab = k
            break
    if ab and any(x in t for x in ('赐', '赋予', '给', '让', '保佑', '祝福', '使')):
        hits = found_in(t)
        return {'action': 'bless', 'person': hits[0] if len(hits) == 1 else None, 'ability': ab}

    # 改天换地
    shape = None
    if any(x in t for x in ('拔山', '造山', '移山', '起山', '堆山', '垒山')):
        shape = '拔山'
    elif any(x in t for x in ('引水成湖', '造湖', '挖湖', '成湖', '开湖', '改道', '引水')):
        shape = '引水成湖'
    elif any(x in t for x in ('育林', '成林', '造林', '造森林', '种树成林', '长成树林', '长出一片林')):
        shape = '育林'
    if shape or '改天换地' in t:
        place = None
        if '河' in t or '水' in t:
            place = '河边'
        elif '林' in t or '树' in t:
            place = '林边'
        elif '营' in t or '火' in t or '旁' in t or '附近' in t:
            place = '营地旁'
        return {'action': 'terraform', 'shape': shape, 'place': place, 'tile': None}

    # 天灾
    if any(x in t for x in ('解除旱灾', '免受旱灾', '不再干旱', '不再有旱灾', '免去旱灾')):
        return {'action': 'rain'}
    if '天灾' in t and not any(x in t for x in ('洪水', '瘟疫', '旱灾', '大旱')):
        return {'action': 'disaster', 'disaster': None}
    if any(x in t for x in ('洪水', '发大水', '水淹', '大水')):
        return {'action': 'disaster', 'disaster': '洪水'}
    if any(x in t for x in ('瘟疫', '疫病', '鼠疫', '时疫')):
        return {'action': 'disaster', 'disaster': '瘟疫'}
    if any(x in t for x in ('旱灾', '大旱', '旱情', '干旱')):
        return {'action': 'disaster', 'disaster': '旱灾'}

    # 甘霖
    if any(x in t for x in ('降雨', '下雨', '甘霖', '降水', '雨水', '渴雨')):
        return {'action': 'rain'}

    # 丰收
    if any(x in t for x in ('丰收', '丰登', '结穗', '长出粮食', '五谷', '收成')):
        return {'action': 'harvest'}

    return unknown()


# ----------------------------------------------------------------------------
# 追问
# ----------------------------------------------------------------------------
def _people_options(w, people):
    return [{'value': p['id'], 'label': p['name'],
             'hint': f"{world.display_age(w, p)}岁 · {p['traits']['label']}" + (' · 伴侣' if world.partner_name(w, p) else '')}
            for p in people]


def question_for(w, intent, field):
    action = intent['action']
    if field == 'person':
        if action == 'resurrect':
            dead = [p for p in w['people'] if not p['alive']]
            if not dead:
                raise Reject('此刻还没有人死去。')
            opts = [{'value': p['id'], 'label': p['name'],
                     'hint': f"{world.display_age(w, p)}岁 · 第 {p['died_day']} 日{p.get('cause', '辞世')}"} for p in dead]
            return {'field': 'person', 'kind': 'choice', 'title': '要召回哪一位亡者？',
                    'reason': '死者的名字需要说清楚。地图上的墓碑也可以直接点选。', 'options': opts}
        alive = [p for p in w['people'] if p['alive']]
        if action == 'twist_love':
            alive = [p for p in alive if world.age_years(w, p) >= 16]
        if not alive:
            raise Reject('此刻世上没有合适的人选。')
        return {'field': 'person', 'kind': 'choice', 'title': '这句话落在谁的身上？',
                'reason': '点选一个人，或者关掉后把名字写进原话。', 'options': _people_options(w, alive)}
    if field == 'target':
        alive = [p for p in w['people'] if p['alive'] and p['id'] != intent.get('person')
                 and world.age_years(w, p) >= 16]
        if not alive:
            raise Reject('世上没有别的活人可以选。')
        return {'field': 'target', 'kind': 'choice', 'title': '要让TA爱上谁？',
                'reason': '目标必须是此刻在世的另一个人。', 'options': _people_options(w, alive)}
    if field == 'layer':
        return {'field': 'layer', 'kind': 'choice', 'title': '你要改动哪一层？',
                'reason': '同一份心动，有六种写法。每次只落下一层。',
                'options': [{'value': l, 'label': '扭曲' + l, 'hint': world.LAYER_DESC[l]} for l in world.LAYERS]}
    if field == 'ability':
        return {'field': 'ability', 'kind': 'choice', 'title': '赐予哪一种才能？',
                'reason': '恩赐会一直留在TA身上。',
                'options': [{'value': k, 'label': k, 'hint': world.ABILITY_DESC[k]} for k in world.ABILITIES]}
    if field == 'place':
        if action == 'terraform':
            return {'field': 'place', 'kind': 'choice', 'title': '要让这片地落在哪里？',
                    'reason': '也可以关掉弹窗，直接点地图上想改写的地方。',
                    'options': [{'value': '营地旁', 'label': '营地旁', 'hint': '离营地不远的一片空地。'},
                                {'value': '河边', 'label': '河边', 'hint': '靠近河岸，适合引水或填河。'},
                                {'value': '林边', 'label': '林边', 'hint': '挨着现有树林。'}]}
        return {'field': 'place', 'kind': 'choice', 'title': '祭坛立在哪里？',
                'reason': '也可以关掉弹窗，直接点地图上的空地。',
                'options': [{'value': '营地旁', 'label': '营地旁', 'hint': '离营火最近，人们常经过。'},
                            {'value': '河边', 'label': '河边', 'hint': '靠近河水，安静而开阔。'},
                            {'value': '林边', 'label': '林边', 'hint': '挨着树林，采果的人会看见。'}]}
    if field == 'disaster':
        return {'field': 'disaster', 'kind': 'choice', 'title': '降下哪一种天灾？',
                'reason': '天灾不辨善恶，落下之后所有人都要一起承受。',
                'options': [{'value': k, 'label': k, 'hint': world.DISASTER_DESC[k]} for k in world.DISASTERS]}
    if field == 'shape':
        return {'field': 'shape', 'kind': 'choice', 'title': '要如何改天换地？',
                'reason': '地形会永久改变，选一处 3×3 的范围。',
                'options': [{'value': k, 'label': k, 'hint': world.SHAPE_DESC[k]} for k in world.SHAPES]}
    if field == 'message':
        return {'field': 'message', 'kind': 'text', 'title': '梦里的那句话',
                'reason': '限 80 字。TA 会把它当成一个梦，怎么理解由TA自己决定。',
                'placeholder': '例如：明日去渡口看一看。', 'maxlength': 80}
    raise Reject('缺少必要的信息。')


def answer_label(w, field, value):
    if field in ('person', 'target'):
        p = world.by_id(w, value)
        return p['name'] if p else str(value)
    if field == 'layer':
        return '扭曲' + str(value)
    if field == 'message':
        return '「' + str(value) + '」'
    return str(value)


def apply_answer(w, intent, field, value):
    if field in ('person', 'target'):
        pid = resolve_person(w, value)
        if not pid:
            raise Reject('没有找到这个人。')
        intent[field] = pid
    elif field == 'layer':
        if value not in world.LAYERS:
            raise Reject('请选择五种层次之一。')
        intent[field] = value
    elif field == 'ability':
        if value not in world.ABILITIES:
            raise Reject('请选择一种才能。')
        intent[field] = value
    elif field == 'place':
        if value not in world.PLACES:
            raise Reject('请选择一处位置。')
        intent[field] = value
    elif field == 'disaster':
        if value not in world.DISASTERS:
            raise Reject('请选择一种天灾。')
        intent[field] = value
    elif field == 'shape':
        if value not in world.SHAPES:
            raise Reject('请选择一种改天换地的方式。')
        intent[field] = value
    elif field == 'message':
        if not isinstance(value, str) or not value.strip():
            raise Reject('梦里的那句话不能是空的。')
        msg = value.strip()
        if len(msg) > 80:
            raise Reject('梦中的话最多 80 字。')
        intent[field] = msg
    else:
        raise Reject('无效的回答。')
    return intent


# ----------------------------------------------------------------------------
# 预览
# ----------------------------------------------------------------------------
def preview_meta(w, intent):
    cost = 0 if w['mode'] == 'free' else action_cost(intent)
    ok = w['mode'] == 'free' or w['faith_pool'] + 1e-9 >= cost
    reason = ''
    if not ok:
        reason = f"信仰值不足：需要 {cost}，现在只有 {w['faith_pool']:.1f}。等信徒的祈祷与供奉再多一些吧。"
    return cost, ok, reason


def build_preview(w, intent):
    action = intent['action']
    d = w['day']
    hl = {}
    if action == 'twist_love':
        a, b = world.by_id(w, intent['person']), world.by_id(w, intent['target'])
        layer = intent['layer']
        title = f"扭曲情感 · {a['name']} → {b['name']}"
        understanding = f"让 {a['name']} 对 {b['name']} 的爱，在「{layer}」这一层被改写。"
        lines = [world.LAYER_DESC[layer]]
        if a.get('twists'):
            prev=a['twists'][-1]
            if prev['target']==b['id'] and prev['layer']==layer:
                raise Reject('同一层扭曲仍然有效，不会重复扣费。')
            lines.append('将解除上一道扭曲，保留已经发生的经历和关系变化。')
        if a.get('partner') and a['partner'] != b['id']:
            old = world.by_id(w, a['partner'])
            if old:
                lines.append(f"{a['name']}现在的伴侣是{old['name']}。{'将强制分开。' if layer=='意志' else '四日后，TA 会自己做出选择。'}")
        limits = '被扭曲的人会保留自己的记忆与判断。TA 之后如何面对这份心动，由TA自己决定。'
        if layer=='意志': limits='这次连行动也受约束，但目标的心意仍由其自己决定。'
        hl = {'person': a['id'], 'target': b['id']}
    elif action == 'resurrect':
        p = world.by_id(w, intent['person'])
        title = f"召回亡者 · {p['name']}"
        understanding = f"让死去的 {p['name']} 回到人间。"
        lines = [f"{p['name']}，{world.display_age(w, p)} 岁，第 {p['died_day']} 日{p.get('cause', '辞世')}。",
                 'TA 会带着「自己死过」的记忆重新站起来。']
        limits = '生与死之间的门被推开一次。营地里的其他人会记得这一刻。'
        hl = {'person': p['id']}
    elif action == 'bless':
        p = world.by_id(w, intent['person'])
        ab = intent['ability']
        title = f"赐福 · {p['name']} · {ab}"
        understanding = f"赐予 {p['name']}「{ab}」。"
        lines = [world.ABILITY_DESC[ab]]
        if p.get('prayer'):
            lines.append(f"这份恩赐会回应 {p['name']} 此刻跪着的祈祷。")
        limits = '恩赐会留在TA身上，直到生命尽头。'
        hl = {'person': p['id']}
    elif action == 'dream':
        p = world.by_id(w, intent['person'])
        title = f"托梦 · {p['name']}"
        understanding = f"给 {p['name']} 托一个梦，梦里那句话是：「{intent['message']}」。"
        lines = ['梦只会传达话语，不会命令TA做事。怎么理解，由TA自己决定。']
        limits = '比起直接赐福，梦更轻，也更暧昧。'
        hl = {'person': p['id']}
    elif action == 'harvest':
        title = '丰收'
        understanding = '让营地的田地一夜丰收。'
        lines = ['存粮 +38 份。', '所有正在为饥饿祈祷的人，都会觉得这是回应。']
        limits = '粮食会被吃完，饥饿的人还会再来祈祷。'
        hl = {'tile': [25, 12]}
    elif action == 'rain':
        title = '甘霖'
        understanding = '让河湾降下一场持续许久的雨。'
        lines = ['未来 20 日有雨，存粮 +14。', '为饥饿祈祷的人会得到慰藉。']
        limits = '雨只解一时之渴，不直接改变人心。'
        hl = {'tile': [21, 12]}
    elif action == 'build_altar':
        x, y = intent['tile']
        title = '筑立祭坛'
        understanding = f"在「{intent.get('place') or '地图选定的空地'}」建起一座祭坛。"
        lines = [f'位置：地图第 {x} 列、第 {y} 行。',
                 '祭坛会提升众人的信仰，并持续产生信仰之力。人们会常来低头默念。']
        limits = '祭坛一旦立起，便成为人们低头的方向。'
        hl = {'tile': [x, y]}
    elif action == 'disaster':
        kind = intent['disaster']
        title = f"天灾 · {kind}"
        understanding = f"在河湾降下「{kind}」。"
        lines = [world.DISASTER_DESC[kind]]
        if kind == '瘟疫':
            lines.append('营中若有「医术」或祭坛，病亡的风险会小很多；神迹也可以直接治愈病人。')
        if kind == '洪水':
            lines.append('若营中有「医术」或「静心」之人，被卷走的风险会小很多。')
        if kind == '旱灾':
            lines.append('已经下雨的日子可以缓解一部分，但田土仍会受损。')
        limits = '天灾不辨善恶。落下的这一刻，营地里的每个人都会记住。'
        hl = {'tile': {'洪水': [13, 12], '旱灾': [25, 12], '瘟疫': [21, 12]}[kind]}
    elif action == 'terraform':
        shape = intent['shape']
        x, y = intent['tile']
        title = f"改天换地 · {shape}"
        understanding = f"在「{intent.get('place') or '地图选定的位置'}」{shape}，改写周围 3×3 的地。"
        lines = [world.SHAPE_DESC[shape], f'落点中心：地图第 {x} 列、第 {y} 行。']
        if any(abs(a['x'] - x) <= 1 and abs(a['y'] - y) <= 1 for a in w['altars']):
            lines.append('这片范围覆盖了一座祭坛——它会被大地吞没。')
        limits = '地形会永久改变。若覆盖到人、祭坛或墓碑，会被逼退或抹去；营火附近动不得。'
        hl = {'tile': [x, y], 'area': 3}
    else:
        raise Reject('未知的权柄。')
    cost, ok, reason = preview_meta(w, intent)
    return {
        'action': action, 'label': ACTIONS[action]['label'], 'channel': ACTIONS[action]['channel'],
        'title': title, 'understanding': understanding, 'lines': lines, 'limits': limits,
        'cost': cost, 'mode': w['mode'], 'faith': round(w['faith_pool'], 1),
        'can_confirm': ok, 'reason': reason, 'highlight': hl,
    }


def step(w, intent):
    """返回 ('question', question) 或 ('preview', preview)。校验不通过则抛 Reject。"""
    action = intent.get('action')
    if action not in ACTIONS:
        raise Reject('未知的权柄。')
    if action == 'twist_love':
        for f in ('person', 'target', 'layer'):
            if not intent.get(f):
                if f == 'person' and not [p for p in w['people'] if p['alive']]:
                    raise Reject('此刻世上已经没有人了。')
                return 'question', question_for(w, intent, f)
        a, b = world.by_id(w, intent['person']), world.by_id(w, intent['target'])
        if not a:
            return 'question', question_for(w, intent, 'person')
        if not a['alive']:
            raise Reject(f"{a['name']}已经离世，扭曲传不到亡者身上。")
        if not b:
            return 'question', question_for(w, intent, 'target')
        if not b['alive']:
            raise Reject(f"{b['name']}已经离世，换一个在世的目标吧。")
        if a['id'] == b['id']:
            raise Reject('不能让她爱上自己，请另选一人。')
        if world.age_years(w, a) < 16 or world.age_years(w, b) < 16:
            raise Reject('TA还太小，这份权柄落不下去。')
    elif action == 'resurrect':
        if not intent.get('person'):
            return 'question', question_for(w, intent, 'person')
        p = world.by_id(w, intent['person'])
        if not p:
            return 'question', question_for(w, intent, 'person')
        if p['alive']:
            raise Reject(f"{p['name']}还活着，不需要召回。")
    elif action == 'bless':
        for f in ('person', 'ability'):
            if not intent.get(f):
                if f == 'person' and not [p for p in w['people'] if p['alive']]:
                    raise Reject('此刻世上已经没有人了。')
                return 'question', question_for(w, intent, f)
        p = world.by_id(w, intent['person'])
        if not p or not p['alive']:
            raise Reject('此人已经不在人世，恩赐落不下去。')
    elif action == 'dream':
        if not intent.get('person'):
            if not [p for p in w['people'] if p['alive']]:
                raise Reject('此刻世上已经没有人了。')
            return 'question', question_for(w, intent, 'person')
        p = world.by_id(w, intent['person'])
        if not p or not p['alive']:
            raise Reject('此人已经不在人世，托梦传不到那里。')
        if not intent.get('message'):
            return 'question', question_for(w, intent, 'message')
    elif action == 'build_altar':
        if intent.get('tile') is None:
            if not intent.get('place'):
                return 'question', question_for(w, intent, 'place')
            spot = world.altar_spot(w, intent['place'])
            if not spot:
                raise Reject('找不到合适的地方建祭坛。')
            intent['tile'] = spot
        x, y = intent['tile']
        if not world.tile_buildable(w, x, y):
            raise Reject('那里不能建祭坛，请另选一块空地。')
    elif action == 'disaster':
        if not intent.get('disaster'):
            return 'question', question_for(w, intent, 'disaster')
        if intent['disaster'] not in world.DISASTERS:
            raise Reject('请选择一种天灾。')
    elif action == 'terraform':
        if not intent.get('shape'):
            return 'question', question_for(w, intent, 'shape')
        if intent['shape'] not in world.SHAPES:
            raise Reject('请选择一种改天换地的方式。')
        if intent.get('tile') is None:
            if not intent.get('place'):
                return 'question', question_for(w, intent, 'place')
            spot = world.shape_spot(w, intent['place'])
            if not spot:
                raise Reject('找不到合适的位置改天换地。')
            intent['tile'] = spot
        if not world.terraform_tile_ok(w, intent['tile']):
            raise Reject('那里动不得——营火周围 3×3 是营地的心脏，请另选一处。')
    return 'preview', build_preview(w, intent)
