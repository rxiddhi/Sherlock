import unittest

from src.analyzer.classifier import classify
from src.analyzer.stats import aggregate_summaries, compute_fee_rate_stats, compute_script_distribution


class StatsAndClassifierTests(unittest.TestCase):
    def test_compute_fee_rate_stats_filters_invalid_values(self):
        stats = compute_fee_rate_stats([3.25, None, -1, 1.04, 2.26])
        self.assertEqual(
            stats,
            {
                "min_sat_vb": 1.0,
                "max_sat_vb": 3.2,
                "median_sat_vb": 2.3,
                "mean_sat_vb": 2.2,
            },
        )

    def test_compute_fee_rate_stats_returns_zeroes_when_empty(self):
        self.assertEqual(
            compute_fee_rate_stats([]),
            {
                "min_sat_vb": 0.0,
                "max_sat_vb": 0.0,
                "median_sat_vb": 0.0,
                "mean_sat_vb": 0.0,
            },
        )

    def test_compute_script_distribution_counts_known_and_unknown_types(self):
        distribution = compute_script_distribution(
            [
                {"outputs": [{"script_type": "p2wpkh"}, {"script_type": "p2tr"}]},
                {"outputs": [{"script_type": "custom"}, {}]},
            ]
        )
        self.assertEqual(distribution["p2wpkh"], 1)
        self.assertEqual(distribution["p2tr"], 1)
        self.assertEqual(distribution["custom"], 1)
        self.assertEqual(distribution["unknown"], 1)
        self.assertNotIn("p2pkh", distribution)

    def test_aggregate_summaries_merges_counts_and_fee_rates(self):
        summary = aggregate_summaries(
            [
                {
                    "total_transactions_analyzed": 2,
                    "heuristics_applied": ["coinjoin", "cioh"],
                    "flagged_transactions": 1,
                    "script_type_distribution": {"p2wpkh": 2},
                    "_fee_rates": [1.0, 5.0],
                },
                {
                    "total_transactions_analyzed": 3,
                    "heuristics_applied": ["change_detection", "cioh"],
                    "flagged_transactions": 2,
                    "script_type_distribution": {"p2tr": 1, "p2wpkh": 3},
                    "_fee_rates": [2.0],
                },
            ]
        )
        self.assertEqual(summary["total_transactions_analyzed"], 5)
        self.assertEqual(summary["flagged_transactions"], 3)
        self.assertEqual(summary["heuristics_applied"], ["change_detection", "cioh", "coinjoin"])
        self.assertEqual(summary["script_type_distribution"], {"p2wpkh": 5, "p2tr": 1})
        self.assertEqual(summary["fee_rate_stats"]["median_sat_vb"], 2.0)

    def test_classify_coinbase_is_simple_payment(self):
        result = classify({"is_coinbase": True, "outputs": []}, {})
        self.assertEqual(result, "simple_payment")

    def test_classify_uses_heuristic_priority_order(self):
        tx = {"outputs": [{"script_type": "p2wpkh"}]}
        heuristic_results = {
            "coinjoin": {"detected": True},
            "consolidation": {"detected": True},
            "self_transfer": {"detected": True},
        }
        self.assertEqual(classify(tx, heuristic_results), "coinjoin")

    def test_classify_detects_batch_payment_with_many_outputs(self):
        tx = {"outputs": [{"script_type": "p2wpkh"} for _ in range(5)]}
        self.assertEqual(classify(tx, {}), "batch_payment")

    def test_classify_treats_change_detected_small_tx_as_simple_payment(self):
        tx = {
            "outputs": [
                {"script_type": "p2wpkh"},
                {"script_type": "p2tr"},
                {"script_type": "op_return"},
            ]
        }
        result = classify(tx, {"change_detection": {"detected": True}})
        self.assertEqual(result, "simple_payment")

    def test_classify_single_output_is_simple_payment(self):
        tx = {"outputs": [{"script_type": "p2wpkh"}]}
        self.assertEqual(classify(tx, {}), "simple_payment")

    def test_classify_falls_back_to_unknown(self):
        tx = {"outputs": [{"script_type": "p2wpkh"}, {"script_type": "p2tr"}]}
        self.assertEqual(classify(tx, {"change_detection": {"detected": False}}), "unknown")

    def test_classify_detects_batch_payment_even_when_missing_heuristics(self):
        tx = {"is_coinbase": False, "outputs": [{"script_type": "foo"} for _ in range(6)]}
        self.assertEqual(classify(tx, {}), "batch_payment")

    def test_classify_ignores_op_return_for_batch_counting(self):
        tx = {"is_coinbase": False, "outputs": [{"script_type": "p2pkh"} for _ in range(3)] + [{"script_type": "op_return"} for _ in range(5)]}
        self.assertEqual(classify(tx, {}), "unknown")


    def test_classify_detects_consolidation_explicitly(self):
        self.assertEqual(classify({"outputs": [{"script_type": "p2wpkh"}]}, {"consolidation": {"detected": True}}), "consolidation")

    def test_classify_detects_self_transfer_explicitly(self):
        self.assertEqual(classify({"outputs": [{"script_type": "p2wpkh"}]}, {"self_transfer": {"detected": True}}), "self_transfer")

if __name__ == "__main__":
    unittest.main()
