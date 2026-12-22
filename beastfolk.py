"""兽族自主聚落。每季议事，接触必须由在场的双方完成。"""
import random
from collections import Counter
import world as W
import chronicles as C

# 好奇、亲和、勇气。所有持有的元素都参与计算。
TEMPER={'水':(0,2,-1),'火':(0,-1,2),'风':(2,0,0),'雷':(1,-1,1),'土':(-1,1,0)}
NAMES={'水':'涟','火':'烬','雷':'霆','风':'岚','土':'砾'}
LESSONS={'水':'辨泉','火':'熏肉','风':'识踪','雷':'观雷','土':'培土'}

def record(w,c,msg,p=None):
    line=c['name']+' · '+msg
    c['memory']=(c['memory']+[[w['day'],msg]])[-10:]
    W.add_notice(w,'兽史',line)
    w.setdefault('archive',[]).append(dict(w['notices'][-1]))


def awaken(w,a,d):
    rng=random.Random(str(w['seed'])+'mind'+a['id'])
    weights=Counter(k[0] for k,v in w['wild']['spirits'].items() if v==a['id'])
    traits=[round(sum(TEMPER[k][i]*n for k,n in weights.items())/max(1,sum(weights.values())))+rng.randint(-2,2) for i in range(3)]
    a['mind']=dict(day=d,name=NAMES[a['id'][0]]+rng.choice('川禾舟岩泉灯青野星')+'溪川羽林山石原野雪木云风月岚霜谷昼夜岫砂'[int(a['id'][1:])%20],
                   born=traits,traits=traits.copy(),events=[])

def change(a,why,delta):
    m=a['mind']
    m['traits']=[max(-6,min(6,v+x)) for v,x in zip(m['traits'],delta)]
    m['events']=(m['events']+[why])[-5:]

def harm(w,a,hunter,killed):
    z=w['wild']
    c=z.get('clans',{}).get(a['pack'],{})
    if not c.get('name'):
        z.setdefault('earlyHarm',{}).setdefault(a['pack'],0)
        z['earlyHarm'][a['pack']]+=2 if killed else 1
        return
    C.remember(w,c,hunter,'猎杀' if killed else '猎伤',hunter['name']+('猎杀' if killed else '击伤')+a['kind']+'。',
               '猎人为村庄寻找食物，遭到野兽反扑。','猎手突袭，族人遭难。',-1,-2)
    c['trust']=max(-10,c['trust']-(7 if killed else 4))
    c['loss']+=int(killed)
    c['enemy']=hunter['id']
    for q in z['animals']:
        if q.get('pack')==a['pack'] and q.get('mind'):
            change(q,'遭到猎杀',(0,-2,-1 if killed else 1))
    record(w,c,hunter['name']+('猎杀了' if killed else '射伤了')+a['kind']+'，族人记下了猎手的名字。',hunter)

def protected(z,a,d):
    c=z.get('clans',{}).get(a.get('pack'),{})
    return c.get('name') and (C.init(c)['pact']>d or c['trust']>=2 or d<c['peace'] or c['war'])

def contact(w,c,a,p,d):
    z=w['wild']
    C.meet(w,c,p,a,d)
    name=a['mind']['name']
    c['contact']=p['id']
    if c['words']<2:
        c['words']+=1
        msg=('以树枝画出河流，'+p['name']+'指认了河对岸的村庄。' if c['words']==1 else
             '学会了人言中的“交换”，'+p['name']+'也能听懂它的问候。')
        record(w,c,name+msg,p)
        W.add_memory(p,d,'我与林中的来客用手势和声音问候。')
        change(a,'互认言语',(1,1,0))
        c['trust']=min(10,c['trust']+1)
        return
    if d>=c['peace'] and d>=c.get('appeal',0) and w['stockpile']<max(8,len(W.alive_people(w))*2) and c['stores']>=5:
        c['appeal']=d+90
        if c['trust']+a['mind']['traits'][1]>=4:
            c['stores']-=4
            w['stockpile']+=4
            C.remember(w,c,p,'赈济','兽族送给河湾四份干肉。','饥年得到四份救命粮。','族人分出余粮，救助邻居。',2,1)
            change(a,'接济邻村',(0,1,0))
            record(w,c,'村中缺粮，'+name+'应'+p['name']+'之请送出四份干肉。',p)
        elif p['hunger']>=40 or w['stockpile']<4:
            c['stores']-=4
            w['stockpile']+=4
            c.update(trust=max(-10,c['trust']-7),enemy=p['id'])
            C.remember(w,c,p,'抢粮',p['name']+'借粮遭拒，抢走四份干肉。','村人忍饥多日，取回四份干肉救急。','我们拒绝借粮，来客便强夺四份干肉。',-1,-2)
            change(a,'粮仓被抢',(0,-2,1))
            record(w,c,'借粮遭拒后，'+p['name']+'带人抢走四份干肉。',p)
        else:
            record(w,c,name+'拒绝借粮，'+p['name']+'空手而回。',p)
        return
    if c['trust']<0:
        c['trust']+=1
        record(w,c,p['name']+'放下武器，双方同意再谈。',p)
        return
    if not c['craft']:
        c['craft']='储粮'
        skill=LESSONS[a['element']]
        p.setdefault('beastLore',[])
        if skill not in p['beastLore']:p['beastLore'].append(skill)
        record(w,c,p['name']+'教会族人储粮，向'+name+'学得「'+skill+'」。',p)
        C.remember(w,c,p,'互学','双方交流储粮与'+skill+'。','用储粮法换来了'+skill+'。','我们教会村人'+skill+'，也学会了储粮。',2,1)
        change(a,'结识老师',(1,1,0))
    elif c['stores']>=4 and w.get('wood',0)>=14 and z['meat']<max(12,len(W.alive_people(w))*3) and c['timber']<8:
        c['stores']-=3
        c['timber']+=2
        w['wood']-=2
        z['meat']+=3
        c['deals']+=1
        change(a,'互市守约',(0,1,0))
        if c['deals']<=2 or c['deals']%10==0:
            C.remember(w,c,p,'贸易','河湾以两份木材换三份肉。','用木材换回肉食。','用余肉换来建材。',1,1)
            record(w,c,p['name']+'以两份木材换回三份肉，第'+str(c['deals'])+'次成交。',p)
    else:return
    c['trust']=min(10,c['trust']+2)

