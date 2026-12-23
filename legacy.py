"""薪火相传：家庭、师承与季节。"""
import random
import math
import world as W

def terrain(w):
    """Blend continuous height and moisture fields with a winding river basin."""
    m=w['map']
    width,height=m['w'],m['h']
    rng=random.Random(w['seed'] ^ 0x1A2B)
    sin,cos=math.sin,math.cos
    phase=[rng.uniform(0,math.tau) for _ in range(8)]
    a,b,c,d,e,f,g,h=phase
    scale=rng.uniform(.65,1.45)
    sea=rng.uniform(-1.85,-.78)
    ridge=rng.uniform(1.35,2.1)
    axis=rng.uniform(.12,.88)
    orientation=rng.choice(('north','east','delta','lakes'))
    cx,cy=W.CAMP
    for y,row in enumerate(m['tiles']):
        river=width*axis+min(width*.16,23)*sin(y/19+a)+3*sin(y/6+b)
        river=max(3,min(width-4,river))
        radius=1.65+.8*cos(y/8+c)
        for x in range(width):
            u,v=x*scale,y*scale
            dist=math.hypot(x-cx,y-cy)
            if dist<=3 or (row[x]==6 and dist<6):continue
            if dist<5.5:
                row[x]=0
                continue
            level=(sin(u/11+b)+cos(v/13+c)+.72*sin((u+v)/8+d)
                   +.45*cos((u-v)/5+e)+.22*sin(u/2+v/3+f)+rng.uniform(-.09,.09))
            level+=max(0,10-dist)*.32
            bank=abs(x-river)-radius
            if orientation=='east':
                bank=abs(y-height*axis-min(height*.18,19)*sin(x/17+a)-2*cos(x/4+b))-radius
            elif orientation=='delta':
                fork=river+min(width*.4,max(0,y-height*.2)*.7)+4*sin(y/7+a)
                bank=min(bank,abs(x-fork)-radius*.7)
            elif orientation=='lakes':
                bank=10
            forest=sin(u/6+g)+cos(v/5+h)+.55*sin((u-v)/3+a)
            if level<sea or bank<0:tile=1
            elif level<sea+.17 or bank<1:tile=2
            elif level>ridge and dist>9:tile=9
            else:tile=3 if rng.random()<max(.025,min(.77,.15+.25*forest)) else 0
            row[x]=tile
    # Keep the original settlement accessible even where a river bends around it.
    for p in W.alive_people(w):
        if not W.walkable(w,round(p['x']),round(p['y'])):
            spot=W.nearest_walkable(w,round(p['x']),round(p['y']))
            if spot:p['x'],p['y']=spot
    # A small accessible woodlot provides food and timber even on dry maps.
    angle=rng.random()*math.tau
    x,y=cx+round(7*cos(angle)),cy+round(7*sin(angle))
    for i in range(5,8):
        px,py=cx+round(i*cos(angle)),cy+round(i*sin(angle))
        m['tiles'][py][px]=0
        m['tiles'][py][px-1 if px<=cx else px+1]=3
    W.refresh_forage(w)


def traits(w,p):
    if 'gifts' in p:return
    r=random.Random(str(w['seed'])+p['id'])
    parents=[W.by_id(w,i) for i in p.get('parents',[])]
    p['gifts']={}
    for k in ('观察','创造','记忆','理解','毅力','灵性','领导','魅力','野心','共情'):
        v=r.randint(1,100)
        vals=[q['gifts'][k] for q in parents if q and 'gifts' in q]
        p['gifts'][k]=round(.75*v+.25*sum(vals)/len(vals)) if vals else v
    p.update(tools=0,skill=0,clan=p.get('clan',parents[0].get('clan',0) if parents and parents[0] else 0))

