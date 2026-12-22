"""降临、人物选择与凡间见闻。"""
import souls
import re
from collections import deque
import world as W
from intent import Reject

def begin(w,b):
    w['origin']=b.get('origin','create')
    if w['origin']=='foreign':
        for _ in range(240):
            W.advance_day(w)
        scribe=next((p for p in W.alive_people(w) if p['job'] not in ('史学家','孩童','神学家')),None)
        if scribe and not any(p['job']=='神学家' for p in W.alive_people(w)):
            scribe['job']='神学家'
            W.add_memory(scribe,w['day'],'我把祖辈口中的旧雨写成了讲章。')
            W.add_notice(w,'faith',scribe['name']+'《河湾旧祷》：初年雨坏仓廪，乃上天教人分粮。')
        w['speed']=0
        W.add_notice(w,'world','河湾已有四年往事。今日，外神初至。')
def decide(w,d,rnd):
    for p in W.alive_people(w):
        c=p.get('choice')
        if not c or c['due']>d: continue
        p.pop('choice')
        q=W.by_id(w,c['target'])
        old=W.by_id(w,p['partner'])
        if not q or not q['alive']:
            W.add_memory(p,d,'话还没说出口，心上的人已经走了。')
            continue
        name=q['name']
        result=c.get('decision')
        if not result:
            loyalty=p['traits']['label'] in ('温婉','沉稳','寡言','安静')
            trust=p['rel'].get(p['partner'],{}).get('trust',0)
            result=rnd.choices(['隐瞒','坦白','追随'],[4 if loyalty else 2,1+trust/20,
                       7 if c['layer'] in ('记忆','概念') else 1 if loyalty else 4])[0]
        if c.get('gentle') and old and old!=q and not c.get('decision'):
            result=rnd.choices(['隐瞒','坦白','追随','私会','纠结'],
                [4 if loyalty else 1,1+trust/20,1 if loyalty else 3,1 if loyalty else 4,3])[0]
        if result=='私会':
            p['destined']=q['id']
            note=f'我和{name}约好以后私下见面。我还没想好怎么面对家里。'
            W.add_memory(q,d,p['name']+'和我约了下一次私会。')
        elif result=='纠结':
            note=f'我想见{name}，又害怕失去现在的家。等过些日子再说吧。'
            c['due']=d+90
            p['choice']=c
        elif result=='隐瞒':
            note=f'我把对{name}的感情藏了起来，打算避开这个人。'
            p['avoid']=q['id']
        else:
            if result=='追随' and old and old!=q:
                souls.record_split(p,old)
                p['partner']=old['partner']=None
                old['heartbroken']=d
                old['grief_until']=d+14
                old['rel'][p['id']]['trust']=0
                W.add_memory(old,d,f"{p['name']}说要离开我，去找{name}。")
                W.mark_thought(old,'伴侣离去')
            whom=old if result=='坦白' and old else q
            note=f"我向{whom['name']}说了心里话。我喜欢{name}。"
            W.add_memory(whom,d,f"{p['name']}亲口告诉我，心里惦记着{name}。")
            p['destined']=whom['id']
            p.pop('avoid',None)
        W.add_memory(p,d,note)
        p['decision']=note
        p['impression']=note
        p['impressionDay']=d
        W.mark_thought(p,note)
        if p['watched']: W.add_notice(w,'world',p['name']+' · '+note,p['id'])
    v=w.get('visit')
    if v and not W.by_id(w,v['id'])['alive']:
        w['visit']=None
        w['speed']=0

def plan(game,p):
    c=p['choice']
    q=W.by_id(game.world,c['target'])
    obj=game.ai.chat_json('依据人物性格和记忆决定怎样面对爱意。只返回 JSON，decision 取 隐瞒、坦白、追随 之一。追随意味着离开原伴侣。',
        {'人物':p['name'],'性格':p['traits'],'心上人':q['name'],'伴侣':W.partner_name(game.world,p),
         '记忆':p['memory'][-8:]},max_tokens=90,timeout=8)
    if isinstance(obj,dict) and obj.get('decision') in ('隐瞒','坦白','追随'):
        c['decision']=obj['decision']

def living(w,pid):
    p=W.by_id(w,pid)
    if not p or not p['alive']: raise Reject('这里已经没有这个人。')
    return p

