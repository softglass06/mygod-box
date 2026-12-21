"""兽族自主聚落。每季议事，接触必须由在场的双方完成。"""
import random
from collections import Counter
import world as W

# 好奇、亲和、勇气。所有持有的元素都参与计算。
TEMPER={'水':(0,2,-1),'火':(0,-1,2),'风':(2,0,0),'雷':(1,-1,1),'土':(-1,1,0)}
NAMES={'水':'涟','火':'烬','雷':'霆','风':'岚','土':'砾'}
LESSONS={'水':'辨泉','火':'熏肉','风':'识踪','雷':'观雷','土':'培土'}

def record(w,c,msg,p=None):
    line=c['name']+' · '+msg
    c['memory']=(c['memory']+[[w['day'],msg]])[-10:]
    W.add_notice(w,'兽史',line)
    w.setdefault('archive',[]).append(dict(w['notices'][-1]))
    if p:W.add_memory(p,w['day'],line)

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
    c['trust']=max(-10,c['trust']-(7 if killed else 4))
    c['loss']+=int(killed)
    c['enemy']=hunter['id']
    for q in z['animals']:
        if q.get('pack')==a['pack'] and q.get('mind'):
            change(q,'遭到猎杀',(0,-2,-1 if killed else 1))
    record(w,c,hunter['name']+('猎杀了' if killed else '射伤了')+a['kind']+'，族人记下了猎手的名字。',hunter)

def protected(z,a,d):
    c=z.get('clans',{}).get(a.get('pack'),{})
    return c.get('name') and (c['trust']>=2 or d<c['peace'] or c['war'])

def contact(w,c,a,p,d):
    z=w['wild']
    name=a['mind']['name']
    c['contact']=p['id']
    if c['words']<2:
        c['words']+=1
        msg=('以树枝画出河流，'+p['name']+'指认了河对岸的村庄。' if c['words']==1 else
             '学会了人言中的“交换”，'+p['name']+'也能听懂它的问候。')
        record(w,c,name+msg,p)
        change(a,'互认言语',(1,1,0))
        c['trust']=min(10,c['trust']+1)
        return
    if d>=c['peace'] and d>=c.get('appeal',0) and w['stockpile']<max(8,len(W.alive_people(w))*2) and c['stores']>=5:
        c['appeal']=d+90
        if c['trust']+a['mind']['traits'][1]>=4:
            c['stores']-=4
            w['stockpile']+=4
            change(a,'接济邻村',(0,1,0))
            record(w,c,'村中缺粮，'+name+'应'+p['name']+'之请送出四份干肉。',p)
        elif p['hunger']>=40 or w['stockpile']<4:
            c['stores']-=4
            w['stockpile']+=4
            c.update(trust=max(-10,c['trust']-7),enemy=p['id'])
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
        change(a,'结识老师',(1,1,0))
    elif c['stores']>=4 and w.get('wood',0)>=14 and z['meat']<max(12,len(W.alive_people(w))*3) and c['timber']<8:
        c['stores']-=3
        c['timber']+=2
        w['wood']-=2
        z['meat']+=3
        c['deals']+=1
        change(a,'互市守约',(0,1,0))
        if c['deals']<=2 or c['deals']%10==0:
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
        if c['trust']<0:weights['战团']+=2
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
    target=min(people,key=lambda p:E.distance(a,p),default=None)
    if c['war']:
        if not any(p['id']==c['enemy'] for p in people) or len(kin)<2 or d-c['war']>=60 or c['stores']<3:
            c.update(war=False,peace=d+180,trust=-1,policy='休战',reason='战事消耗，族人要求休养')
            change(a,'经历战乱',(0,1,-2))
            record(w,c,'撤回战士，立下三年休战之约。')
        else:
            fight(w,c,kin,people,d)
        return
    if c['trust']<=-3 and d>=c['peace']:
        enemy=W.by_id(w,c.get('enemy'))
        if enemy and enemy['alive']:target=enemy
        if target and len(kin)>=2 and courage-c['trust']>=5 and c['stores']>=6:
            c.update(war=d,enemy=target['id'],policy='出征',reason='旧怨未解，议事者主张报复')
            record(w,c,'因积怨向河湾宣战，追讨'+target['name']+'。',target)
            import souls
            souls.spotlight(w,target,'兽族宣战',c['name']+'向河湾宣战。')
            return
        c.update(policy='避世',reason='族人受伤，选择远离猎场')
        c['trust']+=1
        return
    if c['stores']>=12 and c['level']==0 and not c['deals']:
        c['stores']-=8
        c['level']=1
        record(w,c,'集体储备充足，族人自行挖成地窖。')
    if not target or (curiosity+affinity<0 and not c['words'] and d%90):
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
    if sum(q['strength'] for q in near)+int(c['path']=='战团')>guard:
        take=min(5,max(0,int(w['stockpile'])))
        w['stockpile']-=take
        c['stores']+=take
        p['hunger']=min(98,p['hunger']+20)
        record(w,c,'冲破防线，夺走了'+str(take)+'份口粮。',p)
    else:
        for b in near:b['hp']=max(1,b['hp']-1)
        c['stores']=max(0,c['stores']-5)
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
        for b in kin:
            if b.get('vengeance') or b.get('prey') or b.get('flee',0)>d:continue
            if c['war']:
                goal=W.by_id(w,c.get('enemy'))
                if not goal or not goal['alive']:continue
            elif b['id']==c['chief'] and c['policy'] in ('探路','访学','互市') and people:
                goal=min(people,key=lambda p:E.distance(b,p))
            else:
                goal=dict(zip(('x','y'),c['home']))
                if E.distance(b,goal)<5:continue
            E.approach(w,b,goal,r)
            if c['path']=='远行' or c['war']:E.approach(w,b,goal,r)
