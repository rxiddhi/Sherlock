"""Bitcoin block file parser."""

from __future__ import annotations

import hashlib
import math
import struct

from .script import classify_script, extract_address_id
from .varint import read_varint


MAGIC_MAINNET = b"\xf9\xbe\xb4\xd9"


def double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def parse_block_file(data: bytes) -> list[dict]:
    """Parse all blocks from a decoded blk file."""
    blocks: list[dict] = []
    offset = 0
    data_len = len(data)

    while offset + 8 <= data_len:
        if data[offset : offset + 4] != MAGIC_MAINNET:
            next_magic = data.find(MAGIC_MAINNET, offset + 1)
            if next_magic == -1:
                break
            offset = next_magic

        block_size = struct.unpack_from("<I", data, offset + 4)[0]
        block_start = offset + 8
        block_end = block_start + block_size
        if block_end > data_len:
            break

        block = parse_single_block(data[block_start:block_end])
        if block is not None:
            blocks.append(block)
        offset = block_end

    return blocks


def parse_single_block(data: bytes) -> dict | None:
    if len(data) < 81:
        return None

    header = data[:80]
    block_hash = double_sha256(header)[::-1].hex()
    timestamp = struct.unpack_from("<I", header, 68)[0]

    try:
        offset = 80
        tx_count, offset = read_varint(data, offset)
        transactions = []
        for tx_index in range(tx_count):
            tx, offset = parse_transaction(data, offset, is_coinbase=(tx_index == 0))
            transactions.append(tx)
    except (IndexError, ValueError, struct.error):
        return None

    return {
        "block_hash": block_hash,
        "block_height": decode_block_height(transactions[0]) if transactions else 0,
        "timestamp": timestamp,
        "tx_count": tx_count,
        "transactions": transactions,
    }


def parse_transaction(data: bytes, offset: int, is_coinbase: bool = False) -> tuple[dict, int]:
    if offset + 4 > len(data):
        raise ValueError("Truncated transaction version")

    tx_start = offset
    offset += 4

    marker_offset = offset
    has_witness = offset + 1 < len(data) and data[offset] == 0 and data[offset + 1] != 0
    if has_witness:
        offset += 2

    input_count, offset = read_varint(data, offset)
    script_sig = b""
    for _ in range(input_count):
        offset += 32
        offset += 4
        script_len, offset = read_varint(data, offset)
        script_sig = data[offset : offset + script_len]
        offset += script_len
        offset += 4

    output_count, offset = read_varint(data, offset)
    outputs = []
    for index in range(output_count):
        value = struct.unpack_from("<q", data, offset)[0]
        offset += 8
        script_len, offset = read_varint(data, offset)
        script_pubkey = data[offset : offset + script_len]
        offset += script_len
        script_type = classify_script(script_pubkey)
        outputs.append(
            {
                "index": index,
                "value": value,
                "script_pubkey": script_pubkey if script_type == "op_return" else b"",
                "script_type": script_type,
                "address_id": extract_address_id(script_pubkey, script_type),
            }
        )

    witness_size = 0
    if has_witness:
        witness_start = offset
        for _ in range(input_count):
            item_count, offset = read_varint(data, offset)
            for _ in range(item_count):
                item_len, offset = read_varint(data, offset)
                offset += item_len
        witness_size = offset - witness_start

    if offset + 4 > len(data):
        raise ValueError("Truncated transaction locktime")
    offset += 4
    tx_end = offset

    if has_witness:
        stripped = bytearray()
        stripped += data[tx_start : tx_start + 4]
        stripped += data[marker_offset + 2 : marker_offset + 2 + _calc_io_size(data, marker_offset + 2, input_count, output_count)]
        stripped += data[tx_end - 4 : tx_end]
        txid = double_sha256(bytes(stripped))[::-1].hex()
    else:
        txid = double_sha256(data[tx_start:tx_end])[::-1].hex()

    if has_witness:
        total_size = tx_end - tx_start
        base_size = total_size - 2 - witness_size
        weight = base_size * 4 + witness_size + 2
    else:
        weight = (tx_end - tx_start) * 4
    vsize = math.ceil(weight / 4)

    return (
        {
            "txid": txid,
            "inputs": [],
            "input_count": input_count,
            "outputs": outputs,
            "vsize": vsize,
            "is_coinbase": is_coinbase and input_count > 0,
            "coinbase_script_sig": script_sig if is_coinbase and input_count > 0 else b"",
        },
        offset,
    )


def _calc_io_size(data: bytes, offset: int, input_count: int, output_count: int) -> int:
    start = offset
    _, offset = read_varint(data, offset)
    for _ in range(input_count):
        offset += 36
        script_len, offset = read_varint(data, offset)
        offset += script_len + 4
    _, offset = read_varint(data, offset)
    for _ in range(output_count):
        offset += 8
        script_len, offset = read_varint(data, offset)
        offset += script_len
    return offset - start


def decode_block_height(coinbase_tx: dict) -> int:
    script_sig = coinbase_tx.get("coinbase_script_sig")
    if script_sig is None:
        if not coinbase_tx.get("inputs"):
            return 0
        script_sig = coinbase_tx["inputs"][0].get("script_sig", b"")
    if not script_sig:
        return 0
    size = script_sig[0]
    if size == 0 or size > 8 or len(script_sig) < 1 + size:
        return 0
    return int.from_bytes(script_sig[1 : 1 + size], "little")