def enter(w,b):
    kind=b.get('kind')
    if w.get('visit') or kind not in ('new','host','wake'): raise Reject('请选择降临方式。')
    if kind=='new':
        name=str(b.get('name','')).strip()[:12] or '沈川'
        if any(q['name']==name for q in w['people']+w.get('sleepers',[])): raise Reject('已有人使用此名。')
        p=W._base_person('v'+str(W._nid(w)),name,'f' if b.get('sex')=='f' else 'm',
            w['day']-25*W.YEAR_DAYS,82,'好奇','远方来的旅人','旅人',*W.camp(w))
        p['family']=p['id']
        p['avatar']=True
        w['people'].append(p)
    elif kind=='wake':
        p=next((x for x in w.get('sleepers',[]) if x['id']==b.get('id')),None)
        if not p: raise Reject('没有这具沉睡的化身。')
        spot=W.nearest_walkable(w,round(p['x']),round(p['y'])) or W.camp(w)
        w['sleepers'].remove(p)
        p['born_day']+=w['day']-p.pop('slept')
        p['x'],p['y']=spot
        w['people'].append(p)
    else:
        p=living(w,b.get('id'))
    if kind in ('new','wake'):W.link_resident(w,p)
    aware=kind=='host' and bool(b.get('aware'))
    w.pop('undo',None)
    if aware: W.add_memory(p,w['day'],'有人在我心中睁开了眼睛。我听得见那位神明。')
    p.update(state='idle',task=None,tx=None,ty=None)
    w['visit']={'id':p['id'],'kind':kind,'aware':aware,'speed':w['speed']}
    w['speed']=1

def leave(w,p,b):
    fate=b.get('fate')
    if w['visit']['kind'] in ('new','wake'):
        if fate in ('sleep','vanish'):
            w['letters']=[e for e in w.get('letters',[]) if e['pid']!=p['id']]
            w['people'].remove(p)
            if fate=='sleep':
                p['slept']=w['day']
                w.setdefault('sleepers',[]).append(p)
        elif fate in ('independent','echo'):
            p['avatar']=False
            if fate=='independent':
                p['traits']={'label':'倔强','desc':'决意走自己的路'}
                W.add_memory(p,w['day'],'从今天起，我要自己决定往哪儿去。')
            else:
                p['traits']={'label':'好奇','desc':'仍想拜访那些曾交谈过的人'}
                p['destined']=p.get('lastTalk')
                W.add_memory(p,w['day'],'我记得旅途中的每一句话，还想再去听听他们的故事。')
        else: raise Reject('请选择化身的去向。')
    elif w['visit']['aware']:
        W.add_memory(p,w['day'],'心中的那个声音离开了。')
    w['speed']=0
    w['visit']=None

def distance(p,q):
    return max(abs(q['x']-p['x']),abs(q['y']-p['y']))

def walk(w,p,x,y):
    if type(x)!=int or type(y)!=int or not W.walkable(w,x,y): raise Reject('那里无法落脚。')
    start=(round(p['x']),round(p['y']))
    todo=deque([start])
    prev={start:None}
    while todo:
        a,b=todo.popleft()
        if (a,b)==(x,y): break
        for t in ((a+1,b),(a-1,b),(a,b-1),(a,b+1)):
            if t not in prev and W.walkable(w,*t):
                prev[t]=(a,b)
                todo.append(t)
    else: raise Reject('山水阻隔，没有通路。')
    t=(x,y)
    while prev[t] and prev[t]!=start: t=prev[t]
    p['x'],p['y']=t

# Each visitor keeps their own clues. The answer stays on the server.
MYSTERIES = (
    ('守护', '我常往林子边上绕，怕有人跟着。', '小家伙还不会自己找食，叫起来可响了。','我在林边照顾一只失去母亲的幼兽。'),
    ('远行', '我总在打听，过了山的人是怎么回来的。','鞋底缝了两层，干粮也装好了。','我想一个人走出河湾，看看山那头的世界。'),
    ('思念', '每次见到营火，我就想起一个人。','有些话，我在心里写了好几遍，始终没能送出去。','我一直惦记着一个故人，想再见对方一面。'),
    ('悔意', '别人说起仓里的粮，我就不敢接话。','那夜我听见了响动，却没去看粮袋。','我怕自己那晚的疏忽害大家挨饿，一直不敢提。'),
)
GUESSES=['你在保护谁？','你打算离开这里？','你很想念一个人？','你在为过去的事自责？']


