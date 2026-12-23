"""《神说》像素沙盒 · 会话与调度。"""
import json
import os
import secrets
import shutil
import threading
import time
from pathlib import Path

import ai
import re
import mortal
import oath
import land
from copy import deepcopy
import intent
import world
import souls, town
from intent import Reject

SPEED_RATE = {0: 0.0, 1: 2.0, 3: 6.0, 10: 20.0}
VISIT_DAY_SECONDS = 120

def day_rate(speed, visiting):
    return speed / VISIT_DAY_SECONDS if visiting else SPEED_RATE.get(speed, 0.0)

FIELD_LABEL = {'person': '对象', 'target': '爱上', 'layer': '层次', 'ability': '才能', 'place': '位置', 'message': '梦话'}


class Game:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.world_path = self.data_dir / 'world.json'
        self.ai = ai.AI(str(self.data_dir / 'config.json'))
        self.lock = threading.RLock()
        self.world = None
        self.rev = 0
        self.session = secrets.token_hex(8)
        self.journey = None
        self.pending = None
        self._acc = 0.0
        self._dirty = False
        self._last_save = time.monotonic()
        self._stop = threading.Event()
        self._load()
        self._tick_thread = threading.Thread(target=self._tick_loop, daemon=True)
        self._tick_thread.start()
        self._thought_thread = threading.Thread(target=self._thought_loop, daemon=True)
        self._thought_thread.start()
        self._oath_thread = threading.Thread(target=self._oath_ai_loop, daemon=True)
        self._oath_thread.start()

    def close(self):
        self._stop.set()
        with self.lock:
            if self.world:
                self._save()

    # ------------------------------------------------------------------ 存档
    def _load(self):
        if not self.world_path.is_file():
            return
        try:
            with open(self.world_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            w = data.get('world')
            if isinstance(w, dict) and isinstance(w.get('people'),list) and w.get('map'):
                if w.get('saveVersion')!=90:
                    backup=self.world_path.with_name('world.before-0.9.json')
                    if not backup.exists():shutil.copyfile(self.world_path,backup)
                if w.get('saveVersion') not in (60,70,80,90):
                    backup=self.world_path.with_name('world.before-0.6.json')
                    if not backup.exists():
                        shutil.copyfile(self.world_path,backup)
                if 'inner' not in w:
                    backup=self.world_path.with_name('world.before-souls.json')
                    if not backup.exists():shutil.copyfile(self.world_path,backup)
                self.world = world.upgrade(w)
                import wild, incarnation
                wild.init(self.world)
                incarnation.ledger(self.world)
                self.rev = int(data.get('rev', 0))
        except Exception:
            self.world = None

    def _save(self):
        if not self.world:
            return
        self.world['saveVersion']=90
        tmp = self.world_path.with_suffix('.tmp')
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'world': self.world, 'rev': self.rev}, f, ensure_ascii=False)
        os.replace(tmp, self.world_path)
        self._last_save = time.monotonic()
        self._dirty = False

    # ------------------------------------------------------------------ 后台
    def _autosave(self):
        try:
            self._save()
            self._save_failed=False
        except OSError:
            # A locked save file must not terminate the clock thread.
            self._last_save=time.monotonic()
            if not getattr(self,'_save_failed',False):
                world.add_notice(self.world,'world','自动保存失败，稍后重试。请检查磁盘空间与存档权限。')
                self._save_failed=True
                self.rev+=1

    def _journey_step(self):
        w=self.world
        trip=self.journey
        deadline=time.monotonic()+.05
        for _ in range(40):
            world.advance_day(w)
            stop = w['day']>=trip['end'] or w.get('danger') or not world.alive_people(w)
            if w.get('era')=='oath' and (w.get('oath') or {}).get('pending_descent'):
                stop = True  # 年末神临之约：先停在年末处理下凡
            if stop:
                self._finish_journey()
                break
            if time.monotonic()>=deadline:break
        self.rev+=1
        self._dirty=True
        if not self.journey or time.monotonic()-self._last_save>2.5:self._autosave()

    def _finish_journey(self):
        if not self.journey:return
        trip,self.journey=self.journey,None
        w=self.world
        if w.get('era')=='oath':
            w['returnNews']=oath.return_summary(w,trip)
            st=w.setdefault('oath',oath.default_oath())
            st['away']=False
            st['absence']=None
            w.setdefault('oath',{}).setdefault('absence_deaths',[])
        else:
            w['returnNews']=dict(days=w['day']-trip['begin'],start=trip['population'],
                                 end=len(world.alive_people(w)))

    def _tick_loop(self):
        last = time.monotonic()
        while not self._stop.is_set():
            time.sleep(.005 if self.journey else .05)
            now = time.monotonic()
            dt = min(0.5, now - last)
            last = now
            with self.lock:
                if self._stop.is_set():
                    return
                if self.pending and now-self.pending.get('created',now)>120:
                    self.pending=None
                if not self.world or self.pending:
                    continue
                if self.world.get('era')=='oath' and self.world.get('danger'):
                    e0=self.world['danger'][0]
                    if e0.get('era')=='oath' and e0.get('due',0)<time.time():
                        try:souls.resolve(self.world,{'id':e0['id'],'save':False})
                        except Exception:pass
                        self.rev+=1
                        self._dirty=True
                        continue
                if self.journey:
                    try:self._journey_step()
                    except Exception:
                        import traceback
                        self._finish_journey()
                        world.add_notice(self.world,'world','跨年推演中断，已返回。')
                        self.rev+=1
                        try:(self.data_dir/'simulation-error.log').write_text(traceback.format_exc(),encoding='utf8')
                        except OSError:pass
                    continue
                speed = self.world.get('speed', 0)
                rate = day_rate(speed, bool(self.world.get('visit')))
                if rate <= 0:
                    if self._dirty and now - self._last_save > 2.5:
                        self._autosave()
                    continue
                self._acc += rate * dt
                days = int(self._acc)
                if days > 0:
                    self._acc -= days
                    days = min(days, 30)
                    for _ in range(days):
                        try:
                            world.advance_day(self.world)
                        except Exception:
                            # 让玩家看到实际暂停原因，保留线程以便恢复。
                            import traceback
                            self.world["speed"] = 0
                            self._acc = 0
                            world.add_notice(self.world, "world", "第%d日推演异常，时间已暂停。请保留存档。" % self.world["day"])
                            try:
                                (self.data_dir / "simulation-error.log").write_text(traceback.format_exc(), encoding="utf8")
                            except OSError:
                                pass
                            break
                        if self.world.get('danger') or self.world['speed']==0:
                            self._acc=0
                            break
                    self.rev += 1
                    self._dirty = True
                if self._dirty and now - self._last_save > 2.5:
                    self._autosave()

    def _thought_loop(self):
        while not self._stop.is_set():
            time.sleep(0.35)
            task = None
            with self.lock:
                if self.world and not self.pending:
                    for p in self.world['people']:
                        if p['alive'] and p['watched'] and p.get('thought_pending'):
                            hint = p['thought_pending']
                            p['thought_pending'] = ''
                            task = (p['id'], hint)
                            break
            if not task:
                continue
            pid, hint = task
            try:
                self._generate_thought(pid, hint)
            except Exception:
                pass

    def _thought_context(self, pid, hint=''):
        w = self.world
        p = world.by_id(w, pid)
        if not p:
            return None, None
        ctx = world.context_for_ai(w)
        me = next((x for x in ctx['people'] if x['name'] == p['name']), None)
        if not me:
            return None, None
        payload = {'当前人物': me, '此刻的引子': hint or '这些日子',
                   '今日': {'神历': w['year'], '在营人数': len(world.alive_people(w)),
                            '存粮': round(w['stockpile'], 1), '是否有祭坛': bool(w['altars'])}}
        payload.update(家庭=souls.family(w,p),心愿=p.get('plan'),感受=p.get('impression'),察觉注视=p.get('awareWatch',False),秘密=p.get('secret'))
        return payload, p['name']

    def _generate_thought(self, pid, hint=''):
        with self.lock:
            origin=self.world
            if not origin:return None
            epoch=(world.by_id(origin,pid) or {}).get('mindRev',0)
            ctx, name = self._thought_context(pid, hint)
        if ctx is None:
            return None
        obj = None
        src = 'local'
        if self.ai.configured():
            obj = self.ai.monologue(ctx)
            if isinstance(obj, dict) and isinstance(obj.get('thought'), str) and obj['thought'].strip():
                src = 'ai'
            else:
                obj = None
        if obj is None:
            with self.lock:
                w = self.world
                p = world.by_id(w, pid) if w else None
                if not p:
                    return None
                obj = world.local_thought(w, p)
                src = 'local'
        mood = str(obj.get('mood') or '').strip()[:8]
        thought = str(obj.get('thought') or '').strip()[:220]
        if not thought:
            return None
        with self.lock:
            w = self.world
            p = world.by_id(w, pid) if w else None
            if not w or not p or not p['alive'] or w is not origin or epoch!=p.get('mindRev',0):
                return None
            p['thought'] = thought
            p['thought_src'] = src
            p['thought_day'] = w['day']
            if mood:
                p['mood'] = mood
            self.rev += 1
            self._dirty = True
        return {'mood': mood, 'thought': thought, 'src': src}

    # ------------------------------------------------------------------ 入世 AI 后台
    def _oath_ai_loop(self):
        """锁外调用 AI 写祈愿文本；回来后校验世界、人物、祈愿是否仍有效。"""
        while not self._stop.is_set():
            time.sleep(0.12)
            task = None
            with self.lock:
                w = self.world
                if w and w.get('era') == 'oath' and not self.pending and not self.journey:
                    q = (w.get('oath') or {}).get('ai_tasks')
                    if q:
                        if self.ai.configured():
                            task = q.pop(0)
                        else:
                            q.clear()
            if not task:
                continue
            try:
                self._generate_prayer_text(task)
            except Exception:
                pass

    def _oath_talk_ai(self, data, payload):
        """S 级人物对话：锁外调用 AI 润色对方台词；失败保留本地台词并回传错误提示。"""
        npc_turn = payload.pop('_npc_turn', None)
        info = {'sClass': True, 'used': False, 'configured': self.ai.configured(), 'error': ''}
        if not info['configured']:
            data['ai'] = info
            return data
        obj = self.ai.talk_text(payload)
        reply = obj.get('reply') if isinstance(obj, dict) else None
        if isinstance(reply, str) and reply.strip():
            turns = list(data.get('turns') or [])
            if isinstance(npc_turn, int) and 0 <= npc_turn < len(turns):
                turns[npc_turn] = dict(turns[npc_turn], text=reply.strip(), ai=True)
            data['turns'] = turns
            data['line'] = oath._join_turns(turns)
            info['used'] = True
        else:
            info['error'] = self.ai.last_error or '调用失败'
        data['ai'] = info
        return data

    def _generate_prayer_text(self, task):
        if not isinstance(task, dict) or task.get('kind') != 'prayer_text':
            return None
        with self.lock:
            origin = self.world
            if not origin or origin.get('era') != 'oath':
                return None
            pr = next((x for x in origin.get('prayers', []) if x['id'] == task.get('prayer')), None)
            p = world.by_id(origin, task.get('pid'))
            if not pr or not p or not p['alive'] or p.get('prayer') != pr['id']:
                return None
            if pr.get('answered') or pr.get('expired') or pr.get('twisted'):
                return None
            if pr.get('day') != task.get('day') or p.get('mindRev', 0) != task.get('mindRev', 0):
                return None
            payload = oath.prayer_ai_payload(origin, p, pr)
            pr_id = pr['id']
            pid = p['id']
            day = pr['day']
            rev = task.get('mindRev', 0)
        obj = self.ai.prayer_text(payload)
        text = ''
        if isinstance(obj, dict) and isinstance(obj.get('text'), str):
            text = obj['text'].strip()
        if not (4 <= len(text) <= 160):
            return None
        with self.lock:
            w = self.world
            if not w or w is not origin or w.get('era') != 'oath':
                return None
            pr2 = next((x for x in w.get('prayers', []) if x['id'] == pr_id), None)
            p2 = world.by_id(w, pid)
            if not pr2 or not p2 or not p2['alive'] or p2.get('prayer') != pr_id:
                return None
            if pr2.get('answered') or pr2.get('expired') or pr2.get('twisted'):
                return None
            if pr2.get('day') != day or p2.get('mindRev', 0) != rev:
                return None
            pr2['text'] = text[:160]
            pr2['text_src'] = 'ai'
            self.rev += 1
            self._dirty = True
        return True

    def _is_oath(self):
        return bool(self.world and self.world.get('era') == 'oath')

    # ------------------------------------------------------------------ 状态
    def state(self):
        with self.lock:
            base = {'ai': self.ai.status(), 'rev': self.rev, 'session': self.session}
            if not self.world:
                return dict(base, started=False)
            snap = world.snapshot(self.world)
            if self.world.get('visit'):
                if self.world.get('era')=='oath':
                    return dict(base,started=True,**oath.avatar_view(self.world,snap))
                import presence
                return dict(base,started=True,**presence.view(self.world,snap))
            snap['land']=land.view(self.world)
            snap['journey']=self.journey
            return dict(base, started=True, **snap)

    # ------------------------------------------------------------------ 对外动作
    def handle(self, action, body):
        if action=='talk':
            if self._is_oath():
                with self.lock:
                    data = self.oath_avatar('talk', body)
                    payload = data.pop('_ai_payload', None) if isinstance(data, dict) else None
                if payload:
                    data = self._oath_talk_ai(data, payload)
                return data
            with self.lock:
                if self._require().get('danger'):raise Reject('请先处理危机。')
                data=mortal.handle(self,action,body)
                draft=data.pop('_draft',None)
            return mortal.express(self,data,draft) if draft else data
        if action=='prayer':
            with self.lock:
                return self.oath_prayer(body)
        if action=='oath':
            with self.lock:
                return self.oath_command(body)
        if action=='probe':
            if not self.ai.configured(): raise Reject('请填写密钥并启用 AI。')
            result=self.ai.chat_json('你是村里人，只说一句简短的问候。','你好',max_tokens=128,timeout=20,dialogue=True)
            ok=isinstance(result,dict) and bool(result.get('reply'))
            return {'ok':ok,'message':'连接成功，模型已返回对话台词。' if ok else self.ai.last_error or '接口已响应，但测试格式不正确。','ai':self.ai.status()}
        with self.lock:
            if self._is_oath() and action in ('enter','leave','walk'):
                return self.oath_avatar(action, body)
            if self._is_oath() and action in ('decree','intent','answer','confirm','monologue','land','silence'):
                raise Reject('入世之中，你只能回应世人的祈愿。')
            if self._is_oath() and action in ('archive','journal'):
                raise Reject('入世中不查阅私密记录。')
            if self.world and self.world.get('visit') and action not in ('archive','journal','walk','leave','speed','config','reset'):
                if not (action=='story' and body.get('op')=='rescue'):raise Reject('请先返回俯瞰。')
            if action=='story' and body.get('op')=='seen':
                w=self._require()
                w['letters']=[e for e in w.get('letters',[]) if not (
                    e['id']==body.get('id') and e['kind'] in ('荐','大事') )]
                self.rev+=1
                self._dirty=True
                return self.state()
            if self.world and self.world.get('danger') and not (action=='story' and body.get('op')=='rescue'):
                raise Reject('请先决定是否救人。')
            if self.journey and action not in ('speed','archive','journal'):
                raise Reject('正在跨年，点击返回或倍率即可提前结束。')
            if action=='story':
                w=self._require()
                op=body.get('op')
                if self._is_oath() and op not in ('rescue','away','seen'):
                    raise Reject('入世不能直接施为。')
                if op=='rescue':souls.resolve(w,body)
                elif self.pending or w.get('visit'):raise Reject('请先结束神谕或返回俯瞰。')
                elif op=='away':
                    years=body.get('years')
                    if years not in (10,50,100):raise Reject('请选择离去的年数。')
                    before=w['day']
                    start=len(world.alive_people(w))
                    w['speed']=0
                    if w.get('era')=='oath':
                        st=w.setdefault('oath',oath.default_oath())
                        st['away']=True
                        st['absence']={'since':before,'population':start}
                    self.journey=dict(begin=before,end=before+years*world.YEAR_DAYS,population=start)
                    self._acc=0
                elif op=='relic':
                    import incarnation
                    incarnation.command(w,body)
                elif op=='replant':
                    import wild
                    z=wild.init(w)
                    x,y=body.get('x'),body.get('y')
                    if not any(a[:2]==[x,y] for a in z['stumps']) or world.tile_at(w,x,y)!=0 or town.taken(w,x,y):
                        raise Reject('请选一处空闲的树桩。')
                    if z.get('planting'):raise Reject('村民正在补种另一棵树。')
                    z['planting']=[x,y]
                elif op=='ore':
                    import wild
                    x,y=body.get('x'),body.get('y')
                    z=wild.init(w)
                    if type(x)!=int or type(y)!=int or world.tile_at(w,x,y)!=0 or town.taken(w,x,y) or any(a[:2]==[x,y] and a[2] for a in z['rocks']):raise Reject('请选空草地。')
                    if w['mode']!='free':
                        if w['faith_pool']<10:raise Reject('需要十点信仰。')
                        w['faith_pool']-=10
                    z['rocks'].append([x,y,24])
                elif op=='empower':souls.empower(w,body)
                elif op=='guide':souls.guide(w,body)
                elif op=='suggest':souls.suggest(w,body)
                elif op=='forget':
                    p=world.by_id(w,body.get('id'))
                    if p:p['ideas']=[x for x in p.get('ideas',[]) if x['id']!=body.get('idea')]
                elif op=='build':town.build(w,body)
                elif self._is_oath():raise Reject('入世不能直接施为。')
                else:raise Reject('未知操作')
                w.pop('undo',None)
                self.rev+=1
                self._save()
                return self.state()
            if action=='land':
                w=self._require()
                if self.pending or w.get('visit'):raise Reject('请先结束神谕或返回俯瞰。')
                if body.get('op')=='release':
                    p=world.by_id(w,body.get('id'))
                    if not p or not p.get('twists'):raise Reject('没有生效的扭曲。')
                    world.release_twist(w,p)
                    w.pop('undo',None)
                else:land.handle(w,body)
                self.rev+=1
                self._save()
                return self.state()
            if action=='silence':
                w=self._require()
                if 'all' in body:
                    w['silent']=bool(body['all'])
                    if w['silent']:
                        for pr,p in list(world._open_prayer_records(w)):
                            world.dismiss(w,p,pr)
                else:
                    pair=next(((pr,p) for pr,p in world._open_prayer_records(w) if str(pr['id'])==str(body.get('id'))),None)
                    if not pair: raise Reject('这份祈祷已经结束。')
                    world.dismiss(w,pair[1],pair[0])
                self.rev+=1
                self._save()
                return self.state()
            if action in ('archive','enter','leave','walk','talk','journal'):
                return mortal.handle(self,action,body)
            if self.world and self.world.get('visit') and action in ('intent','decree','watch','monologue'):
                raise Reject('请先返回俯瞰。')
            if action == 'start':
                return self.start(body)
            if action == 'reset':
                return self.reset()
            if action == 'speed':
                return self.set_speed(body)
            if action == 'config':
                self.ai.configure(body)
                return {'ok': True, 'ai': self.ai.status()}
            if action == 'decree':
                return self.decree(body)
            if action == 'intent':
                return self.submit_intent(body)
            if action == 'answer':
                return self.answer(body)
            if action == 'confirm':
                return self.confirm(body)
            if action == 'cancel':
                return self.cancel(body)
            if action == 'watch':
                return self.watch(body)
            if action == 'monologue':
                return self.monologue(body)
            raise Reject('没有此操作。')

    def start(self, body):
        mode = body.get('mode')
        if mode not in ('free', 'faith'):
            raise Reject('需要先选择超脱或入世。')
        # 入世新世界用 era='oath' 明确开启新规则；旧调用（不带 era）与超脱保持旧规则。
        era = 'oath' if (mode == 'faith' and body.get('era') == 'oath') else None
        if era == 'oath' and body.get('origin') not in (None, '', 'create'):
            raise Reject('入世新世界从创世开始，不能跳过四年往事。')
        names = body.get('names')
        if not isinstance(names, list):
            names = list('abcd')
        names = [str(n)[:12] for n in names[:4]]
        names += ['']*(4-len(names))
        if body.get('fate') in ('random','strangers'):
            names=['' if n==v else n for n,v in zip(names,'abcd')]
        w = world.create_world(secrets.randbits(32), mode, names, era=era)
        souls.setup(w,body)
        town.init(w,body)
        import legacy
        legacy.setup(w,body)
        if era == 'oath':
            oath.ensure_world(w)
        mortal.begin(w,body)
        if era == 'oath':
            # 入世新世界开局静立，由玩家点倍率让时间流动；每条祈愿到来时也会自动停顿。
            w['speed'] = 0
            world.add_notice(w, 'world', '入世 · 世人向你祈祷。回应什么，人间就长出什么。点上方 1× 让时间开始。')
            oath.upgrade_world(w)
        self._acc = 0.0
        self.world = w
        self.pending = None
        self.rev += 1
        self._dirty = False
        self._save()
        return self.state()

    # ------------------------------------------------------------------ 入世祈愿
    def oath_prayer(self, body):
        w = self._require()
        if w.get('era') != 'oath':
            raise Reject('只有入世新世界可以这样回应祈愿。')
        if self.journey:
            raise Reject('正在跨年。')
        if w.get('danger'):
            raise Reject('请先决定是否救人。')
        if w.get('visit'):
            raise Reject('下凡期间请先返回俯瞰，再回应祈愿。')
        op = body.get('op')
        if op == 'options':
            pr = next((x for x in w.get('prayers', []) if str(x['id']) == str(body.get('id'))), None)
            if not pr:
                raise Reject('没有找到这份祈愿。')
            if pr.get('answered') or pr.get('expired') or pr.get('twisted'):
                raise Reject('这份祈愿已经结束。')
            entry = next((e for e in oath.prayer_entries(w) if e['id'] == pr['id']), None)
            return {'ok': True, 'options': oath.prayer_options(w, pr), 'prayer': entry,
                    'faith': round(w.get('faith_pool', 0.0), 1)}
        if op == 'respond':
            pr = next((x for x in w.get('prayers', []) if str(x['id']) == str(body.get('id'))), None)
            if not pr:
                raise Reject('没有找到这份祈愿。')
            params = body.get('params') if isinstance(body.get('params'), dict) else None
            receipt = oath.resolve_prayer(w, pr, str(body.get('key') or ''), params)
            self.rev += 1
            self._save()
            state = self.state()
            state['receipt'] = receipt
            return state
        raise Reject('未知操作。')

    # ------------------------------------------------------------------ 下凡与神权动作
    def oath_avatar(self, action, body):
        w = self._require()
        if w.get('era') != 'oath':
            raise Reject('此操作只用于入世。')
        body = body if isinstance(body, dict) else {}
        if action == 'enter':
            if w.get('danger'):
                raise Reject('请先决定是否救人。')
            oath.avatar_enter(w, body)
            self._acc = 0.0
            self.rev += 1
            self._save()
            return self.state()
        if action == 'leave':
            oath.avatar_leave(w, body)
            self._acc = 0.0
            self.rev += 1
            self._save()
            return self.state()
        if action == 'walk':
            if w.get('danger'):
                raise Reject('请先决定是否救人。')
            oath.avatar_walk(w, body.get('x'), body.get('y'))
            self.rev += 1
            self._dirty = True
            return self.state()
        if action == 'talk':
            data = oath.avatar_talk(w, body)
            self.rev += 1
            self._save()
            return data
        raise Reject('未知操作。')

    def oath_command(self, body):
        w = self._require()
        if w.get('era') != 'oath':
            raise Reject('此操作只用于入世。')
        op = body.get('op')
        if op == 'reforge':
            name = str(body.get('name') or '')
            oath.start_reforge(w, name)
            self.rev += 1
            self._save()
            return self.state()
        raise Reject('未知操作。')

    def reset(self):
        self.world = None
        self.pending = None
        self.rev = 0
        self.session = secrets.token_hex(8)
        self.journey = None
        try:
            if self.world_path.exists():
                self.world_path.unlink()
        except OSError:
            pass
        return self.state()

    def set_speed(self, body):
        w = self._require()
        value = body.get('value')
        if type(value) is not int or value not in SPEED_RATE:
            raise Reject('无效的时间流速。')
        if w.get('era') == 'oath' and not w.get('visit') and (w.get('oath') or {}).get('pending_descent'):
            raise Reject('神临之约：请先下凡，再继续时间。')
        self._finish_journey()
        if value and self.pending:self.pending=None
        w['speed'] = value
        self.rev+=1
        self._dirty = True
        return self.state()

    def _require(self):
        if not self.world:
            raise Reject('先让世界开始。')
        return self.world

    def watch(self, body):
        w = self._require()
        p = world.by_id(w, body.get('id'))
        if not p:
            raise Reject('没有找到这个人。')
        if not p['alive']:raise Reject('亡者无法接受注视。')
        if w.get('era') == 'oath':
            # 入世中的“关注”是眷顾：庇护与优先信息，不展示心语；同时只能眷顾少数人。
            if not p['watched']:
                watching = [q for q in w['people']
                            if q.get('watched') and q.get('alive') and not q.get('avatar')]
                if len(watching) >= oath.WATCH_LIMIT:
                    raise Reject(f'你只能同时眷顾 {oath.WATCH_LIMIT} 人。先取消一位，再眷顾{p["name"]}。')
            p['watched'] = not p['watched']
            p['mindRev'] = p.get('mindRev', 0) + 1
            if p['watched']:
                p['awareWatch'] = False
            self.rev += 1
            self._dirty = True
            return self.state()
        if not p['watched']:
            likes=w.setdefault('likes',{})
            for e in w.get('letters',[]):
                if e['pid']==p['id'] and e.get('topic'):
                    k=e['topic']
                    likes[k]=likes.get(k,0)+1
        p['watched'] = not p['watched']

        p['mindRev']=p.get('mindRev',0)+1
        p['awareWatch']=p['watched'] and bool(body.get('aware'))
        w['letters']=[e for e in w.get('letters',[]) if e['pid']!=p['id'] or e['kind'] not in ('荐','问','大事')]
        if p['watched']:
            p.setdefault('plan','我想把'+p['job']+'的本领学好。')
            if p['awareWatch']:world.add_memory(p,w['day'],'我感到神明正看着我。')
            world.mark_thought(p, '感到神明的目光' if p['awareWatch'] else '此生的打算')
        else:
            p['thought_pending'] = ''
        self.rev += 1
        self._dirty = True
        return self.state()

    def monologue(self, body):
        w = self._require()
        p = world.by_id(w, body.get('id'))
        if not p:
            raise Reject('没有找到这个人。')
        if not p['alive']:
            raise Reject('亡者已不会再有新的心语。')
        if not p['watched']:
            raise Reject('先关注TA，才能听见TA的心语。')
        hint = '聆听心声'
        with self.lock:
            ctx, _ = self._thought_context(p['id'], hint)
        if ctx is None:
            raise Reject('此刻听不清TA的心声。')
        obj = None
        src = 'local'
        if self.ai.configured():
            obj = self.ai.monologue(ctx)
            if isinstance(obj, dict) and isinstance(obj.get('thought'), str) and obj['thought'].strip():
                src = 'ai'
            else:
                obj = None
        if obj is None:
            obj = world.local_thought(w, p)
            src = 'local'
        thought = str(obj.get('thought') or '').strip()[:220]
        if not thought:
            raise Reject('没有听清TA的心声。')
        p['thought'] = thought
        p['thought_src'] = src
        p['thought_day'] = w['day']
        mood = str(obj.get('mood') or '').strip()[:8]
        if mood:
            p['mood'] = mood
        self.rev += 1
        self._dirty = True
        return self.state()

    # ------------------------------------------------------------------ 神谕
    def _ai_context(self, w):
        ctx = world.context_for_ai(w)
        return {
            '人物名单': [{'name': p['name'], 'alive': p['alive'], 'age': p['age'],
                      'partner': p['partner'], 'trait': p['trait']} for p in ctx['people']],
            '可选层次': world.LAYERS,
            '可选才能': world.ABILITIES,
            '可选位置': world.PLACES,
            '可选天灾': world.DISASTERS,
            '可选改地方式': world.SHAPES,
            '已发明': [x['name'] for x in w.get('steam', {}).get('inventions', [])],
            '已有祭坛': len(w['altars']),
            '存粮': round(w['stockpile'], 1),
            '信仰值': round(w['faith_pool'], 1) if w['mode'] == 'faith' else '无穷',
        }

    def decree(self, body):
        w = self._require()
        text = intent.clean_text(body.get('text'))
        parts=[s.strip() for s in re.split(r'[；;]|[，,]?(?:然后|再让|同时让)(?=.)',text) if s.strip()]
        parts=[parts[0]]+[('让'+s if '爱上' in s and not s.startswith('让') else s) for s in parts[1:]] if parts else []
        if not 1<=len(parts)<=3 or re.search('除非|每当|直到|如果|天后|年后|日后',text):
            return {'status':'reply','text':'暂支持一至三道即时神谕，用分号分开。长期条件和延时尚未开放。','source':'本地'}
        group=[self.parse_one(w,s) for s in parts]
        for item,src in group:
            if item.get('action')=='unknown':
                return {'status':'reply','text':item.get('note') or intent.HINTS,'source':src}
        parsed,source=group[0]
        token=secrets.token_urlsafe(12)
        pending={'token':token,'intent':parsed,'source':' + '.join(dict.fromkeys(x[1] for x in group)),
                 'group':[x[0] for x in group],'words':text,'notes':[],'created':time.monotonic()}
        self.pending=pending
        try:
            return self._advance(pending)
        except Reject as exc:
            self.pending=None
            return {'status':'reply','text':str(exc),'source':source}

    def parse_one(self,w,text):
        source = '本地'
        parsed = None
        if self.ai.configured():
            obj = self.ai.interpret(text, self._ai_context(w))
            if isinstance(obj, dict):
                act = str(obj.get('action') or '').strip()
                if act == 'unknown' or act in intent.ACTIONS:
                    parsed = intent.normalize(w, obj)
                    source = 'AI'
        if parsed is None:
            parsed = intent.normalize(w, intent.local_parse(w, text))
            source = '本地'
        return parsed,source

    def submit_intent(self, body):
        w = self._require()
        raw = body.get('intent')
        if isinstance(raw,dict) and raw.get('action')=='dream':raise Reject('此操作已取消。')
        parsed = intent.normalize(w, raw)
        if parsed.get('action') == 'unknown':
            raise Reject(parsed.get('note') or intent.HINTS)
        token = secrets.token_urlsafe(12)
        pending = {'token': token, 'intent': parsed, 'source': '手势', 'words': None, 'notes': [],
                   'question': None, 'preview': None, 'created': time.monotonic()}
        self.pending = pending
        try:
            return self._advance(pending)
        except Reject as exc:
            self.pending = None
            return {'status': 'reply', 'text': str(exc), 'source': '手势'}

    def batch(self,w,p):
        group=p.get('group',[p['intent']])
        views=[]
        for i,item in enumerate(group):
            kind,v=intent.step(w,item)
            if kind=='question':
                p['intent']=item
                if len(group)>1: v['title']=f'第{i+1}道 · '+v['title']
                return kind,v
            views.append(v)
        subjects=[item['person'] for item in group if item['action']=='twist_love']
        if len(set(subjects))!=len(subjects):
            raise Reject('同一人只能保留一道扭曲，请分开落言。')
        first=views[0]
        if len(group)>1:
            if any(x['action'] not in ('twist_love','bless','rain','harvest') for x in group):
                raise Reject('复合神谕支持扭曲、赐福、甘霖和丰收。其他权柄请单独施展。')
            cost=sum(x['cost'] for x in views)
            ok=all(x['can_confirm'] for x in views) and (w['mode']=='free' or cost<=w['faith_pool'])
            first=dict(first,title='复合神谕 · 依次生效',understanding=p['words'],
                       lines=[x['understanding']+' '+ ' '.join(x['lines']) for x in views],
                       limits='一并确认。对同一人的多次扭曲，以最后一道决定后续选择。',
                       cost=cost,can_confirm=ok,reason='' if ok else '信仰不足或条件不满足')
        return 'preview',first

    def _advance(self, pending):
        w = self._require()
        kind,payload=self.batch(w,pending)
        if kind=='question' and len(pending['notes'])>=3:
            self.pending=None
            return {'status':'reply','text':'仍有细节不明确，请拆开落言或写明对象与层次。','source':pending['source']}
        if kind == 'question':
            pending['question'] = payload
            pending['preview'] = None
            return {'status': 'question', 'token': pending['token'], 'question': payload,
                    'source': pending['source'], 'notes': pending['notes']}
        pending['question'] = None
        pending['preview'] = payload
        return {'status': 'preview', 'token': pending['token'], 'preview': payload,
                'source': pending['source'], 'notes': pending['notes']}

    def _check_pending(self, body):
        p = self.pending
        if not p or body.get('token') != p['token']:
            raise Reject('这段推敲已经过期，请重新落言。')
        if time.monotonic() - p['created'] > 900:
            self.pending = None
            raise Reject('神谕在风中散了太久，请重新落言。')
        return p

    def answer(self, body):
        w = self._require()
        p = self._check_pending(body)
        q = p.get('question')
        if not q:
            raise Reject('现在没有需要回答的问题。')
        if body.get('field') != q['field']:
            raise Reject('问题已变化，请重新查看。')
        field = q['field']
        value = body.get('value', body.get('answer'))
        intent.apply_answer(w, p['intent'], field, value)
        p['notes'].append(f"{FIELD_LABEL.get(field, '补充')}：{intent.answer_label(w, field, p['intent'][field])}")
        return self._advance(p)

    def confirm(self, body):
        w = self._require()
        p = self._check_pending(body)
        if not p.get('preview'):
            raise Reject('还有问题没有回答，不能执行。')
        # 以当前世界状态重新校验一次（时间可能已走过，状态可能变化）
        kind, preview = self.batch(w,p)
        if kind != 'preview':
            return self._advance(p)
        if not preview['can_confirm']:
            raise Reject(preview['reason'] or '条件不足，不能落言。')
        w.pop('undo',None)
        if p['intent']['action'] in ('terraform','disaster'):
            w['undo']=deepcopy(w)
            w['speed']=0
        if w['mode'] == 'faith':
            w['faith_pool'] = max(0.0, round(w['faith_pool'] - preview['cost'], 1))
        for item in p.get('group',[p['intent']]):
            world.apply_action(w,item)
            if item['action']=='twist_love':
                a=world.by_id(w,item['person'])
                if a.get('choice') and a['watched'] and self.ai.configured():
                    mortal.plan(self,a)
        self.pending = None
        self.rev += 1
        self._save()
        return self.state()

    def cancel(self, body):
        if self.pending and body.get('token') == self.pending['token']:
            self.pending = None
        elif body.get('token') is None:
            self.pending = None
        return {'ok': True}
