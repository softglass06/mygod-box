import json
import unittest
import world as W
import wild
import incarnation as I
from intent import Reject


class Split(unittest.TestCase):
    def setUp(self):
        self.w = w = W.create_world(2)
        self.z = z = wild.init(w)
        self.a,self.b = w["people"][:2]
        self.keys = list(z["spirits"])[:10]
        z["animals"] = [a for a in z["animals"] if a["id"] not in self.keys]
        z["spirits"].update(dict.fromkeys(self.keys,"old"))
        I.death(w,dict(id="old", memory=["山谷","旧仇"]))
        I.seal(w,"old")
        self.box = z["spirits"][self.keys[0]]
        self.s = I.ledger(w)

    def give(self,p,keys):
        I.command(self.w,dict(mode="open",owner=self.box,target=p["id"],keys=keys))

    def split(self):
        self.give(self.a,self.keys[:5])
        self.give(self.b,self.keys[5:])
        self.assertEqual(len(self.s["minds"]),2)
        self.assertLess(sum(t["will"] for t in self.s["traces"]),132*I.YEAR)

    def test_union(self):
        self.split()
        W.add_memory(self.a,1,"家人")
        W.add_memory(self.b,1,"山河")
        self.assertTrue(I.meet(self.w,self.a,self.b))
        m = next(iter(self.s["minds"].values()))
        for word in ["家人","山河","山谷","旧仇"]:
            self.assertIn(word,str(m["memory"]))
        self.assertEqual(len(self.s["minds"]),1)
        self.assertTrue(self.b["alive"])
        self.assertEqual(len(I.held(self.w,self.a["id"])),10)
        self.assertNotIn("inner",W.snapshot(self.w))

    def test_independence(self):
        self.split()
        self.w["day"] += 30*I.YEAR
        self.assertFalse(I.meet(self.w,self.a,self.b))
        self.assertTrue(I.common(self.s,self.a["id"],self.b["id"]))
        self.w["day"] += 30*I.YEAR
        I.age(self.s,self.w["day"])
        self.assertFalse(I.common(self.s,self.a["id"],self.b["id"]))
        self.assertEqual(len(self.s["minds"]),2)
        self.assertFalse(I.meet(self.w,self.a,self.b))

    def test_sealed(self):
        self.w["day"] += 200*I.YEAR
        self.give(self.a,self.keys)
        self.assertFalse(self.s["minds"])
        self.assertFalse(self.s["traces"])
        self.assertEqual(len(I.held(self.w,self.a["id"])),10)

    def test_recursive(self):
        for key in self.keys:
            self.give(self.a,[key])
        self.assertLess(sum(t["will"] for t in self.s["traces"]),80*I.YEAR)
        with self.assertRaises(Reject):
            self.give(self.b,self.keys)
        self.assertEqual(len(I.held(self.w,self.a["id"])),10)

    def test_reload(self):
        self.split()
        copy=json.loads(json.dumps(self.s))
        for day in range(self.w["day"],1500):
            I.age(copy,day)
        I.age(self.s,1499)
        self.assertEqual(self.s,copy)

    def test_latent_reunion(self):
        self.give(self.a,self.keys[:2])
        self.assertFalse(self.s["minds"])
        self.give(self.a,self.keys[2:])
        self.assertEqual(len(self.s["minds"]),1)

    def test_automatic(self):
        self.split()
        self.a.update(x=self.b["x"],y=self.b["y"])
        self.w["day"]=5
        I.daily(self.w,set())
        self.assertEqual(len(self.s["minds"]),1)

    def test_legacy_migration(self):
        import tempfile
        from pathlib import Path
        from game import Game
        with tempfile.TemporaryDirectory() as tmp:
            g = Game(tmp)
            path = g.world_path
            g.close()
            w = W.create_world(8)
            z = wild.init(w)
            z["spirits"].update({"火1":None,"火2":None})
            before = json.dumps(dict(world=w))
            path.write_text(before,encoding="utf8")
            g = Game(tmp)
            try:
                self.assertEqual((Path(tmp)/"world.before-souls.json").read_text(encoding="utf8"),before)
                items = g.world["wild"]["spirits"]
                self.assertNotEqual(items["火1"],items["火2"])
                self.assertFalse(g.world["inner"]["traces"])
            finally:
                g.close()

    def test_split_save_game(self):
        import tempfile
        from game import Game
        self.split()
        with tempfile.TemporaryDirectory() as tmp:
            g=Game(tmp)
            g.world=self.w
            self.w["speed"]=0
            g.close()
            g=Game(tmp)
            try:
                self.assertEqual(g.world["inner"],self.s)
                self.assertTrue(I.meet(g.world,*g.world["people"][:2]))
            finally:
                g.close()

    def test_new_life(self):
        self.split()
        self.w["day"] += I.YEAR*100
        old=self.s["traces"][0]["root"]
        I.death(self.w,self.a)
        self.assertEqual(len(self.s["traces"]),1)
        self.assertNotEqual(old,self.s["traces"][0]["root"])