def conversation(w,p,q,history,choice):
    import random
    clue=q.setdefault('inquiries',{}).setdefault(p['id'],dict(stage=0))
    rng=random.Random(str(w['seed'])+':'+q['id'])
    index=rng.randrange(len(MYSTERIES))
    _,first,second,answer=MYSTERIES[index]
    if q.get('secret'):
        answer=q['secret']
        first='这事我没跟几个人提过。'
        second='你肯听，也肯替我守口如瓶吗？'
    stage=clue['stage']
    options={'life':'今天过得怎样？','past':'你还记得从前的事吗？','family':'说说你的家人吧。'}
    if stage==0:options['hint']='你看起来有心事。'
    elif stage==1:options['detail']='刚才的话，能再说一点吗？'
    elif stage==2:
        if q.get('secret'):options['promise']='我会替你保密。'
        else:options.update({str(i):v for i,v in enumerate(GUESSES) if i not in clue.get('tried',[])})
    else:options['recall']='上次你告诉我的那件事……'
    if not choice:
        return dict(history=history[-30:],options=options,clues=clue.get('notes',[]))
    if choice not in options:raise Reject('话题已改变，请重新交谈。')
    if choice=='life':
        lines=['今天没什么大事。你呢？','你来得正好，我想找人说说话。','忙了大半天，正想歇会儿。']
        if q['hunger']>=40:reply='肚子空得慌。你知道哪儿还有吃的吗？'
        elif W.is_sick(w,q):reply='身上发冷，今天实在走不动。'
        else:reply=q.get('plan') or lines[len(history)%len(lines)]
    elif choice=='past':
        past=[m['text'] for m in q['memory'] if '对我说' not in m['text']]
        reply=past[-1-len(history)%len(past)] if past else q['traits']['desc']
    elif choice=='family':
        reply=souls.family(w,q) or '家里的事，让我慢慢想想。'
    elif choice in ('hint','detail'):
        reply=first if stage==0 else second
        clue['stage']+=1
        clue.setdefault('notes',[]).append(reply)
    elif choice=='recall':reply=answer
    elif choice in ('promise',str(index)):
        reply='你愿意听，我就直说了。'+answer
        clue['stage']=3
        clue['notes'].append(answer)
        W.add_memory(q,w['day'],'我把心事告诉了'+p['name']+'。')
    else:
        clue.setdefault('tried',[]).append(int(choice))
        reply='你猜偏了。再想想我刚才说的后半句。'
    return options[choice],reply


