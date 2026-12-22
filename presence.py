"""Local perception, witness memory and physical consequences of a visit."""
import random
import re

import world as W
from intent import Reject


def distance(a,b):
    return max(abs(a['x']-b['x']),abs(a['y']-b['y']))


def spirit(w,p):
    v=w.get('visit') or {}
    return v.get('id')==p['id'] and v.get('kind') in ('new','wake')


def visible(w,p,x,y):
    if not (0<=x<w['map']['w'] and 0<=y<w['map']['h']):return False
    dx,dy=x-p['x'],y-p['y']
    steps=round(max(abs(dx),abs(dy)))
    if dx*dx+dy*dy>64:return False
    if spirit(w,p):return True
    for i in range(1,steps):
        if W.tile_at(w,round(p['x']+dx*i/steps),round(p['y']+dy*i/steps)) in (3,6,9):
            return False
    return True


def actor(w,uid):
    q=W.by_id(w,uid)
    if q and q['alive']:return q
    return next((a for a in w.get('wild',{}).get('animals',[]) if a['id']==uid and a.get('species')),None)


def label(q):
    return q.get('name') or (q.get('mind') or {}).get('name') or q.get('kind','陌生人')


def view(w,s):
    p=W.by_id(w,w['visit']['id'])
    m=w['map']
    x,y=round(p['x']),round(p['y'])
    seen={(i,j) for i in range(max(0,x-8),min(m['w'],x+9))
                for j in range(max(0,y-8),min(m['h'],y+9)) if visible(w,p,i,j)}
    tiles=[[-1]*m['w'] for _ in range(m['h'])]
    for i,j in seen:tiles[j][i]=m['tiles'][j][i]
    def local(q):return (round(q['x']),round(q['y'])) in seen
    people=[]
    for q in s['people']:
        if not q['alive'] or not local(q):continue
        known=q['id']==p['id'] or q['id'] in p.get('met',[])
        item={k:q[k] for k in ('id','x','y','alive','sex','isChild','state','speech') if k in q}
        item.update(name=q['name'] if known else ('孩童' if q.get('isChild') else '陌生人'),
                    job=q['job'] if known else '尚未相识',twists=[],abilities=[])
        people.append(item)
    z=s['wild']
    beasts=[]
    for a in z['animals']:
        if not local(a):continue
        entry={k:a[k] for k in ('id','x','y','kind','flying','species') if k in a}
        entry.update(name=label(a) if a['id'] in p.get('met',[]) else a['kind'],job='山野生灵')
        beasts.append(entry)
    terrain=dict(w=m['w'],h=m['h'],tiles=tiles)
    if W.camp(w) in seen:terrain['camp']=W.camp(w)
    else:terrain['camp']=[-100,-100]
    t=s['town']
    sites=[a for a in t['sites'] if local(a)]
    near={a['kind'] for a in sites if distance(a,p)<=3}
    return dict(map=terrain,visit=w['visit'],people=people,day=s['day'],year=s['year'],
        dayOfYear=s['dayOfYear'],speed=s['speed'],weather=s['weather'],legacy={'season':(s['legacy'] or {}).get('season')},
        town=dict(sites=sites,books=[b for b in t['books'] if b['kind'] in near],effect=t['effect'],wood=0),
        wild=dict(animals=beasts,clans={},spirits={},raiders=[],herd=0,trend=[],
                  **{k:[r for r in z.get(k,[]) if tuple(r[:2]) in seen] for k in ('rocks','flames','stumps')}),
        steam=dict(inventions=[i for i in s['steam']['inventions'] if tuple(i.get('tile',[])) in seen]),
        danger=[dict(id=e['id'],pid=e['pid'],day=e['day'],cause='远方有人命悬一线') for e in s['danger']],
        faith=0,faithRate=0,mode='free',fx=[],prayers=[],highlights=[],letters=[],notices=[],altars=[],land={},stockpile=0)


def options(w,p,q):
    choices={'introduce':'我该怎么称呼你？','news':'你亲眼见过什么？','probe':'你似乎在试探我。','reveal':'我曾借别人的眼睛来看你。'}
    bond=q.get('rapport',{}).get(p['id'],0)
    if bond<0:
        choices['apology']='是我问得太急了。愿意重新认识一下吗？'
    else:
        choices.update(listen='你慢慢讲，我听着。',doubt='你说得这么含糊，是在骗我吗？')
    if q.get('testimony'):choices['report']='你当时站在哪里？还看见了谁？'
    if p.get('heard'):choices['verify']='有人提起那件事，你能作证吗？'
    if q.get('species'):
        choices.update(years='你还记得以前的旅人吗？',habitat='你喜欢在什么地方落脚？',
                       kin='你和同族一起生活吗？',respect='我不会打扰你的族人。')
        if bond>0:choices['welcome']='我能再来拜访你们吗？'
    if q.get('inquiries',{}).get(p['id'],{}).get('stage')==3:
        choices['expose']='我要把你的秘密告诉所有人。'
    if q.get('suspect',{}).get(p['id'],0)>=2:
        choices.update(deny='你认错人了。',admit='不错，我就是神。')
    if q.get('anger',{}).get(p['id'],0):
        choices.update(calm='我不会伤害你，先冷静下来。',press='我倒要看看你能把我怎样。')
    if (w.get('visit') or {}).get('bound')==q['id']:choices['free']='放我走，我保证不再追问。'
    return choices


