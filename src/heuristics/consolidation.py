#Detect many-input / few-output consolidations.


def analyze(tx: dict, prevouts: list[dict]) -> dict:
    if tx.get("is_coinbase"):
        return {"detected": False}
    input_count = tx.get("input_count", len(tx.get("inputs", [])))
    outputs = [output for output in tx["outputs"] if output["script_type"] != "op_return"]
    if input_count < 5 or len(outputs) > 2:
        return {"detected": False}
    input_types = {prevout.get("script_type") for prevout in prevouts if prevout.get("script_type") not in {None, "unknown"}}
    output_types = {output["script_type"] for output in outputs if output["script_type"] != "unknown"}
    return {
        "detected": True,
        "input_count": input_count,
        "output_count": len(outputs),
        "same_script_type": bool(input_types & output_types) if input_types and output_types else True,
    }
