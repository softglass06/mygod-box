"""地貌、神迹余波与河湾的林业。"""
from collections import deque
import random
import world as W
from intent import Reject

WEATHER={'洪水':'flood_until','旱灾':'drought_until','瘟疫':'plague_until'}
FOREST=('采伐','守护','荒野')

def record(w,item):
    d=w['day']
    kind=item.get('shape') or item.get('disaster')
    mark={'id':W._nid(w),'day':d,'kind':kind}
    if kind in WEATHER:
        mark['key']=WEATHER[kind]
        old={p['id']:p['sick_until'] for p in w['people']}
        W.do_disaster(w,kind,d)
        mark['until']=w['weather'][mark['key']]
        mark['patients']={p['id']:old[p['id']] for p in w['people'] if p['sick_until']!=old[p['id']]}
        for prior in w.get('marks',[]):
            if prior['kind']==kind:prior['ended']=True
    else:
        x,y=item['tile']
        mark['tile']=[x,y]
        cells=[]
        for j in range(max(0,y-1),min(y+2,w['map']['h'])):
            for i in range(max(0,x-1),min(x+2,w['map']['w'])):
                value=W.tile_at(w,i,j)
                if value==1 and kind=='育林':continue
                altar=next((a for a in w['altars'] if (i,j)==(a['x'],a['y'])),None)
                grave=next((p['id'] for p in w['people'] if p.get('grave')==[i,j]),None)
                cells.append([i,j,value,altar,grave])
        W.do_terraform(w,kind,[x,y],d)
        mark['cells']=cells
        mark['value']={'育林':3,'拔山':9,'引水成湖':1}[kind]
        if kind=='育林':
            near=abs(x-W.camp(w)[0])+abs(y-W.camp(w)[1])<=17
            devotion=any(p['faith']>=65 or p['job']=='神学家' for p in W.alive_people(w))
            rng=random.Random(str(w['seed'])+'forest'+str(mark['id']))
            policy=rng.choices(FOREST,[5,5 if devotion else 1,2])[0] if near else '荒野'
            mark['policy']=policy
            W.add_notice(w,'world',{'守护':'村民系起金绳，约定不砍神林。','采伐':'有人打算从新林里取木。','荒野':'这片林子暂时无人问津。'}[policy])
    w.setdefault('marks',[]).append(mark)

def active(w):
    return [m for m in w.get('marks',[]) if not m.get('ended') and
            (m.get('cells') or m.get('until',0)>w['day'])]

def restore(w,mark,cells):
    for cell in cells:
        x,y,v,altar,grave=cell
        if W.tile_at(w,x,y)!=mark['value']:continue
        if altar:w['altars'].append(altar)
        if grave:
            p=W.by_id(w,grave)
            if p and not p['alive'] and not p.get('grave'):p['grave']=[x,y]
            else:v=0
        W._tiles(w)[y][x]=v
        mark['cells'].remove(cell)
    for p in W.alive_people(w):
        x,y=round(p['x']),round(p['y'])
        if not W.walkable(w,x,y):
            p['x'],p['y']=W.nearest_walkable(w,x,y) or W.camp(w)
            p.update(state='idle',task=None,tx=None,ty=None)
    W.refresh_forage(w)

def covered(w,mark):
    return {(c[0],c[1]) for m in active(w) if m['id']>mark['id'] for c in m.get('cells',[])}

def handle(w,b):
    action=b.get('op')
    m=next((m for m in active(w) if str(m['id'])==str(b.get('id'))),None)
    if action=='undo' and w.get('undo'):
        old=w.pop('undo')
        if old['day']!=w['day']:raise Reject('当日已经结束。')
        serial=w['next_id']
        w.clear()
        w.update(old,next_id=serial,speed=0)
        W.add_notice(w,'world','神意收回，世间回到落言前。')
        return
    if not m:raise Reject('神迹已经消退。')
    if action=='policy' and m.get('policy') and b.get('policy') in FOREST:
        m['policy']=b['policy']
        W.add_notice(w,'world','林地的约定改为「'+m['policy']+'」。')
    elif action=='restore':
        if 'key' in m:
            w['weather'][m['key']]=0
            for pid,old in m['patients'].items():
                p=W.by_id(w,pid)
                if p and p['sick_until']==m['day']+12:p['sick_until']=old
        else:
            mask=covered(w,m)
            if any(tuple(c[:2]) in mask for c in m['cells']):
                raise Reject('此处叠加了更新的神迹，请先撤回上层。')
            restore(w,m,m['cells'][:])
        m['ended']=True
        W.add_notice(w,'world','你收回了「'+m['kind']+'」，往事仍留在人间。')
    else:raise Reject('无效的林地操作。')
    w.pop('undo',None)

