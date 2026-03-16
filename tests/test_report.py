import unittest

from src.report import generate_report


FIXTURE_RESULT = {
    "file": "blk99999.dat",
    "block_count": 1,
    "analysis_summary": {
        "total_transactions_analyzed": 2,
        "heuristics_applied": ["cioh", "change_detection", "coinjoin", "op_return", "round_number_payment"],
        "flagged_transactions": 1,
        "script_type_distribution": {"p2wpkh": 2, "op_return": 1},
        "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 2.0, "mean_sat_vb": 2.5, "max_sat_vb": 4.0},
    },
    "blocks": [
        {
            "block_hash": "ab" * 32,
            "block_height": 100,
            "timestamp": 1_700_000_000,
            "tx_count": 2,
            "analysis_summary": {
                "total_transactions_analyzed": 2,
                "heuristics_applied": ["cioh", "change_detection", "coinjoin", "op_return", "round_number_payment"],
                "flagged_transactions": 1,
                "script_type_distribution": {"p2wpkh": 2, "op_return": 1},
                "fee_rate_stats": {"min_sat_vb": 1.0, "median_sat_vb": 2.0, "mean_sat_vb": 2.5, "max_sat_vb": 4.0},
            },
            "transactions": [
                {
                    "txid": "cd" * 32,
                    "classification": "coinjoin",
                    "heuristics": {"coinjoin": {"detected": True}, "cioh": {"detected": True}},
                }
            ],
        }
    ],
}


class ReportTests(unittest.TestCase):
    def test_report_contains_required_sections(self):
        report = generate_report(FIXTURE_RESULT)
        for section in ["Summary", "Block", "Heuristic", "Fee Rate"]:
            self.assertIn(section, report)


if __name__ == "__main__":
    unittest.main()
