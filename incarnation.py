"""万物有灵。私有记录只进入存档，特性的唯一归属仍在 wild.spirits。"""
from collections import defaultdict
from itertools import combinations
import random

import world as W
from intent import Reject

YEAR = W.YEAR_DAYS
MIN = 5 * YEAR


def ledger(w):
    z = w["wild"]
    if "inner" not in w:
        w["inner"] = dict(next=0, traces=[], minds={}, history=[])
        for k, v in z["spirits"].items():
            if v is None:
                z["spirits"][k] = "vault:" + k
    return w["inner"]


def uid(s):
    s["next"] += 1
    return str(s["next"])


def held(w, owner):
    return sorted(k for k, v in w["wild"]["spirits"].items() if v == owner)


def mark(s, day, kind, *ids):
    s["history"] = (s["history"] + [[day, kind, *ids]])[-256:]


def age(s, day):
    for t in s["traces"]:
        elapsed = day - t["day"]
        if elapsed < 0:
            raise ValueError("时间倒流")
        rate = {"sealed": 1, "latent": 2, "awake": 1, "lost": 3}[t["state"]]
        expiry = t["day"] + (t["will"] + rate - 1) // rate
        t["will"] = max(0, t["will"] - elapsed * rate)
        t["day"] = day
        if not t["will"]:
            mark(s, expiry, "消散", t["root"], t["branch"])
    s["traces"] = [t for t in s["traces"] if t["will"]]
    for m in s["minds"].values():
        m["growth"] += day - m["day"]
        m["day"] = day


def death(w, body):
    """只有真实死亡才留下新的意志。被压制者不会再生成一份完整原魂。"""
    owner = body["id"]
    keys = held(w, owner)
    if not keys:
        return
    s = ledger(w)
    day = w["day"]
    age(s, day)
    m = s["minds"].pop(owner, None)
    for t in s["traces"]:
        if t["host"] == owner:
            t["state"] = "lost"
    strength = m["growth"] if m else (12 + 12 * len(keys)) * YEAR
    if strength < MIN:
        return
    # 逃亡中的兽族倾向把后手集中在一份特性中，其余特性仍可正常流转。
    if body.get("flee",0) > day and len(keys) > 1:
        keys = [keys[-1]]
    root = uid(s)
    memories = (m["memory"] if m else []) + body.get("memory", [])[-8:]
    if body.get("kind"):
        memories.append(body["kind"] + "最后停在" + str((body["x"], body["y"])))
    s["traces"].append(dict(root=root, branch=uid(s), host=owner, keys=keys,
        will=strength, day=day, state="lost", memory=memories,
        desire="复仇" if body.get("vengeance") or body.get("slayer") else "归乡"))
    mark(s, day, "遗志", root, owner)


def route(w, old, dest, keys, state):
    """在归属写入前分束。每次真正分开扣除总量的五分之一。"""
    s = ledger(w)
    age(s, w["day"])
    moving = set(keys)
    if not moving or len(moving) != len(keys) or not moving <= set(held(w, old)) or old == dest:
        raise Reject("特性归属已改变。")
    result = []
    for t in s["traces"]:
        if t["host"] != old or moving.isdisjoint(t["keys"]):
            result.append(t)
            continue
        take = sorted(moving.intersection(t["keys"]))
        left = sorted(set(t["keys"]) - moving)
        if not left:
            mode = "latent" if state == "awake" and t["state"] != "awake" else state
            result.append(dict(t, host=dest, state=mode))
            continue
        total = t["will"] * 4 // 5
        part = total * len(take) // len(t["keys"])
        for i, (host, group, amount, mode) in enumerate([
                (dest, take, part, state), (old, left, total-part, t["state"])]):
            if amount >= MIN:
                result.append(dict(t, host=host, keys=group, will=amount, state=mode,
                                   branch=uid(s), memory=t["memory"][i::2]))
        mark(s, w["day"], "分裂", t["root"], old, dest)
    s["traces"] = result


def resolve(w, p):
    s = ledger(w)
    age(s, w["day"])
    owner = p["id"]
    if owner in s["minds"]:
        m = s["minds"][owner]
        active = {t["root"] for t in s["traces"] if t["host"] == owner and t["state"] == "awake"}
        for t in s["traces"]:
            if t["host"] == owner and t["state"] == "latent" and t["root"] in active:
                t["state"] = "awake"
                m["memory"].extend(t["memory"])
        return
    groups = defaultdict(list)
    for t in s["traces"]:
        if t["host"] == owner and t["state"] == "latent":
            groups[t["root"]].append(t)
    if not groups:
        return
    total = lambda group: sum(t["will"] for t in group)
    win = max(groups.values(), key=total)
    carriers = {k for t in win for k in t["keys"]}
    resistance = 30 + 9 * (len(held(w, owner)) - len(carriers))
    if p.get("partner"):
        resistance += 10
    if p.get("pathElement") and all(k[0] != p["pathElement"] for k in carriers):
        resistance += 15
    if total(win) <= resistance * YEAR:
        return
    for t in win:
        t["state"] = "awake"
    s["minds"][owner] = dict(id=uid(s), day=w["day"], growth=0,
        memory=[item for t in win for item in t["memory"]], desire=win[0]["desire"],
        bonds=[], origins=[win[0]["root"]])
    mark(s, w["day"], "苏醒", owner, win[0]["root"])


def common(s, a, b):
    def roots(owner):
        return {t["root"] for t in s["traces"] if t["host"] == owner
                and t["state"] == "awake" and t["will"]}
    return roots(a) & roots(b)


