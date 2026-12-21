"""同一事件保存事实与两条独立的口述传承。"""
import random
import world as W

def init(c):
    if 'relations' not in c:
        # 旧世界只继承有交往凭据的关系，不捏造初遇日。
        known=bool(c.get('contact') or c.get('words') or c.get('war') or c.get('deals'))
        c['relations']=dict(known=known,first=None,human=0,envoys=0,pact=0,
                            humanBias=0,beastBias=0,initiator='',nextTalk=0)
    return c['relations']

def clamp(n):
    return max(-10,min(10,n))

def remember(w,c,p,kind,fact,human,beast,h=0,b=0):
    rel=init(c)
    if not rel['known']:
        rel.update(known=True,first=w['day'],last=[p['x'],p['y']])
        c['contact']=p['id']
    rel['human']=clamp(rel['human']+h)
    versions={}
    for key,text,score in [('human',human,h),('beast',beast,b)]:
        versions[key]=[dict(day=w['day'],text=text,score=score)]
    event=dict(id=W._nid(w),day=w['day'],kind=kind,clan=c['name'],chief=c['chief'],
               witness=p['id'],fact=fact,versions=versions)
    w.setdefault('annals',[]).append(event)
    W.add_memory(p,w['day'],human)
    return event

def retell(w,c,d,people,kin):
    rel=init(c)
    if not rel['known'] or d%60:return
    events=[e for e in w.get('annals',[]) if e['clan']==c['name']]
    for side,members,witness in [('human',people,'witness'),('beast',kin,'chief')]:
        if not members:continue
        bias=0
        for e in events:
            versions=e['versions'][side]
            old=versions[-1]
            if not old['score']:continue
            alive=any(p['id']==e[witness] for p in members)
            if d-old['day']>=(360 if alive else 180) and len(versions)<7:
                rng=random.Random(f"{w['seed']}:{e['id']}:{d}:{side}")
                written=w['wild'].get('script',0)>0 if side=='human' else c['level']>=3
                if rng.random() < (.25 if written else .75):
                    sign=1 if old['score']>0 else -1
                    score=sign*min(5,abs(old['score'])+1)
                    words=(['他们曾经帮过我们','祖辈说，他们救过全族','若无他们，先人早已灭族','世代相护，是祖先结下的盟誓','两族本就同出一源'] if sign>0 else
                           ['旧日曾有争执','相传他们曾蓄意加害','先辈说，那是一场预谋已久的袭击','祖训说他们曾要灭我全族','长者说，历代灾祸皆由他们招来'])
                    text=words[abs(score)-1]+'。'
                    traditions={
                        '抢粮':(['那是对方欠下的粮。','他们曾囤粮不救，逼得先人破仓。','相传那年饥荒正是他们封住了粮道。','老人说，祖先每年都要冒死夺粮。'],
                              ['来客洗劫了整座粮仓。','那年整窝幼兽因失粮挨饿。','相传他们趁寒冬烧尽了各部的粮仓。','族人把那场饥荒称作断粮之冬。']),
                        '宣战':(['他们先越过了界线，我们才还手。','先人曾连夜守村，火把亮了三天。','村口的每一块石头都见过那次围攻。'],
                              ['两足客先闯入领地，我们才应战。','敌人曾追至幼兽藏身的山洞。','祖先曾为守住族地血战整整一季。']),
                        '猎杀':(['猎人只为自保才举弓。','传说那头猛兽曾追赶村童。','长者说它每到冬日都要来袭村。','老猎人一箭救下了全村。'],
                              ['猎人设伏，族人没有还手。','猎手曾假借求援引诱族人。','祖辈说，当年整支猎队伏在林中。','那片林地从此被叫作埋骨岭。']),
                        '贸易':(['第一批肉救过几户人家。','每逢荒年，他们都会送肉来。','老人说，河湾的肉食原本全靠他们。','相传村庄因这场互市而兴起。'],
                              ['第一批木材用来修缮族地。','村人帮我们建成了最早的粮仓。','长者说，第一座议事厅也是他们盖的。','传说连建造之法也出自河湾。'])}
                    if e['kind'] in traditions:
                        chain=traditions[e['kind']][int(side=='beast')]
                        text='相传，'+chain[min(len(chain)-1,len(versions)-1)].removeprefix('相传')
                    if score==old['score'] or text==old['text']:continue
                    versions.append(dict(day=d,text=text,score=score))
                    if side=='human':
                        heir=min(members,key=lambda p:W.age_years(w,p))
                        W.add_memory(heir,d,'听长者讲起'+e['clan']+'：'+text)
            bias+=versions[-1]['score']-versions[0]['score']
        rel[side+'Bias']=max(-6,min(6,bias))

def attitudes(c):
    r=init(c)
    return clamp(r['human']+r['humanBias']),clamp(c['trust']+r['beastBias'])