def setup(w,b=None):
    if 'legacy' in w:return
    new=b is not None
    b=b or {}
    s=w['legacy']=dict(hard=max(0,min(3,int(b.get('hard',1)))),kin=b.get('kin','strict'),
        pace=[1,4,10,20][max(0,min(3,int(b.get('pace',2))))],progress=0 if new else 150,
        fields=[],stores=0,loss=0,harvest=0,log=[],gather=0,eaten=0)
    if new:
        if b.get('region'):
            import regions
            regions.generate(w,b['region'])
        else:terrain(w)
        n=max(0,min(24,int(b.get('count',4))))
        groups=max(0,min(4,int(b.get('groups',0))))
        people=w['people']
        del people[n:]
        ids={p['id'] for p in people}
        for p in people:
            if p['partner'] not in ids:p['partner']=None
            p['rel']={i:v for i,v in p['rel'].items() if i in ids}
            if b.get('fate')!='custom':p['job']='采集者'
        r=random.Random(w['seed'])
        import wild
        for j in range(len(people),n+groups*4):
            g=0 if j<n else 1+(j-n)//4
            if 'regions' in w['map']:
                cx,cy=W.camp(w)
                x,y=W.nearest_walkable(w,cx+r.randint(-3,3),cy+r.randint(-3,3)) or (cx,cy)
            else:x,y=W.nearest_walkable(w,21+g*4,12+g*3) or W.CAMP
            name=wild.name(w,r,{q['name'] for q in people})
            p=W._base_person('p'+str(j+1),name,'mf'[j%2],-60*r.randint(18,27),r.randint(70,84),'好奇','生于河湾','采集者',x,y)
            p.update(clan=g,family=p['id'])
            for q in people:
                for u,v in ((p,q),(q,p)):u['rel'][v['id']]=dict(love=0,trust=25,hate=0)
            W.add_memory(p,1,'族人在河湾点起了火。')
            people.append(p)
        for p in people:
            mate=W.by_id(w,p.get('partner'))
            if mate and not allowed(w,p,mate):
                from intent import Reject
                raise Reject('近亲禁婚时不能将手足同时设为伴侣。')
        w['notices']=[]
        w['archive']=[]
        W.add_notice(w,'world',f"河湾初开，世上共有{len(people)}位初民。")
        w['stockpile']=len(people)*6
        # 入世新纪世保留第 9 日求缘与第 24 日坏粮/求食的脚本开场；旧模式仍跳过脚本。
        if w.get('era') != 'oath':
            w['script'].update(hardship=True,hardship_prayer=True)
    for p in w['people']:traits(w,p)

def close(a,b):
    x,y=set(a.get('parents',[])),set(b.get('parents',[]))
    return bool(b['id'] in a.get('siblings',[]) or x&y or a['id'] in y or b['id'] in x)

def allowed(w,a,b):
    return 'legacy' not in w or (a is not b and (w['legacy']['kin']!='strict' or not close(a,b)))

def news(w,p,msg):
    s=w['legacy']
    s['log']=(s['log']+[f"第{w['year']}年 · "+msg])[-12:]
    W.add_memory(p,w['day'],msg)
    W.add_notice(w,'world',msg,p['id'])
    if '第一次尝试' in msg or '试验成功' in msg:
        import souls
        souls.recommend(w,p,'首创'+msg.split('改良了')[-1] if '改良了' in msg else '首创播种',msg)

def inherit(w,p):
    if 'legacy' not in w:return
    heirs=[q for q in W.alive_people(w) if p['id'] in q.get('parents',[])]
    mate=W.by_id(w,p.get('partner'))
    if mate and mate['alive']:heirs.append(mate)
    for i,f in enumerate(w['legacy']['fields']):
        if f['owner']==p['id']:f['owner']=heirs[i%len(heirs)]['id'] if heirs else None
    if heirs:
        for i in range(p.get('tools',0)):heirs[i%len(heirs)]['tools']+=1
        if p.get('tools'):news(w,heirs[0],heirs[0]['name']+'等人继承了'+p['name']+'的家产。')
    p['tools']=0

