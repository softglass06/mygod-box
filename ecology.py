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

def setup(w):
    z=w['wild']
    if z.get('ecology'):return z
    z.update(ecology=1,meat=0,gold=0,losses={},raiders=[],chronicle=[],bows=False)
    for row in z['trend']:
        row.append(0)
    r=random.Random(w['seed']+921)
    beasts=[a for a in z['animals'] if a['id'] in z['spirits'].values()]
    width,height=w['map']['w'],w['map']['h']
    # 打乱后分区，避免同元素排成带状。旧世界仅移动仍在野外的个体。
    r.shuffle(beasts)
    cols=max(1,round((len(beasts)*width/height)**.5))
    rows=max(1,(len(beasts)+cols-1)//cols)
    for i,a in enumerate(beasts):
        x=int((i%cols+r.uniform(.16,.84))*width/cols)
        y=int((i//cols+r.uniform(.16,.84))*height/rows)
        for _ in range(50):
            if W.walkable(w,x,y):break
            x=r.randrange(width)
            y=r.randrange(height)
        if not W.walkable(w,x,y):x,y=W.nearest_walkable(w,x,y) or (21,12)
        a.update(x=x,y=y,species=a['kind'],strength=1)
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
    z=w['wild']
    for k,v in z['spirits'].items():
        if v==old:z['spirits'][k]=a['id']
    count=list(z['spirits'].values()).count(a['id'])
    a['strength']=count
    if count>=5:
        a['flying']=True
        a['kind']='巨鸟' if a['id'][0] in '风雷水' else '翼龙'
    elif count>=3:a['kind']='巨型'+a['species']
    msg=f"{a['species']}聚合到{count}份特性，现为{a['kind']}。"
    z['chronicle'].append([w['day'],msg])
    note(w,msg)

def bite(w,a,b):
    z=w['wild']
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

def ecology(w,d,r):
    z=w['wild']
    beasts=[a for a in z['animals'] if a.get('species')]
    counts=Counter(z['spirits'].values())
    people=[p for p in W.alive_people(w) if counts[p['id']]]
    hunted=z.get('hunt',{}).get('target')
    available=[a for a in beasts if a['id']!=hunted]
    if d%60==0 and d>=180 and len(available)>=2 and not z['raiders']:
        if d>=z.get('truce',0) and (max(z['losses'].values(),default=0)>=3 or sum(counts[p['id']] for p in people)>=len(z['spirits'])*.3):
            target=max(people or W.alive_people(w),key=lambda p:counts[p['id']],default=None)
            if target:
                z['raiders']=[a['id'] for a in sorted(available,key=lambda a:distance(a,target))[:4]]
                z.update(victim=target['id'],siegeEnd=d+2*w['map']['w'])
                note(w,'兽群向河湾集结，盯上了'+target['name']+'。',target)
        if not z['raiders'] and len(available)>2:
            a=r.choice(available)
            b=min((q for q in available if q!=a),key=lambda q:distance(a,q))
            a['prey']=b['id']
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
                target['beastKiller']=attacker['id']
                W.kill(w,target,d,'在兽群的围攻中遇难',r)
                if not any(e['pid']==target['id'] for e in w.get('danger',[])):target.pop('beastKiller',None)
        z.update(raiders=[],losses={},truce=d+300)
        return
    if d%2 or d<180:return
    for a in available:
        if not a.get('prey'):continue
        b=next((q for q in available if q['id']==a['prey']),None)
        if not b:
            a.pop('prey')
            continue
        approach(w,a,b,r)
        if distance(a,b)<=1:
            a.pop('prey')
            if b.get('flying') and not a.get('flying'):continue
            if r.random()<a['strength']/(a['strength']+b['strength']):bite(w,a,b)
            else:bite(w,b,a)
            break

def daily(w,d,busy,people):
    import town
    z=w['wild']
    t=town.data(w)
    r=random.Random(w['seed']+d*991)
    ecology(w,d,r)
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
