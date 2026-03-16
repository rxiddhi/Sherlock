#Detect CoinJoin-like equal-output patterns.

from collections import Counter


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}

    input_count = tx.get("input_count", len(tx.get("inputs", [])))
    if input_count < 3:
        return {"detected": False}

    values = [output["value"] for output in tx["outputs"] if output["script_type"] != "op_return" and output["value"] > 0]
    if len(values) < 3:
        return {"detected": False}

    value, count = Counter(values).most_common(1)[0]
    if count < 2:
        return {"detected": False}

    return {
        "detected": True,
        "equal_output_count": count,
        "equal_output_value": value,
        "input_count": input_count,
        "output_count": len(tx["outputs"]),
    }
