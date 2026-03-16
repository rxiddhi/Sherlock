"""Main analysis orchestration."""

from __future__ import annotations

import os

from ..heuristics import HEURISTIC_IDS, run_all
from ..parser.block_parser import parse_block_file
from ..parser.undo_parser import parse_undo_file
from ..parser.xor import read_and_decode, read_xor_key
from .classifier import classify
from .stats import aggregate_summaries, compute_fee_rate_stats, compute_script_distribution


def analyze_block_file(blk_path: str, rev_path: str, xor_path: str) -> dict:
    xor_key = read_xor_key(xor_path)
    blocks = parse_block_file(read_and_decode(blk_path, xor_key))
    undo_blocks = parse_undo_file(read_and_decode(rev_path, xor_key))

    block_results = []
    summaries = []
    for index, block in enumerate(blocks):
        undo_for_block = undo_blocks[index] if index < len(undo_blocks) else []
        result = analyze_single_block(block, undo_for_block, index)
        block_results.append(result)
        summaries.append(result["analysis_summary"])

    return {
        "ok": True,
        "mode": "chain_analysis",
        "file": os.path.basename(blk_path),
        "block_count": len(block_results),
        "analysis_summary": aggregate_summaries(summaries),
        "blocks": block_results,
    }


def analyze_single_block(block: dict, undo_records: list[list[dict]], block_index: int) -> dict:
    transactions = block["transactions"]
    analyzed = []
    fee_rates = []
    flagged = 0
    undo_index = 0
    heuristic_counts = {heuristic: 0 for heuristic in HEURISTIC_IDS}
    classification_counts: dict[str, int] = {}
    notable_transactions = []

    for tx in transactions:
        prevouts = []
        if not tx.get("is_coinbase") and undo_index < len(undo_records):
            prevouts = undo_records[undo_index]
            undo_index += 1

        heuristic_results = run_all(tx, prevouts)
        classification = classify(tx, heuristic_results)

        if prevouts and not tx.get("is_coinbase"):
            input_total = sum(prevout.get("value", 0) for prevout in prevouts)
            output_total = sum(output["value"] for output in tx["outputs"])
            fee = input_total - output_total
            if fee >= 0 and tx["vsize"] > 0:
                fee_rates.append(round(fee / tx["vsize"], 1))

        if any(result.get("detected") for result in heuristic_results.values()):
            flagged += 1

        entry = {"txid": tx["txid"], "heuristics": heuristic_results, "classification": classification}
        classification_counts[classification] = classification_counts.get(classification, 0) + 1
        for heuristic, details in heuristic_results.items():
            if details.get("detected"):
                heuristic_counts[heuristic] = heuristic_counts.get(heuristic, 0) + 1

        if classification in {"coinjoin", "consolidation", "self_transfer", "batch_payment"} and len(notable_transactions) < 12:
            notable_transactions.append(entry)

        if block_index == 0:
            analyzed.append(entry)

    summary = {
        "total_transactions_analyzed": block["tx_count"],
        "heuristics_applied": list(HEURISTIC_IDS),
        "flagged_transactions": flagged,
        "script_type_distribution": compute_script_distribution(transactions),
        "fee_rate_stats": compute_fee_rate_stats(fee_rates),
        "_fee_rates": fee_rates,
        "_heuristic_counts": heuristic_counts,
        "_classification_counts": classification_counts,
    }

    return {
        "block_hash": block["block_hash"],
        "block_height": block["block_height"],
        "tx_count": block["tx_count"],
        "timestamp": block["timestamp"],
        "analysis_summary": summary,
        "transactions": analyzed if block_index == 0 else [],
        "_notable_transactions": notable_transactions,
    }
