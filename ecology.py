"""元素生态。每份元素始终只有一个持有者，动物、人物和遗体共用同一账本。"""
import random
from collections import Counter
import world as W
import land

def note(w,msg,p=None):
    import wild
    wild.record(w,msg,p)

def distance(a,b):
    return abs(a['x']-b['x'])+abs(a['y']-b['y'])

# 物种与形态：基础兽分走兽与飞禽/水生（元素决定能力倾向，不等于会飞）。
# flying 只表示“可越过障碍的移动形态”（飞禽/水生/顶点异兽），与名字、立绘一致。
# 进化尽量顺着物种本身走：狐→九尾狐、鸟→凤凰、鹿→麒麟、鲤→巨鲸、狼→狼王、羊→磐岳巨兽。
SPECIES = {
    '火狐': dict(element='火', flying=False, giant='赤焰火狐', apex='九尾炎狐', apex_flying=False),
    '火鸟': dict(element='火', flying=True, giant='赤羽火鸟', apex='火凤凰', apex_flying=True),
    '风狼': dict(element='风', flying=False, giant='巨风狼', apex='苍风狼王', apex_flying=False),
    '风鸟': dict(element='风', flying=True, giant='青羽风隼', apex='裂空风龙', apex_flying=True),
    '水鹿': dict(element='水', flying=False, giant='灵泉水鹿', apex='水麒麟', apex_flying=False),
    '水鲤': dict(element='水', flying=True, giant='锦鳞水鲤', apex='渊海巨鲸', apex_flying=True),
    '水鹭': dict(element='水', flying=True, giant='白羽水鹭', apex='渊海巨鲸', apex_flying=True),  # 旧档兼容
    '岩羊': dict(element='土', flying=False, giant='磐岩羊', apex='磐岳巨兽', apex_flying=False),
    '土枭': dict(element='土', flying=True, giant='巨土枭', apex='岩羽巨枭', apex_flying=True),
    '雷狼': dict(element='雷', flying=False, giant='巨雷狼', apex='雷兽', apex_flying=False),
    '雷鸟': dict(element='雷', flying=True, giant='紫羽雷鸟', apex='雷鹏', apex_flying=True),
}
BASE_SPECIES = {'火': ('火狐', '火鸟'), '风': ('风狼', '风鸟'), '水': ('水鹿', '水鲤'),
                '土': ('岩羊', '土枭'), '雷': ('雷狼', '雷鸟')}
# 混系顶点：仅限恰好两种属性，十种组合各有一个混血形态。
MIXED_APEX = {
    '火水': ('沸渊龙', True), '火风': ('焚风鸢', True), '火土': ('熔岩兽', False),
    '火雷': ('炎雷兽', False), '水风': ('沧风龙', True), '水土': ('泽岳巨龟', False),
    '水雷': ('霆渊鲸', True), '风土': ('岚岩兽', False), '风雷': ('风雷隼', True),
    '土雷': ('震岳兽', False),
}


def base_species(element, index):
    """第 index 份（从 1 起）元素兽的基础物种：每四只里有一只是飞禽/水生，其余为走兽。"""
    ground, air = BASE_SPECIES.get(element, ('风狼', '风鸟'))
    return air if index % 4 == 0 else ground


def species_form(species, n, types):
    """由物种、特性份数与元素种类算出当前形态名与是否会飞。"""
    meta = SPECIES.get(species) or SPECIES.get('风狼')
    mixed = {k for k, v in types.items() if v > 0}
    if n >= 5:
        if len(mixed) == 2:
            key = ''.join(sorted(mixed, key='火水风土雷'.index))
            if key in MIXED_APEX:
                return MIXED_APEX[key]
        return meta['apex'], bool(meta['apex_flying'])
    if n >= 3:
        return meta['giant'], bool(meta['flying'])
    return species, bool(meta['flying'])