def council(w,key,c,kin,people,d):
    import ecology as E
    z=w['wild']
    for a in kin:
        if a.get('mind'):continue
        threshold=60+random.Random(str(w['seed'])+a['id']).randrange(0,16)*15
        if c['days']>=threshold or a['strength']>=3 or a['hp']<a['maxHp']:
            awaken(w,a,d)
    awake=[a for a in kin if a.get('mind')]
    if not awake:return
    a=max(awake,key=lambda b:(b['strength']+b['mind']['traits'][1],-b['mind']['day']))
    m=a['mind']
    if 'name' not in c:
        c.update(name=a['species']+'·'+m['name']+'部',home=[a['x'],a['y']],memory=[],stores=0,
                 timber=0,trust=-min(8,z.get('earlyHarm',{}).get(key,0)),loss=0,words=0,war=False,
                 peace=0,deals=0,craft='',contact=None,chief=a['id'],level=0,policy='',reason='')
        record(w,c,m['name']+'开智，在此立下族地。'+('族人仍记得早年的猎杀。' if c['trust'] else ''))
    if c['chief']!=a['id']:
        c['chief']=a['id']
        record(w,c,m['name']+'得到族人推举，开始主持议事。')
    curiosity,affinity,courage=m['traits']
    # 经验可推翻早期选择，战争和贸易也会改变下一次议事。
    if not c.get('path') or d%60==0:
        weights={'远行':curiosity,'共济':affinity,'战团':courage,'屯粮':1-curiosity}
        if c['loss']:weights['屯粮']+=min(c['loss'],3)
        if C.attitudes(c)[1]<0:weights['战团']+=2
        if c['deals']>=2:weights['共济']+=2
        path=max(weights,key=weights.get)
        if path!=c.get('path'):
            c['path']=path
            why=m['events'][-1] if m['events'] else '初立族地'
            record(w,c,why+'后，'+m['name']+'提议以「'+path+'」为族中首务。')
    c['stores']=min(45,c['stores']+len(kin)+int(bool(c['craft']))*2+c['level']+2*(c['path']=='屯粮'))
    if c['path']=='共济':
        hurt=min(kin,key=lambda b:b['hp']-b['maxHp'])
        if hurt['hp']<hurt['maxHp'] and c['stores']>=2:
            hurt['hp']+=1
            c['stores']-=2
    if d%60==0 and c['level']<3 and c['stores']>=10 and len(kin)>=2:
        c['stores']-=5
        c['timber']+=1+int(c['path']=='屯粮')
    if c['timber']>=4 and c['level']<3:
        c['timber']-=4
        c['level']+=1
        record(w,c,'合力建成了'+['粮仓','议事厅','传习所'][c['level']-1]+'。')
    if c['level']>=2 and d%60==0:
        # 议事厅让成员的经历也能改变首领的主张。
        for i in range(3):
            mean=sum(b['mind']['traits'][i] for b in awake)/len(awake)
            if abs(mean-m['traits'][i])>=1:
                m['traits'][i]+=1 if mean>m['traits'][i] else -1
    if c['level']==3:
        for b in kin:
            if not b.get('mind'):awaken(w,b,d);break
    rel=C.init(c)
    C.retell(w,c,d,people,kin)
    nearby=[p for p in people if E.distance(a,p)<=5]
    target=min(nearby,key=lambda p:E.distance(a,p),default=None)
    if target:C.meet(w,c,target,a,d)
    if rel['known'] and not target:
        target=next((p for p in people if p['id']==c.get('enemy')),None) or next((p for p in people if p['id']==c.get('contact')),None)
    if c['war']:
        if not any(p['id']==c['enemy'] for p in people) or len(kin)<2 or d-c['war']>=60 or c['stores']<3:
            witness=next((q for q in people if q['id']==c['enemy']),None)
            if witness:
                C.remember(w,c,witness,'议和','两族约定休战三年。','村庄守住了和平。','族人以撤兵换得休养之期。',1,1)
            rel['nextTalk']=d+15
            rel['human']=max(-4,rel['human'])
            c.update(war=False,peace=d+180,trust=-1,policy='休战',reason='战事消耗，族人要求休养')
            change(a,'经历战乱',(0,1,-2))
            record(w,c,'撤回战士，立下三年休战之约。')
        else:
            fight(w,c,kin,people,d)
        return
    if target and (target in nearby or c.get('enemy')==target['id'] or (rel.get('first') is not None and d-rel['first']<15)):
        if C.diplomacy(w,c,a,kin,people,target,d):return
    if c['stores']>=12 and c['level']==0 and not c['deals']:
        c['stores']-=8
        c['level']=1
        record(w,c,'集体储备充足，族人自行挖成地窖。')
    if not nearby:
        exploring=curiosity+affinity>=0 or d%90==0 or rel['known']
        c.update(policy='探路' if exploring else '守土',reason='沿旧路寻访' if rel['known'] else '在族地周围探索' if exploring else '尚未相遇，留守族地')
        return
    rel['last']=[target['x'],target['y']]
    if curiosity+affinity<0 and not c['words'] and d%90:
        c.update(policy='守土',reason='尚未相遇，留守族地')
        return
    c.update(policy='互市' if c['craft'] else '访学' if c['words'] else '探路',
             reason='往来守信，愿意交换' if c['trust']>=2 else '寻找邻居，试探来意')
    if E.distance(a,target)<=5:contact(w,c,a,target,d)

