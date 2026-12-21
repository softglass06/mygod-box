"""河湾里能够亲眼看见的相遇。"""
import world as W

def heart(p,d,mood,line):
    p['echo']={'day':d,'mood':mood,'line':line}
    p.update(mood=mood,thought=line,thought_day=d,thought_src='local')
    W.add_memory(p,d,line)
    W.mark_thought(p,line)

def answered(w,p,pr):
    d=w['day']
    kind=pr['kind']
    if kind=='love':
        q=W.by_id(w,pr.get('about'))
        if not q:return
        if p['traits']['label'] in ('倔强','好奇'):
            heart(p,d,'惊疑',f"{q['name']}真的回头了。倘若我那夜没有许愿呢？")
        else:
            heart(p,d,'欣喜若狂',f"我只敢在夜里念{q['name']}的名字。今天，竟是我先躲开了那双眼睛。神真的听见了！")
            p['faith']=min(100,p['faith']+26)
            p['calling']=d
        return
    lines={'food':('安心','终于能吃饱了。我想把最后一块饼留到明早。'),
           'family':('宽慰','这回能让家里人安稳睡个觉了。'),
           'sick':('庆幸','热退了。原来能自己走到河边，是件这样好的事。'),
           'grief':('恍惚','那张脸我梦见过许多回。这次我不敢眨眼。'),
           'conflict':('释然','总算能听清自己心里的声音了。')}
    heart(p,d,*lines.get(kind,('感激','我说得那么轻，竟也有人听见。')))

def twisted(w,a,b,layer,old_love,wished):
    d=w['day']
    if layer=='情感':
        if old_love<40:
            line=f"从前{b['name']}走过，我连头都不抬。今天光听脚步就认出来了。这颗心还是我的吗？"
        else:
            line=f"我原就喜欢{b['name']}。可从哪一刻起，连片刻不想都做不到了？"
        heart(a,d,'心乱',line)
    pairs=w.setdefault('encounters',[])
    pairs[:]=[x for x in pairs if x['a']!=a['id']]
    pairs.append(dict(a=a['id'],b=b['id'],start=d,stage='seek',due=d+1,
                      conflict=old_love<40 and layer=='情感',wished=wished))

def speak(w,p,q,kind,line):
    d=w['day']
    p['speech']={'until':d+4,'kind':kind,'text':line}
    for x in (p,q):
        W.add_memory(x,d,f"{p['name']}对{q['name']}说：“{line}”")
    W.add_notice(w,'scene',f"{p['name']} · {kind}「{line}」",p['id'])

def play(w,d,rnd):
    busy=set()
    for p in W.alive_people(w):
        if 'calling' in p and d-p['calling']>=12:
            del p['calling']
            if p['faith']>=65 and p['job'] not in ('史学家','神学家') and rnd.random()<.45:
                p['job']='神学家'
                W.add_memory(p,d,'我把应验的祈愿写成第一篇讲章。')
                W.add_notice(w,'vocation',p['name']+'从那次愿望应验起信了神，如今开始讲道。',p['id'])
    # 日常相处也会产生主动的靠近，避开正在发生的神迹事件。
    if d%36==0 and not w.get('encounters'):
        pairs=[(p,W.by_id(w,p['partner'])) for p in W.alive_people(w) if p.get('partner')]
        pairs=[(p,q) for p,q in pairs if q and q['alive'] and p['id']!=q.get('avoid')]
        if pairs:
            p,q=rnd.choice(pairs)
            w.setdefault('encounters',[]).append(dict(a=p['id'],b=q['id'],start=d,stage='seek',due=d,
                conflict=p['rel'][q['id']]['trust']<35,wished=False,ordinary=True))
    for e in w.get('encounters',[])[:]:
        a,b=W.by_id(w,e['a']),W.by_id(w,e['b'])
        if d-e['start']>65 or not a or not b or not a['alive'] or not b['alive']:
            w['encounters'].remove(e)
            continue
        if any(p['id'] in busy or p['id']==(w.get('visit') or {}).get('id') or W.is_sick(w,p)
               or p['hunger']>55 or (p['state']=='pray' and p['busy_until']>d) for p in (a,b)):continue
        stage=e['stage']
        if d<e['due'] and stage=='return': continue
        busy.update([a['id'],b['id']])
        if d<e['due']: continue
        if stage=='reply' and max(abs(a['x']-b['x']),abs(a['y']-b['y']))>1.6:
            W.set_go(b,'chat',*W._approach_tile(w,b,a),a['id'])
            W.move_toward(w,b,rnd)
            continue
        if stage in ('seek','return'):
            mover,other=(b,a) if e['wished'] or stage=='return' else (a,b)
            if max(abs(a['x']-b['x']),abs(a['y']-b['y']))>1.6:
                W.set_go(mover,'chat',*W._approach_tile(w,mover,other),other['id'])
                W.move_toward(w,mover,rnd)
                if mover['stuck']>=2:
                    busy.discard(other['id'])
                continue
            for p in (a,b):p.update(state='idle',task=None,tx=None,ty=None)
            if stage=='return':
                speak(w,b,a,'和解','对不起。你不必回答那句话。')
                a['rel'][b['id']]['trust']=min(100,a['rel'][b['id']]['trust']+8)
                b.pop('avoid',None)
                w['encounters'].remove(e)
                continue
            words='你也在等我吗？' if e['wished'] else '能陪我走一段吗？'
            if e.get('ordinary'):
                words=rnd.choice(['今天一起回家吧。','我给你留了半块饼。','今晚去看看月亮？']) if not e['conflict'] else '你这几天总躲着我。'
            speak(w,mover,other,'靠近',words)
            e.update(stage='reply',due=d+5)
        elif stage=='reply':
            r=a['rel'][b['id']]
            if e['conflict'] or a.get('avoid')==b['id']:
                argue=r['trust']<42 or e['wished']
                speak(w,a,b,'争执' if argue else '躲避',('你向神求了什么？' if e['wished'] else '别逼我回答！') if argue else '让我一个人待会儿。')
                r['trust']=max(0,r['trust']-12)
                b['avoid']=a['id']
                e.update(stage='away',due=d+1)
            else:
                line='好啊，去河边吧。' if r['trust']>=40 else '先在这里坐一会儿吧。'
                if e.get('ordinary'):line='嗯，我一直在等你。'
                speak(w,a if e['wished'] else b,b if e['wished'] else a,'并肩',line)
                r['trust']=min(100,r['trust']+4)
                w['encounters'].remove(e)
        else:
            x,y=round(a['x']),round(a['y'])
            spots=[(x+i,y+j) for i,j in [(0,1),(0,-1),(1,0),(-1,0)] if W.walkable(w,x+i,y+j)]
            if spots:
                a['x'],a['y']=max(spots,key=lambda t:(t[0]-b['x'])**2+(t[1]-b['y'])**2)
            if d>=e['due']+2:
                if a['rel'][b['id']]['trust']>=30 and b['rel'][a['id']]['hate']<25:
                    e.update(stage='return',due=d+5)
                else:w['encounters'].remove(e)
    return busy