def witness(w,p,q,text):
    if not q.get('species'):return 0
    meetings=q.setdefault('strangers',{})
    if re.search('借别人|我是神|就是神|改写|扭曲|降临|几百年|前世|上辈子|造物',text):
        meetings.setdefault(p['id'],dict(day=w['day'],words=text[:60]))
    return len(meetings.keys()-{p['id']})


def answer(w,p,q,key,prior):
    if key=='habitat':
        home={'水':'东海的岛岸，潮水能漫过脚背','火':'西漠的沙丘，入夜也还留着暖意',
              '风':'北原的旷野，风从冰面上一路吹来','土':'南疆的山林，树根紧紧缠着岩壁',
              '雷':'中州的平野，抬眼就看得见远处的雷云'}
        return '我偏爱'+home.get(q.get('element'),'林子边的草地')+'。你是来找谁的？'
    if key=='kin':
        clan=w['wild'].get('clans',{}).get(q.get('pack'),{})
        if clan.get('name'):return '我属于'+clan['name']+'。你打听我的族人做什么？'
        return '我们还没有部族的名号。你打听这些做什么？'
    if key=='respect':return '那就别追着我们跑。想见我，在这里喊我一声就好。'
    if key=='welcome':return '我认得你了。再来时，先找我，别惊动其他生灵。'
    if key=='apology':return '那就从头说吧。这回，别替我下结论。'
    if key=='doubt':return '你已经认定我在说谎了，又何必来问？'
    if key=='listen':
        if q.get('species'):return '你倒是肯等。那些匆匆而来的过客，总是问完就走。'
        return '谢谢你肯听。有些话，我一直不知道能跟谁说。'
    if key=='introduce':
        met=p.setdefault('met',[])
        if q['id'] not in met:met.append(q['id'])
        return '你可以叫我'+label(q)+'。你问名字，是打算再来吗？'
    if key=='report':
        e=q['testimony'][-1]
        p['heard']=e['id']
        return e['line']
    if key=='verify':
        e=next((v for v in reversed(q.get('testimony',[])) if v['id']==p['heard']),None)
        return e['line'] if e else '我没亲眼看见。这件事，我不能替别人作证。'
    if key=='news':
        if q.get('testimony'):
            e=q['testimony'][-1]
            p['heard']=e['id']
            return e['line']
        if q.get('species'):
            events=(q.get('mind') or {}).get('events',[])
            return events[-1] if events else '我只能告诉你我见过的。昨夜林子那边的动静，我没有看清。'
        memories=[m['text'] for m in q['memory'] if '对我说' not in m['text']]
        return memories[-1] if memories else '我没亲眼见过，不敢乱说。'
    if key=='years':
        old=next((v for k,v in q.get('strangers',{}).items() if k!=p['id']),None)
        if old and 'vanished' in old:
            return ('那人说过“'+old['words']+'”。' if old['words'] else '')+'第%d日，我眼看着一个人凭空消失了。你也会吗？'%old['vanished']
        return ('第%d日，有人对我说过：“%s” 你为什么来问这个？'%(old['day'],old['words'])) if old else '来往的人很多，还没有谁让我记住。'
    if key=='probe':return '你先说说，为什么偏偏来找我？'
    if key=='deny':return '也许吧。你走你的路。'
    if key in ('calm','free'):return '好。记住你自己说过的话。'
    if key in ('expose','press'):return '你真想让所有人都知道？'
    if key in ('reveal','admit'):return '那你凭什么要我相信？'
    if prior:return '我见过与你很像的旅人。你们说话时，连停顿都一样。'
    return '风里有陌生的气味。你来我的领地做什么？'


