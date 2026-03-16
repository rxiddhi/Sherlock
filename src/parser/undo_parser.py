"""Bitcoin undo file parser."""

from __future__ import annotations

from .script import classify_script, decompress_script, extract_address_id
from .varint import decompress_amount, read_compressed_varint, read_varint


MAGIC_MAINNET = b"\xf9\xbe\xb4\xd9"


def parse_undo_file(data: bytes) -> list[list[list[dict]]]:
    """Parse all block undo entries from a decoded rev file."""
    blocks: list[list[list[dict]]] = []
    offset = 0
    data_len = len(data)

    while offset + 8 <= data_len:
        if data[offset : offset + 4] != MAGIC_MAINNET:
            next_magic = data.find(MAGIC_MAINNET, offset + 1)
            if next_magic == -1:
                break
            offset = next_magic

        size = int.from_bytes(data[offset + 4 : offset + 8], "little")
        start = offset + 8
        end = start + size
        if end > data_len:
            break
        try:
            blocks.append(parse_block_undo(data[start:end]))
        except Exception:
            blocks.append([])
        offset = end

    return blocks


def parse_block_undo(data: bytes) -> list[list[dict]]:
    if len(data) <= 32:
        return []

    offset = 0
    end = len(data) - 32
    try:
        tx_count, offset = read_varint(data, offset)
    except ValueError:
        return []
    tx_undos = []
    for _ in range(tx_count):
        try:
            prevouts, offset = parse_tx_undo(data, offset, end)
        except ValueError:
            break
        tx_undos.append(prevouts)
    return tx_undos


def parse_tx_undo(data: bytes, offset: int, end: int) -> tuple[list[dict], int]:
    input_count, offset = read_varint(data, offset)
    prevouts = []

    for _ in range(input_count):
        if offset >= end:
            break
        code, offset = read_compressed_varint(data, offset)
        height = code >> 1
        if height > 0:
            _, offset = read_compressed_varint(data, offset)

        amount_code, offset = read_compressed_varint(data, offset)
        value = decompress_amount(amount_code)

        script_code, offset = read_compressed_varint(data, offset)
        script, offset = read_script(script_code, data, offset)
        script_type = classify_script(script)
        prevouts.append(
            {
                "value": value,
                "script_type": script_type,
                "address_id": extract_address_id(script, script_type),
                "height": height,
            }
        )

    return prevouts, offset


def read_script(script_code: int, data: bytes, offset: int) -> tuple[bytes, int]:
    if script_code in (0, 1):
        if offset + 20 > len(data):
            raise ValueError("Truncated undo script payload")
        payload = data[offset : offset + 20]
        return decompress_script(script_code, payload), offset + 20
    if script_code in (2, 3, 4, 5):
        if offset + 32 > len(data):
            raise ValueError("Truncated undo script payload")
        payload = data[offset : offset + 32]
        return decompress_script(script_code, payload), offset + 32
    raw_length = script_code - 6
    if raw_length < 0 or offset + raw_length > len(data):
        raise ValueError("Truncated undo script payload")
    payload = data[offset : offset + raw_length]
    return payload, offset + raw_length
