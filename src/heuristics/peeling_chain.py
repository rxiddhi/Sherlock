#Detect local peeling-chain shapes.


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    outputs = [output for output in tx["outputs"] if output["script_type"] != "op_return"]
    if len(outputs) != 2:
        return {"detected": False}
    total = sum(output["value"] for output in outputs)
    if total <= 0:
        return {"detected": False}
    small = min(outputs, key=lambda output: output["value"])
    large = max(outputs, key=lambda output: output["value"])
    ratio = small["value"] / total
    if ratio > 0.10:
        return {"detected": False}
    return {
        "detected": True,
        "small_output_index": small["index"],
        "large_output_index": large["index"],
        "small_ratio": round(ratio, 4),
    }