def fight(w,c,kin,people,d):
    import ecology as E
    p=next((q for q in people if q['id']==c['enemy']),None)
    if not p:return
    c['stores']-=3
    near=[b for b in kin if E.distance(b,p)<=3]
    if not near:return
    guard=sum(E.distance(q,p)<=4 for q in people)+int(w['wild']['bows'])*2
    if C.init(c)['initiator']=='人族':
        if guard>=sum(q['strength'] for q in near):
            take=min(c['stores'],4)
            c['stores']-=take
            w['stockpile']+=take
            for b in near:b['hp']=max(1,b['hp']-1)
            C.remember(w,c,p,'战斗','村民夺走了'+str(take)+'份储肉。','村人出击夺回给养。','入侵者劫走了族粮。',-1,-2)
        else:
            p['hunger']=min(98,p['hunger']+20)
            C.remember(w,c,p,'战斗','人族进攻被击退。','出征受挫，村人负伤。','守卫击退了侵犯领地的村民。',-2,-1)
        return
    if sum(q['strength'] for q in near)+int(c['path']=='战团')>guard:
        take=min(5,max(0,int(w['stockpile'])))
        w['stockpile']-=take
        c['stores']+=take
        p['hunger']=min(98,p['hunger']+20)
        C.remember(w,c,p,'战斗','兽族夺走'+str(take)+'份口粮。','兽群闯入村庄抢粮。','战士讨回了欠下的口粮。',-2,-1)
        record(w,c,'冲破防线，夺走了'+str(take)+'份口粮。',p)
    else:
        for b in near:b['hp']=max(1,b['hp']-1)
        c['stores']=max(0,c['stores']-5)
        C.remember(w,c,p,'战斗','兽族进攻被击退。','村民守住了家园。','族人遭阻击负伤。',-1,-2)
        record(w,c,p['name']+'率乡人守住村口，来袭者负伤。',p)

