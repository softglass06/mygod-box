import json
import unittest
from soul_ledger_v2 import Ledger

class SoulLedgerTest(unittest.TestCase):
    def setUp(self):
        self.keys = list("abcdefghij")
        self.w = Ledger(dict.fromkeys(self.keys, "beast"))
        self.w.imprint("beast", "old", 100, 0, 2)

    def test_two_weak_hosts_and_reunion(self):
        self.w.move(self.keys[:5], "beast", "A")
        self.w.move(self.keys[5:], "beast", "B")
        self.assertEqual(self.w.branches("old"), {"A":50, "B":50})
        self.w.move(self.keys[5:], "B", "A")
        self.assertEqual(self.w.branches("old"), {"A":100})
        with self.assertRaises(ValueError):
            self.w.imprint("A", "old", 100, 0, 2)

    def test_storage(self):
        self.w.move(self.keys, "beast", "vault")
        self.w.age(3)
        w = Ledger.load(json.loads(json.dumps(self.w.dump())))
        w.age(7)
        self.w.age(7)
        self.assertEqual(w.dump(), self.w.dump())
        w.age(10)
        w.move(self.keys, "vault", "A")
        self.assertEqual(w.branches("old"), {})
        self.assertEqual(len(w.owners), 10)

    def test_too_thin(self):
        self.w.imprint("beast", "faint", 10, 0, 2)
        self.assertFalse(self.w.branches("faint"))

    def test_egg_and_invalid_transfer(self):
        self.w.move(self.keys, "beast", "egg")
        self.w.move("a", "egg", "child")
        with self.assertRaises(ValueError):
            self.w.move("ba", "egg", "child")
        self.assertEqual(self.w.owners["b"], "egg")
