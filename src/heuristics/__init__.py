"""Heuristic runner."""

from __future__ import annotations

from . import address_reuse, change_detection, cioh, coinjoin, consolidation, op_return, peeling_chain, round_number, self_transfer


HEURISTIC_IDS = [
    "cioh",
    "change_detection",
    "address_reuse",
    "coinjoin",
    "consolidation",
    "self_transfer",
    "peeling_chain",
    "op_return",
    "round_number_payment",
]

HEURISTIC_MODULES = {
    "cioh": cioh,
    "change_detection": change_detection,
    "address_reuse": address_reuse,
    "coinjoin": coinjoin,
    "consolidation": consolidation,
    "self_transfer": self_transfer,
    "peeling_chain": peeling_chain,
    "op_return": op_return,
    "round_number_payment": round_number,
}


def run_all(tx: dict, prevouts: list[dict]) -> dict:
    results = {}
    for heuristic_id, module in HEURISTIC_MODULES.items():
        try:
            results[heuristic_id] = module.analyze(tx, prevouts)
        except Exception:
            results[heuristic_id] = {"detected": False}
    return results