def talk(game,w,p,b):
    q=living(w,b.get('id'))
    if distance(p,q)>3 or (p==q and not w['visit']['aware']): raise Reject('请走近一些再交谈。')
    text=str(b.get('text','')).strip()[:200]
    history=q.setdefault('talks',{}).setdefault(p['id'],[])
    choice=b.get('choice')
    if choice:text,chosen=conversation(w,p,q,history,str(choice))
    elif not text:return conversation(w,p,q,history,None)
    w['speed']=0
    p['lastTalk']=q['id']
    known=q.setdefault('suspect',{})
    score=known.get(p['id'],0)
    if re.search('我是神|我就是神|我是造物|我改写|我扭曲|我让你爱',text): score+=2
    if p==q: score=3
    if q.get('twists') and any(W.by_id(w,t['target']) and W.by_id(w,t['target'])['name'] in text for t in q['twists']) and re.search('心动|本心|扭曲|改写',text):
        score+=1
    known[p['id']]=score
    if score>=2 and p!=q and p['id'] not in q.setdefault('detected',[]):
        q['detected'].append(p['id'])
        W.add_memory(q,w['day'],p['name']+'知道得太多。莫非真是神明？')
    reply=chosen if choice else souls.reply(w,q,text)
    past=[x['text'] for x in q.get('journal',[]) if '对我说' not in x['text']]
    generated=False
    if not reply and game.ai.configured() and (q['watched'] or p==q):
        generated=True
        obj=game.ai.chat_json('你是架空河湾里的凡人，用第一人称简短回应。只知道自己的记忆，不能读心；可以犹豫、隐瞒或拒绝。不要把传闻当事实。仅返回 JSON 对象，reply 为台词。',
            {'家庭':souls.family(w,q),'感受':q.get('impression'),'秘密':q.get('secret') if q.get('inquiries',{}).get(p['id'],{}).get('stage')==3 else None,'打算':q.get('plan'),'姓名':q['name'],'职业':q['job'],'性格':q['traits'],'往事':past[:2]+past[-6:],'重要决定':q.get('decision'),'记忆':q['memory'][-8:],
             '伴侣':W.partner_name(w,q),'来者':p['name'] if p!=q else '心中的神明',
             '怀疑来者是神':score>=2,'之前':history[-6:],'对方说':text},max_tokens=230,timeout=14)
        if isinstance(obj,dict) and isinstance(obj.get('reply'),str): reply=obj['reply'].strip()[:360]
    source='AI' if generated and reply else '本地'
    if not reply:
        memories=past
        if p==q and not history: reply='你听得见我吗？你借我的眼睛，是想看谁？'
        elif score>=2 and re.search('神|扭曲|改写|心动|本心',text): reply='真的是你？那你告诉我，我心里那些念头，究竟有多少是我自己的？'
        elif re.search('吵|争执|躲|和好|和解|道歉',text):
            reply=next((s for s in reversed(memories) if '对' in s and '说：“' in s),'有些事情，我还没想好该怎么说。')
        elif q.get('echo') and re.search('祈祷|愿望|许愿|应验',text):
            reply=q['echo']['line']
        elif re.search('爱|喜欢|心|妻|夫|伴侣|难过',text):
            reply=q.get('decision') or next((m for m in reversed(memories) if re.search('心动|眼神|喜欢|离开|惦记|心里话',m)),None)
            if not reply: reply=('我和'+W.partner_name(w,q)+'还在一起。') if q['partner'] else '这话太私密了，容我想想。'
        elif re.search('记得|上次|说过',text) and history: reply='你上次问我：“'+history[-1]['ask']+'”'
        elif re.search('以前|往事|过去|后来',text) and memories: reply=memories[-1-len(history)%len(memories)]
        else: reply=f"我叫{q['name']}，是个{q['job']}。"+('有些往事，我还记得。' if memories else '你从哪里来？')
    history.append(dict(day=w['day'],ask=text,reply=reply,source=source))
    W.add_memory(q,w['day'],p['name']+'对我说：'+text)
    if p!=q: W.add_memory(p,w['day'],q['name']+'对我说：'+reply)
    return conversation(w,p,q,history,None)

def handle(game,action,b):
    w=game._require()
    if game.pending: raise Reject('请先结束神谕。')
    if action in ('archive','journal','talk') and w['speed']:
        game.set_speed({'value':0})
    if action=='archive':
        import chronicles
        return {'accounts':chronicles.copies(w),'items':w.get('archive',[]) if not w.get('visit') else
                [x for x in w.get('archive',[]) if x['kind'] in ('history','faith')]}
    if action=='enter':
        enter(w,b)
        game._acc=0.0
    elif action=='journal':
        p=W.by_id(w,b.get('id'))
        if not p or w.get('visit'): raise Reject('只能在俯瞰时查看。')
        kin=[]
        for x in w['people']:
            role=('双亲' if x['id'] in p.get('parents',[]) else '孩子' if p['id'] in x.get('parents',[]) else
                  '伴侣' if p['partner']==x['id'] else '手足' if set(x.get('parents',[])) & set(p.get('parents',[])) else '')
            if role: kin.append([x['id'],x['name'],role+('' if x['alive'] else ' · 已故')])
        return {'items':p.get('journal',p['memory']),'kin':kin}
    else:
        p=living(w,(w.get('visit') or {}).get('id'))
        if action=='leave': leave(w,p,b)
        if action=='walk': walk(w,p,b.get('x'),b.get('y'))
        if action=='talk':
            data=talk(game,w,p,b)
            game._save()
            return data
    game.rev+=1
    if action=='walk': game._dirty=True
    else: game._save()
    return game.state()
