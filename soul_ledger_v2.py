"""2.0 isolated design prototype. Integer will units and days are test fixtures."""
from dataclasses import dataclass, asdict
from copy import deepcopy

@dataclass
class Echo:
    units: int
    day: int

class Ledger:
    def __init__(self, owners):
        self.owners = dict(owners)
        self.echoes = {key: {} for key in owners}

    def move(self, ids, source, target):
        keys = tuple(ids)
        if not keys or len(set(keys)) != len(keys) or any(self.owners[k] != source for k in keys):
            raise ValueError("invalid transfer")
        self.owners.update(dict.fromkeys(keys, target))

    def imprint(self, source, root, units, day, minimum):
        keys = sorted(k for k,v in self.owners.items() if v == source)
        if not keys or units < 0 or minimum <= 0 or any(root in e for e in self.echoes.values()):
            raise ValueError("invalid or repeated origin")
        share = units // len(keys)
        for k in keys:
            self.echoes[k][root] = Echo(share if share >= minimum else 0, day)

    def age(self, day):
        for entries in self.echoes.values():
            for e in entries.values():
                if day < e.day:
                    raise ValueError("time reversal")
                e.units = max(0, e.units - (day - e.day))
                e.day = day

    def branches(self, root):
        result = {}
        for k, entries in self.echoes.items():
            if root in entries and entries[root].units:
                owner = self.owners[k]
                result[owner] = result.get(owner, 0) + entries[root].units
        return result

    def dump(self):
        return dict(owners=deepcopy(self.owners), echoes={
            k: {r: asdict(e) for r,e in entries.items()} for k,entries in self.echoes.items()})

    @classmethod
    def load(cls, data):
        ledger = cls(data["owners"])
        ledger.echoes = {k: {r: Echo(**e) for r,e in entries.items()}
                         for k,entries in data["echoes"].items()}
        if ledger.owners.keys() != ledger.echoes.keys():
            raise ValueError("missing trait")
        return ledger