def season(d):return ((d-1)//15)%4
def capacity(w):return 30+w['legacy']['stores']*100+sum(20 for a in w.get('town',{}).get('sites',[]) if a['kind']=='民居' and a['hp'])

def daily(w,d,r,alive):
    s=w['legacy']
    for p in alive:traits(w,p)
    if d%15==1:
        s.update(loss=0,gather=0,eaten=0)
    food=w['stockpile']
    decay=min(food,round(food*(.004 if alive else .04)+max(0,food-capacity(w))*.12,1))
    if not alive:decay=min(food,max(.1,decay))
    w['stockpile']=round(food-decay,1)
    s['loss']=round(s['loss']+decay,1)
    z=w.get('wild')
    if z and d%15==1 and z['meat']:z['meat']-=max(1,z['meat']//10)
    if d%15!=1:return
    s['fields']=[f for f in s['fields'] if W.tile_at(w,f['x'],f['y'])==5]
    adults=[p for p in alive if W.age_years(w,p)>=16 and not p.get('avatar')]
    if not adults:
        if not alive and not s.get('ended'):
            s['ended']=d
            last=max(w['people'],key=lambda a:a.get('died_day') or 0,default=None)
            if last:news(w,last,last['name']+'因'+last['cause']+'离世，河湾再无人烟。')
        return
    s.pop('ended',None)
    for p in adults:
        mate=W.by_id(w,p.get('partner'))
        if mate and not mate['alive'] and d>p.get('grief_until',0):p['partner']=None
    singles=[p for p in adults if not p['partner'] and 18<=W.age_years(w,p)<=52 and not p.get('choice') and not p['twists']]
    r.shuffle(singles)
    for p in singles:
        if p['partner']:continue
        options=[q for q in singles if not q['partner'] and q['sex']!=p['sex'] and allowed(w,p,q) and abs(W.age_years(w,q)-W.age_years(w,p))<17 and p.get('avoid')!=q['id'] and q.get('avoid')!=p['id'] and not any(u['rel'][v['id']]['hate']>20 for u,v in ((p,q),(q,p)))]
        if not options:continue
        q=max(options,key=lambda q:p['rel'][q['id']]['love']+r.random()*10)
        for u,v in ((p,q),(q,p)):
            rel=u['rel'][v['id']]
            rel.update(love=min(100,rel['love']+r.randint(4,12)),trust=min(100,rel['trust']+6))
            u['suitor']=v['id']
        if all(u['rel'][v['id']]['love']>=70 and u['rel'][v['id']]['trust']>=40 for u,v in ((p,q),(q,p))):
            W.form_couple(w,p,q,d)
    for p in alive:
        age=W.age_years(w,p)
        if age>=16:continue
        kin=[a for a in adults if a['id'] in p.get('parents',[])]
        if not kin:
            guardian=W.by_id(w,p.get('guardian'))
            if not guardian or not guardian['alive']:
                guardian=max(adults,key=lambda a:a['gifts']['共情'])
                p['guardian']=guardian['id']
                news(w,p,guardian['name']+'收养了'+p['name'])
        if age<7:continue
        if not p.get('noticed') and max(p['gifts'].values())>=97:
            import souls
            talent=max(p['gifts'],key=p['gifts'].get)
            souls.recommend(w,p,'天赋'+p['id'],p['name']+'幼时便展现出罕见的'+talent+'天赋')
            p['noticed']=True
        master=W.by_id(w,p.get('master'))
        if not master or not master['alive']:
            master=max(adults,key=lambda a:a['skill']+r.random()*4)
            p['master']=master['id']
            news(w,p,p['name']+'拜'+master['name']+'为师，学习'+master['job']+'的手艺。')
        p['trade']=master['job']
        p['skill']=min(master['skill'],p['skill']+1+p['gifts']['理解']//50)
    if season(d)==0:
        lead=max(adults,key=lambda a:a['gifts']['观察']+a['gifts']['创造'])
        s['progress']+=.5+(lead['gifts']['观察']+lead['gifts']['创造'])/300
        if w.get('wood',0)>=5 and food>capacity(w)*.7 and capacity(w)<len(alive)*18:
            w['wood']-=5
            s['stores']+=1
            news(w,lead,'族人建起储粮窖，新增百份仓容。')
        for level,job in [(5,'猎人'),(12,'木匠'),(60,'草医'),(100,'抄书人')]:
            if s['progress']>=level*s['pace'] and not any(a['job']==job for a in adults):
                worker=next((a for a in adults if a['job']=='采集者'),None)
                if worker:worker['job']=job
        if s['progress']>=s['pace']:
            for p in adults:
                if w.get('wood',0)>0 and p['tools']<3:
                    w['wood']-=1
                    p['tools']+=1
            rich=max(adults,key=lambda p:p['tools'])
            poor=min(adults,key=lambda p:p['tools'])
            if rich['tools']-poor['tools']>=2:
                rich['tools']-=1
                poor['tools']+=1
                if poor['skill']>rich['skill']:
                    rich['skill']+=1
                    news(w,rich,rich['name']+'用工具换取了'+poor['name']+'的手艺。')
                else:news(w,poor,rich['name']+'赠给'+poor['name']+'一件工具。')
        if s['progress']>=30*s['pace']:
            if not s['fields']:news(w,lead,lead['name']+'第一次尝试在河湾播种。')
            squares=[(x,y) for y in range(W.camp(w)[1]-4,W.camp(w)[1]+8) for x in range(W.camp(w)[0]-6,W.camp(w)[0]+10) if W.tile_at(w,x,y)==0 and not __import__('town').taken(w,x,y)]
            if squares and len(s['fields'])<len(adults):
                x,y=r.choice(squares)
                W._tiles(w)[y][x]=5
                farmer=min(adults,key=lambda a:(sum(f['owner']==a['id'] for f in s['fields']),-a['gifts']['观察']-a['gifts']['创造']))
                s['fields'].append(dict(x=x,y=y,owner=farmer['id'],soil=100))
            for f in s['fields']:
                owner=W.by_id(w,f['owner']) or lead
                f['owner']=owner['id']
                f['sown']=w['stockpile']>=2
                if f['sown']:
                    w['stockpile']-=2
                    if owner['job']=='采集者':owner['job']='农人'
    if season(d)==2:
        s['harvest']=0
        for f in s['fields']:
            if not f.get('sown') or W.tile_at(w,f['x'],f['y'])!=5:continue
            p=W.by_id(w,f['owner']) or adults[0]
            yield0=round((24+p['skill']*2+p['tools'])*f['soil']/100*r.uniform(.7,1.3))
            if d<w['weather']['drought_until'] or d<w['weather']['flood_until']:yield0//=2
            if d<w['weather'].get('fertile_until',0):yield0=round(yield0*1.5)
            s['harvest']+=yield0
            w['stockpile']+=yield0
            f.update(sown=False,soil=max(45,f['soil']-4) if p['skill']<4 else min(100,f['soil']+3))
            if p['skill']<12 and r.randrange(650)<p['gifts']['创造']:
                p['skill']+=1
                if p['skill']>=3:p['job']='农学家'
                news(w,p,p['name']+'试验成功，改良了'+['选种','深耕','灌溉','轮作'][min(3,p['skill']-1)]+'。')

def summary(w):
    if 'legacy' not in w:return {}
    s=w['legacy']
    demand=sum(.6 if W.age_years(w,p)<16 else 1 for p in W.alive_people(w))
    return dict(s,season='春夏秋冬'[season(w['day'])],capacity=capacity(w),days=int(w['stockpile']/demand) if demand else '—')

def profile(w,p):
    def name(i):
        q=W.by_id(w,i)
        return q['name'] if q else '无'
    return dict(gifts=p.get('gifts',{}),master=name(p.get('master')),guardian=name(p.get('guardian')),
        parents=[name(i) for i in p.get('parents',[])],children=[q['name'] for q in w['people'] if p['id'] in q.get('parents',[])],
        clan=p.get('clan',0),tools=p.get('tools',0),skill=p.get('skill',0),
        plots=sum(f['owner']==p['id'] for f in w.get('legacy',{}).get('fields',[])))