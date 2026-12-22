"""凡人的身份、个人感受、注视与生死。"""
import random
import time
import re
import world as W
from intent import Reject

def setup(w,b):
    rng=random.Random(w['seed'])
    mode=b.get('fate','fixed')
    people=w['people']
    if mode=='custom' and (len(b.get('profiles',[]))!=4 or not all(isinstance(x,dict) for x in b['profiles'])):raise Reject('请填写四名初民。')
    if mode!='fixed':
        for i,p in enumerate(people):
            p.update(memory=[],journal=[],partner=None,family=p['id'])
            for rel in p['rel'].values():
                rel.update(love=0,trust=20,hate=0)
            if mode in ('random','custom'):
                data=(b.get('profiles') or [{}]*4)[i] if mode=='custom' else {}
                try:age=int(data.get('age',rng.randint(19,44)))
                except (TypeError,ValueError):raise Reject('请填入年龄。')
                if not 18<=age<=65:raise Reject('初民年龄应在18至65岁之间。')
                if data.get('sex') in ('m','f'):p['sex']=data['sex']
                p['born_day']=1-age*60
                p['job']=str(data.get('job') or rng.choice(['农人','猎人','木匠','草医','抄书人','矿工']))[:10]
                p['traits']={'label':str(data.get('trait') or rng.choice(['好奇','温婉','倔强','沉稳','寡言']))[:12],
                             'desc':str(data.get('past') or '从远方独自来到河湾')[:100]}
                p['secret']=str(data.get('secret',''))[:100]
                W.add_memory(p,1,p['traits']['desc'])
            W.add_memory(p,1,'今天我来到河湾，还不知道这里会不会成为我的家。')
        if mode=='random':
            u,v,z=rng.sample(people,3)
            if rng.random()<.7:W.form_couple(w,u,v,1)
            z['rel'][v['id']]['love']=53
        elif mode=='custom':
            for i,data in enumerate(b.get('profiles',[])):
                j=int(data.get('to',-1))
                if j<0:continue
                if j>3 or i==j:raise Reject('关系对象须是另一位初民。')
                a,c=people[i],people[j]
                if data.get('bond')=='伴侣':
                    if a['partner']==c['id']:continue
                    if a['partner'] or c['partner']:raise Reject('初始伴侣关系冲突。')
                    W.form_couple(w,a,c,1)
                elif data.get('bond')=='手足':
                    for u,v in ((a,c),(c,a)):u.setdefault('siblings',[]).append(v['id'])
                elif data.get('bond')=='暗恋':a['rel'][c['id']]['love']=53
                else:a['rel'][c['id']]['trust']=80
    for p in people:
        if p['partner']:
            p['rel'][p['partner']].update(love=82,trust=84)
    w['fate']=mode

def family(w,p):
    current=W.partner_name(w,p)
    former=[W.by_id(w,pid)['name'] for pid in p.get('former',[]) if W.by_id(w,pid) and pid!=p.get('partner')]
    kids=[q for q in w['people'] if p['id'] in q.get('parents',[])]
    facts=[]
    if current:
        mate=W.by_id(w,p['partner'])
        facts.append(current+'是我的'+('丈夫' if mate['sex']=='m' else '妻子')+'。')
    elif p.get('partner') and W.by_id(w,p['partner']):
        facts.append(W.by_id(w,p['partner'])['name']+'是我已故的伴侣。')
    if former:facts.append('我和'+'、'.join(former)+'曾是伴侣，后来分开了。')
    for q in kids:
        other=next((W.by_id(w,x) for x in q['parents'] if x!=p['id']),None)
        if other:facts.append(q['name']+'是我和'+other['name']+'的孩子。')
    parents=[W.by_id(w,i)['name'] for i in p.get('parents',[]) if W.by_id(w,i)]
    if parents:facts.append('我的父母是'+'和'.join(parents)+'。')
    return ''.join(facts)

def reply(w,q,text):
    facts=family(w,q)
    tw=q['twists'][-1] if q['twists'] else None
    feeling=q.get('impression','') or q.get('decision','')
    if tw and not feeling:
        target=W.by_id(w,tw['target'])
        if target and tw['layer'] in ('恐惧','憎恨'):
            feeling='我一见到'+target['name']+'，心里就生出一股'+tw['layer']+'。我知道，那是神的手笔。'
        elif target:feeling='我一见到'+target['name']+'就心跳得厉害。明明从前并非如此，我还没有想好怎么办。'
    if tw and tw['layer']=='记忆' and not feeling.startswith('每次想到'):
        target=W.by_id(w,tw['target'])
        if target:feeling='奇怪的是，我回忆从前，脑海中站着的却总是'+target['name']+'。'
    if facts and re.search('丈夫|老婆|老公|妻子|配偶|孩子|儿子|女儿|父母|结婚|婚姻|伴侣',text):
        return facts+feeling
    if q.get('rumor') and re.search('听说|传闻|最近|神迹|故事',text):return q['rumor']
    if feeling and re.search('爱|喜欢|心动|好感|想念',text):return feeling
    if q.get('plan') and re.search('将来|打算|理想|梦想',text):return q['plan']
    return ''

