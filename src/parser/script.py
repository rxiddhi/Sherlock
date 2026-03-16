"""Bitcoin script classification and undo-script decompression."""

from __future__ import annotations


def classify_script(script: bytes) -> str:
    """Classify a scriptPubKey by common output type."""
    length = len(script)
    if length >= 1 and script[0] == 0x6A:
        return "op_return"
    if length == 25 and script[:3] == b"\x76\xa9\x14" and script[-2:] == b"\x88\xac":
        return "p2pkh"
    if length == 23 and script[:2] == b"\xa9\x14" and script[-1:] == b"\x87":
        return "p2sh"
    if length == 22 and script[:2] == b"\x00\x14":
        return "p2wpkh"
    if length == 34 and script[:2] == b"\x00\x20":
        return "p2wsh"
    if length == 34 and script[:2] == b"\x51\x20":
        return "p2tr"
    return "unknown"


def extract_address_id(script: bytes, script_type: str) -> str:
    """Extract a stable fingerprint for reuse detection."""
    if script_type == "p2pkh":
        return script[3:23].hex()
    if script_type == "p2sh":
        return script[2:22].hex()
    if script_type in {"p2wpkh", "p2wsh", "p2tr"}:
        return script[2:].hex()
    if script_type == "op_return":
        return ""
    return script.hex() if script else ""


def decompress_script(script_type_code: int, data: bytes) -> bytes:
    """Decompress Bitcoin Core undo script encoding."""
    if script_type_code == 0:
        return b"\x76\xa9\x14" + data[:20] + b"\x88\xac"
    if script_type_code == 1:
        return b"\xa9\x14" + data[:20] + b"\x87"
    if script_type_code in (2, 3):
        pubkey = bytes([script_type_code]) + data[:32]
        return bytes([len(pubkey)]) + pubkey + b"\xac"
    if script_type_code in (4, 5):
        prefix = 0x02 + (script_type_code - 4)
        pubkey = bytes([prefix]) + data[:32]
        return bytes([len(pubkey)]) + pubkey + b"\xac"
    return data
