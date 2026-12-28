import copy
import unittest
from electrical_budget import dc_budget


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.case = {'supply_min_V': 24, 'load_min_V': 12, 'current_A': .022,
                     'segments': [{'id': 'out', 'length_m': 500, 'resistance_ohm_per_km': 24},
                                  {'id': 'return', 'length_m': 500, 'resistance_ohm_per_km': 24}],
                     'fixed_drops_V': [3, 5.5]}

    def test_synthetic_loop(self):
        result = dc_budget(self.case)
        self.assertAlmostEqual(result['wire_drop_V'], .528)
        self.assertAlmostEqual(result['margin_V'], 2.972)
        self.assertEqual(result['status'], 'pass')

    def test_insufficient(self):
        self.case['supply_min_V'] = 20
        self.assertEqual(dc_budget(self.case)['status'], 'fail')

    def test_missing_is_not_pass(self):
        del self.case['current_A']
        self.assertEqual(dc_budget(self.case)['status'], 'not_evaluated')

    def test_invalid(self):
        for value in (float('nan'), float('inf'), -1, True, '24'):
            case = copy.deepcopy(self.case)
            case['supply_min_V'] = value
            with self.assertRaises(ValueError):
                dc_budget(case)

    def test_duplicate_segment(self):
        self.case['segments'][1]['id'] = 'out'
        with self.assertRaises(ValueError):
            dc_budget(self.case)

    def test_no_hidden_length_multiplier(self):
        self.case['segments'] = self.case['segments'][:1]
        self.assertAlmostEqual(dc_budget(self.case)['wire_drop_V'], .264)

    def test_zero_margin(self):
        self.case['supply_min_V'] = 12 + 8.5 + .528
        self.assertAlmostEqual(dc_budget(self.case)['margin_V'], 0)

    def test_incomplete_segment(self):
        del self.case['segments'][0]['resistance_ohm_per_km']
        self.assertEqual(dc_budget(self.case)['status'], 'not_evaluated')


if __name__ == '__main__':
    unittest.main()