def record_split(p,q):
    for a,b in ((p,q),(q,p)):
        if b['id'] not in a.setdefault('former',[]):a['former'].append(b['id'])

def spotlight(w,p,kind,text):
    if not p or not p['alive']:return
    letters=w.setdefault('letters',[])
    urgent=kind in ('围攻','兽群复仇','兽族宣战')
    if any(e['pid']==p['id'] and e['text']==text for e in letters):return
    e=dict(id=W._nid(w),pid=p['id'],name=p['name'],kind='大事',topic=kind,
           day=w['day'],text=text,urgent=urgent)
    letters.append(e)
    w.setdefault('archive',[]).append(dict(e,kind='人物'))


def recommend(w,p,kind,text):
    if not p or not p['alive']:return
    key=kind if kind!='tech' else kind+text.partition('「')[2].partition('」')[0]
    seen=w.setdefault('noted',[])
    if key in seen:return
    if kind.startswith('愿'):return
    seen.append(key)
    if kind=='tech' or kind.startswith('灵') or kind.startswith('首创'):
        spotlight(w,p,kind,text)
        return
    if p['watched'] or key in p.get('offered',[]):return
    p.setdefault('offered',[]).append(key)
    spotlight(w,p,key,text)

def danger(w,p,cause):
    if not p['watched'] or not p['alive']:return False
    if w.get('era')=='oath':
        import oath
        st=w.setdefault('oath',oath.default_oath())
        if st.get('away'):
            return False  # 神离开凡间（跨年/沉睡）：不拦阻死亡
        queue=w.setdefault('danger',[])
        if not any(e['pid']==p['id'] and e.get('era')=='oath' for e in queue):
            cost=oath.protection_cost(p)
            queue.append(dict(pid=p['id'],id=W._nid(w),cause=cause,day=w['day'],cost=cost,
                              era='oath',due=time.time()+60,count=int(p.get('saved_count',0))+1))
        w['speed']=0
        return True
    if p.get('shield',0)>w['day']:return True
    queue=w.setdefault('danger',[])
    if not any(e['pid']==p['id'] for e in queue):
        queue.append(dict(pid=p['id'],id=W._nid(w),cause=cause,day=w['day']))
    w['speed']=0
    return True

def resolve(w,b):
    queue=w.get('danger',[])
    if type(b.get('save')) is not bool:raise Reject('请明确选择是否帮助。')
    if not queue or queue[0]['id']!=b.get('id'):raise Reject('这次危机已经结束。')
    if w.get('era')=='oath':
        import oath
        e=queue[0]
        p=W.by_id(w,e['pid'])
        if not b.get('save'):
            queue.pop(0);w['speed']=0
            if p and p.get('alive'):oath.protect_decline(w,p,e['cause'])
            if (w.get('visit') or {}).get('id')==(p or {}).get('id'):w['visit']=None
            return
        if not p or not p.get('alive'):
            queue.pop(0);return
        oath.protect_accept(w,p,e['cause'])
        queue.pop(0);w['speed']=0
        return
    e=queue.pop(0)
    p=W.by_id(w,e['pid'])
    d=w['day']
    w['speed']=0
    if not b.get('save'):
        W.kill(w,p,d,e['cause'],confirmed=True)
        if (w.get('visit') or {}).get('id')==p['id']:w['visit']=None
        return
    p.pop('slayer',None)
    p.pop('beastKiller',None)
    p['shield']=max(d+5,*[w['weather'][k] for k in ('flood_until','plague_until','drought_until')])
    p['hunger']=0
    if e['cause']=='寿终正寝':p['lifespan']=max(p['lifespan'],W.display_age(w,p)+3)
    if W.is_sick(w,p):W.cure(w,p,d)
    W.add_memory(p,d,'金光在我身边合拢，我活了下来。')
    W.add_fx(w,'bless',a=p['id'],life=5)
    W.add_notice(w,'miracle',p['name']+'被护盾救下。时间仍然暂停。',p['id'])

def event(w,p,kind,text):
    if not any(e['pid']==p['id'] and e['kind']==kind for e in w.setdefault('letters',[])):
        letter=dict(pid=p['id'],id=W._nid(w),kind=kind,text=text,day=w['day'])
        if kind=='问':letter['options']=options(text)
        w['letters'].append(letter)

