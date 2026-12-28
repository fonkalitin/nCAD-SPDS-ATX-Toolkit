import copy
import unittest
from validate_snapshot import validate, format_geometry


def line(layer, a, b, weight=25):
    return {"type": "Line", "layer": {"name": layer},
            "geometry": {"start": a, "end": b},
            "properties": {"lineweight": {"native_value": weight}}}


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.items = [line("СПДС_ФОРМАТЫ", [0, 0], [10, 0], 50),
                      line("ATX_CIRCUIT", [2, 1], [2, 8], 60)]
        import json
        self.reference = json.loads(json.dumps(format_geometry(self.items)))

    def test_valid(self):
        self.assertEqual(validate(self.items, self.reference), [])

    def test_diagonal_rejected(self):
        changed = copy.deepcopy(self.items)
        changed[1]["geometry"]["end"][0] = 3
        self.assertTrue(validate(changed, self.reference))

    def test_format_size_and_weight_protected(self):
        for change in ("size", "weight"):
            changed = copy.deepcopy(self.items)
            if change == "size":
                changed[0]["geometry"]["end"][0] = 11
            else:
                changed[0]["properties"]["lineweight"]["native_value"] = 25
            self.assertTrue(validate(changed, self.reference))


if __name__ == "__main__":
    unittest.main()
