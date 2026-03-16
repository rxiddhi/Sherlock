import unittest

from src.heuristics.change_detection import analyze as analyze_change
from src.heuristics.coinjoin import analyze as analyze_coinjoin
from src.heuristics.round_number import analyze as analyze_round


class HeuristicTests(unittest.TestCase):
    def test_change_detection_prefers_script_match(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 5_000_000, "script_type": "p2wpkh"},
                {"index": 1, "value": 12_345_678, "script_type": "p2tr"},
            ],
        }
        result = analyze_change(tx, [{"script_type": "p2tr"}])
        self.assertTrue(result["detected"])
        self.assertEqual(result["likely_change_index"], 1)
        self.assertEqual(result["method"], "script_type_match")

    def test_coinjoin_requires_equal_outputs(self):
        tx = {
            "is_coinbase": False,
            "inputs": [{}, {}, {}],
            "outputs": [
                {"value": 100_000, "script_type": "p2wpkh"},
                {"value": 100_000, "script_type": "p2wpkh"},
                {"value": 100_000, "script_type": "p2wpkh"},
                {"value": 234_567, "script_type": "p2wpkh"},
            ],
        }
        result = analyze_coinjoin(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["equal_output_count"], 3)

    def test_round_number_detection(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 10_000_000, "script_type": "p2wpkh"},
                {"index": 1, "value": 234_567, "script_type": "p2wpkh"},
            ],
        }
        result = analyze_round(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["round_count"], 1)


if __name__ == "__main__":
    unittest.main()
