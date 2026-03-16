import unittest

from src.parser.script import classify_script, decompress_script
from src.parser.varint import decompress_amount, read_compressed_varint


class ParserUtilityTests(unittest.TestCase):
    def test_compressed_varint_example(self):
        value, offset = read_compressed_varint(bytes([0x80, 0x00]), 0)
        self.assertEqual(value, 128)
        self.assertEqual(offset, 2)

    def test_decompress_amount(self):
        self.assertEqual(decompress_amount(0), 0)
        self.assertEqual(decompress_amount(9), 100_000_000)

    def test_decompress_p2pkh_script(self):
        script = decompress_script(0, bytes.fromhex("11" * 20))
        self.assertEqual(classify_script(script), "p2pkh")


if __name__ == "__main__":
    unittest.main()
