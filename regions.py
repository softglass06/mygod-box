"""Five contiguous regions. Coordinates are relative to the dimensions of this save."""
import math
import random
import world as W

CENTRES={'中州':(.5,.5),'西漠':(.16,.5),'东海':(.83,.5),'北原':(.5,.19),'南疆':(.5,.8)}
PREFER={'火':'西漠','水':'东海','风':'北原','土':'南疆','雷':'中州'}
GROUND={'火':(12,2),'水':(1,2,13),'风':(11,0),'土':(9,3),'雷':(0,5)}


def region(m,x,y):
    if 'regions' not in m:return '河湾'
    return tuple(CENTRES)[int(m['regions'][y][x])]


def generate(w,choice):
    m=w['map']
    width,height=m['w'],m['h']
    rng=random.Random(w['seed']+5723)
    if choice not in CENTRES:choice=rng.choice(list(CENTRES))
    centres={k:[round(u*width),round(v*height)] for k,(u,v) in CENTRES.items()}
    cx,cy=centres[choice]
    m.update(names=list(CENTRES),camp=[cx,cy],origin=choice,centres=centres,regions=[])
    a,b,c,d=[rng.uniform(0,math.tau) for _ in range(4)]
    oases=[(width*.16,height*.5,4.2)]
    for _ in range(2+width//55):
        oases.append((rng.uniform(.03,.26)*width,rng.uniform(.27,.76)*height,rng.uniform(2,5)))
    for y,row in enumerate(m['tiles']):
        zones=[]
        for x in range(width):
            u,v=x/width-.5,y/height-.5
            wave=math.sin(x/6+a)+math.cos(y/5+b)+.5*math.sin((x+y)/3+c)
            rough=wave+.42*math.sin(x/2-y/2+d)+rng.uniform(-.22,.22)
            dx=u+.024*math.sin(y/4+a)
            dy=v+.028*math.cos(x/7+b)
            if max(abs(dx),abs(dy))<.21+.018*wave:zone='中州'
            elif abs(dx)>abs(dy):zone='东海' if dx>0 else '西漠'
            else:zone='南疆' if dy>0 else '北原'
            zones.append(zone)
            roll=rng.random()
            if zone=='西漠':
                water=min(math.hypot(x-i,y-j)-r for i,j,r in oases)
                tile=1 if water< -1.6 else (3 if roll<.27 else 13) if water<1 else 9 if rough>2.2 else 12
            elif zone=='北原':
                tile=9 if rough>1.75 else 1 if rough< -2 else 3 if roll<.06 else 11
            elif zone=='南疆':
                tile=9 if rough>1.08 else 1 if rough< -2.2 else 3 if roll<.57 else 0
            elif zone=='东海':
                island=math.sin(x/2.4+a)+math.cos(y/2.8+b)+.55*wave
                tile=1 if island<1.15 else 2 if island<1.58 else 3 if roll<.26 else 0
            else:
                bend=height*(.39+.045*math.sin(x/8+c))+math.sin(x/3+a)
                tile=1 if abs(y-bend)<1.25 else 2 if abs(y-bend)<2 else 3 if roll<.12 else 0
            row[x]=tile
        m['regions'].append(''.join(str(m['names'].index(k)) for k in zones))
    # Keep a few small, fully separated islands even on very wet seeds.
    for fraction in (.27,.72):
        ix,iy=round(width*.92),round(height*fraction)
        radius=rng.randint(2,3)
        for y in range(iy-radius-1,iy+radius+2):
            for x in range(ix-radius-1,ix+radius+2):
                r=math.hypot(x-ix,y-iy)
                m['tiles'][y][x]=1 if r>radius else 2 if r>radius-1 else 3 if rng.random()<.3 else 0
    # A connected landing, with a nearby food source, on every starting biome.
    for y in range(cy-7,cy+8):
        for x in range(cx-7,cx+8):
            r=math.hypot(x-cx,y-cy)
            if r<=3:m['tiles'][y][x]=4
            elif r<=5.6+.45*math.sin(x+y+a):m['tiles'][y][x]=0
            elif choice=='东海' and r<=6.5:m['tiles'][y][x]=2
    for ox,oy in [(3,-2),(4,-2)]:m['tiles'][cy+oy][cx+ox]=6
    for ox,oy in [(-5,1),(4,3),(-2,-5)]:m['tiles'][cy+oy][cx+ox]=3
    for p in w['people']:
        p['x'],p['y']=W.nearest_walkable(w,cx+round(p['x'])-21,cy+round(p['y'])-12) or (cx,cy)
    W.refresh_forage(w)