def adapt(z,a):
    types=Counter(k[0] for k,v in z['spirits'].items() if v==a['id'])
    if not types:return
    element=max(types,key=lambda k:(types[k],k==a['id'][0]))
    n=sum(types.values())
    species=a.get('species') or a.get('kind') or '风狼'
    kind,flying=species_form(species,n,types)
    hp=(2 if flying else 4)+min(n-1,4)
    a.update(element=element,flying=flying,maxHp=hp,hp=hp,strength=n,kind=kind)
    if 'pack' not in a:
        tail=''.join(ch for ch in str(a['id'])[1:] if ch.isdigit())
        a['pack']=a['species']+str(((int(tail)-1)//6) if tail else 0)

def preference(w,a,x,y):
    import regions
    kind=a['element']
    adjacent=sum(W.tile_at(w,x+i,y+j) in regions.GROUND[kind] for i,j in
                 ((0,0),(1,0),(-1,0),(0,1),(0,-1)) if 0<=x+i<w['map']['w'] and 0<=y+j<w['map']['h'])
    return adjacent+5*(regions.region(w['map'],x,y)==regions.PREFER[kind])


def habitat(w,a,r):
    if 'regions' in w['map']:
        import regions
        m=w['map']
        a['preferred']=regions.PREFER[a['element']]
        opts=[(a['x'],a['y'])]
        for _ in range(130):
            x,y=r.randrange(m['w']),r.randrange(m['h'])
            if W.walkable(w,x,y):opts.append((x,y))
        a['x'],a['y']=max(opts,key=lambda t:preference(w,a,*t)+r.random()*2)
        return
    tile={'土':9,'水':1}.get(a['element'])
    if not tile:return
    width,height=w['map']['w'],w['map']['h']
    def score(pos):
        x,y=pos
        return sum(W.tile_at(w,x+i,y+j)==tile for i in range(-3,4) for j in range(-3,4)
                   if 0<=x+i<width and 0<=y+j<height)
    opts=[(a['x'],a['y'])]
    for _ in range(100):
        x,y=r.randrange(width),r.randrange(height)
        if W.walkable(w,x,y):opts.append((x,y))
    a['x'],a['y']=max(opts,key=score)

def family_loss(w,a,hunter,r):
    z=w['wild']
    import beastfolk
    beastfolk.harm(w,a,hunter,True)
    if z.get('clans',{}).get(a['pack'],{}).get('name'):return
    deaths=z.setdefault('packDeaths',Counter())
    key=a['pack']
    deaths[key]=deaths.get(key,0)+1
    if deaths[key]<2:return
    kin=[q for q in z['animals'] if q.get('pack')==key and q['id'] not in z['raiders']]
    if not kin:return
    deaths[key]=0
    if len(kin)<2 or r.random()<.5:
        for q in kin:
            q.pop('prey',None)
            q.update(flee=w['day']+90,origin=[a['x'],a['y']])
        note(w,a['species']+'一族接连失亲，逃离猎场。')
    else:
        leader=max(kin,key=lambda q:q['strength'])
        for q in kin:
            q.pop('prey',None)
            if q!=leader:bite(w,leader,q)
        leader.update(vengeance=hunter['id'],until=w['day']+2*w['map']['w'])
        note(w,leader['kind']+'吞下同族，向'+hunter['name']+'复仇。',hunter)
        import souls
        souls.spotlight(w,hunter,'兽群复仇',leader['kind']+'吞并同族，正追杀'+hunter['name']+'。')

def setup(w):
    z=w['wild']
    z.setdefault('motes',{})
    if z.get('ecology'):
        if not z.get('packs'):
            for a in z['animals']:
                if a.get('species'):adapt(z,a)
            z['packs']=True
        return z
    z.update(packs=True,ecology=1,meat=0,gold=0,losses={},raiders=[],chronicle=[],bows=False)
    for row in z['trend']:
        row.append(0)
    r=random.Random(w['seed']+921)
    beasts=[a for a in z['animals'] if a['id'] in z['spirits'].values()]
    width,height=w['map']['w'],w['map']['h']
    # 打乱后分区，避免同元素排成带状。旧世界仅移动仍在野外的个体。
    r.shuffle(beasts)
    cols=max(1,round((len(beasts)*width/height)**.5))
    rows=max(1,(len(beasts)+cols-1)//cols)
    # 族群按物种、按元素编号稳定分组（每 6 只一群），打乱只影响落点。
    per_species=Counter()
    for a in sorted(beasts,key=lambda q:(q['id'][0],int(q['id'][1:]))):
        a['species']=a.get('species') or a['kind']
        per_species[a['species']]+=1
        a['pack']=a['species']+str((per_species[a['species']]-1)//6)
    for i,a in enumerate(beasts):
        x=int((i%cols+r.uniform(.16,.84))*width/cols)
        y=int((i//cols+r.uniform(.16,.84))*height/rows)
        for _ in range(50):
            if W.walkable(w,x,y):break
            x=r.randrange(width)
            y=r.randrange(height)
        if not W.walkable(w,x,y):x,y=W.nearest_walkable(w,x,y) or W.camp(w)
        a.update(x=x,y=y,strength=1)
        adapt(z,a)
        habitat(w,a,r)
    for p in w['people']:
        types=[k[0] for k,v in z['spirits'].items() if v==p['id']]
        if types:
            p['pathElement']=Counter(types).most_common(1)[0][0]
            if len(set(types))>1:p['legacyMix']=True
    return z

def absorb(w,p,k):
    z=w['wild']
    path=p.setdefault('pathElement',k[0])
    if path==k[0]:return True
    p['madUntil']=w['day']+60
    msg=f"{p['name']}已有{path}系，却又吸收{k[0]}系，陷入疯乱。异系特性沉寂，无法施展。"
    if not z.get('lesson'):
        z['lesson']=dict(day=w['day'],text=msg)
        W.add_notice(w,'history',msg,p['id'])
    note(w,msg,p)
    return False

def rank(z,p,e):
    if p.get('pathElement')!=e:return 0
    n=sum(v==p['id'] and k[0]==e for k,v in z['spirits'].items())
    return int(n>0)+int(n>=3)+int(n>=5)

def evolve(w,a,old):
    import incarnation as I
    keys=I.held(w,old)
    if keys:I.route(w,old,a['id'],keys,'latent')
    z=w['wild']
    for k,v in z['spirits'].items():
        if v==old:z['spirits'][k]=a['id']
    count=list(z['spirits'].values()).count(a['id'])
    adapt(z,a)
    I.resolve(w,a)
    if not a['flying'] and not W.walkable(w,a['x'],a['y']):
        a['x'],a['y']=W.nearest_walkable(w,a['x'],a['y']) or W.camp(w)
    msg=f"{a['species']}聚合到{count}份特性，现为{a['kind']}。"
    z['chronicle'].append([w['day'],msg])
    note(w,msg)

def bite(w,a,b):
    z=w['wild']
    import incarnation
    incarnation.death(w,b)
    z['animals'].remove(b)
    evolve(w,a,b['id'])

def approach(w,a,b,r):
    if distance(a,b)<2:return
    dx=1 if b['x']>a['x'] else -1
    dy=1 if b['y']>a['y'] else -1
    opts=[(dx,0),(0,dy),(-dx,0),(0,-dy)]
    r.shuffle(opts)
    opts.sort(key=lambda t:abs(a['x']+t[0]-b['x'])+abs(a['y']+t[1]-b['y']))
    for i,j in opts:
        x,y=a['x']+i,a['y']+j
        if W.walkable(w,x,y) or (a.get('flying') and 0<=x<w['map']['w'] and 0<=y<w['map']['h']):
            a.update(x=x,y=y)
            return

TRADITIONS={'水':'共疗','火':'合猎','风':'巡游','土':'筑巢','雷':'疾袭'}

def learn(w,beasts,d):
    # 同族累积共同生活的经验，成员散失后仍由幸存者保留。
    if d%15:return
    clans=w['wild'].setdefault('clans',{})
    for key in sorted({a['pack'] for a in beasts}):
        kin=[a for a in beasts if a['pack']==key]
        if len(kin)<2:continue
        elder=max(kin,key=lambda a:a['strength'])
        clan=clans.setdefault(key,dict(days=0,arts=[],leader=None))
        clan.update(days=clan['days']+15,leader=elder['id'])
        for a in kin:
            if a['hp']<a['maxHp'] and '水' in clan['arts']:a['hp']+=1
        if clan['days']%60:continue
        votes=Counter(a['element'] for a in kin)
        choice=next((k for k,_ in votes.most_common() if k not in clan['arts']),None)
        if not choice:continue
        clan['arts'].append(choice)
        msg=elder['species']+'一族由'+elder['kind']+'领悟了「'+TRADITIONS[choice]+'」，开始传授同族。'
        W.add_notice(w,'兽史',msg)
        w.setdefault('archive',[]).append(dict(w['notices'][-1]))

def arts(z,a):
    return set(z.get('clans',{}).get(a['pack'],{}).get('arts',[]))

def ecology(w,d,r):
    z=w['wild']
    beasts=[a for a in z['animals'] if a.get('species')]
    learn(w,beasts,d)
    import beastfolk
    beastfolk.step(w,beasts,d,r)
    counts=Counter(z['spirits'].values())
    people=[p for p in W.alive_people(w) if counts[p['id']]]
    hunted=z.get('hunt',{}).get('target')
    available=[]
    for a in beasts:
        if a['id']==hunted:continue
        if d<a.get('flee',0):
            x,y=a['origin']
            dx,dy=a['x']-x,a['y']-y
            if not dx and not dy:dx=r.choice((-1,1))
            approach(w,a,dict(x=a['x']+2*dx,y=a['y']+2*dy),r)
            continue
        if a.get('vengeance'):
            p=W.by_id(w,a['vengeance'])
            if p and p['alive'] and d<a['until']:
                approach(w,a,p,r)
                if distance(a,p)>1:continue
                if r.random()<.45 and (not a['flying'] or z['bows']):note(w,p['name']+'击退了复仇的'+a['kind'],p)
                else:
                    p['beastKiller']=a['id']
                    W.kill(w,p,d,'遭兽族复仇',r)
                    if not w.get('danger'):p.pop('beastKiller',None)
            a.pop('vengeance')
        available.append(a)
    feral=[a for a in available if not z.get('clans',{}).get(a['pack'],{}).get('name')]
    if d%60==0 and d>=180 and len(feral)>=2 and not z['raiders']:
        if d>=z.get('truce',0) and (max(z['losses'].values(),default=0)>=3 or sum(counts[p['id']] for p in people)>=len(z['spirits'])*.3):
            target=max(people or W.alive_people(w),key=lambda p:counts[p['id']],default=None)
            if target:
                z['raiders']=[a['id'] for a in sorted(feral,key=lambda a:distance(a,target))[:4]]
                import souls
                souls.spotlight(w,target,'围攻','兽群正在集结，目标是'+target['name']+'。')
                z.update(victim=target['id'],siegeEnd=d+2*w['map']['w'])
                note(w,'兽群向河湾集结，盯上了'+target['name']+'。',target)
        if not z['raiders'] and len(available)>2:
            a=r.choice(feral)
            b=min((q for q in available if q['pack']!=a['pack'] and (a['flying'] or not q['flying'])),key=lambda q:distance(a,q),default=None)
            if b:a['prey']=b['id']
    if z['raiders']:
        target=W.by_id(w,z['victim'])
        group=[a for a in available if a['id'] in z['raiders']]
        if target and target['alive'] and len(group)>1 and d<z['siegeEnd']:
            for a in group:
                approach(w,a,target,r)
                if a.get('flying'):approach(w,a,target,r)
            near=[a for a in group if distance(a,target)<=2]
            if len(near)<2:return
            attacker=max(near,key=lambda a:a['strength'])
            if r.random()<(.3+.3*z['bows']+.1*rank(z,target,'土')) and (not attacker.get('flying') or z['bows']):
                note(w,'村民合力击退了围攻的兽群。',target)
            else:
                import defense
                target=defense.protect(w,target)
                W.add_fx(w,'扑击',tile=[target['x'],target['y']],life=9)
                target['beastKiller']=attacker['id']
                W.kill(w,target,d,'在兽群的围攻中遇难',r)
                if not any(e['pid']==target['id'] for e in w.get('danger',[])):target.pop('beastKiller',None)
        z.update(raiders=[],losses={},truce=d+300)
        return
    if d%2 or d<180:return
    for a in available:
        if not a.get('prey'):continue
        b=next((q for q in available if q['id']==a['prey']),None)
        if not b or b['pack']==a['pack']:
            a.pop('prey')
            continue
        skills=arts(z,a)
        approach(w,a,b,r)
        if '风' in skills:approach(w,a,b,r)
        if distance(a,b)<=1:
            a.pop('prey')
            if b.get('flying') and not a.get('flying'):continue
            attack=a['strength']+int('雷' in skills)
            winner,loser=(a,b) if r.random()<attack/(attack+b['strength']) else (b,a)
            allies='火' in arts(z,winner) and any(q is not winner and q['pack']==winner['pack'] and distance(q,winner)<=5 for q in beasts)
            loser['hp']-=max(1,1+winner['strength']+int(allies)-int('土' in arts(z,loser)))
            if loser['hp']<=0:bite(w,winner,loser)
            else:a['prey']=b['id']
            break

def process_motes(w,d,r,people):
    """地上的无主超凡特性：人、超凡兽、普通野兽靠近都能拾取；每 30 日有些会在附近漂移。"""
    z=w['wild']
    motes=z.setdefault('motes',{})
    if not motes:return
    for p in people:
        if not p.get('alive') or p.get('avatar'):continue
        for uid,(mx,my) in list(motes.items()):
            if abs(p['x']-mx)+abs(p['y']-my)<=1:
                motes.pop(uid);z['spirits'][uid]=p['id']
                absorb(w,p,uid)
                W.add_memory(p,d,f'我在村外拾起了一份{uid[0]}之特性。')
                note(w,f'{p["name"]}在野外拾得一份「{uid[0]}」之特性。',p)
                break
    for a in list(z['animals']):
        for uid,(mx,my) in list(motes.items()):
            if abs(a['x']-mx)+abs(a['y']-my)<=1:
                motes.pop(uid);z['spirits'][uid]=a['id']
                if a.get('species'):
                    old=a.get('kind')
                    adapt(z,a)
                    note(w,f'{old}吞下地上的「{uid[0]}」之特性，聚合成{a["kind"]}。')
                else:
                    species=BASE_SPECIES[uid[0]][0]
                    old_kind=a.get('kind','野兽')
                    used={x['id'] for x in z['animals']}|set(z['spirits'])
                    tail=1000
                    while f'{uid[0]}{tail}' in used:tail+=1
                    a['id']=f'{uid[0]}{tail}'
                    z['spirits'][uid]=a['id']
                    a['species']=species
                    a['pack']=species+'0'
                    adapt(z,a)
                    note(w,f'{old_kind}吞下了地上的「{uid[0]}」之特性，化作{species}！')
                break
    if d%30==0:
        for uid,(mx,my) in list(motes.items()):
            if r.random()<0.5:
                opts=[(mx+i,my+j) for i,j in ((1,0),(-1,0),(0,1),(0,-1)) if W.walkable(w,mx+i,my+j)]
                if opts:motes[uid]=list(r.choice(opts))


def _earth_move(w,a,d,r):
    """土系三阶及以上：搬山——在周围隆起山石，永久改变地形。"""
    import town
    z=w['wild']
    raised=0
    for _ in range(40):
        if raised>=3:break
        dx,dy=r.randint(-4,4),r.randint(-4,4)
        if not 2<=abs(dx)+abs(dy)<=4:continue
        x,y=a['x']+dx,a['y']+dy
        if W.tile_at(w,x,y)!=0 or town.taken(w,x,y,1):continue
        if any(a2[:2]==[x,y] for a2 in z['rocks']):continue
        if any(abs(x-p['x'])<=1 and abs(y-p['y'])<=1 for p in W.alive_people(w)):continue
        W._tiles(w)[y][x]=9
        raised+=1
    if raised:
        W.refresh_forage(w)
        note(w,f'{a["kind"]}搬山——周围隆隆隆起{raised}格山石，地形为之改变。')


def _water_flood(w,a,d,r):
    """水系三阶及以上：兴风作浪——靠近活人时可能发动洪水。"""
    if d<w.get('weather',{}).get('flood_until',0):return
    if not any(distance(a,p)<=14 for p in W.alive_people(w) if not p.get('avatar')):return
    if r.random()>=0.45:return
    W.do_disaster(w,'洪水',d)
    note(w,f'{a["kind"]}兴风作浪，引来一场大水。')


def _thunder_strike(w,a,d,r):
    """雷系三阶及以上：落雷——远程击杀附近身怀特性的生灵并夺走其特性。"""
    z=w['wild']
    targets=[b for b in z['animals'] if b.get('species') and b['id']!=a['id']
             and b.get('pack')!=a.get('pack') and distance(a,b)<=8]
    if not targets:
        targets=[{'x':p['x'],'y':p['y'],'id':p['id'],'_person':p} for p in W.alive_people(w)
                 if not p.get('avatar') and p['id'] in z['spirits'].values() and distance(a,p)<=8]
    if not targets or r.random()>=0.6:return
    t=r.choice(targets)
    W.add_fx(w,'闪电',tile=[t['x'],t['y']],life=8)
    if t.get('_person'):
        p=t['_person']
        p['beastKiller']=a['id']
        W.kill(w,p,d,'被雷电劈中',r)
        note(w,f'一道落雷劈下——{a["kind"]}借雷电击杀了{p["name"]}，夺走了TA身上的特性。')
    else:
        old_kind=t['kind']
        bite(w,a,t)
        note(w,f'一道落雷劈下——{a["kind"]}借雷电击杀{old_kind}，夺得它的特性。')


def beast_feats(w,d,beasts,r):
    """超凡兽的元素本事：让兽不只是数值，也能像神迹一样改变世界。"""
    z=w['wild']
    for a in list(beasts):
        if a['id'] not in {b['id'] for b in z['animals']}:continue
        if a.get('strength',0)<3:continue
        el=a.get('element')
        if el=='土' and d%30==0:_earth_move(w,a,d,r)
        elif el=='水' and d%60==0:_water_flood(w,a,d,r)
        elif el=='雷' and d%60==30:_thunder_strike(w,a,d,r)


def daily(w,d,busy,people):
    import town
    z=w['wild']
    t=town.data(w)
    r=random.Random(w['seed']+d*991)
    ecology(w,d,r)
    process_motes(w,d,r,people)
    beast_feats(w,d,[a for a in z['animals'] if a.get('species')],r)
    if not z['bows'] and t['iron']>=2 and w.get('wood',0)>=15 and any(a['kind']=='工坊' and a['hp'] for a in t['sites']):
        t['iron']-=2
        w['wood']-=2
        z['bows']=True
        note(w,'工坊制成铁弩，猎人终于能射击高空的猎物。')
    for p in sorted(people,key=lambda p:-p.get('meatDays',0)):
        if not p['alive']:continue
        shortage=p.get('meatDays',0)+1
        if shortage>=10 and z['meat']:
            shortage=0
            z['meat']-=1
        if shortage==31:W.add_memory(p,d,'已经一个月吃不到肉，干活越来越吃力。')
        p['meatDays']=shortage
        if p.pop('legacyMix',False):
            k=next((k for k,v in z['spirits'].items() if v==p['id'] and k[0]!=p['pathElement']),None)
            if k:absorb(w,p,k)
        if p.get('madUntil',0)>d and p['id']!=(w.get('visit') or {}).get('id'):
            busy.add(p['id'])
            p.update(state='idle',task=None,tx=None,ty=None)
            if d%4==0:
                dest=W.adjacent_walkable(w,round(p['x']),round(p['y'])) or [p['x'],p['y']]
                p.update(x=dest[0],y=dest[1],speech=dict(kind='疯乱',text='别跟着我！',until=d+2))
            continue
        water=rank(z,p,'水')
        p['water_ward']=water>=2
        if water>=2 and d%10==0:
            for q in people:
                if q.get('family')==p.get('family') and W.is_sick(w,q) and q.get('sick_until',0)>d+2:
                    q['sick_until']=max(d+1,q['sick_until']-2)
        if water>=3 and d%60==0:
            weather=w['weather']
            if d>=weather.get('rain_until',0) and (d<weather.get('drought_until',0) or w.get('stockpile',0)<len(people)*5):
                weather['rain_until']=d+15
                weather['last_rain']=d
                weather['drought_until']=0
                note(w,p['name']+'引水成雨，解了一时旱情。',p)
        earth=rank(z,p,'土')
        if earth>=2 and d%30==0:
            rock=min((a for a in z['rocks'] if a[2] and W.tile_at(w,*a[:2])==0),key=lambda a:abs(a[0]-p['x'])+abs(a[1]-p['y']),default=None)
            if rock and abs(rock[0]-p['x'])+abs(rock[1]-p['y'])<=12:
                take=min(3,rock[2])
                rock[2]-=take
                t['stone']+=take
                t['iron']+=1
            if d%180==0:
                for _ in range(16):
                    x,y=round(p['x'])+r.randint(-5,5),round(p['y'])+r.randint(-5,5)
                    if W.tile_at(w,x,y)==0 and not town.taken(w,x,y,1) and not any(abs(x-q['x'])+abs(y-q['y'])<2 for q in people) and not any(a[:2]==[x,y] for a in z['rocks']):
                        W._tiles(w)[y][x]=9
                        W.refresh_forage(w)
                        note(w,p['name']+'聚土成山。',p)
                        break
            if earth==3 and t['stone']:
                t['stone']-=1
                z['gold']+=1
                note(w,p['name']+'点石成金，库中添了一份金。',p)

def plant(w,people,busy,d):
    import town
    z=w['wild']
    x,y=z['planting']
    if W.tile_at(w,x,y)!=0 or town.taken(w,x,y) or any(a[:2]==[x,y] for a in z['rocks']):
        z.pop('planting')
        note(w,'树桩已被占用，村民放弃补种。')
        return
    for p in sorted(people,key=lambda q:abs(q['x']-x)+abs(q['y']-y)):
        if (p['id'] in busy or p['id']==(w.get('visit') or {}).get('id') or
                W.is_sick(w,p) or W.age_years(w,p)<16 or p['state']=='pray'):continue
        if abs(p['x']-x)+abs(p['y']-y)>28:continue
        path=land.route(w,p,{(x,y)})
        if not path:continue
        busy.add(p['id'])
        p.update(state='idle',task=None,tx=None,ty=None,speech=dict(kind='补种',text='我去栽棵树。',until=d+1))
        if path[1]:
            p['x'],p['y']=path[1][0]
        elif not any((round(q['x']),round(q['y']))==(x,y) for q in people):
            W._tiles(w)[y][x]=3
            W.refresh_forage(w)
            z['stumps']=[s for s in z['stumps'] if s[:2]!=[x,y]]
            z.pop('planting')
            note(w,p['name']+'亲手补种了一棵树。',p)
        return
    # No reachable worker. Retry another stump on the next planting day.
    z.pop('planting',None)
