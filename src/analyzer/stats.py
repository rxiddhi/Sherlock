"""Statistics and aggregation helpers."""

from __future__ import annotations

import statistics


SCRIPT_ORDER = ["p2wpkh", "p2tr", "p2sh", "p2pkh", "p2wsh", "op_return", "unknown"]


def compute_fee_rate_stats(fee_rates: list[float]) -> dict:
    valid = sorted(rate for rate in fee_rates if rate is not None and rate >= 0)
    if not valid:
        return {"min_sat_vb": 0.0, "max_sat_vb": 0.0, "median_sat_vb": 0.0, "mean_sat_vb": 0.0}
    return {
        "min_sat_vb": round(min(valid), 1),
        "max_sat_vb": round(max(valid), 1),
        "median_sat_vb": round(statistics.median(valid), 1),
        "mean_sat_vb": round(statistics.mean(valid), 1),
    }


def compute_script_distribution(transactions: list[dict]) -> dict:
    counts = {script_type: 0 for script_type in SCRIPT_ORDER}
    for tx in transactions:
        for output in tx.get("outputs", []):
            counts[output.get("script_type", "unknown")] = counts.get(output.get("script_type", "unknown"), 0) + 1
    return {key: value for key, value in counts.items() if value > 0}


def aggregate_summaries(summaries: list[dict]) -> dict:
    all_heuristics = sorted({heuristic for summary in summaries for heuristic in summary.get("heuristics_applied", [])})
    script_distribution = {}
    all_fee_rates: list[float] = []
    for summary in summaries:
        for key, value in summary.get("script_type_distribution", {}).items():
            script_distribution[key] = script_distribution.get(key, 0) + value
        all_fee_rates.extend(summary.get("_fee_rates", []))
    return {
        "total_transactions_analyzed": sum(summary["total_transactions_analyzed"] for summary in summaries),
        "heuristics_applied": all_heuristics,
        "flagged_transactions": sum(summary["flagged_transactions"] for summary in summaries),
        "script_type_distribution": script_distribution,
        "fee_rate_stats": compute_fee_rate_stats(all_fee_rates),
    }