def meet(w, a, b):
    import wild
    s = ledger(w)
    age(s, w["day"])
    x, y = a["id"], b["id"]
    shared = common(s, x, y)
    if not shared:
        return False
    m, n = s["minds"][x], s["minds"][y]
    def pull(owner):
        return sum(t["will"] for t in s["traces"] if t["host"] == owner
                   and t["root"] in shared and t["state"] == "awake")
    if any(pull(k) <= v["growth"] + len(v["bonds"]) * 5 * YEAR
           for k, v in [(x,m), (y,n)]):
        mark(s, w["day"], "拒绝", x, y)
        return False
    if pull(y)+n["growth"] > pull(x)+m["growth"]:
        a,b,x,y,m,n = b,a,y,x,n,m
    # 只迁移承载同源意识的特性。另一具身体及其私人经历仍在。
    keys = sorted({k for t in s["traces"] if t["host"] == y and
                   t["state"] == "awake" and t["root"] in shared for k in t["keys"]})
    m["memory"] += a.get("memory", [])[-8:] + n["memory"] + b.get("memory", [])[-8:]
    m["growth"] += n["growth"]
    m["bonds"] = sorted(set(m["bonds"] + n["bonds"]))
    m["desire"] = "守家" if m["bonds"] else n["desire"] if n["growth"] > m["growth"]/2 else m["desire"]
    del s["minds"][y]
    import ecology
    if "species" in a:
        route(w,y,x,keys,"awake")
        w["wild"]["spirits"].update(dict.fromkeys(keys,x))
        ecology.adapt(w["wild"],a)
    else:
        wild.transfer(w, y, a, keys, merging=True)
    if "species" in b:
        if held(w,y):
            ecology.adapt(w["wild"],b)
        else:
            b.update(strength=0, flying=False, kind=b["species"], hp=2, maxHp=2)
            b.pop("element",None)
    if not any(k.startswith(b.get("pathElement", "?")) for k in held(w, y)):
        rest = held(w, y)
        b.pop("pathElement", None)
        if rest:
            b["pathElement"] = rest[0][0]
    b["mood"] = "恍如隔世"
    name = lambda p: p.get("name") or p["kind"]
    wild.record(w, name(b)+"在"+name(a)+"身旁醒来，一时认不出归路。", b if "name" in b else None)
    mark(s, w["day"], "归一", x, y)
    return True


def daily(w, busy):
    import ecology
    s = ledger(w)
    day = w["day"]
    age(s, day)
    if not s["minds"]:
        return
    people = {p["id"]: p for p in W.alive_people(w)}
    people.update({a["id"]: a for a in w["wild"]["animals"] if a.get("species")})
    active = sorted(people.keys() & s["minds"].keys())
    for k in active:
        m, p = s["minds"][k], people[k]
        if p.get("partner") and p["partner"] not in m["bonds"]:
            m["bonds"].append(p["partner"])
            m["desire"] = "守家"
        if day % YEAR == 0 and "name" in p:
            if m["desire"] == "守家" and p.get("partner") in p["rel"]:
                rel = p["rel"][p["partner"]]
                rel["trust"] = min(100, rel["trust"]+2)
            elif m["desire"] == "归乡":
                p["mood"] = "思乡"
            elif m["desire"] == "复仇":
                p["mood"] = "愤懑"
        if day % YEAR == 0:
            m["memory"] = (m["memory"] + p.get("memory", [])[-2:])[-64:]
    used = set()
    for x,y in combinations(active, 2):
        if x in used or y in used:
            continue
        a,b = people[x],people[y]
        kin = common(s,x,y)
        if not kin:
            if day % 30 or not ({k[0] for k in held(w,x)} & {k[0] for k in held(w,y)}):
                continue
        dist = ecology.distance(a,b)
        if dist > (12 if kin else 5):
            continue
        used.update([x,y])
        if dist <= 1:
            if kin and day % 5 == 0:
                meet(w,a,b)
        elif day % 3 == 0:
            for p,q in [(a,b),(b,a)]:
                if "species" in p:
                    ecology.approach(w,p,q,random.Random(w["seed"]+day))
                    continue
                if p["id"] in busy or p["state"] == "pray":
                    continue
                target = p["tx"],p["ty"]
                p["tx"],p["ty"] = q["x"],q["y"]
                W.move_toward(w,p,random.Random(w["seed"]+day))
                p["tx"],p["ty"] = target
                busy.add(p["id"])


def seal(w, owner):
    import wild
    s = ledger(w)
    vault = "vault:" + uid(s)
    keys = held(w, owner)
    route(w, owner, vault, keys, "sealed")
    w["wild"]["spirits"].update(dict.fromkeys(keys, vault))
    w["wild"].setdefault("sealedDay", {})[vault] = w["day"]
    wild.record(w, "将"+"、".join(keys)+"封入遗匣。")


def command(w, body):
    import wild
    z = wild.init(w)
    ledger(w)
    op = body.get("mode")
    if op == "share":
        z["shareHunt"] = not z.get("shareHunt")
        return
    if op == "policy":
        z["sealHunt"] = not z.get("sealHunt")
        return
    owner = body.get("owner")
    if not isinstance(owner, str):
        raise Reject("请选择来源。")
    p = W.by_id(w, owner)
    if op == "grave" and p and not p["alive"]:
        seal(w, owner)
        return
    dest = W.by_id(w, body.get("target"))
    keys = body.get("keys")
    if (op != "open" or not owner.startswith("vault:") or not dest or not dest["alive"]
            or not isinstance(keys,list) or not all(isinstance(k,str) for k in keys)):
        raise Reject("请选择遗匣与在世的承接者。")
    wild.transfer(w, owner, dest, keys)
    if not held(w,owner):
        z.get("sealedDay",{}).pop(owner,None)
