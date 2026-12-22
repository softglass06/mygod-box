"""村庄遇袭时优先疏散孩子、组织有限的远程防守。"""
import random
import world as W
import land
from ecology import distance

def threats(w,d):
    z=w.get('wild',{})
    result=[]
    for a in z.get('animals',[]):
        c=z.get('clans',{}).get(a.get('pack'),{})
        if a['id'] in z.get('raiders',[]) or (a.get('vengeance') and a.get('until',0)>d):
            result.append(a)
        elif c.get('war') and c.get('relations',{}).get('initiator')!='人族':
            if abs(a['x']-W.camp(w)[0])+abs(a['y']-W.camp(w)[1])<=12:result.append(a)
    return result

def move(w,p,goal):
    x,y=round(goal['x']),round(goal['y'])
    if distance(p,goal)<=1:return
    cells={(x+i,y+j) for i,j in ((0,0),(1,0),(-1,0),(0,1),(0,-1)) if W.walkable(w,x+i,y+j)}
    route=land.route(w,p,cells) if cells else None
    if route:p['x'],p['y']=(route[1] or [route[0]])[0]
    elif cells:
        start=round(p['x']),round(p['y'])
        path=W.walking_path(w,start,min(cells,key=lambda t:abs(start[0]-t[0])+abs(start[1]-t[1])))
        if path:p['x'],p['y']=path[0]

def protect(w,p):
    guard=W.by_id(w,p.get('escort'))
    if guard and guard['alive'] and distance(p,guard)<=2:
        W.add_memory(guard,w['day'],'我挡在了'+p['name']+'身前。')
        W.add_fx(w,'挡护',tile=[p['x'],p['y']],life=7)
        return guard
    return p

def shoot(w,p,a,d,rng):
    import wild,incarnation,beastfolk
    z=w['wild']
    bow=p['militia']=='弓箭手'
    if d<p.get('reload',0) or distance(a,p)>(8 if bow else 5):return
    if a.get('flying') and not bow:return
    if not bow:
        if not z.get('spears'):return
        z['spears']-=1
    p['reload']=d+(4 if bow else 3)
    W.add_fx(w,'箭' if bow else '矛',tile=[p['x'],p['y'],a['x'],a['y']],life=9)
    if rng.random()>(.36 if bow else .42)/max(1,a['strength']**.5):return
    a['hp']-=1
    if a['hp']>0:return
    W.add_fx(w,'击杀',tile=[a['x'],a['y']],life=10)
    incarnation.death(w,a)
    z['animals'].remove(a)
    if a['id'] in z['raiders']:z['raiders'].remove(a['id'])
    if not z['raiders'] and 'victim' in z:z.update(truce=d+300,losses={})
    beastfolk.harm(w,a,p,True)
    if z.get('sealHunt'):incarnation.seal(w,a['id'])
    else:wild.transfer(w,a['id'],p)
    p['defeats']=p.get('defeats',0)+1
    W.add_notice(w,'history',p['name']+'以'+('弓箭' if bow else '木矛')+'击杀了来袭的'+a['kind']+'。')

def mobilize(w,d):
    z=w.get('wild',{})
    residents=W.alive_people(w)
    for p in residents:
        p.pop('duty',None)
        p.pop('escort',None)
    enemies=threats(w,d)
    if not enemies:
        if z.pop('defending',False):
            z['rebuildUntil']=d+120
            W.add_notice(w,'world','警报解除，村民返回各自的生计。')
        return set()
    w.pop('logging',None)
    w.get('town',{}).pop('worker',None)
    z.pop('hunt',None)
    z.pop('planting',None)
    villagers=[p for p in residents if p['id']!=(w.get('visit') or {}).get('id')]
    kids=[p for p in villagers if W.age_years(w,p)<16]
    adults=[p for p in villagers if W.age_years(w,p)>=16 and not W.is_sick(w,p) and p.get('madUntil',0)<=d]
    for p in villagers:
        p.update(state='idle',task=None,tx=None,ty=None,duty='就近避险')
        if p.get('speech',{} ) and p['speech'].get('kind') not in ('迎敌','护幼'):p.pop('speech',None)
    camp=dict(x=W.camp(w)[0],y=W.camp(w)[1])
    front=min(enemies,key=lambda a:distance(a,camp))
    # 到营火背向来敌的一侧集结，优先由近亲护送。
    safe=W.nearest_walkable(w,camp['x']+(4 if front['x']<camp['x'] else -4),
        camp['y']+(3 if front['y']<camp['y'] else -3)) or W.camp(w)
    haven=dict(zip(('x','y'),safe))
    for child in kids:
        child['duty']='撤向避难处'
        if adults:
            guard=min(adults,key=lambda q:(q['id'] not in child.get('parents',[]),distance(child,q)))
            adults.remove(guard)
            guard['duty']='护送'+child['name']
            child['escort']=guard['id']
            move(w,guard,child if distance(child,guard)>2 else haven)
        move(w,child,haven)
    if not z.get('defending'):
        z['defending']=True
        W.add_notice(w,'world','兽袭！村民停工，护送幼童撤离。' if kids else '兽袭！村民停工迎敌。')
        if z.get('spears',0)<3 and w.get('wood',0)>0 and adults:
            w['wood']-=1
            z['spears']=z.get('spears',0)+3
            W.add_notice(w,'world','村民削去一份木材，制成三支投矛。')
    rng=random.Random(w['seed']+d*7717)
    adults.sort(key=lambda p:(not p.get('militia'),p['job']!='猎人',distance(p,front)))
    bows=1 if z.get('bows') else 0
    spears=min(2,z.get('spears',0))
    # 轮值后勤只在粮食不足时出动，沿用同一份采集收益。
    if adults and w['stockpile']<len(residents)*4:
        need=max(1,(len(residents)+1)//2)
        for _ in range(min(need,max(1,len(adults)-1))):
            supply=adults.pop()
            supply['duty']='就近筹集口粮'
            move(w,supply,haven)
            if d%3==0:
                gain=W.forage_gain(w,supply,d)
                w['stockpile']+=gain
                if 'legacy' in w:w['legacy']['gather']+=gain
    for p in adults:
        if not enemies:break
        target=min(enemies,key=lambda a:distance(a,p))
        if bows:
            role='弓箭手'
            bows-=1
        elif spears:
            role='投矛手'
            spears-=1
        else:
            p['duty']='守卫村庄'
            move(w,p,camp)
            continue
        p.update(militia=role,duty=role+' · 迎敌')
        if distance(p,target)>6:move(w,p,camp)
        shoot(w,p,target,d,rng)
        if target['hp']<=0:enemies.remove(target)
    return {p['id'] for p in villagers}
