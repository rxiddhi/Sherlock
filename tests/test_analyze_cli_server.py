import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

from src.analyzer.analyze import analyze_block_file, analyze_single_block
from src.cli import clean, main
from src.server import load_block_index


class AnalyzeCliServerTests(unittest.TestCase):
    def test_analyze_single_block_computes_fees_and_limits_transaction_details(self):
        block = {
            "block_hash": "ab" * 32,
            "block_height": 10,
            "timestamp": 123,
            "tx_count": 2,
            "transactions": [
                {"txid": "coinbase", "is_coinbase": True, "inputs": [{}], "outputs": [{"value": 50, "script_type": "p2wpkh"}], "vsize": 100},
                {"txid": "spend", "is_coinbase": False, "inputs": [{}], "outputs": [{"value": 900, "script_type": "p2wpkh"}], "vsize": 50},
            ],
        }
        undo_records = [[{"value": 1_000, "script_type": "p2wpkh"}]]

        with patch("src.analyzer.analyze.run_all", side_effect=[{"cioh": {"detected": False}}, {"cioh": {"detected": True}}]):
            with patch("src.analyzer.analyze.classify", side_effect=["simple_payment", "unknown"]):
                result = analyze_single_block(block, undo_records, 0)

        self.assertEqual(result["analysis_summary"]["flagged_transactions"], 1)
        self.assertEqual(result["analysis_summary"]["fee_rate_stats"]["mean_sat_vb"], 2.0)
        self.assertEqual(len(result["transactions"]), 2)
        self.assertEqual(result["analysis_summary"]["_heuristic_counts"]["cioh"], 1)
        self.assertEqual(result["analysis_summary"]["_classification_counts"]["simple_payment"], 1)
        self.assertEqual(result["analysis_summary"]["_classification_counts"]["unknown"], 1)

    def test_analyze_single_block_omits_transaction_details_after_second_block(self):
        block = {
            "block_hash": "ab" * 32,
            "block_height": 10,
            "timestamp": 123,
            "tx_count": 1,
            "transactions": [{"txid": "spend", "is_coinbase": False, "inputs": [{}], "outputs": [], "vsize": 10}],
        }
        with patch("src.analyzer.analyze.run_all", return_value={"cioh": {"detected": False}}):
            with patch("src.analyzer.analyze.classify", return_value="unknown"):
                result = analyze_single_block(block, [], 2)
        self.assertEqual(result["transactions"], [])
        self.assertEqual(result["analysis_summary"]["_classification_counts"]["unknown"], 1)

    def test_analyze_single_block_keeps_only_first_block_transaction_array(self):
        block = {
            "block_hash": "ab" * 32,
            "block_height": 10,
            "timestamp": 123,
            "tx_count": 1,
            "transactions": [{"txid": "spend", "is_coinbase": False, "inputs": [{}], "outputs": [], "vsize": 10}],
        }
        with patch("src.analyzer.analyze.run_all", return_value={"cioh": {"detected": False}}):
            with patch("src.analyzer.analyze.classify", return_value="unknown"):
                first = analyze_single_block(block, [], 0)
                second = analyze_single_block(block, [], 1)
        self.assertEqual(len(first["transactions"]), 1)
        self.assertEqual(second["transactions"], [])

    def test_analyze_block_file_coordinates_parser_and_aggregation(self):
        parsed_blocks = [
            {"block_hash": "11", "block_height": 1, "timestamp": 1, "tx_count": 0, "transactions": []},
            {"block_hash": "22", "block_height": 2, "timestamp": 2, "tx_count": 0, "transactions": []},
        ]
        block_results = [
            {"analysis_summary": {"total_transactions_analyzed": 1, "heuristics_applied": [], "flagged_transactions": 0, "script_type_distribution": {}, "fee_rate_stats": {}, "_fee_rates": []}},
            {"analysis_summary": {"total_transactions_analyzed": 2, "heuristics_applied": [], "flagged_transactions": 1, "script_type_distribution": {}, "fee_rate_stats": {}, "_fee_rates": []}},
        ]

        with patch("src.analyzer.analyze.read_xor_key", return_value=b"key"):
            with patch("src.analyzer.analyze.read_and_decode", side_effect=[b"blk", b"rev"]):
                with patch("src.analyzer.analyze.parse_block_file", return_value=parsed_blocks):
                    with patch("src.analyzer.analyze.parse_undo_file", return_value=[[], []]):
                        with patch("src.analyzer.analyze.analyze_single_block", side_effect=block_results):
                            result = analyze_block_file("/tmp/blk99999.dat", "/tmp/rev99999.dat", "/tmp/xor.dat")

        self.assertTrue(result["ok"])
        self.assertEqual(result["file"], "blk99999.dat")
        self.assertEqual(result["block_count"], 2)
        self.assertEqual(result["analysis_summary"]["total_transactions_analyzed"], 3)

    def test_clean_strips_internal_keys_recursively(self):
        payload = {"visible": 1, "_hidden": 2, "items": [{"keep": True, "_drop": False}]}
        self.assertEqual(clean(payload), {"visible": 1, "items": [{"keep": True}]})

    def test_cli_main_rejects_invalid_argument_count(self):
        with patch("src.cli.sys.argv", ["cli.py"]):
            with patch("src.cli.emit_error") as emit_error:
                with self.assertRaises(SystemExit) as exc:
                    main()
        self.assertEqual(exc.exception.code, 1)
        emit_error.assert_called_once()

    def test_cli_main_rejects_missing_files(self):
        argv = ["cli.py", "blk.dat", "rev.dat", "xor.dat"]
        with patch("src.cli.sys.argv", argv):
            with patch("src.cli.os.path.isfile", return_value=False):
                with patch("src.cli.emit_error") as emit_error:
                    with self.assertRaises(SystemExit) as exc:
                        main()
        self.assertEqual(exc.exception.code, 1)
        emit_error.assert_called_once()

    def test_cli_main_writes_json_and_markdown_outputs(self):
        result = {
            "ok": True,
            "file": "blk123.dat",
            "block_count": 0,
            "analysis_summary": {
                "total_transactions_analyzed": 0,
                "heuristics_applied": [],
                "flagged_transactions": 0,
                "script_type_distribution": {},
                "fee_rate_stats": {"min_sat_vb": 0.0, "median_sat_vb": 0.0, "mean_sat_vb": 0.0, "max_sat_vb": 0.0},
            },
            "blocks": [],
        }
        argv = ["cli.py", "blk123.dat", "rev123.dat", "xor.dat"]
        mocked_open = mock_open()

        with patch("src.cli.sys.argv", argv):
            with patch("src.cli.os.path.isfile", return_value=True):
                with patch("src.cli.analyze_block_file", return_value=result):
                    with patch("src.cli.generate_report", return_value="# report"):
                        with patch("src.cli.os.makedirs"):
                            with patch("builtins.open", mocked_open):
                                main()

        opened_paths = [call.args[0] for call in mocked_open.call_args_list]
        self.assertIn("out/blk123.json", opened_paths)
        self.assertIn("out/blk123.md", opened_paths)

    def test_load_block_index_reads_valid_json_and_falls_back_for_invalid_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            valid_path = os.path.join(tmpdir, "blk1.json")
            invalid_path = os.path.join(tmpdir, "blk2.json")
            with open(valid_path, "w") as handle:
                json.dump(
                    {
                        "file": "blk1.dat",
                        "block_count": 2,
                        "analysis_summary": {
                            "total_transactions_analyzed": 7,
                            "flagged_transactions": 3,
                            "heuristics_applied": ["cioh"],
                        },
                    },
                    handle,
                )
            with open(invalid_path, "w") as handle:
                handle.write("{not-json")

            with patch("src.server.OUT_DIR", Path(tmpdir)):
                blocks = load_block_index()

        self.assertEqual(blocks[0]["file"], "blk1.dat")
        self.assertEqual(blocks[0]["flagged_transactions"], 3)
        self.assertEqual(blocks[1]["file"], "blk2.json")


if __name__ == "__main__":
    unittest.main()