def step(w,beasts,d,r):
    import ecology as E
    if d%3:return
    z=w['wild']
    groups={}
    for a in beasts:groups.setdefault(a['pack'],[]).append(a)
    people=[p for p in W.alive_people(w) if W.age_years(w,p)>=16 and p['id']!=(w.get('visit') or {}).get('id')]
    for key,kin in groups.items():
        c=z.get('clans',{}).get(key)
        if not c:continue
        if d%15==0:council(w,key,c,kin,people,d)
        if not c.get('name'):continue
        C.init(c)
        # 由真正相遇的族人带回消息；非首领也能成为第一位目击者。
        if not c['relations']['known']:
            for scout in kin:
                if not scout.get('mind'):continue
                witness=next((p for p in people if E.distance(scout,p)<=5),None)
                if witness:
                    C.meet(w,c,witness,scout,d)
                    break
        for b in kin:
            if b.get('vengeance') or b.get('prey') or b.get('flee',0)>d:continue
            if c['war']:
                if c['relations']['initiator']=='人族':
                    goal=dict(zip(('x','y'),c['relations'].get('front',c['home'])))
                    E.approach(w,b,goal,r)
                    continue
                enemy=W.by_id(w,c.get('enemy'))
                if not enemy or not enemy['alive']:continue
                if E.distance(b,enemy)<=5:
                    c['relations']['last']=[enemy['x'],enemy['y']]
                goal=dict(zip(('x','y'),c['relations'].get('last',c['home'])))
            elif b.get('flying') and w.get('era')=='oath':
                # 入世：开智后的飞行族不再停在族地不动（独立随机源，不扰动旧世界的随机序列）
                rr=random.Random(str(w['seed'])+':'+b['id']+':'+str(d))
                home=dict(zip(('x','y'),c['home']))
                if b['id']==c['chief'] and c['policy'] in ('探路','访学','互市'):
                    visible=[p for p in people if E.distance(b,p)<=5]
                    if visible:
                        tgt=min(visible,key=lambda p:E.distance(b,p))
                        C.meet(w,c,tgt,b,d)
                        c['relations']['last']=[tgt['x'],tgt['y']]
                        E.approach(w,b,tgt,rr)
                        continue
                    last=c['relations'].get('last')
                    roam=b.get('roam')
                    if (last and d%90<45 and E.distance(b,dict(zip(('x','y'),last)))>1):
                        goal=dict(zip(('x','y'),last))
                    elif not roam or d>=roam[0] or E.distance(b,dict(x=roam[1],y=roam[2]))<=1:
                        tx=max(0,min(w['map']['w']-1,b['x']+rr.randint(-16,16)))
                        ty=max(0,min(w['map']['h']-1,b['y']+rr.randint(-12,12)))
                        b['roam']=[d+10,tx,ty]
                        goal=dict(x=tx,y=ty)
                    else:
                        goal=dict(x=roam[1],y=roam[2])
                else:
                    roam=b.get('roam')
                    far=E.distance(b,home)>10
                    if far:
                        goal=home
                    elif not roam or d>=roam[0] or E.distance(b,dict(x=roam[1],y=roam[2]))<=1:
                        tx=max(0,min(w['map']['w']-1,c['home'][0]+rr.randint(-8,8)))
                        ty=max(0,min(w['map']['h']-1,c['home'][1]+rr.randint(-6,6)))
                        b['roam']=[d+10,tx,ty]
                        goal=dict(x=tx,y=ty)
                    else:
                        goal=dict(x=roam[1],y=roam[2])
                E.approach(w,b,goal,rr)
                E.approach(w,b,goal,rr)
                continue
            elif b['id']==c['chief'] and c['policy'] in ('探路','访学','互市'):
                visible=[p for p in people if E.distance(b,p)<=5]
                if visible:
                    goal=min(visible,key=lambda p:E.distance(b,p))
                    C.meet(w,c,goal,b,d)
                    c['relations']['last']=[goal['x'],goal['y']]
                elif c['relations'].get('last') and d%90<45:
                    goal=dict(zip(('x','y'),c['relations']['last']))
                else:
                    if not c.get('trail') or d%45==0 or [b['x'],b['y']]==c['trail']:
                        c['trail']=[max(0,min(w['map'][dim]-1,b[axis]+r.randint(-16,16)))
                                    for dim,axis in [('w','x'),('h','y')]]
                        c.pop('route',None)
                    goal=dict(zip(('x','y'),c['trail']))
                    if not b.get('flying'):
                        import land
                        if not c.get('route'):
                            route=land.route(w,b,{tuple(c['trail'])}) if W.walkable(w,*c['trail']) else None
                            if route:c['route']=route[1]+[route[0]]
                            else:c.pop('trail',None)
                        if c.get('route'):
                            path=c['route']
                            for _ in range(2 if c['path']=='远行' else 1):
                                if not path:break
                                x,y=path.pop(0)
                                if abs(b['x']-x)+abs(b['y']-y)!=1 or not W.walkable(w,x,y):
                                    path.clear()
                                    break
                                b.update(x=x,y=y)
                            continue
            else:
                goal=dict(zip(('x','y'),c['home']))
                if E.distance(b,goal)<5:continue
            E.approach(w,b,goal,r)
            if c['path']=='远行' or c['war']:E.approach(w,b,goal,r)