def options(text):
    parts=text.removeprefix('我该').rstrip('？').split('，还是',1)
    return parts if len(parts)==2 else ['追寻自己的理想','留下照顾家人']

def decide(w,p,line):
    d=w['day']
    p['plan']='我决定'+line
    W.add_memory(p,d,p['plan'])
    if '矿' in line:p['job']='矿工'
    elif '教给' in line:
        child=min((q for q in W.alive_people(w) if 7<=W.age_years(w,q)<16),key=lambda q:q['skill'],default=None)
        if child:
            child.update(master=p['id'],trade=p['job'])
            W.add_memory(child,d,p['name']+'答应亲自教我手艺。')
    elif '研究' in line or '理想' in line:
        if 'legacy' in w:w['legacy']['progress']+=.2
    elif '家人' in line:
        for q in W.alive_people(w):
            if q.get('family')==p.get('family') and q!=p:
                q['hunger']=max(0,q['hunger']-4)
                W.add_memory(q,d,p['name']+'留在家里照料我。')
    elif '盖房' in line:
        import town
        try:town.build(w,dict(kind='民居'))
        except Reject:W.add_memory(p,d,'眼下还没有条件盖房。')
    elif '公开' in line or '考验' in line:W.add_notice(w,'history',p['name']+'决定'+line)
    elif '写' in line or '书' in line:p['job']='抄书人'
    W.mark_thought(p,line)

def guide(w,b):
    e=next((x for x in w.get('letters',[]) if x['id']==b.get('id')),None)
    if not e:raise Reject('这封信已处理。')
    p=W.by_id(w,e['pid'])
    if e['kind']=='异心' and b.get('punish') and p['alive']:
        p['abilities']=[a for a in p['abilities'] if p['ability_src'].get(a)!='赐']
        p['awe']+=1
        p['mood']='惊惧'
        W.add_memory(p,w['day'],'雷声在头顶炸开，我失去了神明曾赐给我的力量。')
        W.add_notice(w,'miracle',p['name']+'受到警告，神赐已被收回。',p['id'])
    if e['kind']=='问' and p and p['alive']:
        choices=e.get('options') or options(e['text'])
        if b.get('dream'):raise Reject('此操作已取消。')
        line=''
        if b.get('pick') in ('A','B'):line=choices[b['pick']=='B']
        if line:
            p['guidance']=line
            W.add_memory(p,w['day'],'神的答复：'+line)
            W.mark_thought(p,line)
        else:
            i=int(p.get('gifts',{}).get('共情',0)>p.get('gifts',{}).get('野心',0))
            W.add_memory(p,w['day'],'神没有回信，我要自己拿主意。')
            decide(w,p,choices[i])
    w['letters'].remove(e)

def suggest(w,b):
    p=W.by_id(w,b.get('id'))
    q=W.by_id(w,b.get('target'))
    if not p or not q or p==q or not all(x['alive'] and W.age_years(w,x)>=18 for x in (p,q)):
        raise Reject('需要两名在世成年人。')
    words=str(b.get('words','')).strip()[:120]
    if not words:raise Reject('请写下具体感受或回忆。')
    if w['mode']=='faith':
        if w['faith_pool']<8:raise Reject('信仰不足，需要 8 点。')
        w['faith_pool']-=8
    kind=b.get('kind','相遇')
    if kind not in ('相遇','记忆','疏离'):kind='相遇'
    idea=dict(id=W._nid(w),target=q['id'],kind=kind,words=words,strength=18 if b.get('strong') else 7,
              remaining=4 if b.get('repeat') else 1,after=w['day'],aware=bool(b.get('aware')))
    p.setdefault('ideas',[]).append(idea)
    if kind=='记忆':experience(w,p,q,idea)
    W.add_notice(w,'miracle',p['name']+'心里多了一道关于'+q['name']+'的暗示。',p['id'])

