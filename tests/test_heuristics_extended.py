import unittest
from unittest.mock import patch

from src.heuristics import run_all
from src.heuristics.address_reuse import analyze as analyze_address_reuse
from src.heuristics.change_detection import analyze as analyze_change
from src.heuristics.cioh import analyze as analyze_cioh
from src.heuristics.coinjoin import analyze as analyze_coinjoin
from src.heuristics.consolidation import analyze as analyze_consolidation
from src.heuristics.op_return import analyze as analyze_op_return
from src.heuristics.peeling_chain import analyze as analyze_peeling_chain
from src.heuristics.self_transfer import analyze as analyze_self_transfer


class ExtendedHeuristicTests(unittest.TestCase):
    def test_address_reuse_detects_overlap(self):
        tx = {"is_coinbase": False, "outputs": [{"address_id": "a1"}, {"address_id": "b2"}]}
        prevouts = [{"address_id": "z9"}, {"address_id": "a1"}]
        result = analyze_address_reuse(tx, prevouts)
        self.assertTrue(result["detected"])
        self.assertEqual(result["reuse_count"], 1)
        self.assertEqual(result["reused_addresses"], ["a1"])

    def test_address_reuse_ignores_coinbase(self):
        self.assertEqual(analyze_address_reuse({"is_coinbase": True, "outputs": []}, []), {"detected": False})

    def test_change_detection_uses_round_number_heuristic(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 20_000_000, "script_type": "p2wpkh"},
                {"index": 1, "value": 123_456, "script_type": "p2tr"},
            ],
        }
        result = analyze_change(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["likely_change_index"], 1)
        self.assertEqual(result["method"], "round_number")

    def test_change_detection_falls_back_to_value_analysis_for_two_outputs(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 111_111, "script_type": "p2wpkh"},
                {"index": 1, "value": 222_222, "script_type": "p2tr"},
            ],
        }
        result = analyze_change(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["likely_change_index"], 1)
        self.assertEqual(result["method"], "value_analysis")

    def test_change_detection_requires_multiple_non_op_return_outputs(self):
        tx = {"is_coinbase": False, "outputs": [{"index": 0, "value": 1, "script_type": "op_return"}]}
        self.assertEqual(analyze_change(tx, []), {"detected": False})

    def test_cioh_detects_multi_input_transactions(self):
        self.assertEqual(analyze_cioh({"is_coinbase": False, "inputs": [{}, {}]}, []), {"detected": True})

    def test_coinjoin_requires_three_inputs(self):
        tx = {
            "is_coinbase": False,
            "inputs": [{}, {}],
            "outputs": [{"value": 50, "script_type": "p2wpkh"} for _ in range(3)],
        }
        self.assertEqual(analyze_coinjoin(tx, []), {"detected": False})

    def test_consolidation_reports_counts_and_script_overlap(self):
        tx = {
            "is_coinbase": False,
            "inputs": [{}, {}, {}, {}, {}],
            "outputs": [{"script_type": "p2wpkh"}, {"script_type": "p2tr"}],
        }
        prevouts = [{"script_type": "p2wpkh"}]
        result = analyze_consolidation(tx, prevouts)
        self.assertTrue(result["detected"])
        self.assertEqual(result["input_count"], 5)
        self.assertEqual(result["output_count"], 2)
        self.assertTrue(result["same_script_type"])

    def test_op_return_detects_known_protocol_and_pushdata1(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {
                    "index": 0,
                    "script_type": "op_return",
                    "script_pubkey": b"\x6a\x04omni",
                },
                {
                    "index": 1,
                    "script_type": "op_return",
                    "script_pubkey": b"\x6a\x4c\x04OTS\x01",
                },
            ],
        }
        result = analyze_op_return(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["op_return_count"], 2)
        self.assertEqual(result["outputs"][0]["protocol"], "omni_layer")
        self.assertEqual(result["outputs"][1]["protocol"], "opentimestamps")

    def test_peeling_chain_detects_small_change_output(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 50_000, "script_type": "p2wpkh"},
                {"index": 1, "value": 950_000, "script_type": "p2wpkh"},
            ],
        }
        result = analyze_peeling_chain(tx, [])
        self.assertTrue(result["detected"])
        self.assertEqual(result["small_output_index"], 0)
        self.assertEqual(result["large_output_index"], 1)
        self.assertEqual(result["small_ratio"], 0.05)

    def test_peeling_chain_rejects_balanced_outputs(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"index": 0, "value": 200_000, "script_type": "p2wpkh"},
                {"index": 1, "value": 800_000, "script_type": "p2wpkh"},
            ],
        }
        self.assertEqual(analyze_peeling_chain(tx, []), {"detected": False})

    def test_self_transfer_detects_small_same_type_transaction(self):
        tx = {
            "is_coinbase": False,
            "outputs": [{"value": 123_456, "script_type": "p2wpkh"}],
        }
        prevouts = [{"script_type": "p2wpkh"}]
        self.assertEqual(analyze_self_transfer(tx, prevouts), {"detected": True})

    def test_self_transfer_rejects_round_number_multi_output(self):
        tx = {
            "is_coinbase": False,
            "outputs": [
                {"value": 100_000, "script_type": "p2wpkh"},
                {"value": 123_456, "script_type": "p2wpkh"},
            ],
        }
        prevouts = [{"script_type": "p2wpkh"}]
        self.assertEqual(analyze_self_transfer(tx, prevouts), {"detected": False})

    def test_cioh_ignores_coinbase(self):
        self.assertEqual(analyze_cioh({"is_coinbase": True, "inputs": [{}, {}]}, []), {"detected": False})

    def test_peeling_chain_ignores_coinbase(self):
        self.assertEqual(analyze_peeling_chain({"is_coinbase": True, "outputs": []}, []), {"detected": False})

    def test_peeling_chain_requires_two_outputs(self):
        self.assertEqual(analyze_peeling_chain({"is_coinbase": False, "outputs": [{"value": 100, "script_type": "p2wpkh"}]}, []), {"detected": False})

    def test_peeling_chain_requires_positive_total(self):
        self.assertEqual(analyze_peeling_chain({"is_coinbase": False, "outputs": [{"value": 0, "script_type": "p2wpkh"}, {"value": 0, "script_type": "p2wpkh"}]}, []), {"detected": False})

    def test_peeling_chain_rejects_large_ratio(self):
        self.assertEqual(analyze_peeling_chain({"is_coinbase": False, "outputs": [{"value": 150_000, "script_type": "p2wpkh"}, {"value": 850_000, "script_type": "p2wpkh"}]}, []), {"detected": False})

    def test_consolidation_ignores_coinbase(self):
        self.assertEqual(analyze_consolidation({"is_coinbase": True, "inputs": [], "outputs": []}, []), {"detected": False})

    def test_consolidation_requires_many_inputs_few_outputs(self):
        self.assertEqual(analyze_consolidation({"is_coinbase": False, "inputs": [{}], "outputs": []}, []), {"detected": False})

    def test_address_reuse_not_detected_when_empty(self):
        self.assertEqual(analyze_address_reuse({"is_coinbase": False, "outputs": [{"address_id": "a"}]}, [{"address_id": "b"}]), {"detected": False})

    def test_coinjoin_ignores_coinbase(self):
        self.assertEqual(analyze_coinjoin({"is_coinbase": True}, []), {"detected": False})

    def test_coinjoin_requires_many_outputs(self):
        self.assertEqual(analyze_coinjoin({"is_coinbase": False, "inputs": [{}, {}, {}], "outputs": [{"value": 50, "script_type": "p2"}]}, []), {"detected": False})

    def test_op_return_ignores_coinbase(self):
        self.assertEqual(analyze_op_return({"is_coinbase": True}, []), {"detected": False})

    def test_op_return_ignores_non_opreturn(self):
        self.assertEqual(analyze_op_return({"is_coinbase": False, "outputs": [{"script_type": "p2wpkh"}]}, []), {"detected": False})

    def test_op_return_handles_unknown_protocol(self):
        self.assertEqual(analyze_op_return({"is_coinbase": False, "outputs": [{"index": 0, "script_type": "op_return", "script_pubkey": b"\x6a\x02zz"}]}, [])["outputs"][0]["protocol"], "unknown")

    def test_round_number_ignores_coinbase(self):
        from src.heuristics.round_number import analyze as analyze_round_number
        self.assertEqual(analyze_round_number({"is_coinbase": True}, []), {"detected": False})

    def test_round_number_rejects_non_round(self):
        from src.heuristics.round_number import analyze as analyze_round_number
        self.assertEqual(analyze_round_number({"is_coinbase": False, "outputs": [{"value": 12345, "script_type": "p2wpkh"}]}, []), {"detected": False})

    def test_self_transfer_ignores_coinbase(self):
        self.assertEqual(analyze_self_transfer({"is_coinbase": True}, []), {"detected": False})

    def test_self_transfer_rejects_no_outputs(self):
        self.assertEqual(analyze_self_transfer({"is_coinbase": False, "outputs": []}, []), {"detected": False})

    def test_self_transfer_rejects_mismatch(self):
        self.assertEqual(analyze_self_transfer({"is_coinbase": False, "outputs": [{"script_type": "p2tr", "value": 100}]}, [{"script_type": "p2wpkh"}]), {"detected": False})

    def test_change_detection_ignores_coinbase(self):
        self.assertEqual(analyze_change({"is_coinbase": True}, []), {"detected": False})

    def test_change_detection_rejects_one_output(self):
        self.assertEqual(analyze_change({"is_coinbase": False, "outputs": [{"script_type": "foo"}]}, []), {"detected": False})

    def test_change_detection_empty_prevouts_value(self):
        tx = {"is_coinbase": False, "outputs": [{"index": 0, "value": 100, "script_type": "p2wpkh"}, {"index": 1, "value": 200, "script_type": "p2wpkh"}]}
        res = analyze_change(tx, [])
        self.assertTrue(res["detected"])
        self.assertEqual(res["method"], "value_analysis")
        self.assertEqual(res["likely_change_index"], 1)

    def test_coinjoin_fails_when_all_unique_values(self):
        tx = {"is_coinbase": False, "inputs": [{}, {}, {}], "outputs": [{"value": 50, "script_type": "p2pkh"}, {"value": 60, "script_type": "p2pkh"}, {"value": 70, "script_type": "p2pkh"}]}
        self.assertEqual(analyze_coinjoin(tx, []), {"detected": False})

    def test_round_number_detects_multiple_outputs(self):
        from src.heuristics.round_number import analyze as analyze_round_number
        tx = {"is_coinbase": False, "outputs": [{"index": 0, "value": 10_000_000, "script_type": "p"}, {"index": 1, "value": 200, "script_type": "p"}, {"index": 2, "value": 20_000_000, "script_type": "p"}]}
        res = analyze_round_number(tx, [])
        self.assertTrue(res["detected"])
        self.assertEqual(res["round_count"], 2)

    def test_self_transfer_fails_on_no_input_types(self):
        tx = {"is_coinbase": False, "outputs": [{"script_type": "p2pkh"}]}
        self.assertEqual(analyze_self_transfer(tx, [{}]), {"detected": False})

    def test_change_detection_fallback_false_on_many_outputs(self):
        tx = {"is_coinbase": False, "outputs": [
            {"index": 0, "value": 123, "script_type": "p"},
            {"index": 1, "value": 456, "script_type": "p"},
            {"index": 2, "value": 789, "script_type": "p"}
        ]}
        self.assertEqual(analyze_change(tx, []), {"detected": False})

    def test_op_return_handles_malformed_script(self):
        tx = {"is_coinbase": False, "outputs": [{"index": 0, "script_type": "op_return", "script_pubkey": b"\x6a\x4d"}]}
        res = analyze_op_return(tx, [])
        self.assertTrue(res["detected"])

    def test_round_number_skips_op_return_and_zero(self):
        from src.heuristics.round_number import analyze as analyze_round_number
        tx = {"is_coinbase": False, "outputs": [
            {"index": 0, "value": 0, "script_type": "p"},
            {"index": 1, "value": 100, "script_type": "op_return"}
        ]}
        self.assertEqual(analyze_round_number(tx, []), {"detected": False})

    def test_run_all_recovers_from_individual_heuristic_errors(self):
        tx = {"is_coinbase": False, "inputs": [], "outputs": []}
        with patch("src.heuristics.HEURISTIC_MODULES", {"broken": object()}):
            with patch("src.heuristics.HEURISTIC_IDS", ["broken"]):
                with patch("src.heuristics.HEURISTIC_MODULES", {"broken": type("Broken", (), {"analyze": staticmethod(lambda *_: 1 / 0)})}):
                    result = run_all(tx, [])
        self.assertEqual(result, {"broken": {"detected": False}})


if __name__ == "__main__":
    unittest.main()
