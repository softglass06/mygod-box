"""河湾建设与馆藏。"""
import world as W
import land
from intent import Reject

COST={'民居':[3,0,0,6],'木桥':[6,0,0,8],'教堂':[6,4,0,12],'图书馆':[6,4,2,12],'工坊':[6,6,4,15]}
EFFECT={'民居':'人口上限 +4','木桥':'河面可以通行','教堂':'收录讲章，提升虔诚','图书馆':'典藏编年史，积累灵感','工坊':'改良采石工具'}
def init(w,b):
    size=b.get('size',80)
    if size not in (80,160,320,640):raise Reject('地图尺寸不对。')
    if size==80:return
    tiles=W._tiles(w)
    for row in tiles:row.extend([0]*(size-len(row)))
    tiles.extend([[0]*size for _ in range(size*3//5-len(tiles))])
    w['map'].update(w=size,h=len(tiles))

def data(w):
    if 'town' not in w:
        cx,cy=W.camp(w)
        mine=next(([x,y] for x in range(cx+4,cx+12) for y in range(cy+2,cy+10) if W.tile_at(w,x,y)==0),[cx+4,cy+1])
        w['town']=dict(mine=mine,stone=0,iron=0,sites=[],books=[])
    return w['town']

def view(w):
    return dict(**data(w),cost=COST,effect=EFFECT,wood=w.get('wood',0))

def taken(w,x,y,r=0):
    t=data(w)
    return any(abs(x-i)<=r and abs(y-j)<=r for i,j in [t['mine']]+[c for a in t['sites'] for c in a['cells']])

def build(w,b):
    t=data(w)
    k=b.get('kind')
    if k not in COST:raise Reject('没有这种建筑。')
    bridge=k=='木桥'
    pos=b.get('pos')
    if not pos:
        cx,cy=W.camp(w)
        options=sorted(((x,y) for y in range(max(0,cy-10),min(cy+11,w["map"]["h"])) for x in range(max(0,cx-15),min(cx+16,w["map"]["w"]))
                         if W.tile_at(w,x,y)==(1 if bridge else 0) and not taken(w,x,y,1)
                         and abs(x-W.camp(w)[0])+abs(y-W.camp(w)[1])>3),key=lambda v:abs(v[0]-cx)+abs(v[1]-cy))
        if not options:raise Reject('营地周围没有合适的空位。')
        pos=list(options[0])
    if not isinstance(pos,list) or len(pos)!=2 or any(type(x)!=int for x in pos):raise Reject('选址无效。')
    x,y=pos
    cells=[[x,y]]
    if bridge:
        if W.tile_at(w,x,y)!=1:raise Reject('请在水面上架桥。')
        for delta in (-1,1):
            i=x+delta
            while W.tile_at(w,i,y)==1 and len(cells)<18:
                cells.append([i,y])
                i+=delta
            if not W.walkable(w,i,y):raise Reject('河道过宽或岸边有障碍。')
    elif W.tile_at(w,x,y) not in (0,2,11,12,13):raise Reject('请选择草地或沙地。')
    if any(taken(w,*c) for c in cells):raise Reject('此处已有设施。')
    wonder=bool(b.get('wonder'))
    if wonder and w['mode']=='faith':
        if w['faith_pool']<COST[k][3]:raise Reject('信仰不足。')
        w['faith_pool']-=COST[k][3]
    a=dict(id=W._nid(w),kind=k,cells=cells,x=x,y=y,wonder=wonder,status='待料',hp=0)
    t['sites'].append(a)
    if wonder:finish(w,a)
    else:W.add_notice(w,'world',k+'已选址，等候备料。')

def finish(w,a):
    a.update(status='落成',hp=5 if a['wonder'] else 2)
    if a['kind']=='木桥':
        for x,y in a['cells']:W._tiles(w)[y][x]=10
    W.add_notice(w,'world',('神赐奇观 · ' if a['wonder'] else '')+a['kind']+'落成了。')
    write(w,a)

def damage(w):
    for a in data(w)['sites']:
        if a['hp']>0:
            a['hp']-=1
            if not a['hp']:
                a['status']='待修'
                if a['kind']=='木桥':
                    for x,y in a['cells']:W._tiles(w)[y][x]=1
                W.add_notice(w,'world',a['kind']+'在洪水中损毁，乡民准备重建。')

def write(w,a):
    k=a['kind']
    if k not in ('教堂','图书馆'):return
    t=data(w)
    holy=k=='教堂'
    job='神学家' if holy else '史学家'
    adults=[p for p in W.alive_people(w) if W.age_years(w,p)>=16 and p['job'] not in (('史学家',) if holy else ('神学家',))]
    if not adults:return
    p=max(adults,key=lambda p:(p['job']==job,p['faith'] if holy else int(p['job']=='抄书人')))
    p['job']=job
    prev=max((b['day'] for b in t['books'] if b['kind']==k),default=0)
    entries=[e for e in w.get('archive',[]) if e['day']>prev and e['kind'] in ('disaster','birth','death','tech','hardship','awaken')]
    if not entries and prev:return
    notes=[]
    for e in entries[-8:]:
        fact=e['text']
        if holy:
            lesson={'hardship':'雨水浸坏粮食，主让每扇紧闭的门都为饥民而开。','birth':'这孩子带着主的应许而来。','death':'愿主收留这位归人。','tech':'工匠说是自己想的。可谁把那一点灵光放进他梦里？','disaster':'灾祸是神的告诫。幸存的人当记得今日。'}.get(e['kind'],'主的手落在凡人肩上。')
            fact=fact+' '+lesson
        notes.append('第%d日　%s'%(e['day'],fact))
    title=('《河湾讲章》' if holy else '《营火编年》')+' · 第%d日'%w['day']
    intro='我把这几件事讲给前来点灯的人听。' if holy else '逐日抄录，未得证实的神意暂不入卷。'
    t['books'].append(dict(kind=k,title=title,author=p['name'],day=w['day'],text='\n\n'.join([intro]+(notes or ['河湾初立，今日开卷。']))))
    W.add_memory(p,w['day'],'我写下了'+title)
    W.add_notice(w,'faith' if holy else 'history',p['name']+'写下了'+title,p['id'])
    for q in W.alive_people(w):
        if q!=p and (not q.get('rumor') or (w['day']+len(q.get('journal',[])))%2):
            q['rumor']='听'+p['name']+'说，'+(notes[-1] if notes else '河湾的往事也有人写成书了。')

def step(w,d,busy):
    import wild
    z=wild.init(w)
    t=data(w)
    if z.get('defending'):return
    s=w.get('legacy')
    if d%45==0 and w.get('wood',0)>=3:
        missing=next((k for k in COST if not any(a['kind']==k for a in t['sites'])),None)
        if s and s['progress']<100*s['pace'] and missing not in ('民居','木桥'):missing=None
        if missing:
            try:build(w,dict(kind=missing))
            except Reject:
                if missing=='木桥' and not s:buildable=next((k for k in ('教堂','图书馆','工坊') if not any(a['kind']==k for a in t['sites'])),None)
                else:buildable=None
                if buildable:
                    try:build(w,dict(kind=buildable))
                    except Reject:pass
    bonus=0
    for a in t['sites']:
        k=a['kind']
        if a['hp']:
            power=2 if a['wonder'] else 1
            if k=='工坊':bonus+=power
            if k=='教堂' and d%10==0:
                for q in W.alive_people(w):q['faith']=min(100,q['faith']+power)
            if k=='图书馆':w['steam']['insight']+=.16*power
            if d%60==0:write(w,a)
        elif a['status']=='在建':
            if d>=a['due']:finish(w,a)
        else:
            wood,stone,iron,_=COST[k]
            if w.get('wood',0)>=wood and t['stone']>=stone and t['iron']>=iron:
                w['wood']-=wood
                t['stone']-=stone
                t['iron']-=iron
                a.update(status='在建',due=d+6)
    if s and s['progress']<50*s['pace'] and not any(p['job']=='矿工' for p in W.alive_people(w)):return
    miners=[p for p in W.alive_people(w) if p['id'] not in busy and p['state']!='pray'
        and p['id']!=(w.get('visit') or {}).get('id') and W.age_years(w,p)>=16
        and p['job'] not in ('神学家','史学家','伐木工','猎人','木匠','工匠','抄书人') and not W.is_sick(w,p)]
    if not miners:
        miners=[p for p in W.alive_people(w) if p['id'] not in busy and p['state']!='pray'
            and p['id']!=(w.get('visit') or {}).get('id') and W.age_years(w,p)>=16 and not W.is_sick(w,p)]
    if 'worker' not in t and d%15==0 and miners and w['stockpile']>10 and (t['stone']<60 or t['iron']<8):
        p=max(miners,key=lambda p:(p['job']=='矿工',p.get('mined',0),p['job']=='木匠'))
        goals={tuple(a[:2]) for a in z['rocks'] if a[2] and W.tile_at(w,*a[:2])==0 and not any(a[:2] in b['cells'] for b in t['sites'])}
        if not goals:return
        path=land.route(w,p,goals)
        if path:t['mine']=list(path[0])
        if path:t['worker']=dict(pid=p['id'],route=path[1])
    if 'worker' not in t:return
    task=t['worker']
    p=W.by_id(w,task['pid'])
    if p not in miners:
        del t['worker']
        return
    busy.add(p['id'])
    p.update(state='idle',task=None,tx=None,ty=None)
    if task['route']:
        x,y=task['route'].pop(0)
        if W.walkable(w,x,y):p.update(x=x,y=y)
        else:del t['worker']
        return
    del t['worker']
    rock=next((a for a in z['rocks'] if a[:2]==t['mine'] and a[2]),None)
    if not rock or W.tile_at(w,*t['mine'])!=0:return
    taken_amount=min(rock[2],3+bonus)
    rock[2]-=taken_amount
    t['stone']+=taken_amount
    t['iron']+=1+bonus
    p['mined']=p.get('mined',0)+1
    p['speech']=dict(kind='采矿',until=d+3,text='石缝里有铁！')
    if p['mined']>=3 and p['job'] not in ('矿工','神学家','史学家','伐木工','猎人','木匠','工匠','抄书人'):
        p['job']='矿工'
        W.add_memory(p,d,'我能从石头的纹路认出铁矿，乡人叫我矿工。')
        W.add_notice(w,'vocation',p['name']+'成了矿工。',p['id'])
