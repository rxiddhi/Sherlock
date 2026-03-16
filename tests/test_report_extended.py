import unittest

from src.report import format_timestamp, generate_report


class ExtendedReportTests(unittest.TestCase):
    def test_format_timestamp_handles_missing_and_present_values(self):
        self.assertEqual(format_timestamp(None), "Unknown")
        self.assertEqual(format_timestamp(1_700_000_000), "2023-11-14 22:13:20 UTC")

    def test_generate_report_includes_unknown_timestamp_and_notable_transactions(self):
        result = {
            "file": "blk00001.dat",
            "block_count": 1,
            "analysis_summary": {
                "total_transactions_analyzed": 3,
                "heuristics_applied": ["coinjoin", "cioh"],
                "flagged_transactions": 2,
                "script_type_distribution": {"p2wpkh": 3, "p2tr": 1},
                "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 2.0, "mean_sat_vb": 2.5, "max_sat_vb": 4.0},
            },
            "blocks": [
                {
                    "block_hash": "ab" * 32,
                    "block_height": 99,
                    "timestamp": None,
                    "tx_count": 3,
                    "analysis_summary": {
                        "total_transactions_analyzed": 3,
                        "heuristics_applied": ["coinjoin", "cioh"],
                        "flagged_transactions": 2,
                        "script_type_distribution": {"p2wpkh": 3},
                        "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 2.0, "mean_sat_vb": 2.5, "max_sat_vb": 4.0},
                    },
                    "transactions": [
                        {
                            "txid": "cd" * 32,
                            "classification": "coinjoin",
                            "heuristics": {"coinjoin": {"detected": True}, "cioh": {"detected": False}},
                        },
                        {
                            "txid": "ef" * 32,
                            "classification": "batch_payment",
                            "heuristics": {"coinjoin": {"detected": False}, "cioh": {"detected": True}},
                        },
                        {
                            "txid": "12" * 32,
                            "classification": "unknown",
                            "heuristics": {"coinjoin": {"detected": False}, "cioh": {"detected": False}},
                        },
                    ],
                }
            ],
        }

        report = generate_report(result)

        self.assertIn("Unknown", report)
        self.assertIn("### Notable Transactions", report)
        self.assertIn("| coinjoin | 1 |", report)
        self.assertIn("| cioh | 1 |", report)
        self.assertIn("| batch_payment | 1 |", report)
        self.assertIn("`cdcdcdcdcdcdcdcdcd...`", report)

    def test_generate_report_skips_notable_transactions_section_when_absent(self):
        result = {
            "file": "blk00002.dat",
            "block_count": 1,
            "analysis_summary": {
                "total_transactions_analyzed": 1,
                "heuristics_applied": ["cioh"],
                "flagged_transactions": 0,
                "script_type_distribution": {"p2wpkh": 1},
                "fee_rate_stats": {"min_sat_vb": 0.0, "median_sat_vb": 0.0, "mean_sat_vb": 0.0, "max_sat_vb": 0.0},
            },
            "blocks": [
                {
                    "block_hash": "ff" * 32,
                    "block_height": 1,
                    "timestamp": 1,
                    "tx_count": 1,
                    "analysis_summary": {
                        "total_transactions_analyzed": 1,
                        "heuristics_applied": ["cioh"],
                        "flagged_transactions": 0,
                        "script_type_distribution": {"p2wpkh": 1},
                        "fee_rate_stats": {"min_sat_vb": 0.0, "median_sat_vb": 0.0, "mean_sat_vb": 0.0, "max_sat_vb": 0.0},
                    },
                    "transactions": [
                        {
                            "txid": "aa" * 32,
                            "classification": "unknown",
                            "heuristics": {"cioh": {"detected": False}},
                        }
                    ],
                }
            ],
        }

        report = generate_report(result)
        self.assertNotIn("### Notable Transactions", report)

    def test_generate_report_uses_aggregated_counts_when_transactions_are_omitted(self):
        result = {
            "file": "blk00003.dat",
            "block_count": 1,
            "analysis_summary": {
                "total_transactions_analyzed": 2,
                "heuristics_applied": ["coinjoin", "cioh"],
                "flagged_transactions": 1,
                "script_type_distribution": {"p2wpkh": 2},
                "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 1.0, "mean_sat_vb": 1.0, "max_sat_vb": 1.0},
            },
            "blocks": [
                {
                    "block_hash": "ab" * 32,
                    "block_height": 5,
                    "timestamp": 1,
                    "tx_count": 2,
                    "analysis_summary": {
                        "total_transactions_analyzed": 2,
                        "heuristics_applied": ["coinjoin", "cioh"],
                        "flagged_transactions": 1,
                        "script_type_distribution": {"p2wpkh": 2},
                        "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 1.0, "mean_sat_vb": 1.0, "max_sat_vb": 1.0},
                        "_heuristic_counts": {"coinjoin": 1, "cioh": 2},
                        "_classification_counts": {"coinjoin": 1, "simple_payment": 1},
                    },
                    "transactions": [],
                    "_notable_transactions": [
                        {
                            "txid": "cd" * 32,
                            "classification": "coinjoin",
                            "heuristics": {"coinjoin": {"detected": True}, "cioh": {"detected": True}},
                        }
                    ],
                }
            ],
        }

        report = generate_report(result)
        self.assertIn("| coinjoin | 1 |", report)
        self.assertIn("| cioh | 2 |", report)
        self.assertIn("| simple_payment | 1 |", report)
        self.assertIn("### Notable Transactions", report)


if __name__ == "__main__":
    unittest.main()
