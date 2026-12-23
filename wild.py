"""河湾生态、口传姓名与有限的兽灵。"""
import random
import world as W
import land
import ecology as E
import beastfolk
import incarnation as I

def name(w,rng,used,parent=''):
    stage=w.get('wild',{}).get('script',0)
    if stage==2:
        return W._fresh_name(rng,used,parent[0] if parent and parent[0] in W.SUR else None)
    pool=['石头','泥巴','狗子','芦根','木头','黑牙','大耳','小鱼','草籽','阿土','石蛋','小满','大脚','豆子','秃尾','二娃']
    if stage:pool=[a+b for a in '石木林田江白山河' for b in '禾火鹿谷水风松鸟']
    free=[n for n in pool if n not in used]
    if free:return rng.choice(free)
    return '阿'+str(len(used)+1)

def init(w):
    if 'wild' in w:return E.setup(w)
    import town
    t=town.data(w)
    r=random.Random(w['seed']+741)
    rocks=[[*t['mine'],24]]
    for y in range(0,len(W._tiles(w)),8):
        for x in range(0,len(W._tiles(w)[0]),8):
            for _ in range(7):
                i,j=x+r.randrange(8),y+r.randrange(8)
                if W.tile_at(w,i,j)==0 and not town.taken(w,i,j):
                    rocks.append([i,j,r.choice([6,12,24])])
                    break
    animals=[]
    for i,k in enumerate(['羊']*6+['鹿']*5+['狼']*2):
        cx,cy=W.camp(w)
        x,y=W.nearest_walkable(w,cx+r.randint(-8,8),cy+r.randint(-7,7)) or (cx,cy)
        animals.append(dict(id='beast'+str(i),kind=k,x=x,y=y))
    spirits={}
    motes={}
    width,height=w['map']['w'],w['map']['h']
    for element in '火水风土雷':
        # 总量多投一些（80 宽：每系 18 份）；其中一部分无主特性散落在地图上，人、兽、凡物都能拾取。
        total=18+9*(width//80-1)
        loose=3+2*(width//80-1)
        held=total-loose
        for i in range(total):
            uid=element+str(i+1)
            if i<held:
                spirits[uid]=uid
                kind=E.base_species(element,i+1)
                x,y=W.nearest_walkable(w,r.randrange(3,46),r.randrange(2,29)) or W.camp(w)
                animals.append(dict(id=uid,kind=kind,x=x,y=y))
            else:
                spirits[uid]='mote'
                x,y=W.nearest_walkable(w,r.randrange(2,max(3,width-2)),r.randrange(2,max(3,height-2))) or W.camp(w)
                motes[uid]=[x,y]
    w['wild']=dict(rocks=rocks,animals=animals,herd=0,log=[],trend=[],script=0,stumps=[],
        spirits=spirits,motes=motes)
    return E.setup(w)

def record(w,msg,p=None):
    z=w['wild']
    z['log']=(z['log']+[[w['day'],msg]])[-60:]
    W.add_notice(w,'world',msg,p and p['id'])
    if p:W.add_memory(p,w['day'],msg)

def transfer(w,old,new,keys=None,merging=False):
    if not new:
        return I.seal(w,old)
    if keys is None:
        keys=I.held(w,old)
        if not keys:return
    I.route(w,old,new['id'],keys,'awake' if merging else 'latent')
    for k,v in w.get('wild',{}).get('spirits',{}).items():
        if v==old and k in keys:
            w['wild']['spirits'][k]=new['id'] if new else None
            record(w,(new['name']+'继承了' if new else '无人承接，封存了')+k+'号特性。',new)
            if new and E.absorb(w,new,k):
                import souls
                n=power(z=w['wild'],pid=new['id'],element=k[0])
                if n in (1,3,5):
                    title=new['name']+'掌握了'+k[0]+'元素 · '+str(rank(n))+'阶'
                    if k[0]=='火' and not w['wild'].get('firstFire'):
                        title=new['name']+'第一次徒手点燃了火焰，乡人从此学会借火。'
                        w['wild']['firstFire']=new['id']
                    record(w,title,new)
                    souls.recommend(w,new,'灵'+k[0]+str(rank(n)),title)

    I.resolve(w,new)

def power(z,pid,element):
    return sum(k.startswith(element) and v==pid for k,v in z['spirits'].items())

def rank(n):
    return 0 if not n else 1+(n>=3)+(n>=5)

def death(w,p):
    z=w.get('wild',{})
    if p['id'] not in z.get('spirits',{}).values():return
    I.death(w,p)
    beast=next((a for a in z['animals'] if a['id']==p.get('beastKiller')),None)
    if beast:
        E.evolve(w,beast,p['id'])
        return
    killer=W.by_id(w,p.get('slayer'))
    # 无人击杀时留在遗体中，复生后仍属原主。
    if killer and killer['alive']:transfer(w,p['id'],killer)
    else:record(w,p['name']+'将兽灵带入了坟墓。')

def step(w,d,busy):
    import town
    z=init(w)
    t=town.data(w)
    r=random.Random(w['seed']+d*557)
    people=W.alive_people(w)
    I.daily(w,busy)
    E.daily(w,d,busy,people)
    people=W.alive_people(w)
    if d%5==0 or not z['trend']:
        z['trend']=(z['trend']+[[d,len(people),int(w['stockpile']),w.get('wood',0),t['stone'],t['iron'],z['meat']]])[-73:]
    if d%30==0:
        writing=any(a['hp'] and a['kind']=='图书馆' for a in t['sites'])
        if not z['script'] and (writing or t['books']):
            z.update(script=1,literate=d)
            record(w,'第一批文字被保存下来，人们开始用山川草木为孩子取名。')
        elif z['script']==1 and writing and d-z['literate']>=180:
            z['script']=2
            record(w,'书馆传字已久，家族开始给新生儿取姓和书名。')
    if d%16==0 and z.get('stumps') and not z.get('planting'):
        z['planting']=list(z['stumps'][(d//16)%len(z['stumps'])][:2])
    if z.get('planting'):
        E.plant(w,people,busy,d)
    if d%60==0:
        z['stumps']=[s for s in z['stumps'] if W.tile_at(w,*s[:2])==0]
    if w.get('danger'):return
    if not people:return
    adults=[p for p in people if W.age_years(w,p)>=16 and not W.is_sick(w,p) and p['id']!=(w.get('visit') or {}).get('id') and p.get('madUntil',0)<=d]
    for c in z.get('clans',{}).values():
        if not c.get('war') or c.get('relations',{}).get('initiator')!='人族':continue
        p=next((q for q in adults if q['id']==c['enemy']),None)
        if not p or p['id'] in busy:continue
        busy.add(p['id'])
        p.update(state='idle',task=None,tx=None,ty=None,speech=dict(kind='出征',text='向交战地进发！',until=d+1))
        x,y=map(round,c['relations'].get('front',c['home']))
        if abs(p['x']-x)+abs(p['y']-y)>2:
            goals={(i,j) for i in range(x-2,x+3) for j in range(y-2,y+3) if abs(i-x)+abs(j-y)<=2 and W.walkable(w,i,j)}
            route=land.route(w,p,goals) if goals else None
            if route and route[1]:p['x'],p['y']=route[1][0]
    spirits=z['spirits']
    if d%10==0:
        for owner in people:
            fire,water,wind,earth,storm=[E.rank(z,owner,e) for e in '火水风土雷']
            w['stockpile']+=water*2+fire
            lore=owner.get('beastLore',[])
            w['steam']['insight']+=storm*2+max(0,fire-1)+int('观雷' in lore)
            if '熏肉' in lore and z['meat'] and d%30==0:
                z['meat']-=1
                w['stockpile']+=3
            if earth:owner['stoneUntil']=d+earth*2
            if wind:owner['hunger']=max(0,owner['hunger']-wind*3)
            if fire and d%60==0:
                owner['speech']=dict(kind='火',text=['','借个火吧。','炉温够了，开工！','离远些，火要漫过来了！'][fire],until=d+3)
    z['flames']=[f for f in z.get('flames',[]) if f[2]>=d]
    if d%90==0 and len(adults)>=6:
        holders=[p for p in adults if p['id'] in spirits.values()]
        rivals=adults
        if holders and rivals and r.random()<.13:
            b=r.choice(holders)
            candidates=[p for p in rivals if p!=b]
            a=max(candidates,key=lambda p:sum(power(z,p['id'],e) for e in '火水风土雷' if power(z,b['id'],e))) if r.random()<.6 else r.choice(candidates)
            if r.random()<.55 or b.get('stoneUntil',0)>d:
                record(w,b['name']+'与乡亲击退了前来夺灵的'+a['name']+'。',b)
                W.add_memory(a,d,'我试图夺走'+b['name']+'的兽灵，失败了。')
            else:
                b['slayer']=a['id']
                W.kill(w,b,d,'遭'+a['name']+'夺灵',r)
                if not w.get('danger'):b.pop('slayer',None)
                return
    animals=z['animals']
    hunt=z.get('hunt')
    for a in animals:
        if a.get('vengeance') or a.get('flee',0)>d or a.get('prey') or a['id'] in z['raiders'] or (hunt and hunt['target']==a['id']):continue
        if d%3 or z.get('clans',{}).get(a.get('pack'),{}).get('name'):continue
        if 'regions' in w['map'] and a.get('element') and r.random()<.78:
            options=[(a['x']+i,a['y']+j) for i,j in ((1,0),(-1,0),(0,1),(0,-1),(0,0))]
            valid=[t for t in options if W.walkable(w,*t) or (a.get('flying') and 0<=t[0]<w['map']['w'] and 0<=t[1]<w['map']['h'])]
            if valid:a['x'],a['y']=max(valid,key=lambda t:E.preference(w,a,*t)+r.random()*2)
            continue
        dx,dy=r.choice([(1,0),(-1,0),(0,1),(0,-1)])
        x,y=a['x']+dx,a['y']+dy
        if W.walkable(w,x,y) or (a.get('flying') and 0<=x<w['map']['w'] and 0<=y<w['map']['h']):a.update(x=x,y=y)
    if d%30==0:
        if z['herd']>=2 and z['meat']<max(18,len(people)*4):
            z['herd']+=1
            if z['herd']>6 or z['meat']<8:
                z['herd']-=1
                z['meat']+=18
                record(w,'牧人宰羊，入仓十八份肉。')
        for k in ('羊','鹿'):
            group=[a for a in animals if a['kind']==k]
            if 2<=len(group)<7:animals.append(dict(group[0],id=k+str(d)))
    free=[p for p in adults if p['id'] not in busy and p['state']!='pray']
    if not hunt and d%24==0 and free and w['stockpile']>12:
        choices=[a for a in animals if a['id'] not in spirits.values() or (d>=180 and len(free)>=2)]
        choices=[a for a in choices if not beastfolk.protected(z,a,d) and a['id'] not in z['raiders'] and (not a.get('flying') or z['bows']) and any(E.distance(p,a)<=(5 if a.get('pack') else 24) for p in free)]
        if z['meat']>=max(12,len(people)*3) and z['herd']>=2:
            choices=[a for a in choices if a.get('species') and d%120==0]
        if not choices:return
        food=[a for a in choices if not a.get('species')]
        if z['meat']<8 and food and d%120:choices=food
        a=r.choice(choices)
        if d>=180 and d%120==0 and len(free)>=2:a=next((b for b in choices if b['id'] in spirits.values()),a)
        party=sorted(free,key=lambda p:(p['job']!='猎人',E.distance(p,a)))[:min(3,max(2,len(people)-2)) if a['id'] in spirits.values() else 1]
        hunt=z['hunt']=dict(target=a['id'],party=[p['id'] for p in party],until=d+26)
    if not hunt:return
    a=next((b for b in animals if b['id']==hunt['target']),None)
    if not a or beastfolk.protected(z,a,d) or (a.get('flying') and not z['bows']):
        z.pop('hunt')
        return
    party=[p for p in free if p['id'] in hunt['party']]
    if w['stockpile']<6 or d>hunt['until'] or len(party)!=len(hunt['party']):
        z.pop('hunt')
        return
    ready=True
    for p in party:
        busy.add(p['id'])
        p.update(state='idle',task=None,tx=None,ty=None,speech=dict(kind='追猎',text='看，那头'+a['kind']+'！',until=d+1))
        if E.distance(p,a)<=(7 if z['bows'] else 1):continue
        if E.rank(z,p,'风')==3:
            flyer=dict(p,flying=True)
            for _ in range(3):E.approach(w,flyer,a,r)
            p.update(x=flyer['x'],y=flyer['y'])
            ready=False
            continue
        goals={(a['x'],a['y'])}
        if z['bows'] and not W.walkable(w,a['x'],a['y']):
            goals={(x,y) for x in range(a['x']-6,a['x']+7) for y in range(a['y']-6,a['y']+7)
                   if abs(x-a['x'])+abs(y-a['y'])<=7 and W.walkable(w,x,y)}
        path=land.route(w,p,goals)
        if not path:
            z.pop('hunt',None)
            busy.discard(p['id'])
            return
        if path[1]:
            stride=max(1+int('识踪' in p.get('beastLore',[]))+E.rank(z,p,'风'),E.rank(z,p,'雷')*3)
            p['x'],p['y']=path[1][min(len(path[1]),stride)-1]
        ready=False
    if not ready:return
    z.pop('hunt')
    if a['id'] in spirits.values():
        fire=max(E.rank(z,q,'火') for q in party)
        if fire==3:
            z['flames']=[[a['x']+i,a['y']+j,d+4] for i in range(-2,3) for j in range(-2,3) if i*i+j*j<=5]
            record(w,'烈焰漫过猎场，'+a['kind']+'陷入火海。')
        chance=min(.94,.06+.09*len(party)+.06*len(w['steam']['inventions'])+.06*fire+.12*(t['iron']>=4))
        chance=max(.04,chance-.07*(a.get('strength',1)-1)+.12*(a['maxHp']-a['hp']))
        if d<600:chance=min(chance,.18)
        if a.get('flying'):chance=min(.97,chance+.2)
        if r.random()>chance:
            a['hp']=max(1,a['hp']-1)
            q=r.choice(party)
            beastfolk.harm(w,a,q,False)
            record(w,a['kind']+'反扑，'+q['name']+'未能捕获它。',q)
            if r.random()<.055:W.kill(w,q,d,'被'+a['kind']+'反杀',r)
            else:q['hunger']=min(95,q['hunger']+20)
            return
    if a.get('species'):
        k=a['species']
        z['losses'][k]=z['losses'].get(k,0)+1
    W.add_fx(w,'击杀',tile=[a['x'],a['y']],life=10)
    I.death(w,a)
    animals.remove(a)
    p=r.choice(party)
    if a.get('pack'):E.family_loss(w,a,p,r)
    if a['id'] in spirits.values() and r.random()<.6:
        p=max(party,key=lambda q:power(z,q['id'],a['id'][0]))
    if a['kind']=='羊' and z['herd']<6:
        z['herd']+=1
        record(w,p['name']+'带回一只活羊，圈养在村边。',p)
    else:
        z['meat']+=15
        record(w,'、'.join(q['name'] for q in party)+'猎获'+a['kind']+'，肉食入仓。',p)
        if a.get('species') and z.get('lesson'):
            candidates=[q for q in party if q.get('pathElement') in (None,a['id'][0])]
            if candidates:p=r.choice(candidates)
        if (z.get('sealHunt') or (not z.get('shareHunt') and r.random()<(.35 if z.get('lesson') else .08))) and a['id'] in spirits.values():
            I.seal(w,a['id'])
        elif (z.get('shareHunt') or p.get('gifts',{}).get('共情',0)>p.get('gifts',{}).get('野心',0)) and len(party)>1 and len(keys:=I.held(w,a['id']))>1:
            other=next(q for q in party if q!=p)
            transfer(w,a['id'],p,keys[::2])
            transfer(w,a['id'],other,keys[1::2])
        else:
            transfer(w,a['id'],p)