def view(w):
    return dict(wood=w.get('wood',0),undo=bool(w.get('undo')),
                marks=[dict(id=m['id'],kind=m['kind'],day=m['day'],tile=m.get('tile'),
                            policy=m.get('policy'),until=m.get('until'),
                            cells=[c[:2] for c in m.get('cells',[])]) for m in active(w)])

def route(w,p,goals):
    start=round(p['x']),round(p['y'])
    queue=deque([(start,[])])
    seen={start}
    while queue:
        (x,y),path=queue.popleft()
        if len(path)>26:continue
        for t in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if t in goals:return list(t),path
            if t not in seen and W.walkable(w,*t):
                seen.add(t)
                queue.append((t,path+[list(t)]))
    return None

def step(w,d,busy):
    w.pop('undo',None)
    marks=active(w)
    if d%60==0:
        for m in marks:
            if m['kind'] not in ('拔山','引水成湖') or d-m['day']<120:continue
            mask=covered(w,m)
            cell=next((c for c in m['cells'] if tuple(c[:2]) not in mask and c[2]!=m['value']),None)
            if cell:
                restore(w,m,[cell])
                W.add_notice(w,'world','日晒雨淋，「'+m['kind']+'」的边缘消退了一格。')
    if w.get('wild',{}).get('defending'):return
    forests={tuple(c[:2]):m for m in marks if m.get('policy') for c in m['cells']}
    job=w.get('logging')
    rebuilding=d<w.get('wild',{}).get('rebuildUntil',0) and any(
        site['status']=='待料' for site in w.get('town',{}).get('sites',[]))
    if not job and d%(5 if rebuilding else 10)==0 and w['stockpile']>=12:
        workers=[p for p in W.alive_people(w) if W.age_years(w,p)>=16 and p['id'] not in busy
                 and p['id']!=(w.get('visit') or {}).get('id') and not W.is_sick(w,p)
                 and p['job'] not in ('神学家','史学家','草医','工匠') and p['state']!='pray']
        if not workers:
            workers=[p for p in W.alive_people(w) if W.age_years(w,p)>=16 and p['id'] not in busy and p['state']!='pray'
                     and p['id']!=(w.get('visit') or {}).get('id') and not W.is_sick(w,p)]
        if not workers:return
        p=max(workers,key=lambda p:(p.get('cuts',0),p['job']=='猎人'))
        preferred={t for t,m in forests.items() if m['policy']=='采伐' and W.tile_at(w,*t)==3}
        natural={(x,y) for y,row in enumerate(W._tiles(w)) for x,v in enumerate(row)
                 if v==3 and (x,y) not in forests and abs(x-W.camp(w)[0])+abs(y-W.camp(w)[1])<=18}
        result=route(w,p,preferred) if preferred else None
        if not result:result=route(w,p,natural)
        if not result:
            far={(x,y) for y,row in enumerate(W._tiles(w)) for x,v in enumerate(row)
                 if v==3 and (x,y) not in forests and abs(x-p['x'])+abs(y-p['y'])<=26}
            result=route(w,p,far) if far else None
        if not result:return
        tree,path=result
        job=w['logging']=dict(pid=p['id'],tree=tree,path=path,start=d)
    if not job:return
    p=W.by_id(w,job['pid'])
    pos=tuple(job['tree'])
    forest=forests.get(pos)
    if (not p or not p['alive'] or W.is_sick(w,p) or p['state']=='pray' or p['id'] in busy
            or p['id']==(w.get('visit') or {}).get('id') or d-job['start']>32
            or W.tile_at(w,*pos)!=3 or (forest and forest['policy']!='采伐')):
        w.pop('logging',None)
        return
    busy.add(p['id'])
    p.update(state='idle',task=None,tx=None,ty=None)
    if job['path']:
        x,y=job['path'].pop(0)
        if W.walkable(w,x,y) and max(abs(p['x']-x),abs(p['y']-y))<=1.51:
            p.update(x=x,y=y)
        else:w.pop('logging',None)
        return
    x,y=pos
    if max(abs(p['x']-x),abs(p['y']-y))>1.51:
        w.pop('logging',None)
        return
    if 'swing' not in job:
        job['swing']=d
        p['speech']=dict(until=d+2,kind='伐木',text='树要倒了，退后些！')
        return
    if d-job['swing']<2:return
    w.pop('logging',None)
    if forest:
        cell=next(c for c in forest['cells'] if c[:2]==[x,y])
        if cell[2]==3:cell[2]=0
        restore(w,forest,[cell])
    else:
        W._tiles(w)[y][x]=0
        if 'wild' in w:w['wild']['stumps'].append([x,y,d])
        W.refresh_forage(w)
    w['wood']=w.get('wood',0)+3
    p['cuts']=p.get('cuts',0)+1
    if p['cuts']==4:
        p['job']='伐木工'
        W.add_memory(p,d,'砍下第四棵树时，我已经懂得看树冠判断倒向了。')
        W.add_notice(w,'vocation',p['name']+'成了河湾的伐木工。',p['id'])