def react(w,p,q,text,key,score,prior,exposed):
    if p==q:return '', ''
    visit=w['visit']
    pid=p['id']
    rng=random.Random(str(w['seed'])+q['id'])
    temperament=rng.choice(['谨慎','虔诚','多疑','野心','好斗'])
    if q.get('mind'):
        curiosity,affinity,courage=q['mind']['traits']
        if affinity>=3:temperament='虔诚'
        elif courage>=3:temperament='好斗'
        elif curiosity>=3:temperament='野心'
    elif q.get('faith',0)>=70:temperament='虔诚'
    elif q.get('traits',{}).get('label')=='倔强':temperament='好斗'
    anger=q.setdefault('anger',{})
    fury=anger.get(pid,0)
    threat=bool(re.search('杀了你|揭发|灭口|告诉所有人|动手|毁掉',text))
    if re.search('不要|不能|不会|不想|谁要|别动手|不动手|不杀|不打算',text):threat=False
    if key in ('free','calm','apology') or re.search('放我走|我会保密|对不起|别动手|不要动手',text):
        anger[pid]=0
        q.get('plots',{}).pop(pid,None)
        if visit.get('bound')==q['id']:
            visit.pop('bound')
            return '松绑','束缚松开了，你可以离开。'
        return '缓和','对方退了一步。'
    if exposed and not threat and q.get('rapport',{}).get(pid,0)>0:
        return '倾诉','对方长舒了一口气，等着你的回答。'
    if threat or key=='press' or (exposed and temperament in ('好斗','多疑')):
        fury+=2 if threat or key=='press' or (temperament=='好斗' and not key) else 1
        anger[pid]=fury
        if fury>=2 and (q.get('species') or W.age_years(w,q)>=16) and (temperament=='好斗' or threat or key=='press'):
            visit['wounds']=visit.get('wounds',0)+1
            record(w,p,q,'袭击')
            if visit['wounds']>=2:
                W.kill(w,p,w['day'],'在交涉中被'+label(q)+'杀死')
                if not p['alive']:return '身亡','你的肉身死去，意识回到了天上。'
                return '袭击','致命的一击落下，命运尚未决定。'
            return '袭击','对方突然出手。你已受伤，再受一击可能丧命。'
        return '警觉','对方攥紧了拳头，盯着你的退路。' if not q.get('species') else '它压低身子，盯着你的退路。'
    if score<2:return '',''
    if key not in ('reveal','admit','probe') and not re.search('神|前世|降临|上辈子|几百年|改写|扭曲|消散|消失|换了张脸|换了身体',text):return '',''
    if temperament=='虔诚':
        record(w,p,q,'跪拜')
        q['speech']=dict(kind='祈求',text='求你护佑我们。',until=w['day']+2)
        return '跪拜','对方俯身叩拜，低声祈求庇护。'
    if temperament=='野心' and not visit.get('bound'):
        q.setdefault('plots',{}).setdefault(pid,w['day'])
        return '试探','对方绕到你身侧，朝身后看了一眼。'
    if temperament=='谨慎':return '隐瞒','对方没有接话。'
    return '点破','“换了张脸，还是你。”' if prior else '“你……当真是神？”'


def intercept(w,p):
    visit=w['visit']
    if visit.get('bound'):
        if w['day']<visit['release']:raise Reject('你被困住了。可交涉、等待两日或离开凡间。')
        visit.pop('bound')
    others=W.alive_people(w)+w['wild']['animals']
    for q in others:
        if p['id'] in q.get('plots',{}) and distance(p,q)<=3 and visible(w,q,p['x'],p['y']):
            del q['plots'][p['id']]
            visit.update(bound=q['id'],release=w['day']+2)
            w['speed']=0
            record(w,p,q,'设伏')
            W.add_memory(p,w['day'],'我被'+label(q)+'设伏困住。')
            return True
    return False


def record(w,p,q,kind):
    # Each bystander remembers a fragment, never the other party's private motive.
    uid=W._nid(w)
    for other in W.alive_people(w)+w['wild']['animals']:
        if other is p or other is q or not (other.get('species') or other.get('alive')):continue
        near=distance(other,p)<=5 and visible(w,other,p['x'],p['y'])
        seen=distance(other,q)<=5 and visible(w,other,q['x'],q['y'])
        if not near and not seen:continue
        subject=label(q) if not q.get('species') else q['kind']
        fragment={'袭击':'有人受了伤','跪拜':'有人被当作神明祈求','设伏':'有人突然被困住了'}[kind]
        if seen and (not near or distance(other,q)<distance(other,p)):
            fragment=subject+{'袭击':'先动了手','跪拜':'朝人跪了下去','设伏':'曾在附近埋伏'}[kind]
        line='第%d日，我在（%d，%d）。我看见%s。'%(w['day'],other['x'],other['y'],fragment)
        other['testimony']=(other.get('testimony',[])+[dict(id=uid,line=line)])[-8:]


def stance(q,p):
    value=q.get('rapport',{}).get(p['id'],0)
    if q.get('anger',{}).get(p['id']):return '对方仍在戒备'
    if value<0:return '对方避开了你的目光'
    if value>0:return '对方放松了些'
    return ''


def respond(q,p,choice,text):
    if q is p:return
    scores=q.setdefault('rapport',{})
    pid=p['id']
    if choice in ('doubt','expose','press') or (not choice and re.search('撒谎|骗我|胡说',text)):
        scores[pid]=-1
    elif choice in ('apology','calm','free') or (not choice and '对不起' in text):
        scores[pid]=0
    elif choice in ('listen','promise','respect') or (not choice and '慢慢说' in text):
        scores[pid]=1
