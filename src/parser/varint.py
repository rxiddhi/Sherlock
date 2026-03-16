"""Bitcoin varint and compressed amount decoding."""

from __future__ import annotations

import struct


def _require_bytes(buf: bytes, offset: int, length: int, label: str) -> None:
    if offset < 0 or offset + length > len(buf):
        raise ValueError(f"Truncated {label}")


def read_varint(buf: bytes, offset: int) -> tuple[int, int]:
    """Read a compact-size integer."""
    _require_bytes(buf, offset, 1, "varint")
    first = buf[offset]
    if first < 0xFD:
        return first, offset + 1
    if first == 0xFD:
        _require_bytes(buf, offset + 1, 2, "varint")
        return struct.unpack_from("<H", buf, offset + 1)[0], offset + 3
    if first == 0xFE:
        _require_bytes(buf, offset + 1, 4, "varint")
        return struct.unpack_from("<I", buf, offset + 1)[0], offset + 5
    _require_bytes(buf, offset + 1, 8, "varint")
    return struct.unpack_from("<Q", buf, offset + 1)[0], offset + 9


def read_compressed_varint(buf: bytes, offset: int) -> tuple[int, int]:
    """Read Bitcoin Core's compressed varint from undo files."""
    value = 0
    while True:
        _require_bytes(buf, offset, 1, "compressed varint")
        byte = buf[offset]
        offset += 1
        value = (value << 7) | (byte & 0x7F)
        if byte & 0x80:
            value += 1
        else:
            break
    return value, offset


def decompress_amount(value: int) -> int:
    """Reverse Bitcoin Core amount compression."""
    if value == 0:
        return 0
    value -= 1
    exponent = value % 10
    value //= 10
    if exponent < 9:
        digit = (value % 9) + 1
        value //= 9
        number = value * 10 + digit
    else:
        number = value + 1
    while exponent:
        number *= 10
        exponent -= 1
    return number