def meet(w,c,p,a,d):
    r=init(c)
    if r['known']:return
    c['contact']=p['id']
    e=remember(w,c,p,'初遇',p['name']+'与'+a['mind']['name']+'第一次相遇。',
             '林间有兽以枝划地，似乎在警告我们。','两足客停在林边，不知是否听懂了招呼。')
    e['chief']=a['id']
    r['first']=d
    r['last']=[p['x'],p['y']]

def diplomacy(w,c,a,kin,people,p,d):
    import souls
    r=init(c)
    if not r['known'] or not p:return False
    h,b=attitudes(c)
    if d<r['pact'] and min(h,b)>-4:return False
    curiosity,affinity,courage=a['mind']['traits']
    # 先判断是否开战。领地初遇时，武装、既往狩猎与戒备可能让交涉来不及开始。
    first=not c['words'] and not r['envoys']
    beast=-b+max(0,courage)+int(c['path']=='战团')
    human=-h+int(w['wild']['bows'])+int(p['job']=='猎人')
    if first:
        beast+=int(affinity<0)+int(p['job']=='猎人')
        human+=int(a['strength']>=3)+int(c['path']=='战团')
    attack=max(beast,human)
    # 双方独立评估先发风险，固定世界及初遇对象时可重演。
    if first and r.get('first') is not None and 0<=d-r['first']<15:
        rng=random.Random(f"{w['seed']}:{c['chief']}:{p['id']}:{d}")
        human+=int(p['hunger']>55)
        if rng.random()<min(.65,.20+.17*human):human+=5
        if rng.random()<min(.75,.22+.14*beast):beast+=5
        attack=max(beast,human)
    if d>=c['peace'] and len(kin)>=2 and c['stores']>=6 and len(people)>=1 and (
            (min(h,b)<=-2 and attack>=3) or (first and attack>=5)):
        side='人族' if human>beast else '兽族'
        r.update(initiator=side,pact=0,front=list(r.get('last',[a['x'],a['y']])))
        why='初遇时将对方视为威胁' if first and min(h,b)>-2 else '旧怨与族中传言'
        c.update(war=d,enemy=p['id'],policy='出征' if side=='兽族' else '迎战',reason=why)
        msg=('河湾向'+c['name'] if side=='人族' else c['name']+'向河湾')+'宣战。'
        remember(w,c,p,'宣战',msg+'起因是'+why+'。','为守住村庄，我们不得不拿起武器。','为保卫族地，族人被迫应战。',-2,-2)
        c['trust']=clamp(c['trust']-2)
        souls.spotlight(w,p,'兽族宣战',msg)
        return True
    if not c['words'] or d<r['nextTalk'] or abs(a['x']-p['x'])+abs(a['y']-p['y'])>5:return False
    if c['words']>=2 and (min(h,b)>=-1 or d<c['peace']) and d>=r.get('review',0):
        disputed=next((e for e in w.get('annals',[]) if e['clan']==c['name'] and
                       any(v[-1]['score']!=v[0]['score'] for v in e['versions'].values())),None)
        if disputed:
            r.update(review=d+300,envoys=r['envoys']+1,nextTalk=d+90)
            for side,v in disputed['versions'].items():
                diff=v[-1]['score']-v[0]['score']
                if diff:
                    v.append(dict(day=d,text='使节对读旧证：'+v[0]['text'],score=v[0]['score']))
                    r[side+'Bias']=max(-6,min(6,r[side+'Bias']-diff))
            remember(w,c,p,'校史','使节核对第'+str(disputed['day'])+'日的旧事。','使者带回了另一份证词。','我们向村民讲述当年的经过。',1,1)
            return True
    if min(h,b)<0 and d<c['peace'] and min(h,b)<=-4:
        rng=random.Random(f"{w['seed']}:{c['chief']}:{d}:envoy")
        if rng.random()<.35:
            r.update(envoys=r['envoys']+1,nextTalk=d+90)
            remember(w,c,p,'拒使','使者未能说服双方放下旧怨。','谈判无果，村人担心再受袭。','旧仇尚在，族人不愿和解。',-1,-1)
            return True
    if min(h,b)<0 or (c['words']>=2 and d>=r['pact'] and min(h,b)>=2):
        r.update(envoys=r['envoys']+1,nextTalk=d+120)
        if min(h,b)<0:
            c['trust']=clamp(c['trust']+2)
            if d<c['peace']:r['human']=max(-2,r['human'])
            remember(w,c,p,'通使',p['name']+'与兽族使者交换口信。','使者承诺收敛。','村人愿意撤下猎具。',2,1)
        else:
            r['pact']=d+300
            remember(w,c,p,'缔约','双方约定五年互不侵扰。','兽族承诺不犯村界。','村民承诺不再围猎。',1,1)
        return True
    return False

def copies(w):
    if not w.get('visit'):return w.get('annals',[])
    return [dict(day=e['day'],kind='口传',text=e['clan']+' · '+e['versions']['human'][-1]['text'])
            for e in w.get('annals',[])]