def experience(w,p,q,idea):
    d=w['day']
    text=('每次想到'+q['name']+'，我都记得' if idea['kind']=='记忆' else '遇见'+q['name']+'时，')+idea['words']
    if idea['aware']:text+='这念头来得蹊跷，莫非是神意？'
    p['impressionDay']=d
    p['mindRev']=p.get('mindRev',0)+1
    p['impression']=text
    W.add_memory(p,d,text)
    W.mark_thought(p,text)
    p['thought']=text
    p.update(thought_src='local',thought_day=d)
    idea['remaining']-=1
    idea['after']=d+7
    r=p['rel'].setdefault(q['id'],dict(love=0,trust=10,hate=0))
    back=q['rel'].setdefault(p['id'],dict(love=0,trust=10,hate=0))
    if idea['kind']=='疏离':
        r['love']=max(0,r['love']-idea['strength'])
        p['avoid']=q['id']
        return
    r['love']=min(100,r['love']+idea['strength'])
    if idea['kind']=='记忆':return
    willing=back['trust']>=30 and back['hate']<20 and q.get('avoid')!=p['id']
    if willing:
        back['love']=min(100,back['love']+4)
        p['meetings']=p.get('meetings',0)+1
    p['speech']=dict(kind='偶遇',until=d+4,text='陪我多走一会儿？' if willing else '下回再见吧。')
    if r['love']>=38 and willing and not p.get('choice'):
        p['choice']=dict(target=q['id'],due=d+4,layer='相遇',gentle=True)

MANDATES=('赈粮','救病','安抚')

def empower(w,b):
    p=W.by_id(w,b.get('id'))
    right=b.get('right')
    if not p or not p['alive'] :raise Reject('只能授予在世的人。')
    if right in MANDATES and not p['watched']:raise Reject('旧式权柄需要关注。')
    if right not in (*MANDATES,'神使',''):raise Reject('未知权柄。')
    p['mandate']=right
    W.add_memory(p,w['day'],'神授予了我'+right+'的权柄。' if right else '神收回了我的权柄。')

def act_for_god(w,p,d):
    right=p.get('mandate')
    if not right or d<p.get('nextMandate',0) or W.is_sick(w,p) or p.get('rebel'):return
    others=[q for q in W.alive_people(w) if q!=p and abs(q['x']-p['x'])+abs(q['y']-p['y'])<=10]
    if right=='神使':
        right=('救病' if any(W.is_sick(w,q) for q in others) else
               '赈粮' if any(q['hunger']>=40 for q in others) else '安抚')
    if right=='救病':target=next((q for q in others if W.is_sick(w,q)),None)
    elif right=='安抚':target=next((q for q in others if q.get('grief_until',0)>d),None)
    else:target=max((q for q in others if q['hunger']>=40),key=lambda q:q['hunger'],default=None)
    if not target:return
    if right=='救病':W.cure(w,target,d)
    elif right=='安抚':target.update(grief_until=d,mood='稍感宽慰')
    else:target['hunger']=max(0,target['hunger']-35)
    p['nextMandate']=d+30
    line=p['name']+'行使「'+right+'」，帮助了'+target['name']+'。'
    W.add_memory(target,d,line)
    W.add_memory(p,d,line)
    W.add_notice(w,'miracle',line,p['id'])
    W.add_fx(w,'bless',a=target['id'],life=10)

def daily(w,d):
    for p in W.alive_people(w):
        if p.get('shield') and p['shield']<=d:
            p.pop('shield')
            line='主啊，那天我以为再也看不到日出了。谢谢你把我留下。'
            W.add_memory(p,d,'我低头祈祷：'+line)
            event(w,p,'谢',line)
            p['gratitude']=True
        if p.get('gratitude') and not p.get('prayer'):
            p.pop('gratitude')
            W.start_prayer(w,p,d,W._daily_rng(w),'thanks')
        for idea in p.get('ideas',[]):
            if not idea['remaining'] or d<idea['after']:continue
            q=W.by_id(w,idea['target'])
            if q and q['alive'] and max(abs(p['x']-q['x']),abs(p['y']-q['y']))<=2:
                experience(w,p,q,idea)
        if p['faith']>=85 and p['faith']==max(x['faith'] for x in W.alive_people(w)):
            recommend(w,p,'faith','虔诚冠绝河湾，乡人开始传唱此人的祷词')
        if not p['watched']:continue
        act_for_god(w,p,d)
        if d%30==0:
            rng=random.Random(str(w['seed'])+p['id']+str(d))
            if p.get('guidance'):
                line=p.pop('guidance')
                if p['faith']>=40 or rng.random()<.55:
                    decide(w,p,line)
                else:
                    event(w,p,'异心','公开拒绝了你的指引，劝乡人自行决定命运。')
                    W.add_memory(p,d,'我在人前拒绝了神的安排。')
                    p['faith']=max(0,p['faith']-10)
            elif p['faith']<18 and not p.get('rebel'):
                p['rebel']=True
                event(w,p,'异心','在营火旁宣讲人不该受神摆布。是否降下惩戒？')
                for x in W.alive_people(w):x['faith']=max(0,x['faith']-2)
            if p['job'] in ('木匠','工匠','矿工'):w['steam']['insight']+=1
            W.mark_thought(p,p.get('plan','未来的打算'))
