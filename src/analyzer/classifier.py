"""Transaction classification based on heuristic results."""


def classify(tx: dict, heuristic_results: dict) -> str:
    if tx.get("is_coinbase"):
        return "simple_payment"
    if heuristic_results.get("coinjoin", {}).get("detected"):
        return "coinjoin"
    if heuristic_results.get("consolidation", {}).get("detected"):
        return "consolidation"
    if heuristic_results.get("self_transfer", {}).get("detected"):
        return "self_transfer"

    outputs = [output for output in tx["outputs"] if output["script_type"] != "op_return"]
    if len(outputs) >= 5:
        return "batch_payment"
    if len(outputs) <= 3 and heuristic_results.get("change_detection", {}).get("detected"):
        return "simple_payment"
    if len(outputs) == 1:
        return "simple_payment"
    return "unknown"
