"""Deterministic reference tests. Run with Python unittest from repository root."""
import itertools
import json
import unittest
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = json.loads((ROOT / "fixtures/accepted-four-callouts.json").read_text(encoding="utf-8-sig"))


def catalog():
    result = {}
    for obj in BASE["callouts"]:
        p = obj["params"]
        for n in range(1, 4):
            group, code = p[f"groupMat{n}"], p[f"codeMat{n}"]
            prefix, index = p[f"MaterialPos{n}Prefix"], p[f"MaterialPos{n}"]
            key = (group, code, p[f"MaterialUnit{n}"])
            position = f"{prefix}.{index}"
            if key in result:
                assert result[key] == position
            result[key] = position
    return result


CATALOG = catalog()


def aggregate(callouts):
    totals = defaultdict(Decimal)
    for slots in callouts:
        for key, quantity in slots:
            if quantity:
                totals[key] += Decimal(quantity)
    return dict(totals)


def sorted_reference(callouts):
    items = sorted((key, Decimal(q)) for slots in callouts for key, q in slots if q)
    return {key: sum((q for _, q in group), Decimal(0))
            for key, group in itertools.groupby(items, key=lambda item: item[0])}


def configurations(keys):
    # All three ordered slots, including holes, repeated materials and 1/2 units.
    choices = [(None, 0)] + [(key, q) for key in keys for q in (1, 2)]
    return [tuple((k, q) for k, q in slots if k is not None)
            for slots in itertools.product(choices, repeat=3)]


class RealMaterialMatrix(unittest.TestCase):
    def test_accepted_baseline(self):
        self.assertEqual(len(BASE["callouts"]), 4)
        self.assertEqual(len(CATALOG), 6)
        rows = []
        for obj in BASE["callouts"]:
            p = obj["params"]
            slots = []
            for n in range(1, 4):
                key = (p[f"groupMat{n}"], p[f"codeMat{n}"], p[f"MaterialUnit{n}"])
                slots.append((key, Decimal(p[f"MaterialQt{n}_Place"])))
            rows.append(slots)
        self.assertEqual(set(aggregate(rows).values()), {Decimal(2)})
        self.assertEqual(len(aggregate(rows)), 6)

    def test_exhaustive_two_callouts_per_group(self):
        groups = sorted({key[0] for key in CATALOG})
        self.assertEqual(len(groups), 2)
        for group in groups:
            keys = sorted(key for key in CATALOG if key[0] == group)
            self.assertEqual(len(keys), 3)
            cases = configurations(keys)
            for left, right in itertools.product(cases, repeat=2):
                pair = (left, right)
                totals = aggregate(pair)
                self.assertEqual(totals, sorted_reference(pair))
                self.assertEqual(sum(totals.values()), sum(q for slots in pair for _, q in slots))
                self.assertEqual(totals, aggregate(reversed(pair)))
                self.assertTrue(all(key in keys for key in totals))

    def test_groups_and_fractional_quantities(self):
        groups = sorted({key[0] for key in CATALOG})
        a = next(key for key in CATALOG if key[0] == groups[0])
        b = next(key for key in CATALOG if key[0] == groups[1])
        self.assertEqual(aggregate([[(a, "1.5"), (b, 2)], [(a, "0.5")]]),
                         {a: Decimal(2), b: Decimal(2)})


if __name__ == "__main__":
    unittest.main()
