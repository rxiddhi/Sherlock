"""XOR decoding for Bitcoin Core obfuscated block storage."""

from __future__ import annotations


def read_xor_key(path: str) -> bytes:
    with open(path, "rb") as handle:
        key = handle.read(8)
    if len(key) != 8:
        raise ValueError(f"Expected 8-byte XOR key, got {len(key)} bytes")
    return key


def xor_decode(data: bytes, key: bytes) -> bytes:
    if not key or all(byte == 0 for byte in key):
        return data
    data_len = len(data)
    key_len = len(key)
    tiled_key = (key * (data_len // key_len + 1))[:data_len]
    val_data = int.from_bytes(data, "little")
    val_key = int.from_bytes(tiled_key, "little")
    return (val_data ^ val_key).to_bytes(data_len, "little")


def read_and_decode(path: str, key: bytes) -> bytes:
    with open(path, "rb") as handle:
        return xor_decode(handle.read(), key)
