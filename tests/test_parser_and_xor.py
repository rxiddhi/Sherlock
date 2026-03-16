import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.parser.block_parser import decode_block_height
from src.parser.script import classify_script, decompress_script, extract_address_id
from src.parser.undo_parser import parse_block_undo, parse_tx_undo, read_script
from src.parser.varint import read_compressed_varint, read_varint
from src.parser.xor import read_and_decode, read_xor_key, xor_decode


class ParserAndXorTests(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent

    def test_read_varint_supports_all_prefixes(self):
        self.assertEqual(read_varint(bytes([252]), 0), (252, 1))
        self.assertEqual(read_varint(bytes([0xFD, 0x34, 0x12]), 0), (0x1234, 3))
        self.assertEqual(read_varint(bytes([0xFE, 0x78, 0x56, 0x34, 0x12]), 0), (0x12345678, 5))
        self.assertEqual(
            read_varint(bytes([0xFF, 1, 2, 3, 4, 5, 6, 7, 8]), 0),
            (0x0807060504030201, 9),
        )

    def test_varint_readers_reject_truncated_buffers(self):
        with self.assertRaises(ValueError):
            read_varint(b"", 0)
        with self.assertRaises(ValueError):
            read_varint(bytes([0xFE, 1, 2]), 0)
        with self.assertRaises(ValueError):
            read_compressed_varint(b"", 0)
        with self.assertRaises(ValueError):
            read_compressed_varint(bytes([0x80]), 0)

    def test_classify_script_and_extract_address_id_cover_common_types(self):
        p2sh = bytes.fromhex("a914" + "11" * 20 + "87")
        p2wpkh = bytes.fromhex("0014" + "22" * 20)
        p2tr = bytes.fromhex("5120" + "33" * 32)
        unknown = b"\x51"

        p2wsh = bytes.fromhex("0020" + "44" * 32)
        op_return = bytes.fromhex("6a" + "55" * 10)

        self.assertEqual(classify_script(p2sh), "p2sh")
        self.assertEqual(extract_address_id(p2sh, "p2sh"), "11" * 20)
        self.assertEqual(classify_script(p2wpkh), "p2wpkh")
        self.assertEqual(extract_address_id(p2wpkh, "p2wpkh"), "22" * 20)
        self.assertEqual(classify_script(p2wsh), "p2wsh")
        self.assertEqual(extract_address_id(p2wsh, "p2wsh"), "44" * 32)
        self.assertEqual(classify_script(p2tr), "p2tr")
        self.assertEqual(extract_address_id(p2tr, "p2tr"), "33" * 32)
        self.assertEqual(classify_script(op_return), "op_return")
        self.assertEqual(extract_address_id(op_return, "op_return"), "")
        self.assertEqual(classify_script(unknown), "unknown")
        self.assertEqual(extract_address_id(unknown, "unknown"), "51")

    def test_decompress_script_handles_compressed_and_passthrough_types(self):
        payload20 = bytes.fromhex("aa" * 20)
        payload32 = bytes.fromhex("bb" * 32)
        self.assertEqual(classify_script(decompress_script(1, payload20)), "p2sh")
        self.assertEqual(decompress_script(2, payload32), bytes([33, 0x02]) + payload32 + b"\xac")
        self.assertEqual(decompress_script(3, payload32), bytes([33, 0x03]) + payload32 + b"\xac")
        self.assertEqual(decompress_script(4, payload32), bytes([33, 0x02]) + payload32 + b"\xac")
        self.assertEqual(decompress_script(99, b"raw"), b"raw")

    def test_read_script_supports_raw_and_standard_forms(self):
        payload20 = bytes.fromhex("44" * 20)
        script, offset = read_script(0, payload20 + b"rest", 0)
        self.assertEqual(classify_script(script), "p2pkh")
        self.assertEqual(offset, 20)

        raw_script, offset = read_script(9, b"abcXYZ", 0)
        self.assertEqual(raw_script, b"abc")
        self.assertEqual(offset, 3)

    def test_read_script_rejects_truncated_payloads(self):
        with self.assertRaises(ValueError):
            read_script(0, b"\x01" * 19, 0)
        with self.assertRaises(ValueError):
            read_script(2, b"\x02" * 31, 0)
        with self.assertRaises(ValueError):
            read_script(10, b"abc", 0)

    def test_parse_tx_undo_decodes_height_amount_and_script(self):
        data = bytes(
            [
                1,
                2,
                1,
                9,
                0,
            ]
        ) + bytes.fromhex("55" * 20)
        prevouts, offset = parse_tx_undo(data, 0, len(data))
        self.assertEqual(offset, len(data))
        self.assertEqual(len(prevouts), 1)
        self.assertEqual(prevouts[0]["height"], 1)
        self.assertEqual(prevouts[0]["value"], 100_000_000)
        self.assertEqual(prevouts[0]["script_type"], "p2pkh")
        self.assertEqual(prevouts[0]["address_id"], "55" * 20)

    def test_parse_block_undo_ignores_checksum_only_payload(self):
        self.assertEqual(parse_block_undo(b"\x00" * 32), [])

    def test_parse_block_undo_returns_empty_for_corrupt_header(self):
        self.assertEqual(parse_block_undo(b"\xfd" + b"\x00" * 31), [])

    def test_decode_block_height_handles_valid_and_invalid_coinbase_scripts(self):
        self.assertEqual(decode_block_height({"inputs": [{"script_sig": b"\x02\x10\x27"}]}), 10_000)
        self.assertEqual(decode_block_height({"inputs": [{"script_sig": b""}]}), 0)
        self.assertEqual(decode_block_height({"inputs": [{"script_sig": b"\x09too-short"}]}), 0)
        self.assertEqual(decode_block_height({"inputs": []}), 0)

    def test_xor_decode_is_noop_for_zero_or_empty_keys(self):
        self.assertEqual(xor_decode(b"abc", b""), b"abc")
        self.assertEqual(xor_decode(b"abc", b"\x00" * 8), b"abc")

    def test_xor_decode_and_file_helpers_round_trip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, "xor.dat")
            data_path = os.path.join(tmpdir, "blk.dat")
            key = b"12345678"
            original = b"payload"
            encoded = xor_decode(original, key)
            with open(key_path, "wb") as handle:
                handle.write(key)
            with open(data_path, "wb") as handle:
                handle.write(encoded)

            self.assertEqual(read_xor_key(key_path), key)
            self.assertEqual(read_and_decode(data_path, key), original)

    def test_read_xor_key_requires_exactly_eight_bytes(self):
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(b"short")
            path = handle.name
        try:
            with self.assertRaises(ValueError):
                read_xor_key(path)
        finally:
            os.unlink(path)

    def test_cli_sh_requires_exactly_three_file_arguments_and_keeps_stderr_clean(self):
        completed = subprocess.run(
            ["./cli.sh", "--block", "a", "b", "c", "d"],
            cwd=self.repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stderr, "")
        self.assertIn('"code":"INVALID_ARGS"', completed.stdout)


if __name__ == "__main__":
    unittest.main()
